#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Clonado de repositorios de GitHub a este ordenador (spec 097, fase 3). Solo lee de GitHub; no sube nada.

Flujo: simular (no toca el disco) -> clonar (exige esa simulación idéntica, reciente) en segundo plano, uno tras otro.
Los nombres no se fían del navegador: solo se clona lo que esté en el listado que el servidor pide a GitHub en ese momento, y la
dirección la construye el servidor. El token viaja a git por variables de entorno (nunca en argumentos, ni en .git/config, ni en
el `origin`). Del contenido clonado no se ejecuta nada (sin hooks, sin submódulos, sin LFS, sin fsmonitor). Solo librería estándar."""

import base64
import contextvars
import difflib
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import github_login as gh  # noqa: E402
from github_login import ErrorGitHub  # noqa: E402
from textos import tp  # noqa: E402,F401  (los mensajes de error salen de textos.py, es/en, por la clave de ErrorGitHub)

VIDA_SIMULACION = 600          # segundos que vale una simulación para autorizar el clonado real
TIMEOUT_REPO = 600             # tiempo máximo por repositorio (regla 8)
TIMEOUT_LECTURA = 30
MARGEN_ESPACIO = 1.5           # el tamaño de la API es aproximado: se pide un 50 % más de sitio
UMBRAL_SUPERFICIAL_KB = 200 * 1024   # a partir de ~200 MB se clona con --depth 1
TOPE_SELECCION = 500
TOPE_RUTA = 500
TOPE_HIJAS = 300                # carpetas hijas que se miran, como mucho, al buscar clones ya existentes
NOMBRE_OK = re.compile(r"^[A-Za-z0-9._-]+$")
RESERVADOS = {"con", "prn", "aux", "nul", *("com%d" % i for i in range(1, 10)), *("lpt%d" % i for i in range(1, 10))}
SE_PARECE_A_ENV = (".env.example", ".env.sample", ".env.template", "example.env", ".env.dist")

AHORA = time.time              # reloj sustituible en pruebas
_CERROJO = threading.Lock()
_SIMULACIONES = {}             # (nombres ordenados, carpeta) -> momento de la simulación
_TRABAJOS = {}
_ACTIVO = [None]


# ---------------------------------------------------------------- git (sustituible en pruebas)
def _matar(p):
    try:
        if sys.platform == "win32":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(p.pid)], capture_output=True, timeout=15)
        p.kill()
    except Exception:  # noqa: BLE001  (ya había terminado)
        pass


def git_real(args, env, timeout, parar):
    """(código, texto de salida). -1 tiempo agotado, -2 sin git, -3 parado por el usuario."""
    try:
        p = subprocess.Popen(["git"] + list(args), env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except OSError:
        return -2, ""
    fin = AHORA() + timeout
    while True:
        try:
            salida, _ = p.communicate(timeout=0.5)
            return p.returncode, (salida or b"").decode("utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            if parar():
                _matar(p)
                p.communicate()
                return -3, ""
            if AHORA() > fin:
                _matar(p)
                p.communicate()
                return -1, ""


GIT = git_real
URL = lambda nombre: "https://github.com/%s.git" % nombre   # noqa: E731  (las pruebas apuntan a un repositorio local)


def _env(token):
    """Entorno de git: el token va solo aquí (copia del entorno; el del proceso no se toca). Sin hooks, sin ayudantes de credenciales."""
    e = dict(os.environ)
    e["GIT_TERMINAL_PROMPT"] = "0"
    e["GCM_INTERACTIVE"] = "never"
    cfg = [("core.hooksPath", os.devnull), ("core.fsmonitor", "false"), ("credential.helper", ""),
           ("filter.lfs.smudge", ""), ("filter.lfs.process", ""), ("filter.lfs.required", "false"), ("protocol.ext.allow", "never")]
    if token:
        cab = "AUTHORIZATION: basic " + base64.b64encode(("x-access-token:" + token).encode("utf-8")).decode("ascii")
        cfg.append(("http.https://github.com/.extraheader", cab))
    e["GIT_CONFIG_COUNT"] = str(len(cfg))
    for i, (k, v) in enumerate(cfg):
        e["GIT_CONFIG_KEY_%d" % i], e["GIT_CONFIG_VALUE_%d" % i] = k, v
    return e


# ---------------------------------------------------------------- validaciones
def nombre_valido(texto):
    if not isinstance(texto, str) or not NOMBRE_OK.match(texto) or texto in (".", "..") or texto.endswith("."):
        return False
    return texto.split(".")[0].lower() not in RESERVADOS


_SUFIJO_TOC = re.compile(r"^(.+?)[_-](Mainline|Vanilla|Classic|Cata|Wrath|TBC|BCC|Mists|Standard|WOTLKC|TBCC)$", re.I)


def nombre_de_addon(archivos):
    """Nombre de carpeta de un addon de WoW a partir de los archivos de la raíz del repositorio: el de su `.toc` (WoW exige que la carpeta
    se llame igual), sin el sufijo de versión del juego (`_Mainline`…). None si no hay `.toc` o el nombre no es seguro de escribir en un .bat."""
    nombres = []
    for f in archivos if isinstance(archivos, (list, tuple)) else []:
        if isinstance(f, str) and f.lower().endswith(".toc"):
            base = f[:-4]
            m = _SUFIJO_TOC.match(base)
            nombres.append(m.group(1) if m else base)
    nombres = [n for n in nombres if nombre_valido(n) and len(n) <= 100]
    return min(nombres, key=len) if nombres else None


def script_clonado(nombre, addon=None):
    """(nombre del archivo, texto) de un .bat de Windows que clona `propietario/repositorio` en la carpeta donde se guarde.
    Con `addon` (nombre de carpeta de un addon de WoW, ver `nombre_de_addon`) añade al final, tras clonar, la pregunta de enlazar la carpeta
    con `Interface\\AddOns` de WoW (enlace de carpeta `mklink /J`: lo que cambies en una aparece en la otra).
    Sin claves ni rutas: los nombres se validan aquí, antes de escribirlos en el archivo (solo letras, cifras, punto, guion y guion bajo).
    ErrorGitHub si no son nombres con esa forma."""
    prop, barra, rep = nombre.partition("/") if isinstance(nombre, str) else ("", "", "")
    if not barra or not (nombre_valido(prop) and nombre_valido(rep)) or len(nombre) > 200:
        raise ErrorGitHub("web_gh_err_clon_nombre", 400)
    if addon is not None and not (isinstance(addon, str) and nombre_valido(addon) and len(addon) <= 100):
        raise ErrorGitHub("web_gh_err_clon_nombre", 400)
    url = "https://github.com/%s/%s.git" % (prop, rep)
    siguiente = "goto wow" if addon else "goto fin"
    lineas = [
        "@echo off", 'cd /d "%~dp0"', "echo.",
        "echo " + tp("bat_clonando") % nombre,
        "where git >nul 2>nul", "if errorlevel 1 goto singit",
        'if exist "%s\\" goto existe' % rep,
        'git clone "%s"' % url, "if errorlevel 1 goto fallo",
        "echo.", "echo " + tp("bat_ok") % rep, siguiente,
        ":singit", "echo " + tp("bat_sin_git"), "goto fin",
        ":existe", "echo " + tp("bat_existe") % rep, siguiente,
        ":fallo", "echo " + tp("bat_fallo"), "goto fin",
    ]
    if addon:
        lineas += [
            ":wow", "echo.", "echo " + tp("bat_wow_es") % addon,
            'set "ADD=%ProgramFiles(x86)%\\World of Warcraft\\_retail_\\Interface\\AddOns"',
            "echo " + tp("bat_wow_propuesta"), "echo %ADD%",
            'set "RESP=#"', 'set /p "RESP=%s"' % tp("bat_wow_resp"),
            "set RESP=%RESP:\"=%",  # quita las comillas si la ruta se pega entre comillas
            'if /i "%RESP%"=="N" goto fin',
            'if not "%RESP%"=="#" set "ADD=%RESP%"',  # «#» = solo Enter: se queda la carpeta propuesta
            'if not exist "%ADD%\\" goto wowno',
            'if exist "%ADD%\\' + addon + '" goto wowya',
            'mklink /J "%ADD%\\' + addon + '" "%~dp0' + rep + '"',
            "if errorlevel 1 goto wowfallo",
            "echo " + tp("bat_wow_ok") % addon, "goto fin",
            ":wowno", "echo " + tp("bat_wow_no"), "goto fin",
            ":wowya", "echo " + tp("bat_wow_ya") % addon, "goto fin",
            ":wowfallo", "echo " + tp("bat_wow_fallo"),
        ]
    lineas += [":fin", "echo.", "echo " + tp("bat_pausa"), "pause >nul", ""]
    return "clonar-%s.bat" % rep, "\r\n".join(lineas)


def carpeta_sugerida():
    return os.path.join(os.path.expanduser("~"), "Proyectos")


def _carpeta(texto):
    """Ruta absoluta y real de la carpeta de destino, o ErrorGitHub. No exige que exista (se crea al clonar)."""
    if not isinstance(texto, str) or not texto.strip() or len(texto) > TOPE_RUTA or "\0" in texto:
        raise ErrorGitHub("web_gh_err_clon_carpeta", 400)
    ruta = os.path.expandvars(os.path.expanduser(texto.strip()))
    if not os.path.isabs(ruta):
        raise ErrorGitHub("web_gh_err_clon_carpeta", 400)
    ruta = os.path.realpath(ruta)
    partes = [p.lower() for p in re.split(r"[\\/]", ruta)]
    if ".brain" in partes or os.path.dirname(ruta) == ruta:   # ni dentro de .brain/ ni la raíz de una unidad
        raise ErrorGitHub("web_gh_err_clon_carpeta", 400)
    existente = ruta
    while not os.path.exists(existente):
        existente = os.path.dirname(existente)
    p = existente
    while True:  # ni dentro de otro repositorio
        if os.path.exists(os.path.join(p, ".git")):
            raise ErrorGitHub("web_gh_err_clon_carpeta", 400)
        sup = os.path.dirname(p)
        if sup == p:
            break
        p = sup
    if not os.path.isdir(existente) or not os.access(existente, os.W_OK):
        raise ErrorGitHub("web_gh_err_clon_carpeta", 400)
    return ruta, existente


def _seleccion(datos):
    sel = datos.get("repos") if isinstance(datos, dict) else None
    if not isinstance(sel, list) or not sel or len(sel) > TOPE_SELECCION or not all(isinstance(s, str) for s in sel):
        raise ErrorGitHub("web_gh_err_clon_vacio", 400)
    vistos, res = set(), []
    for s in sel:
        if s not in vistos:
            vistos.add(s)
            res.append(s)
    return res


def _origen_de(dest):
    """URL del origin leída del texto de .git/config (sin ejecutar git), o None."""
    try:
        with open(os.path.join(dest, ".git", "config"), encoding="utf-8", errors="replace") as f:
            m = re.search(r'\[remote "origin"\][^\[]*?\burl\s*=\s*(\S+)', f.read())
        return m.group(1) if m else None
    except OSError:
        return None


def _norm(url):
    return re.sub(r"(\.git)?/*$", "", (url or "").strip()).lower()


def _estado_destino(dest, nombre):
    if not os.path.lexists(dest):
        return "nuevo"
    if os.path.isdir(os.path.join(dest, ".git")) and _norm(_origen_de(dest)) == _norm(URL(nombre)):
        return "saltado"
    return "conflicto"


def _plan(seleccion, carpeta, listado):
    """Cruza lo pedido con el listado de GitHub y decide la carpeta y el estado de cada repositorio."""
    por_nombre = {r["nombre"]: r for r in listado["repos"]}
    usados, items = set(), []
    for nombre in seleccion:
        r = por_nombre.get(nombre)
        if r is None:
            raise ErrorGitHub("web_gh_err_clon_no_listado", 400)
        prop, _, rep = nombre.partition("/")
        if not (nombre_valido(prop) and nombre_valido(rep)):
            raise ErrorGitHub("web_gh_err_clon_nombre", 400)
        local = rep if rep.lower() not in usados else prop + "-" + rep
        usados.add(local.lower())
        dest = os.path.join(carpeta, local)
        estado = "conflicto" if (local.lower() in [i["local"].lower() for i in items]) else _estado_destino(dest, nombre)
        items.append({"nombre": nombre, "local": local, "destino": dest, "estado": estado, "kb": r["kb"],
                      "privado": r["privado"], "superficial": r["kb"] >= UMBRAL_SUPERFICIAL_KB, "arnes": None, "nota": ""})
    return items


def _publico(items):
    return [{k: i[k] for k in ("nombre", "local", "estado", "kb", "privado", "superficial", "arnes", "nota", "env",
                               "sucio", "sin_subir", "stash", "peligro")
             if k in i} for i in items]


# ---------------------------------------------------------------- simulación
def simular(datos):
    """No toca el disco. Dice qué es nuevo, qué se salta y si cabe, y guarda la simulación para autorizar el clonado."""
    seleccion = _seleccion(datos)
    carpeta, existente = _carpeta(datos.get("carpeta"))
    items = _plan(seleccion, carpeta, gh.repositorios())
    nuevos = [i for i in items if i["estado"] == "nuevo"]
    necesario = int(sum(i["kb"] for i in nuevos) * 1024 * MARGEN_ESPACIO)
    try:
        libre = shutil.disk_usage(existente).free
    except OSError:
        libre = 0
    cabe = libre >= necesario
    with _CERROJO:
        for k in [k for k, t in _SIMULACIONES.items() if AHORA() - t > VIDA_SIMULACION]:
            del _SIMULACIONES[k]
        if cabe:
            _SIMULACIONES[(tuple(sorted(seleccion)), carpeta)] = AHORA()
    return {"carpeta": carpeta, "repos": _publico(items), "nuevos": len(nuevos), "kb": sum(i["kb"] for i in nuevos),
            "libre": libre, "cabe": cabe, "vida": VIDA_SIMULACION}


# ---------------------------------------------------------------- clonado real
def clonar(datos):
    seleccion = _seleccion(datos)
    carpeta, _ = _carpeta(datos.get("carpeta"))
    clave = (tuple(sorted(seleccion)), carpeta)
    with _CERROJO:
        t = _SIMULACIONES.get(clave)
        if t is None or AHORA() - t > VIDA_SIMULACION:
            _SIMULACIONES.pop(clave, None)
            raise ErrorGitHub("web_gh_err_clon_sin_simulacion", 409)
        if _ACTIVO[0] is not None and _TRABAJOS[_ACTIVO[0]]["estado"] == "corriendo":
            raise ErrorGitHub("web_gh_err_clon_ocupado", 409)
    if GIT is git_real and not shutil.which("git"):
        raise ErrorGitHub("web_gh_err_clon_sin_git", 500)
    items = _plan(seleccion, carpeta, gh.repositorios())   # se vuelve a pedir el listado: lo que vale es lo de ahora
    ident = uuid.uuid4().hex[:12]
    trabajo = {"id": ident, "estado": "corriendo", "parada": False, "carpeta": carpeta, "items": items}
    with _CERROJO:
        _TRABAJOS[ident] = trabajo
        _ACTIVO[0] = ident
        _SIMULACIONES.pop(clave, None)   # una simulación autoriza un solo clonado
    # el hilo hereda el contexto de quien lo pidió: en modo servidor así usa el token de ESE usuario y ningún otro
    hilo = threading.Thread(target=contextvars.copy_context().run, args=(_correr, trabajo), daemon=True)
    trabajo["hilo"] = hilo
    hilo.start()
    return {"id": ident}


def _parcial(dest):
    """Un clon a medias no se borra: se renombra a nombre.parcial-FECHA."""
    if not os.path.lexists(dest):
        return ""
    base = "%s.parcial-%s" % (dest, time.strftime("%Y%m%d-%H%M%S"))
    nuevo, n = base, 1
    while os.path.lexists(nuevo):   # dos intentos en el mismo segundo: nunca se pisa un parcial anterior
        n += 1
        nuevo = "%s-%d" % (base, n)
    try:
        os.replace(dest, nuevo)
        return os.path.basename(nuevo)
    except OSError:
        return ""


def _una(trabajo, it):
    parar = lambda: trabajo["parada"]   # noqa: E731
    estado = _estado_destino(it["destino"], it["nombre"])   # se mira otra vez: pudo cambiar desde la simulación
    if estado != "nuevo":
        it["estado"] = estado
        return
    it["estado"] = "clonando"
    for intento in (1, 2):
        token = gh._token()
        if not token:
            it["estado"], it["nota"] = "fallido", "web_gh_err_sesion"
            return
        args = ["clone", "--no-recurse-submodules", "--quiet"] + (["--depth", "1"] if it["superficial"] else []) + [URL(it["nombre"]), it["destino"]]
        os.makedirs(trabajo["carpeta"], exist_ok=True)
        codigo, salida = GIT(args, _env(token), TIMEOUT_REPO, parar)
        if codigo == 0:
            break
        nota = _parcial(it["destino"])
        if codigo == -3 or trabajo["parada"]:
            it["estado"], it["nota"] = "parado", nota
            return
        if intento == 2 or codigo == -2:
            ultima = (salida.strip().splitlines() or [""])[-1].replace(token, "***")[:200]
            it["estado"] = "fallido"
            it["nota"] = ("tiempo agotado" if codigo == -1 else ultima) + ((" · " + nota) if nota else "")
            return
    it["estado"] = "ok"
    _repasar(it, token)
    if it["estado"] == "ok":   # spec 097 §17: en un ordenador preparado con el instalador, «borrar todo» debe conocer este clon
        import borrar_todo
        borrar_todo.apuntar_clon(it["nombre"], it["destino"])


def _repasar(it, token):
    """Comprueba que el token no quedó en .git/config y que el origin es la dirección limpia; apunta si trae arnés y .env de ejemplo."""
    dest = it["destino"]
    try:
        with open(os.path.join(dest, ".git", "config"), encoding="utf-8", errors="replace") as f:
            texto = f.read()
    except OSError:
        texto = ""
    if token in texto or "extraheader" in texto.lower():
        it["estado"], it["nota"] = "fallido", "web_gh_err_clon_token"   # no debería pasar; se avisa y no se da por bueno
        return
    it["arnes"] = os.path.isdir(os.path.join(dest, ".brain"))
    try:
        it["env"] = any(os.path.exists(os.path.join(dest, n)) for n in SE_PARECE_A_ENV)
    except OSError:
        it["env"] = False


def _correr(trabajo):
    try:
        for it in trabajo["items"]:
            if trabajo["parada"]:
                if it["estado"] == "nuevo":
                    it["estado"] = "pendiente"   # no llegó a empezar
                continue
            try:
                if it["estado"] == "nuevo":
                    _una(trabajo, it)
            except Exception as e:  # noqa: BLE001  (un fallo no para a los demás; nunca se guarda el mensaje)
                it["estado"], it["nota"] = "fallido", type(e).__name__
    finally:
        trabajo["estado"] = "parado" if trabajo["parada"] else "terminado"


def parar(datos):
    ident = datos.get("id") if isinstance(datos, dict) else None
    with _CERROJO:
        t = _TRABAJOS.get(ident) if isinstance(ident, str) else None
        if not t or t["estado"] != "corriendo":
            raise ErrorGitHub("web_gh_err_clon_sin_trabajo", 404)
        t["parada"] = True
    return {"ok": True}


def estado(ident):
    """Estado del clonado para la web: por repositorio y el resumen. None si no existe."""
    with _CERROJO:
        t = _TRABAJOS.get(ident) if isinstance(ident, str) else None
        if not t:
            return None
        its = _publico(t["items"])
        for pub, orig in zip(its, t["items"]):   # barra de progreso: lo ya descargado frente al tamaño del repositorio (aproximado)
            if pub["estado"] == "clonando" and orig.get("kb"):
                pub["avance"] = max(0, min(99, _tamano_kb(orig["destino"], tope=20000) * 100 // orig["kb"]))
        cuenta = lambda e: sum(1 for i in its if i["estado"] == e)   # noqa: E731
        return {"estado": t["estado"], "repos": its, "clonados": cuenta("ok"), "saltados": cuenta("saltado") + cuenta("conflicto"),
                "fallidos": cuenta("fallido"), "carpeta": t["carpeta"], "borrados": cuenta("borrado"), "tipo": t.get("tipo", "clonar")}


# ---------------------------------------------------------------- borrar clones (spec 097, fase 3)
# Solo se borra una carpeta que sea hija directa de la carpeta elegida, que no sea un enlace, que tenga .git y cuyo `origin` sea
# exactamente la dirección de ese repositorio de GitHub. Nada más, por muy marcado que esté. Antes se simula y se avisa de lo que se perdería.
PALABRAS_BORRAR = ("BORRAR", "DELETE")


def _es_clon(carpeta, dest, nombre):
    """¿`dest` es de verdad el clon de `nombre` dentro de `carpeta`? Un enlace o unión nunca lo es (no se sigue)."""
    try:
        if os.path.normcase(os.path.dirname(os.path.abspath(dest))) != os.path.normcase(carpeta):
            return False
        git_ = os.path.join(dest, ".git")
        if os.path.islink(dest) or os.path.islink(git_) or not os.path.isdir(dest) or not os.path.isdir(git_):
            return False
        if os.path.normcase(os.path.realpath(dest)) != os.path.normcase(os.path.abspath(dest)):
            return False
        return _norm(_origen_de(dest)) == _norm(URL(nombre))
    except OSError:
        return False


def _origen_https(url):
    """`origin` normalizado; la forma SSH de GitHub (git@github.com:dueño/repo) se iguala a la https."""
    u = (url or "").strip()
    m = re.match(r"^(?:ssh://)?git@github\.com[:/](.+)$", u)
    return _norm("https://github.com/" + m.group(1)) if m else _norm(u)


def _sitios(carpeta, registrados=(), buscar_en=()):
    """Carpetas cuyas hijas se miran: la elegida, las de `buscar_en` y la contenedora de cada proyecto registrado."""
    sitios = [carpeta] + [b for b in buscar_en if isinstance(b, str)]
    sitios += [os.path.dirname(os.path.abspath(r)) for r in registrados if isinstance(r, str)]
    return list(dict.fromkeys(os.path.abspath(x) for x in sitios))


PALABRAS_VACIAS = {"de", "del", "la", "el", "the", "of", "y", "and"}


def _clave_nombre(texto):
    """Nombre sin mayúsculas, separadores ni palabras vacías, con las palabras en orden alfabético
    («Guild-Control» y «Control Guild» dan lo mismo; «TraductorVoz» y «Traductor de Voz» también)."""
    palabras = re.findall(r"[A-Za-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", texto or ""))
    return "".join(sorted(p.lower() for p in palabras if p.lower() not in PALABRAS_VACIAS))


def carpetas_parecidas(repos, carpeta, locales, registrados=(), buscar_en=()):
    """Solo mirar (spec 097 §16): {nombre del repo: carpeta} para los repositorios que NO están en `locales` pero tienen,
    en los mismos sitios, una carpeta de nombre casi igual que aún no es el clon de otro repositorio. Es una pista
    («hay una carpeta parecida, sin vínculo con GitHub»), nunca cuenta como «ya está». No ejecuta git ni toca la red."""
    usadas = {os.path.normcase(os.path.abspath(v)) for v in locales.values()}
    claves = {}
    for sitio in _sitios(carpeta, registrados, buscar_en):
        try:
            hijas = sorted(os.listdir(sitio))[:TOPE_HIJAS]
        except OSError:
            continue
        for h in hijas:
            dest = os.path.join(sitio, h)
            if os.path.isdir(dest) and os.path.normcase(os.path.abspath(dest)) not in usadas and not os.path.islink(dest):
                claves.setdefault(dest, _clave_nombre(h))
    res = {}
    for r in repos:
        nombre = r.get("nombre") if isinstance(r, dict) else None
        if not isinstance(nombre, str) or nombre in locales:
            continue
        mia = _clave_nombre(nombre.partition("/")[2])
        if len(mia) < 4:
            continue
        for dest, clave in claves.items():
            if difflib.SequenceMatcher(None, mia, clave).ratio() >= 0.85:
                res[nombre] = dest
                break
    return res


def estados_locales(repos, carpeta, registrados=(), buscar_en=()):
    """Solo mira (spec 097 §16, fase A): {nombre del repo: carpeta local} de los repositorios que ya están en este ordenador.
    Cuenta como «ya está»: un clon dentro de `carpeta` (con el nombre esperado), o cualquier carpeta hija directa de `carpeta`,
    de las de `buscar_en` o de la carpeta contenedora de un proyecto registrado que tenga `.git` y el mismo `origin` (el nombre
    de la carpeta no importa), o un proyecto registrado con ese `origin`. Lee texto de `.git/config`; no ejecuta git ni toca
    la red; mira como mucho TOPE_HIJAS carpetas por sitio. Los que no están, no aparecen."""
    por_origen = {}

    def apunta(ruta):
        origen = _origen_https(_origen_de(ruta)) if isinstance(ruta, str) else ""
        if origen:
            por_origen.setdefault(origen, ruta)

    for ruta in registrados:
        if isinstance(ruta, str):
            apunta(ruta)
    for sitio in _sitios(carpeta, registrados, buscar_en):
        try:
            hijas = sorted(os.listdir(sitio))[:TOPE_HIJAS]
        except OSError:
            continue
        for h in hijas:
            dest = os.path.join(sitio, h)
            if os.path.isdir(os.path.join(dest, ".git")):
                apunta(dest)
    res = {}
    for r in repos:
        nombre = r.get("nombre") if isinstance(r, dict) else None
        if not isinstance(nombre, str):
            continue
        prop, _, rep = nombre.partition("/")
        if not (nombre_valido(prop) and nombre_valido(rep)):
            continue
        for local in (rep, prop + "-" + rep):
            dest = os.path.join(carpeta, local)
            if _es_clon(carpeta, dest, nombre):
                res[nombre] = dest
                break
        else:
            ruta = por_origen.get(_origen_https(URL(nombre)))
            if ruta:
                res[nombre] = ruta
    return res


def _tamano_kb(dest, tope=500_000):
    total, n = 0, 0
    for r, _, archivos in os.walk(dest):
        for a in archivos:
            n += 1
            if n > tope:
                return total // 1024
            try:
                total += os.lstat(os.path.join(r, a)).st_size
            except OSError:
                pass
    return total // 1024


def _riesgo(dest):
    """Lo que se perdería al borrar: cambios sin commitear, commits que no están en GitHub y alijos (stash). Si git no puede
    decirlo, se cuenta como riesgo (mejor una falsa alarma que perder trabajo)."""
    env, nunca = _env(None), lambda: False   # noqa: E731
    def corre(*a):
        c, s = GIT(["-C", dest] + list(a), env, TIMEOUT_LECTURA, nunca)
        if c == -2:
            raise ErrorGitHub("web_gh_err_clon_sin_git", 500)
        return c, [l for l in s.splitlines() if l.strip()]
    c1, st = corre("status", "--porcelain")
    c2, sin = corre("log", "--branches", "--not", "--remotes", "--oneline")
    c3, al = corre("stash", "list")
    ok = c1 == 0 and c2 == 0 and c3 == 0
    r = {"sucio": (not ok) or bool(st), "sin_subir": len(sin) if c2 == 0 else -1, "stash": len(al) if c3 == 0 else -1}
    r["peligro"] = (not ok) or bool(st) or bool(sin) or bool(al)
    return r


def _plan_borrado(seleccion, carpeta, listado):
    por_nombre = {r["nombre"]: r for r in listado["repos"]}
    items = []
    for nombre in seleccion:
        if nombre not in por_nombre:
            raise ErrorGitHub("web_gh_err_clon_no_listado", 400)
        prop, _, rep = nombre.partition("/")
        if not (nombre_valido(prop) and nombre_valido(rep)):
            raise ErrorGitHub("web_gh_err_clon_nombre", 400)
        it = {"nombre": nombre, "local": rep, "destino": os.path.join(carpeta, rep), "estado": "no_clonado", "kb": 0, "nota": ""}
        for local in (rep, prop + "-" + rep):
            dest = os.path.join(carpeta, local)
            if _es_clon(carpeta, dest, nombre):
                it.update({"local": local, "destino": dest, "estado": "borrable"})
                break
        items.append(it)
    return items


def simular_borrado(datos):
    """No borra nada: dice qué carpetas serían borradas, cuánto ocupan y qué trabajo se perdería."""
    seleccion = _seleccion(datos)
    carpeta, _ = _carpeta(datos.get("carpeta"))
    items = _plan_borrado(seleccion, carpeta, gh.repositorios())
    for it in items:
        if it["estado"] == "borrable":
            it["kb"] = _tamano_kb(it["destino"])
            it.update(_riesgo(it["destino"]))
    borrables = [i for i in items if i["estado"] == "borrable"]
    with _CERROJO:
        for k in [k for k, t in _SIMULACIONES.items() if AHORA() - t > VIDA_SIMULACION]:
            del _SIMULACIONES[k]
        if borrables:
            _SIMULACIONES[("borrar", tuple(sorted(seleccion)), carpeta)] = AHORA()
    return {"carpeta": carpeta, "repos": _publico(items), "borrables": len(borrables), "kb": sum(i["kb"] for i in borrables),
            "peligro": any(i.get("peligro") for i in borrables), "vida": VIDA_SIMULACION}


def borrar(datos):
    """Borra de verdad, en segundo plano, lo simulado hace poco. Exige escribir la palabra; lo que tenga trabajo sin guardar
    solo se borra si se pide expresamente (`forzar`)."""
    seleccion = _seleccion(datos)
    carpeta, _ = _carpeta(datos.get("carpeta"))
    if datos.get("texto") not in PALABRAS_BORRAR:
        raise ErrorGitHub("web_gh_err_borrar_texto", 400)
    clave = ("borrar", tuple(sorted(seleccion)), carpeta)
    with _CERROJO:
        t = _SIMULACIONES.get(clave)
        if t is None or AHORA() - t > VIDA_SIMULACION:
            _SIMULACIONES.pop(clave, None)
            raise ErrorGitHub("web_gh_err_borrar_sin_simulacion", 409)
        if _ACTIVO[0] is not None and _TRABAJOS[_ACTIVO[0]]["estado"] == "corriendo":
            raise ErrorGitHub("web_gh_err_clon_ocupado", 409)
    items = [i for i in _plan_borrado(seleccion, carpeta, gh.repositorios()) if i["estado"] == "borrable"]
    ident = uuid.uuid4().hex[:12]
    trabajo = {"id": ident, "estado": "corriendo", "parada": False, "carpeta": carpeta, "items": items, "tipo": "borrar",
               "forzar": datos.get("forzar") is True}
    with _CERROJO:
        _TRABAJOS[ident] = trabajo
        _ACTIVO[0] = ident
        _SIMULACIONES.pop(clave, None)   # una simulación autoriza un solo borrado
    hilo = threading.Thread(target=_correr_borrado, args=(trabajo,), daemon=True)
    trabajo["hilo"] = hilo
    hilo.start()
    return {"id": ident}


def _quitar_solo_lectura(func, ruta, _info):
    os.chmod(ruta, 0o700)   # los objetos de .git son de solo lectura en Windows
    func(ruta)


def _borrar_una(trabajo, it):
    if not _es_clon(trabajo["carpeta"], it["destino"], it["nombre"]):   # se mira otra vez: pudo cambiar desde la simulación
        it["estado"], it["nota"] = "saltado", "web_gh_err_borrar_cambio"
        return
    it.update(_riesgo(it["destino"]))
    if it["peligro"] and not trabajo["forzar"]:
        it["estado"], it["nota"] = "saltado", "web_gh_err_borrar_peligro"
        return
    shutil.rmtree(it["destino"], onerror=_quitar_solo_lectura)
    it["estado"] = "borrado" if not os.path.lexists(it["destino"]) else "fallido"


def _correr_borrado(trabajo):
    try:
        for it in trabajo["items"]:
            if trabajo["parada"]:
                it["estado"] = "pendiente"
                continue
            try:
                _borrar_una(trabajo, it)
            except Exception as e:  # noqa: BLE001  (un fallo no para a los demás)
                it["estado"], it["nota"] = "fallido", type(e).__name__
    finally:
        trabajo["estado"] = "parado" if trabajo["parada"] else "terminado"
