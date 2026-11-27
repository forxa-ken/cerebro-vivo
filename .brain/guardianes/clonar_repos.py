#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Clonado de repositorios de GitHub a este ordenador (spec 097, fase 3). Solo lee de GitHub; no sube nada.

Flujo: simular (no toca el disco) -> clonar (exige esa simulación idéntica, reciente) en segundo plano, uno tras otro.
Los nombres no se fían del navegador: solo se clona lo que esté en el listado que el servidor pide a GitHub en ese momento, y la
dirección la construye el servidor. El token viaja a git por variables de entorno (nunca en argumentos, ni en .git/config, ni en
el `origin`). Del contenido clonado no se ejecuta nada (sin hooks, sin submódulos, sin LFS, sin fsmonitor). Solo librería estándar."""

import base64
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
    return [{k: i[k] for k in ("nombre", "local", "estado", "kb", "privado", "superficial", "arnes", "nota", "env")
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
    hilo = threading.Thread(target=_correr, args=(trabajo,), daemon=True)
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
        cuenta = lambda e: sum(1 for i in its if i["estado"] == e)   # noqa: E731
        return {"estado": t["estado"], "repos": its, "clonados": cuenta("ok"), "saltados": cuenta("saltado") + cuenta("conflicto"),
                "fallidos": cuenta("fallido"), "carpeta": t["carpeta"]}
