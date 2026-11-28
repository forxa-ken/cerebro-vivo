#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""«Borrar todo» (spec 097 §17, fase 4a): deja un ordenador ocasional como estaba antes de preparar Cerebro Vivo en él.

Solo borra lo apuntado en el registro de instalación (%LOCALAPPDATA%\\CerebroVivo\\instalacion.json, fuera de git), que escriben
el instalador y el clonado de la web, y solo si ese registro existe: en un ordenador que no se preparó con el instalador no hay
nada que borrar. Nunca una carpeta por suposición: cada clon se comprueba otra vez al borrar (carpeta real, sin enlaces, con
.git y con el `origin` del repositorio apuntado); la carpeta del arnés, además, debe tener manifiesto.json y VERSION. Nunca se
borra una carpeta del sistema ni una que contenga la del usuario. Primero simula; avisa de lo que se perdería (cambios sin
commitear, commits sin subir, stash); exige escribir BORRAR. Git, Python y las IA solo se desinstalan si los instaló el propio
instalador, si se pide aparte y solo con Ids de una lista cerrada. Solo librería estándar.

Uso: python borrar_todo.py            (simula, pregunta y borra; lo que lanza borrar_todo.bat)
     python borrar_todo.py --simular  (solo dice qué borraría)"""

import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import clonar_repos as cl  # noqa: E402
from textos import tp  # noqa: E402

RUTA_REGISTRO = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "CerebroVivo", "instalacion.json")
REPO_ARNES = "forxa-ken/cerebro-vivo"
PALABRAS = ("BORRAR", "DELETE")
VIDA_SIMULACION = 600
TIMEOUT_WINGET = 600
TOPE_CLONES = 500
# Lo único que se puede desinstalar: lo que instala el instalador (Id exacto de winget, nunca buscado por nombre).
PROGRAMAS = ("Git.Git", "Python.Python.3.12", "Anthropic.ClaudeCode", "OpenAI.Codex", "Google.Antigravity")
URL_AUTORIZACIONES = "https://github.com/settings/apps/authorizations"

AHORA = time.time
_CERROJO = threading.Lock()
_SIMULADA = [None]       # momento de la última simulación hecha desde la web (autoriza un solo borrado)


# ---------------------------------------------------------------- registro de instalación
def cargar():
    """(registro, dañado). (None, False) si no existe; (None, True) si existe pero no se entiende."""
    if not os.path.isfile(RUTA_REGISTRO):
        return None, False
    try:
        with open(RUTA_REGISTRO, encoding="utf-8") as f:
            r = json.load(f)
    except (OSError, ValueError):
        return None, True
    if not isinstance(r, dict) or not isinstance(r.get("clones", []), list) or not isinstance(r.get("programas", []), list):
        return None, True
    return r, False


def _guardar(r):
    os.makedirs(os.path.dirname(RUTA_REGISTRO), exist_ok=True)
    tmp = "%s.%d.tmp" % (RUTA_REGISTRO, threading.get_ident())
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    os.replace(tmp, RUTA_REGISTRO)


def apuntar_clon(nombre, ruta):
    """Lo llama el clonado de la web tras clonar bien. Solo apunta si este ordenador tiene registro (lo preparó el instalador).
    Nunca rompe el clonado: cualquier fallo se calla."""
    try:
        with _CERROJO:
            r, danado = cargar()
            if r is None or danado:
                return False
            clones = r.setdefault("clones", [])
            clave = os.path.normcase(os.path.abspath(ruta))
            if any(isinstance(c, dict) and os.path.normcase(os.path.abspath(str(c.get("ruta", "")))) == clave for c in clones):
                return True
            if len(clones) >= TOPE_CLONES:
                return False
            clones.append({"nombre": nombre, "ruta": os.path.abspath(ruta), "cuando": datetime.datetime.now().isoformat(timespec="seconds")})
            _guardar(r)
            return True
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------- comprobaciones
def _protegidas():
    """Carpetas que nunca se borran, ni ellas ni nada que las contenga."""
    env = os.environ
    ps = [env.get(k) for k in ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData",
                               "USERPROFILE", "HOME", "LOCALAPPDATA", "APPDATA", "PUBLIC", "TEMP", "TMP")]
    ps += [os.path.expanduser("~"), tempfile.gettempdir()]
    return {os.path.normcase(os.path.abspath(p)) for p in ps if p}


def _ruta_segura(ruta):
    """La ruta es absoluta, real (sin enlaces ni uniones), no es la raíz de un disco y no es ni contiene una carpeta protegida,
    ni está dentro de Windows o de Archivos de programa."""
    if not isinstance(ruta, str) or not ruta.strip() or "\0" in ruta or not os.path.isabs(ruta):
        return False
    a = os.path.abspath(ruta)
    if os.path.dirname(a) == a or os.path.islink(a):
        return False
    if os.path.normcase(os.path.realpath(a)) != os.path.normcase(a):
        return False
    n = os.path.normcase(a)
    env = os.environ
    for p in _protegidas():
        if n == p or p.startswith(n.rstrip("\\/") + os.sep):
            return False
    for k in ("SystemRoot", "windir", "ProgramFiles", "ProgramFiles(x86)", "ProgramW6432", "ProgramData"):
        v = env.get(k)
        if v and n.startswith(os.path.normcase(os.path.abspath(v)).rstrip("\\/") + os.sep):
            return False
    return True


def _es_clon(ruta, nombre):
    """¿`ruta` es de verdad un clon de `nombre` (dueño/repo)? Sin seguir enlaces y leyendo solo el texto de .git/config."""
    if not isinstance(nombre, str) or nombre.count("/") != 1:
        return False
    prop, _, rep = nombre.partition("/")
    if not (cl.nombre_valido(prop) and cl.nombre_valido(rep)) or not _ruta_segura(ruta):
        return False
    g = os.path.join(ruta, ".git")
    if not os.path.isdir(ruta) or os.path.islink(g) or not os.path.isdir(g):
        return False
    return cl._origen_https(cl._origen_de(ruta)) == cl._origen_https(cl.URL(nombre))


def _dentro(hijo, padre):
    h, p = os.path.normcase(os.path.abspath(hijo)), os.path.normcase(os.path.abspath(padre))
    return h == p or h.startswith(p.rstrip("\\/") + os.sep)


# ---------------------------------------------------------------- simulación
def simular():
    """No toca nada. Dice qué borraría, cuánto ocupa y qué trabajo se perdería."""
    r, danado = cargar()
    res = {"hay": r is not None, "danado": danado, "registro": RUTA_REGISTRO, "items": [], "programas": [],
           "kb": 0, "peligro": False, "autorizaciones": URL_AUTORIZACIONES}
    if r is None:
        return res
    items = []
    for c in r.get("clones", [])[:TOPE_CLONES]:
        c = c if isinstance(c, dict) else {}
        items.append({"tipo": "clon", "nombre": str(c.get("nombre", "")), "ruta": str(c.get("ruta", ""))})
    if isinstance(r.get("arnes"), str):
        items.append({"tipo": "arnes", "nombre": REPO_ARNES, "ruta": r["arnes"]})
    for it in items:
        if not it["ruta"] or not os.path.lexists(it["ruta"]):
            it["estado"] = "no_esta"
        elif not _es_clon(it["ruta"], it["nombre"]):
            it["estado"] = "rechazado"
        elif it["tipo"] == "arnes" and not (os.path.isfile(os.path.join(it["ruta"], "manifiesto.json")) and os.path.isfile(os.path.join(it["ruta"], "VERSION"))):
            it["estado"] = "rechazado"
        elif it["tipo"] == "arnes" and _dentro(os.path.realpath(sys.executable), it["ruta"]):
            it["estado"] = "rechazado"   # el Python que corre esto vive dentro: no se puede borrar desde aquí
        else:
            it["estado"] = "borrable"
            it["kb"] = cl._tamano_kb(it["ruta"])
            try:
                it.update(cl._riesgo(it["ruta"]))
            except Exception:  # noqa: BLE001  (sin git no se sabe: se cuenta como riesgo)
                it.update({"sucio": True, "sin_subir": -1, "stash": -1, "peligro": True})
    trabajo = r.get("carpeta_trabajo")
    if isinstance(trabajo, dict) and trabajo.get("creada") is True and isinstance(trabajo.get("ruta"), str):
        ok = _ruta_segura(trabajo["ruta"]) and os.path.isdir(trabajo["ruta"])
        items.append({"tipo": "carpeta", "nombre": "", "ruta": trabajo["ruta"], "estado": "si_vacia" if ok else "no_esta"})
    items.append({"tipo": "credencial", "nombre": "", "ruta": "", "estado": "borrable"})
    for p in r.get("programas", []):
        p = p if isinstance(p, dict) else {}
        ident = p.get("id")
        estado = "rechazado" if ident not in PROGRAMAS else ("ya_estaba" if p.get("antes") is not False else "desinstalable")
        res["programas"].append({"id": str(ident)[:60], "estado": estado})
    res["items"] = items
    borrables = [i for i in items if i["estado"] == "borrable"]
    res["kb"] = sum(i.get("kb", 0) for i in borrables)
    res["peligro"] = any(i.get("peligro") for i in borrables)
    return res


# ---------------------------------------------------------------- borrado real
def _rmtree(ruta):
    shutil.rmtree(ruta, onerror=cl._quitar_solo_lectura)


def borrar(forzar=False, programas=False, avisa=lambda texto: None):
    """Borra de verdad lo del registro. Devuelve (resumen, ids de programas a desinstalar al salir). Cada carpeta se vuelve a
    comprobar justo antes; lo que tenga trabajo sin guardar solo se borra con `forzar`. Lo que no se pudo borrar queda en el
    registro para otro intento; si no queda nada, el registro y su carpeta se borran."""
    with _CERROJO:
        r, danado = cargar()
    if r is None:
        return {"borrados": 0, "saltados": 0, "fallidos": 0, "danado": danado}, []
    sim = simular()
    quedan_clones, queda_arnes, borrados, saltados, fallidos = [], False, 0, 0, 0
    por_ruta = {os.path.normcase(i["ruta"]): i for i in sim["items"] if i["tipo"] in ("clon", "arnes")}
    lista = [c for c in r.get("clones", [])[:TOPE_CLONES] if isinstance(c, dict)]
    if isinstance(r.get("arnes"), str):
        lista.append({"nombre": REPO_ARNES, "ruta": r["arnes"], "_arnes": True})   # el arnés, el último
    for c in lista:
        it = por_ruta.get(os.path.normcase(str(c.get("ruta", ""))))
        if not it or it["estado"] == "no_esta":
            continue   # ya no está: se olvida
        if it["estado"] != "borrable" or (it.get("peligro") and not forzar):
            saltados += 1
            avisa(tp("web_bt_cli_saltado") % it["ruta"])
            ok = False
        else:
            try:
                _rmtree(it["ruta"])
            except OSError:
                pass
            ok = not os.path.lexists(it["ruta"])
            if ok:
                borrados += 1
                avisa(tp("web_bt_cli_borrado") % it["ruta"])
            else:
                fallidos += 1
                avisa(tp("web_bt_cli_fallido") % it["ruta"])
        if not ok:
            if c.get("_arnes"):
                queda_arnes = True
            else:
                quedan_clones.append(c)
    trabajo = r.get("carpeta_trabajo")
    queda_trabajo = False
    if isinstance(trabajo, dict) and trabajo.get("creada") is True and isinstance(trabajo.get("ruta"), str) and os.path.isdir(trabajo["ruta"]):
        try:
            if _ruta_segura(trabajo["ruta"]) and not os.listdir(trabajo["ruta"]):
                os.rmdir(trabajo["ruta"])
                avisa(tp("web_bt_cli_borrado") % trabajo["ruta"])
            else:
                queda_trabajo = True
                avisa(tp("web_bt_cli_no_vacia") % trabajo["ruta"])
        except OSError:
            queda_trabajo = True
    try:
        import github_login as gh
        gh.ALMACEN.borrar()
        avisa(tp("web_bt_cli_credencial"))
    except Exception:  # noqa: BLE001
        fallidos += 1
    desinstalar = [p["id"] for p in sim["programas"] if p["estado"] == "desinstalable"] if programas else []
    with _CERROJO:
        if quedan_clones or queda_arnes or queda_trabajo or (not programas and any(p["estado"] == "desinstalable" for p in sim["programas"])):
            r["clones"] = quedan_clones
            if not queda_arnes:
                r.pop("arnes", None)
            if not queda_trabajo:
                r.pop("carpeta_trabajo", None)
            if programas:
                r["programas"] = []
            _guardar(r)
        else:
            try:
                os.remove(RUTA_REGISTRO)
                os.rmdir(os.path.dirname(RUTA_REGISTRO))   # solo si quedó vacía
            except OSError:
                pass
    return {"borrados": borrados, "saltados": saltados, "fallidos": fallidos, "danado": False}, desinstalar


def guion_desinstalar(ids):
    """Archivo .cmd en la carpeta temporal que desinstala con winget, tras cerrarse Python (Python no se desinstala a sí mismo).
    Solo Ids de la lista cerrada. Se borra a sí mismo al terminar. Devuelve su ruta, o None si no hay nada."""
    ids = [i for i in ids if i in PROGRAMAS]
    if not ids:
        return None
    lineas = ["@echo off", "timeout /t 3 /nobreak >nul"]
    for i in ids:
        lineas.append("echo winget uninstall %s" % i)
        lineas.append("winget uninstall --id %s -e --source winget --accept-source-agreements" % i)
    lineas += ["echo.", "pause", '(goto) 2>nul & del "%~f0"']
    fd, ruta = tempfile.mkstemp(prefix="cerebro-vivo-desinstalar-", suffix=".cmd")
    with os.fdopen(fd, "w", encoding="ascii", newline="\r\n") as f:
        f.write("\n".join(lineas) + "\n")
    return ruta


# ---------------------------------------------------------------- desde la web
def simular_web(_datos=None):
    res = simular()
    with _CERROJO:
        _SIMULADA[0] = AHORA() if res["hay"] else None
    return res


def _lanzar_real(args):
    """Abre una consola nueva fuera de la carpeta del arnés (para poder borrarla) que hace el borrado."""
    subprocess.Popen([sys.executable, "-I", "-B", os.path.abspath(__file__)] + args, cwd=tempfile.gettempdir(),
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0), close_fds=True)


def _salir_real():
    threading.Timer(1.5, os._exit, (0,)).start()   # la web se cierra: su carpeta va a borrarse


LANZAR = _lanzar_real    # las pruebas ponen aquí funciones que no lanzan ni cierran nada
SALIR = _salir_real


def borrar_web(datos):
    """Exige la palabra y una simulación reciente. Lanza el borrado en una consola aparte y cierra la web."""
    from github_login import ErrorGitHub
    datos = datos if isinstance(datos, dict) else {}
    if datos.get("texto") not in PALABRAS:
        raise ErrorGitHub("web_gh_err_borrar_texto", 400)
    with _CERROJO:
        t = _SIMULADA[0]
        if t is None or AHORA() - t > VIDA_SIMULACION:
            _SIMULADA[0] = None
            raise ErrorGitHub("web_bt_err_sin_simulacion", 409)
        _SIMULADA[0] = None
    args = ["--confirmado", "--esperar", str(os.getpid())]
    if datos.get("forzar") is True:
        args.append("--forzar")
    if datos.get("programas") is True:
        args.append("--programas")
    LANZAR(args)
    SALIR()
    return {"ok": True}


# ---------------------------------------------------------------- consola
def _esperar_proceso(pid, segundos=30):
    if sys.platform != "win32":
        return
    import ctypes
    k = ctypes.windll.kernel32
    h = k.OpenProcess(0x00100000, False, int(pid))   # SYNCHRONIZE
    if h:
        k.WaitForSingleObject(h, int(segundos * 1000))
        k.CloseHandle(h)


TEXTO_ESTADO = {"borrable": "web_bt_e_borrable", "no_esta": "web_bt_e_no_esta", "rechazado": "web_bt_e_rechazado",
                "si_vacia": "web_bt_e_si_vacia"}
TEXTO_PROGRAMA = {"desinstalable": "web_bt_p_desinstalable", "ya_estaba": "web_bt_p_ya_estaba", "rechazado": "web_bt_p_rechazado"}


def _informe(sim):
    out = []
    for it in sim["items"]:
        if it["tipo"] == "credencial":
            out.append("- " + tp("web_bt_i_credencial"))
            continue
        linea = "- %s · %s" % (it["ruta"], tp(TEXTO_ESTADO[it["estado"]]))
        if it.get("kb"):
            linea += " · %d KB" % it["kb"]
        if it.get("peligro"):
            linea += " · " + tp("web_gh_borrar_peligro")
            if it.get("sucio"):
                linea += " " + tp("web_gh_borrar_sucio")
            if it.get("sin_subir", 0) > 0:
                linea += " " + tp("web_gh_borrar_sin_subir").replace("NN", str(it["sin_subir"]))
            if it.get("stash", 0) > 0:
                linea += " " + tp("web_gh_borrar_stash")
        out.append(linea)
    for p in sim["programas"]:
        out.append("- %s · %s" % (p["id"], tp(TEXTO_PROGRAMA[p["estado"]])))
    return "\n".join(out)


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = list(sys.argv[1:] if argv is None else argv)
    if "--esperar" in args:
        try:
            _esperar_proceso(args[args.index("--esperar") + 1])
        except (IndexError, ValueError, OSError):
            pass
    r, _ = cargar()
    if r is not None and isinstance(r.get("arnes"), str) and _dentro(os.getcwd(), r["arnes"]):
        os.chdir(tempfile.gettempdir())   # desde dentro de la carpeta no se podría borrar
    sim = simular()
    pausa = "--simular" not in args
    try:
        if sim["danado"]:
            print(tp("web_bt_danado") % sim["registro"])
            return 1
        if not sim["hay"]:
            print(tp("web_bt_no_hay"))
            return 0
        print(tp("web_bt_cli_titulo"))
        print(_informe(sim))
        if "--simular" in args:
            return 0
        if "--confirmado" in args:
            forzar, programas = "--forzar" in args, "--programas" in args
        else:
            if input(tp("web_bt_cli_pide")).strip() not in PALABRAS:
                print(tp("web_bt_cli_cancelado"))
                return 0
            forzar = sim["peligro"] and input(tp("web_bt_cli_forzar")).strip().lower() in ("s", "si", "sí", "y", "yes")
            hay_prog = any(p["estado"] == "desinstalable" for p in sim["programas"])
            programas = hay_prog and input(tp("web_bt_cli_programas")).strip().lower() in ("s", "si", "sí", "y", "yes")
        res, ids = borrar(forzar, programas, avisa=print)
        print(tp("web_bt_cli_fin") % (res["borrados"], res["saltados"], res["fallidos"]))
        print(tp("web_bt_autorizaciones") % URL_AUTORIZACIONES)
        guion = guion_desinstalar(ids)
        if guion:
            print(tp("web_bt_cli_desinstalando"))
            subprocess.Popen(["cmd", "/c", guion], cwd=tempfile.gettempdir(), creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
        return 0
    finally:
        if pausa:
            try:
                input(tp("web_bt_cli_intro"))
            except (EOFError, OSError):
                pass


if __name__ == "__main__":
    sys.exit(main())
