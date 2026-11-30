#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Capa de reglas de la web local, fase 2 (spec 090, secciones 12 y 13): proyectos y simulaciones.

No sabe nada de HTTP: la web (web.py) es solo un cliente de `ejecutar()`. Cada acción lleva quién la pide y sobre qué proyecto,
se comprueba el permiso antes de hacerla y queda anotada (`.brain/web_actividad.log`). Lista cerrada de acciones: nada de lo que
llega de fuera se convierte en un comando. Lo único que escribe es la lista de proyectos (`.brain/web_proyectos.json`) y la
actividad; las simulaciones no cambian ningún proyecto. Solo librería estándar."""

import contextlib
import contextvars
import datetime
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from textos import idioma, tp  # noqa: E402

ROLES = ("lectura", "colaborador", "dueno")  # de menos a más
# Lista cerrada de acciones y el rol mínimo de cada una. Un colaborador y las IAs conectadas (fase posterior) no entran en las que cambian algo.
ACCIONES = {"ver_proyectos": "lectura", "registrar_proyecto": "dueno", "simular_actualizar": "dueno", "simular_instalar": "dueno",
            "actualizar_real": "dueno", "instalar_real": "dueno",  # cambian el proyecto (fase 3)
            "tarea_pruebas": "dueno", "tarea_auditor": "dueno", "tarea_cerrar": "dueno", "parar_tarea": "dueno",  # tareas del método (fase 3)
            "github_estado": "dueno", "github_repos": "dueno",  # spec 097, fase 2: login local con GitHub, solo lectura; es la sesión del dueño, nadie más la usa
            "github_iniciar": "dueno", "github_sondear": "dueno", "github_salir": "dueno",
            "github_simular_clonado": "dueno", "github_clonar": "dueno", "github_parar_clonado": "dueno",
            "github_simular_borrado": "dueno", "github_borrar": "dueno",
            "buscar_en_anadir": "dueno", "buscar_en_quitar": "dueno",  # spec 097, fase 3: clonado y borrado de clones
            "github_contenido": "dueno",  # vista previa (solo nombres) de las carpetas de un repositorio de GitHub
            "listar_carpetas": "dueno",  # selector de carpetas dentro de la web: solo lista nombres de carpetas, no cambia nada
            "simular_borrar_todo": "dueno", "borrar_todo_real": "dueno",  # spec 097 §17: dejar un ordenador de paso como estaba
            "poner_dispositivo": "dueno",  # spec 100, fase 1: el nombre de este ordenador (una etiqueta para no confundirse al borrar)
            "copia_subir": "dueno"}  # spec 101, fase 4: archivos de una carpeta del PC a la copia de paso del servidor
BORRAR_TODO = {"simular_borrar_todo": "simular_web", "borrar_todo_real": "borrar_web"}  # acción -> función de borrar_todo.py
TOPE_CARPETAS = 500  # carpetas que se enseñan como máximo en una lista
GITHUB = {"github_estado": "estado", "github_repos": "repositorios", "github_iniciar": "iniciar", "github_sondear": "sondear",
          "github_salir": "salir"}  # acción -> función de github_login.py; nada de lo que llega de fuera elige otra cosa
REALES = {"actualizar_real": "simular_actualizar", "instalar_real": "simular_instalar"}  # cada acción real exige su simulación hecha antes
VIDA_SIMULACION = 600  # segundos que vale una simulación para autorizar la acción real
USUARIO_LOCAL = {"nombre": "local", "rol": "dueno"}  # hoy, un solo usuario: el dueño
NIVELES = ("ligero", "medio", "completo")
ARCHIVO_PROYECTOS = ".brain/web_proyectos.json"
ARCHIVO_BUSCAR_EN = ".brain/web_buscar_en.json"  # carpetas extra donde buscar clones ya existentes (solo se leen sus hijas)
TOPE_BUSCAR_EN = 30
ARCHIVO_ACTIVIDAD = ".brain/web_actividad.log"
TOPE_RUTA = 500
TOPE_NOMBRE = 60
TOPE_PENDIENTES = 6000
TOPE_ACTIVIDAD = 2_000_000  # pasado este tamaño la actividad deja de crecer (no se borra nada)


_ESPACIO = contextvars.ContextVar("espacio_web", default=None)  # spec 099: (carpeta de datos, carpeta límite) de quien hace la petición


@contextlib.contextmanager
def espacio(datos, limite):
    """Modo servidor (spec 099): durante el bloque, la lista de proyectos, la búsqueda y la actividad viven en `datos` (la carpeta de ese
    usuario) y toda ruta que se registre, se liste o se busque tiene que estar dentro de `limite`. Fuera del bloque, todo como siempre."""
    marca = _ESPACIO.set((os.path.abspath(datos), os.path.abspath(limite)))
    try:
        yield
    finally:
        _ESPACIO.reset(marca)


def _dir_datos(raiz):
    e = _ESPACIO.get()
    return e[0] if e else raiz


# ---------------------------------------------------------------- spec 100, fase 1: nombre del dispositivo
# El nombre es una ETIQUETA para no confundir en qué ordenador se está (no prueba quién es). Vive en este ordenador, fuera del
# repositorio, en `~/.cerebro-vivo/` (`CARPETA_DISPOSITIVO` solo lo cambian las pruebas). En el servidor no se usa (spec 101, decisión 4).
CARPETA_DISPOSITIVO = None
ARCHIVO_DISPOSITIVO = "dispositivo.json"
TOPE_DISPOSITIVO = 40


def _ruta_dispositivo():
    return os.path.join(CARPETA_DISPOSITIVO or os.path.join(os.path.expanduser("~"), ".cerebro-vivo"), ARCHIVO_DISPOSITIVO)


def nombre_dispositivo_valido(nombre):
    """El nombre limpio (sin espacios sobrantes) o None: texto de 1 a 40 caracteres, sin saltos de línea ni caracteres de control."""
    if not isinstance(nombre, str) or any(ord(c) < 32 or ord(c) == 127 for c in nombre):  # ni saltos de línea ni tabuladores
        return None
    limpio = " ".join(nombre.split())  # los espacios repetidos o sobrantes se limpian
    return limpio if 0 < len(limpio) <= TOPE_DISPOSITIVO else None


def leer_dispositivo():
    """Nombre guardado de este dispositivo, o None si aún no tiene (o el archivo está roto: se pedirá otra vez)."""
    try:
        with open(_ruta_dispositivo(), encoding="utf-8") as f:
            return nombre_dispositivo_valido(json.load(f).get("nombre"))
    except (OSError, ValueError, AttributeError):
        return None


def propuesta_dispositivo():
    import socket
    try:
        return nombre_dispositivo_valido(socket.gethostname()) or ""
    except OSError:
        return ""


def guardar_dispositivo(nombre):
    """(True, nombre) o (False, clave de texto con el motivo). Escribe en un archivo temporal y lo renombra: nunca queda a medias."""
    limpio = nombre_dispositivo_valido(nombre)
    if not limpio:
        return False, "web_disp_err"
    destino = _ruta_dispositivo()
    try:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        tmp = destino + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"nombre": limpio, "desde": datetime.datetime.now().isoformat(timespec="seconds")}, f, ensure_ascii=False)
        os.replace(tmp, destino)
    except OSError:
        return False, "web_disp_err_guardar"
    return True, limpio


def _dentro_del_limite(ruta):
    """Sin espacio (modo local) siempre verdadero; con él, solo si `ruta` (ya resuelta) cae dentro de la carpeta del usuario."""
    e = _ESPACIO.get()
    if not e:
        return True
    base, ruta = _clave(e[1]), _clave(ruta)
    try:
        return os.path.commonpath([base, ruta]) == base
    except ValueError:
        return False


def permitido(usuario, accion):
    """Verdadero solo si el rol del usuario existe y alcanza el mínimo de una acción de la lista. Todo lo demás, denegado."""
    rol = (usuario or {}).get("rol")
    minimo = ACCIONES.get(accion)
    if rol not in ROLES or minimo is None:
        return False
    return ROLES.index(rol) >= ROLES.index(minimo)


def es_repo_arnes(raiz):
    """Esta web solo gobierna proyectos desde el repo del arnés (tiene manifiesto y VERSION)."""
    return os.path.isfile(os.path.join(raiz, "manifiesto.json")) and os.path.isfile(os.path.join(raiz, "VERSION"))


def _modulo(nombre, ruta):
    espec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(espec)
    espec.loader.exec_module(modulo)
    return modulo


def _sin_prefijo(ruta):
    """Quita el prefijo `\\\\?\\` de Windows: con él, la misma carpeta tendría dos nombres y saltaría las comprobaciones de «ya registrado»."""
    if ruta.startswith("\\\\?\\UNC\\"):
        return "\\\\" + ruta[8:]
    return ruta[4:] if ruta.startswith("\\\\?\\") else ruta


def _clave(ruta):
    return os.path.normcase(_sin_prefijo(os.path.realpath(_sin_prefijo(ruta))))


def _atomico(ruta, texto):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    tmp = "%s.%d.%d.tmp" % (ruta, os.getpid(), threading.get_ident())  # nombre propio de cada hilo
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)
    os.replace(tmp, ruta)


CERROJO_ACTIVIDAD = threading.Lock()


def anotar(raiz, usuario, accion, proyecto, resultado):
    """Una línea JSON por acción: cuándo, quién, qué, sobre qué proyecto y cómo acabó. Nunca rompe la acción si no puede escribir."""
    raiz = _dir_datos(raiz)
    ruta = os.path.join(raiz, *ARCHIVO_ACTIVIDAD.split("/"))
    try:
        with CERROJO_ACTIVIDAD:  # rotar y escribir no se mezclan entre dos hilos
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            if os.path.exists(ruta) and os.path.getsize(ruta) > TOPE_ACTIVIDAD:  # mover, no borrar: la actividad vieja pasa a archive/
                destino = os.path.join(raiz, ".brain", "archive", "web_actividad-%s-%s.log" % (
                    datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f"), uuid.uuid4().hex[:6]))  # nombre único: nunca pisa otro archivo
                os.makedirs(os.path.dirname(destino), exist_ok=True)
                os.replace(ruta, destino)
            linea = {"cuando": datetime.datetime.now().isoformat(timespec="seconds"), "quien": (usuario or {}).get("nombre", "?"),
                     "rol": (usuario or {}).get("rol", "?"), "accion": accion, "proyecto": proyecto or "", "resultado": resultado}
            with open(ruta, "a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(linea, ensure_ascii=False) + "\n")
        return True
    except OSError as e:  # no rompe la acción, pero el fallo se dice por la salida de error y se devuelve False (las tareas no arrancan sin anotar)
        try:
            sys.stderr.write("web: no se pudo anotar la actividad (%s)\n" % type(e).__name__)
        except (OSError, ValueError):
            pass
        return False


def cargar_proyectos(raiz):
    """Lista de {'nombre', 'ruta'} registrados; vacía si no hay archivo o está roto. En el servidor (spec 101, fase 1) no hay lista
    guardada: los proyectos son las copias de GitHub que hay en la carpeta del usuario."""
    e = _ESPACIO.get()
    if e:
        return _copias(e[1])
    try:
        with open(os.path.join(_dir_datos(raiz), *ARCHIVO_PROYECTOS.split("/")), encoding="utf-8") as f:
            datos = json.load(f)
        lista = datos.get("proyectos", []) if isinstance(datos, dict) else []
        return [{"nombre": str(p["nombre"]), "ruta": str(p["ruta"])} for p in lista if isinstance(p, dict) and p.get("nombre") and p.get("ruta")]
    except (OSError, ValueError, KeyError, TypeError):
        return []


# ---------------------------------------------------------------- spec 101, fase 1: copias de paso en el servidor
# GitHub guarda; la copia del servidor es de paso. Se apunta cuándo se usó cada una (fuera del repo, en la carpeta de datos del usuario)
# y la revisión borra las que llevan HORAS_COPIA sin uso, nunca si guardan algo que no está en GitHub.
ARCHIVO_USO = "copias_uso.json"
HORAS_COPIA = 48
GUARDAR_USO_CADA = 600  # segundos: abrir una copia muchas veces seguidas no escribe el archivo cada vez
CERROJO_USO = threading.Lock()


def _copias(limite):
    """Copias de GitHub en la carpeta del usuario: subcarpetas con `.git` (ni ocultas ni enlaces)."""
    try:
        nombres = sorted(os.listdir(limite), key=str.lower)
    except OSError:
        return []
    return [{"nombre": n, "ruta": os.path.join(limite, n)} for n in nombres
            if not n.startswith(".") and not os.path.islink(os.path.join(limite, n)) and os.path.isdir(os.path.join(limite, n, ".git"))]


def _leer_uso(datos):
    try:
        with open(os.path.join(datos, ARCHIVO_USO), encoding="utf-8") as f:
            uso = json.load(f)
        return {k: v for k, v in uso.items() if isinstance(k, str) and isinstance(v, (int, float))} if isinstance(uso, dict) else {}
    except (OSError, ValueError):
        return {}


def marcar_uso(ruta, ahora=None):
    """Modo servidor: apunta que la copia `ruta` se acaba de usar. En local no hace nada."""
    e = _ESPACIO.get()
    if not e:
        return
    ahora = time.time() if ahora is None else ahora
    nombre = os.path.basename(os.path.normpath(ruta))
    try:
        with CERROJO_USO:
            uso = _leer_uso(e[0])
            if nombre in uso and ahora - uso[nombre] < GUARDAR_USO_CADA:
                return
            uso[nombre] = ahora
            _atomico(os.path.join(e[0], ARCHIVO_USO), json.dumps(uso, indent=1) + "\n")
    except OSError:
        pass  # sin poder apuntarlo, la copia solo caduca antes; GitHub sigue teniendo todo lo sincronizado


def estado_copia(datos, ruta, ahora=None):
    """{'horas': horas que le quedan sin uso, 'guarda_algo': si tiene trabajo que no está en GitHub}. Solo mirar."""
    import clonar_repos as cl
    ahora = time.time() if ahora is None else ahora
    usado = _leer_uso(datos).get(os.path.basename(os.path.normpath(ruta)), ahora)
    try:
        guarda = bool(cl._riesgo(ruta)["peligro"])
    except Exception:  # noqa: BLE001  (si git no responde, se da por hecho que guarda algo: así nunca se borra)
        guarda = True
    return {"horas": max(0, int(HORAS_COPIA - (ahora - usado) / 3600)), "guarda_algo": guarda}


def limpiar_copias(datos, limite, ahora=None):
    """Borra las copias de `limite` que llevan HORAS_COPIA sin uso y no guardan nada que no esté en GitHub (sin cambios, sin commits
    sin subir, sin alijos). Una copia sin fecha empieza a contar ahora; una ocupada por una acción no se toca. Devuelve [(nombre, resultado)]."""
    import shutil
    import clonar_repos as cl
    ahora = time.time() if ahora is None else ahora
    res = []
    with CERROJO_USO:
        uso, cambio = _leer_uso(datos), False
        presentes = _copias(limite)
        for n in [n for n in uso if n not in {c["nombre"] for c in presentes}]:  # copias que ya no están: fuera del archivo
            del uso[n]
            cambio = True
        for c in presentes:
            n = c["nombre"]
            if n not in uso:
                uso[n], cambio = ahora, True
                continue
            if ahora - uso[n] < HORAS_COPIA * 3600:
                continue
            with CERROJO_ESTADO:
                if _clave(c["ruta"]) in OCUPADOS:
                    continue
            try:
                peligro = cl._riesgo(c["ruta"])["peligro"]
            except Exception:  # noqa: BLE001
                peligro = True
            if peligro:
                res.append((n, "guardada"))
                continue
            shutil.rmtree(c["ruta"], onerror=cl._quitar_solo_lectura)
            if os.path.lexists(c["ruta"]):
                res.append((n, "fallida"))
            else:
                del uso[n]
                cambio = True
                res.append((n, "borrada"))
        if cambio:
            _atomico(os.path.join(datos, ARCHIVO_USO), json.dumps(uso, indent=1) + "\n")
    return res


# ---------------------------------------------------------------- spec 101, fase 4: carpeta del PC
# El navegador abre una carpeta del PC (con permiso del usuario) y compara huellas con la copia de paso: solo viaja lo distinto.
# El servidor nunca toca el PC; aquí solo se lista, se lee y se escribe DENTRO de la copia del usuario, y solo en modo servidor.
SALTAR_CARPETAS = frozenset({"node_modules", "__pycache__", ".venv", "venv", ".pytest_cache", ".mypy_cache", ".tox"})
TOPE_ARCHIVOS_COPIA = 20000
TOPE_ARCHIVO_COPIA = 12 * 1024 * 1024
TOPE_TOTAL_COPIA = 500 * 1024 * 1024
TOPE_REL = 400
RE_NOMBRE_COPIA = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")


def rel_valida(rel):
    """Ruta relativa con `/`, sin `..`, sin unidad ni raíz, sin caracteres de control. La lista de partes, o None."""
    if not isinstance(rel, str) or not rel or len(rel) > TOPE_REL or "\\" in rel or ":" in rel or rel.startswith("/"):
        return None
    partes = rel.split("/")
    if any(p in ("", ".", "..") or any(ord(c) < 32 or ord(c) == 127 for c in p) for p in partes):
        return None
    return partes


def carpeta_copia(nombre, crear=False):
    """Ruta de la copia `nombre` en la carpeta del usuario (modo servidor), o None. Con `crear`, la crea si no existe."""
    e = _ESPACIO.get()
    if not e or not isinstance(nombre, str) or not RE_NOMBRE_COPIA.match(nombre):
        return None
    ruta = os.path.join(e[1], nombre)
    if os.path.islink(ruta):
        return None
    if not os.path.isdir(ruta):
        if not crear or os.path.lexists(ruta):
            return None
        os.makedirs(ruta)
    return ruta if _dentro_del_limite(ruta) else None


def _hash_archivo(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for trozo in iter(lambda: f.read(1 << 20), b""):
            h.update(trozo)
    return h.hexdigest()


def no_viaja(rel):
    """Lo que nunca se copia entre el PC y el servidor: los «hooks» de git (programas que git ejecuta solo)."""
    return rel == ".git/hooks" or rel.startswith(".git/hooks/")


def lista_copia(base):
    """{'archivos': [{'r': ruta relativa, 'h': SHA-256, 'b': bytes}], 'carpetas': [ruta relativa], 'cortado': bool}.
    Sin enlaces, sin carpetas que se regeneran y sin los hooks de git. Las carpetas van aparte: git necesita algunas aunque estén vacías."""
    archivos, carpetas, total = [], [], 0
    for actual, dirs, ficheros in os.walk(base):
        dirs[:] = sorted(d for d in dirs if d not in SALTAR_CARPETAS and not os.path.islink(os.path.join(actual, d))
                         and not no_viaja(os.path.relpath(os.path.join(actual, d), base).replace(os.sep, "/")))
        rel_dir = os.path.relpath(actual, base).replace(os.sep, "/")
        if rel_dir != "." and rel_valida(rel_dir) is not None:
            carpetas.append(rel_dir)
        for n in sorted(ficheros):
            ruta = os.path.join(actual, n)
            if os.path.islink(ruta) or not os.path.isfile(ruta):
                continue
            tam = os.path.getsize(ruta)
            if len(archivos) >= TOPE_ARCHIVOS_COPIA or total + tam > TOPE_TOTAL_COPIA:
                return {"archivos": archivos, "carpetas": carpetas, "cortado": True}
            rel = os.path.relpath(ruta, base).replace(os.sep, "/")
            if rel_valida(rel) is None:
                continue
            archivos.append({"r": rel, "h": _hash_archivo(ruta), "b": tam})
            total += tam
    return {"archivos": archivos, "carpetas": carpetas, "cortado": False}


def _ruta_en_copia(base, rel):
    """Ruta absoluta de `rel` dentro de `base`, sin pasar por enlaces; None si se sale o algo del camino es un enlace."""
    partes = rel_valida(rel)
    if partes is None:
        return None
    ruta = base
    for p in partes:
        ruta = os.path.join(ruta, p)
        if os.path.islink(ruta):
            return None
    b = _clave(base)
    try:
        return ruta if os.path.commonpath([b, _clave(ruta)]) == b else None
    except ValueError:
        return None


def addon_wow_de_copia(nombre):
    """Si la copia `nombre` es un addon de World of Warcraft (un `.toc` en su raíz), el nombre de carpeta que WoW exige (el del `.toc`,
    sin el sufijo de versión del juego); si no, None. Solo mira nombres de la raíz, no lee archivos."""
    base = carpeta_copia(nombre)
    if not base:
        return None
    import clonar_repos as cl
    try:
        return cl.nombre_de_addon([f for f in os.listdir(base) if os.path.isfile(os.path.join(base, f))])
    except OSError:
        return None


def leer_de_copia(nombre, rel):
    """Bytes de un archivo de la copia (para guardarlo en el PC), o None."""
    base = carpeta_copia(nombre)
    ruta = _ruta_en_copia(base, rel) if base else None
    if not ruta or not os.path.isfile(ruta) or os.path.getsize(ruta) > TOPE_ARCHIVO_COPIA:
        return None
    marcar_uso(base)
    with open(ruta, "rb") as f:
        return f.read()


def ver_lista_copia(nombre):
    base = carpeta_copia(nombre)
    if not base:
        return None
    marcar_uso(base)
    return lista_copia(base)


def subir_a_copia(datos):
    """Escribe y borra archivos de la copia `datos['nombre']` (la crea si es nueva). (código, dict).
    No escribe hooks de git ni pisa un `.git/config` que ya exista (el del servidor no lleva secretos y así se queda). Con `fin`, deja la
    copia con `core.autocrlf=input`: los finales de línea de Windows no cuentan como cambios en el servidor."""
    import base64
    nombre, archivos, borrar = datos.get("nombre"), datos.get("archivos") or [], datos.get("borrar") or []
    carpetas = datos.get("carpetas") or []
    if not isinstance(archivos, list) or not isinstance(borrar, list) or not isinstance(carpetas, list) or \
            max(len(archivos), len(borrar), len(carpetas)) > TOPE_ARCHIVOS_COPIA:
        return 400, {"error": tp("web_err_datos")}
    base = carpeta_copia(nombre, crear=bool(archivos))
    if not base:
        return 400, {"error": tp("web_pc_err_nombre")}
    clave = _clave(base)
    with CERROJO_ESTADO:
        if clave in OCUPADOS:
            return 409, {"error": tp("web_err_ocupado")}
        OCUPADOS.add(clave)
    escritos = borrados = 0
    try:
        for c in carpetas:
            ruta = _ruta_en_copia(base, c) if isinstance(c, str) and not no_viaja(c) else None
            if ruta and not os.path.lexists(ruta):
                os.makedirs(ruta, exist_ok=True)
        for a in archivos:
            if isinstance(a, dict) and isinstance(a.get("r"), str) and (no_viaja(a["r"]) or (
                    a["r"] == ".git/config" and os.path.isfile(os.path.join(base, ".git", "config")))):
                continue
            ruta = _ruta_en_copia(base, a.get("r")) if isinstance(a, dict) else None
            try:
                contenido = base64.b64decode(a.get("b", ""), validate=True) if ruta else None
            except (ValueError, TypeError):
                contenido = None
            if contenido is None or len(contenido) > TOPE_ARCHIVO_COPIA or os.path.isdir(ruta):
                return 400, {"error": tp("web_pc_err_archivo") % (a.get("r") if isinstance(a, dict) else "?")}
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            if _ruta_en_copia(base, a["r"]) != ruta:  # una carpeta del camino cambió a enlace mientras tanto
                return 400, {"error": tp("web_pc_err_archivo") % a["r"]}
            tmp = "%s.%d.tmp" % (ruta, threading.get_ident())
            with open(tmp, "wb") as f:
                f.write(contenido)
            os.replace(tmp, ruta)
            escritos += 1
        for rel in borrar:
            if not isinstance(rel, str) or no_viaja(rel) or rel == ".git/config":
                continue
            ruta = _ruta_en_copia(base, rel)
            if ruta and os.path.isfile(ruta):
                os.remove(ruta)
                borrados += 1
        if datos.get("fin") is True and os.path.isdir(os.path.join(base, ".git")):
            try:
                subprocess.run(["git", "-C", base, "config", "core.autocrlf", "input"], capture_output=True, timeout=10)
            except (OSError, subprocess.SubprocessError):
                pass  # sin esto solo se verían como cambiados los archivos con finales de línea de Windows
        marcar_uso(base)
    finally:
        with CERROJO_ESTADO:
            OCUPADOS.discard(clave)
    return 200, {"escritos": escritos, "borrados": borrados}


def _guardar_proyectos(raiz, lista):
    _atomico(os.path.join(_dir_datos(raiz), *ARCHIVO_PROYECTOS.split("/")), json.dumps({"proyectos": lista}, ensure_ascii=False, indent=2) + "\n")


def cargar_buscar_en(raiz):
    """Carpetas extra donde buscar clones (guardadas por el dueño); vacía si no hay archivo o está roto."""
    try:
        with open(os.path.join(_dir_datos(raiz), *ARCHIVO_BUSCAR_EN.split("/")), encoding="utf-8") as f:
            datos = json.load(f)
        lista = datos.get("carpetas", []) if isinstance(datos, dict) else []
        return [c for c in lista if isinstance(c, str) and c][:TOPE_BUSCAR_EN]
    except (OSError, ValueError, TypeError):
        return []


def cambiar_buscar_en(raiz, ruta, quitar=False):
    """Añade o quita una carpeta de la lista de búsqueda. (True, lista) o (False, clave de texto del motivo). Solo guarda texto."""
    if not isinstance(ruta, str) or not ruta.strip() or "\x00" in ruta or len(ruta) > TOPE_RUTA:
        return False, "web_err_ruta"
    ruta = _sin_prefijo(ruta.strip())
    if not os.path.isabs(ruta):
        return False, "web_err_ruta"
    ruta = os.path.abspath(ruta)
    with CERROJO_REGISTRO:
        lista = cargar_buscar_en(raiz)
        if quitar:
            lista = [c for c in lista if _clave(c) != _clave(ruta)]
        else:
            if not os.path.isdir(ruta):
                return False, "web_err_no_existe"
            if not _dentro_del_limite(ruta):
                return False, "web_err_ruta"
            if any(_clave(c) == _clave(ruta) for c in lista):
                return False, "web_err_repetido"
            if len(lista) >= TOPE_BUSCAR_EN:
                return False, "web_err_datos"
            lista.append(ruta)
        _atomico(os.path.join(_dir_datos(raiz), *ARCHIVO_BUSCAR_EN.split("/")), json.dumps({"carpetas": lista}, ensure_ascii=False, indent=2) + "\n")
    return True, lista


def _registrado(raiz, ruta):
    """El proyecto registrado que coincide con `ruta` (la misma carpeta), o None: solo se actúa sobre lo que Darwin añadió."""
    if not isinstance(ruta, str) or not ruta or "\x00" in ruta or len(ruta) > TOPE_RUTA:
        return None
    clave = _clave(ruta)
    for p in cargar_proyectos(raiz):
        if _clave(p["ruta"]) == clave:
            return p
    return None


def _version_repo(raiz):
    try:
        with open(os.path.join(raiz, "VERSION"), encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _tupla(v):
    try:
        return tuple(int(x) for x in v.split("."))
    except (ValueError, AttributeError):
        return None


def info(raiz, proyecto):
    """Ficha de un proyecto registrado: versión del arnés, nivel, si va atrasado y sus pendientes (solo lectura)."""
    ruta = proyecto["ruta"]
    ficha = {"nombre": proyecto["nombre"], "ruta": ruta, "existe": os.path.isdir(ruta), "version": "", "nivel": "",
             "version_repo": _version_repo(raiz), "atrasado": False, "pendientes": ""}
    if not ficha["existe"]:
        return ficha
    e = _ESPACIO.get()
    if e:  # spec 101, fase 1: cuántas horas le quedan a la copia de paso y si guarda algo que no está en GitHub
        ficha["copia"] = estado_copia(e[0], ruta)
    try:
        reg = _modulo("actualizar_arnes", os.path.join(AQUI, "actualizar_arnes.py")).cargar_registro(ruta)
        ficha["version"] = str(reg.get("version") or "")
        ficha["nivel"] = str(reg.get("nivel") or "")
    except Exception:
        pass
    a, b = _tupla(ficha["version"]), _tupla(ficha["version_repo"])
    ficha["atrasado"] = bool(a and b and b > a)
    try:
        archivo = os.path.join(ruta, ".brain", "pendientes.md")
        base = _clave(os.path.join(ruta, ".brain"))
        if os.path.commonpath([base, _clave(archivo)]) != base:  # un enlace o junction que salga de .brain/ no se sigue
            return ficha
        tamano = os.path.getsize(archivo)
        with open(archivo, "rb") as f:
            if tamano > TOPE_PENDIENTES:
                f.seek(-TOPE_PENDIENTES, os.SEEK_END)
            ficha["pendientes"] = f.read().decode("utf-8", errors="replace")
    except (OSError, ValueError):
        pass
    return ficha


CERROJO_REGISTRO = threading.Lock()  # leer-añadir-guardar de la lista no puede mezclarse entre dos peticiones


def registrar(raiz, ruta, nombre=None):
    """Añade una carpeta existente a la lista. (True, ficha) o (False, clave de texto del motivo)."""
    if not isinstance(ruta, str) or not ruta.strip() or "\x00" in ruta or len(ruta) > TOPE_RUTA:
        return False, "web_err_ruta"
    if _ESPACIO.get():  # spec 101, fase 1: en el servidor no hay lista que registrar; los proyectos son las copias de GitHub
        return False, "web_err_servidor_copias"
    ruta = _sin_prefijo(ruta.strip())
    if not os.path.isabs(ruta):  # una ruta relativa se resolvería contra la carpeta desde la que se lanzó el servidor
        return False, "web_err_ruta"
    ruta = os.path.abspath(ruta)
    if not os.path.isdir(ruta):
        return False, "web_err_no_existe"
    if _clave(ruta) == _clave(raiz):
        return False, "web_err_es_el_repo"
    with CERROJO_REGISTRO:
        if _registrado(raiz, ruta):
            return False, "web_err_repetido"
        nombre = (nombre if isinstance(nombre, str) else "") or os.path.basename(ruta.rstrip("\\/")) or ruta
        lista = cargar_proyectos(raiz) + [{"nombre": nombre.strip()[:TOPE_NOMBRE], "ruta": ruta}]
        _guardar_proyectos(raiz, lista)
    return True, info(raiz, lista[-1])


def simular_actualizar(raiz, proyecto):
    """Texto de lo que haría `actualizar_arnes.py` en el proyecto. No escribe nada (modo simulación del actualizador)."""
    act = _modulo("actualizar_arnes", os.path.join(AQUI, "actualizar_arnes.py"))
    motivo = act.nivel_sin_arnes(proyecto)
    if motivo:
        return act.tp("actualizar_arnes_copia_nada_este") % (motivo, proyecto)
    return act.informe(act.sincronizar(raiz, proyecto, simular=True), True)


def _archivos_del_actualizador(raiz, proyecto, creados):
    """Cuántos archivos del manifiesto, como máximo, añade el actualizador justo después de instalar (la instalación real los copia y la simulación no los cuenta)."""
    try:
        manifiesto = _modulo("actualizar_arnes", os.path.join(AQUI, "actualizar_arnes.py")).cargar_manifiesto(raiz)
    except Exception:
        return 0
    ya = {os.path.relpath(r, proyecto).replace(os.sep, "/") if os.path.isabs(r) else str(r).replace(os.sep, "/") for r in creados}
    return len([r for r in manifiesto["archivos"] if r not in ya and not os.path.exists(os.path.join(proyecto, *r.split("/")))])


def simular_instalar(raiz, proyecto, nivel):
    """Texto de lo que haría el instalador del kit de arranque en la carpeta, en modo simulación (no crea nada)."""
    if nivel not in NIVELES:
        raise ValueError("nivel")
    ruta_kit = os.path.join(AQUI, "..", "biblioteca", "kit-arranque", "instalar.py")  # el del propio arnés que corre esta web
    if not os.path.isfile(ruta_kit):
        raise OSError(ruta_kit)
    ins = _modulo("instalar_kit", ruta_kit)
    en = idioma() == "en"
    hechos = ins.instalar(proyecto, os.path.basename(proyecto.rstrip("\\/")) or proyecto, "the owner" if en else "el dueño",
                          "English" if en else "español", "python -m unittest discover tests", ["claude"], nivel, simular=True)
    L = [tp("web_sim_instalar_titulo") % nivel]
    for clave, texto in (("creados", "web_sim_creara"), ("fusionados", "web_sim_fusionara"), ("respetados", "web_sim_respetara")):
        if hechos[clave]:
            L.append(tp(texto) % len(hechos[clave]))
            L += ["  - " + os.path.relpath(r, proyecto) if os.path.isabs(r) else "  - " + str(r) for r in hechos[clave]]
    extra = _archivos_del_actualizador(raiz, proyecto, hechos["creados"])
    if extra:
        L.append(tp("web_sim_luego") % extra)
    L.append(tp("web_sim_no_escribio"))
    return "\n".join(L)


CERROJO_ESTADO = threading.Lock()
SIMULADAS = {}   # (carpeta, acción simulada, nivel) -> momento de la última simulación buena
OCUPADOS = set()  # carpetas con una acción real en marcha: una por proyecto a la vez


def _anotar_simulada(proyecto, accion, nivel=""):
    clave = _clave(proyecto)
    with CERROJO_ESTADO:
        SIMULADAS[(clave, accion, nivel)] = time.monotonic()  # quien llama tiene la carpeta reservada (ejecutar): nada cambió mientras se simulaba


def _simulada_reciente_sin_cerrojo(clave, accion, nivel=""):
    t = SIMULADAS.get((clave, accion, nivel))
    return t is not None and time.monotonic() - t <= VIDA_SIMULACION


def actualizar_real(raiz, proyecto):
    """Actualiza de verdad con `actualizar_arnes.py` (sin tocar lo modificado a mano; el actualizador hace copia de lo que pisa)."""
    act = _modulo("actualizar_arnes", os.path.join(AQUI, "actualizar_arnes.py"))
    motivo = act.nivel_sin_arnes(proyecto)
    if motivo:
        return act.tp("actualizar_arnes_copia_nada_este") % (motivo, proyecto)
    return act.informe(act.sincronizar(raiz, proyecto, simular=False), False) + "\n" + tp("web_real_sin_pruebas")


def instalar_real(proyecto, nivel):
    """Instala de verdad el kit de arranque (nunca pisa lo que ya existe: lo fusiona o lo respeta)."""
    if nivel not in NIVELES:
        raise ValueError("nivel")
    ins = _modulo("instalar_kit", os.path.join(AQUI, "..", "biblioteca", "kit-arranque", "instalar.py"))
    en = idioma() == "en"
    hechos = ins.instalar(proyecto, os.path.basename(proyecto.rstrip("\\/")) or proyecto, "the owner" if en else "el dueño",
                          "English" if en else "español", "python -m unittest discover tests", ["claude"], nivel, simular=False)
    L = [tp("web_real_instalar_titulo") % nivel]
    for clave, texto in (("creados", "web_real_creo"), ("fusionados", "web_real_fusiono"), ("respetados", "web_real_respeto")):
        if hechos[clave]:
            L.append(tp(texto) % len(hechos[clave]))
            L += ["  - " + os.path.relpath(r, proyecto) if os.path.isabs(r) else "  - " + str(r) for r in hechos[clave]]
    L += ["! " + str(a) for a in hechos.get("avisos", [])]
    return "\n".join(L)


def _real(raiz, usuario, accion, ruta, nivel):
    """Acción que cambia el proyecto. En un solo paso protegido: que no haya otra en marcha, que haya simulación reciente y gastarla
    (vale una sola vez, también si la acción falla: tras un fallo hay que simular de nuevo, el estado ya no es el que se vio)."""
    clave = _clave(ruta)
    with CERROJO_ESTADO:
        if clave in OCUPADOS:
            motivo = "ocupado"
        elif not _simulada_reciente_sin_cerrojo(clave, REALES[accion], nivel):
            motivo = "sin simulación previa"
        else:
            motivo = None
            SIMULADAS.pop((clave, REALES[accion], nivel), None)
            OCUPADOS.add(clave)
    if motivo:
        anotar(raiz, usuario, accion, ruta, motivo)
        return 409, {"error": tp("web_err_ocupado" if motivo == "ocupado" else "web_err_sin_simulacion")}
    try:
        texto = actualizar_real(raiz, ruta) if accion == "actualizar_real" else instalar_real(ruta, nivel)
        anotar(raiz, usuario, accion, ruta, "ok")
        return 200, {"texto": texto}
    finally:
        with CERROJO_ESTADO:
            OCUPADOS.discard(clave)


# ---- Tareas del método (fase 3): comandos fijos del propio proyecto, en segundo plano, con salida visible y botón de parar ----
# Lista cerrada: el comando sale de aquí, nunca del navegador. Lo único que llega de fuera es el texto de «cerrar» (un argumento, sin shell).
TAREAS = {"tarea_pruebas": ("-m", "unittest", "discover", "tests"),
          "tarea_auditor": (".brain/guardianes/auditor.py", "estado"),
          "tarea_cerrar": (".brain/guardianes/cerrar.py",)}
TOPE_SALIDA = 60_000        # caracteres que se guardan de la salida de una tarea
TOPE_TEXTO_CERRAR = 600
TOPE_CHAT = 60
LIMITE_TAREA = 600          # segundos; pasado el límite se para sola
TRABAJOS = {}               # id -> {"clave","ruta","accion","estado","salida","codigo","proc"}
MAX_TRABAJOS = 30


def _crear_grupo(proc):
    """Windows: mete el proceso en un «Job Object» que mata todo lo que cuelga de él, aunque el padre ya haya muerto (taskkill /T
    no encuentra a los hijos huérfanos). Devuelve el asa del grupo o None (entonces se usa taskkill, que es lo mejor que queda).
    Hueco conocido: un hijo creado antes de esta asignación (microsegundos tras arrancar) no entraría en el grupo."""
    if os.name != "nt":
        return None
    try:
        import ctypes
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = wintypes.HANDLE
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        k.CloseHandle.argtypes = [wintypes.HANDLE]

        class _Basico(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_longlong), ("PerJobUserTimeLimit", ctypes.c_longlong),
                        ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD), ("SchedulingClass", wintypes.DWORD)]

        class _Extendido(ctypes.Structure):
            _fields_ = [("Basic", _Basico), ("IoInfo", ctypes.c_ulonglong * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        asa = k.CreateJobObjectW(None, None)
        if not asa:
            return None
        info = _Extendido()
        info.Basic.LimitFlags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE: si el servidor muere, mueren las tareas
        if not k.SetInformationJobObject(asa, 9, ctypes.byref(info), ctypes.sizeof(info)) \
                or not k.AssignProcessToJobObject(asa, wintypes.HANDLE(int(proc._handle))):
            k.CloseHandle(asa)
            return None
        return asa
    except (OSError, AttributeError, ValueError, TypeError):
        return None


def _matar_grupo(proc, grupo=None):
    """Mata todo lo que queda del grupo de la tarea (hijos incluidos), esté vivo el padre o no. No falla nunca."""
    try:
        if os.name == "nt":
            if grupo:
                import ctypes
                from ctypes import wintypes
                k = ctypes.WinDLL("kernel32", use_last_error=True)
                k.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
                k.TerminateJobObject(grupo, 1)
            elif proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, timeout=15)
        else:
            import signal
            os.killpg(proc.pid, signal.SIGKILL)  # start_new_session: el grupo es el pid del padre, y sigue existiendo aunque el padre muera
    except (OSError, subprocess.SubprocessError, ProcessLookupError, AttributeError, ValueError, TypeError):
        pass


def _cerrar_asa(grupo):
    if grupo and os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            k = ctypes.WinDLL("kernel32", use_last_error=True)
            k.CloseHandle.argtypes = [wintypes.HANDLE]
            k.CloseHandle(grupo)
        except (OSError, AttributeError, ValueError, TypeError):
            pass


def _matar(proc, grupo=None):
    """Para el proceso y todo lo que lanzó (las pruebas lanzan procesos hijos)."""
    _matar_grupo(proc, grupo)
    try:
        proc.kill()
    except OSError:
        pass


def _comando_tarea(accion, ruta, datos):
    """(lista de argumentos, None) o (None, clave de texto del error). Comprueba que el guardián exista dentro del proyecto."""
    fijo = TAREAS[accion]
    cmd = [sys.executable] + list(fijo)
    if fijo[0] == "-m":
        if not os.path.isdir(os.path.join(ruta, "tests")):
            return None, "web_err_sin_tests"
        return cmd, None
    script = os.path.join(ruta, *fijo[0].split("/"))
    # El límite es el proyecto, no lo que `guardianes` resuelva: si .brain o .brain/guardianes es un enlace o junction hacia fuera,
    # la carpeta resuelta ya no cuelga del proyecto y se rechaza (auditoría externa, hallazgo 1).
    base = os.path.join(_clave(ruta), ".brain", "guardianes")
    try:
        dentro = (os.path.isfile(script) and _clave(os.path.join(ruta, ".brain", "guardianes")) == base
                  and os.path.commonpath([base, _clave(script)]) == base)
    except ValueError:
        dentro = False
    if not dentro:  # el guardián no existe o es un enlace que sale del proyecto
        return None, "web_err_sin_guardian"
    if accion == "tarea_cerrar":
        texto, chat = datos.get("texto"), datos.get("chat")
        if not isinstance(texto, str) or not isinstance(chat, str) or not texto.strip() or not chat.strip()                 or len(texto) > TOPE_TEXTO_CERRAR or len(chat) > TOPE_CHAT or "\x00" in texto + chat:
            return None, "web_err_datos"
        cmd += ["--chat", " ".join(chat.split()), "--", " ".join(texto.split())]  # «--»: un texto que empiece por «-» no es una opción
    return cmd, None


def _reanudar(proc):
    """Windows: reanuda un proceso creado suspendido (NtResumeProcess)."""
    import ctypes
    from ctypes import wintypes
    nt = ctypes.WinDLL("ntdll")
    nt.NtResumeProcess.argtypes = [wintypes.HANDLE]
    if nt.NtResumeProcess(wintypes.HANDLE(int(proc._handle))) != 0:
        raise OSError("reanudar")


def _arrancar(cmd, ruta, env, validar=None):
    """(proceso, grupo). En Windows el proceso nace SUSPENDIDO, entra en el grupo (Job Object) y solo entonces corre: así ningún hijo
    puede escapar antes de estar dentro. Si no se puede meter en el grupo, la tarea no arranca (taskkill no es una garantía equivalente).
    `validar()` devuelve un motivo de rechazo o None: se vuelve a llamar con el proceso ya creado y, en Windows, todavía parado, para que
    el guardián no pueda cambiarse por un enlace entre la comprobación y la ejecución (queda solo el instante entre esa llamada y reanudar)."""
    comun = dict(cwd=ruta, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, encoding="utf-8",
                 errors="replace", env=env)
    if os.name != "nt":
        proc = subprocess.Popen(cmd, start_new_session=True, **comun)
        if validar and validar():  # en POSIX ya corre: si el guardián se cambió justo ahora, se mata el grupo
            _matar(proc)
            raise OSError("guardian")
        return proc, None
    proc = subprocess.Popen(cmd, creationflags=0x00000004, **comun)  # CREATE_SUSPENDED
    try:
        grupo = _crear_grupo(proc)
        if not grupo:
            raise OSError("grupo")
        if validar and validar():
            _cerrar_asa(grupo)
            raise OSError("guardian")
        try:
            _reanudar(proc)
        except OSError:
            _cerrar_asa(grupo)
            raise
        return proc, grupo
    except OSError:
        try:
            proc.kill()
            proc.wait(timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
        raise


def _vigilar(job_id):
    job = TRABAJOS[job_id]
    proc = job["proc"]
    def leer():
        try:
            import codecs
            deco = codecs.getincrementaldecoder("utf-8")(errors="replace")
            while True:
                bruto = proc.stdout.buffer.read1(4096)  # lo que haya (no espera a llenar el trozo) y nunca más de 4096: una línea sin salto no crece sin límite
                trozo = deco.decode(bruto, final=not bruto)
                if not bruto:
                    if trozo:
                        with CERROJO_ESTADO:
                            if len(job["salida"]) < TOPE_SALIDA:
                                job["salida"] += trozo[:TOPE_SALIDA - len(job["salida"])]
                    break
                with CERROJO_ESTADO:
                    if len(job["salida"]) < TOPE_SALIDA:  # lo que sobra se lee y se descarta, para no bloquear la tarea
                        job["salida"] += trozo[:TOPE_SALIDA - len(job["salida"])]
        except (OSError, ValueError):
            pass
    lector = threading.Thread(target=leer, daemon=True)
    lector.start()
    try:
        codigo = proc.wait(timeout=LIMITE_TAREA)
    except subprocess.TimeoutExpired:
        with CERROJO_ESTADO:
            job["parada"] = "tiempo"
            _matar(proc, job.get("grupo"))
        codigo = proc.wait()
    with CERROJO_ESTADO:
        _matar_grupo(proc, job.get("grupo"))  # el padre ya acabó: lo que dejó vivo (hijos huérfanos) se acaba aquí, y la carpeta no se libera antes
    lector.join(timeout=5)
    with CERROJO_ESTADO:
        _cerrar_asa(job.get("grupo"))
        job["grupo"] = None
        job["codigo"] = codigo
        job["estado"] = "parada" if job.get("parada") else ("ok" if codigo == 0 else "error")
        OCUPADOS.discard(job["clave"])
    anotar(job["raiz"], job["usuario"], job["accion"], job["ruta"], job["estado"] + " (código %s)" % codigo)


def lanzar_tarea(raiz, usuario, accion, ruta, datos):
    """Arranca la tarea en segundo plano. (código HTTP, dict). Una acción por carpeta a la vez."""
    cmd, error = _comando_tarea(accion, ruta, datos)
    if error:
        anotar(raiz, usuario, accion, ruta, "rechazada: " + error)
        return (400 if error == "web_err_datos" else 409), {"error": tp(error)}
    clave = _clave(ruta)
    with CERROJO_ESTADO:
        if clave in OCUPADOS:
            ocupado = True
        else:
            ocupado = False
            OCUPADOS.add(clave)
            for k in [k for k in SIMULADAS if k[0] == clave]:
                del SIMULADAS[k]  # una tarea puede cambiar el proyecto: lo simulado antes ya no describe lo que hay
        for k in [k for k, j in TRABAJOS.items() if j["estado"] != "corriendo"][:max(0, len(TRABAJOS) - MAX_TRABAJOS)]:
            del TRABAJOS[k]  # los terminados más viejos se olvidan (la actividad queda en el registro)
    if ocupado:
        anotar(raiz, usuario, accion, ruta, "ocupado")
        return 409, {"error": tp("web_err_ocupado")}
    try:
        cmd, error = _comando_tarea(accion, ruta, datos)  # otra vez, ya con la carpeta reservada: se acorta la ventana entre comprobar y ejecutar
        if error:
            raise OSError(error)
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        if not anotar(raiz, usuario, accion, ruta, "iniciada"):  # sin poder dejar constancia, no se ejecuta nada
            raise OSError("registro")
        proc, grupo = _arrancar(cmd, ruta, env, lambda: _comando_tarea(accion, ruta, datos)[1])
    except OSError as e:
        with CERROJO_ESTADO:
            OCUPADOS.discard(clave)
        anotar(raiz, usuario, accion, ruta, "error: " + type(e).__name__ + " " + str(e)[:80])
        if str(e) == "registro":
            return 500, {"error": tp("web_err_registro")}
        if str(e) == "guardian":
            return 409, {"error": tp("web_err_sin_guardian")}
        if str(e) in ("grupo", "reanudar"):
            return 500, {"error": tp("web_err_grupo")}
        return 500, {"error": tp("web_err_simulacion") % type(e).__name__}
    job_id = uuid.uuid4().hex[:12]
    with CERROJO_ESTADO:
        TRABAJOS[job_id] = {"clave": clave, "ruta": ruta, "raiz": _dir_datos(raiz), "usuario": usuario, "accion": accion, "estado": "corriendo",
                            "salida": "", "codigo": None, "proc": proc, "grupo": grupo}
    threading.Thread(target=_vigilar, args=(job_id,), daemon=True).start()
    return 200, {"id": job_id}


def estado_tarea(job_id):
    """Estado y salida hasta ahora de una tarea, o None si no existe."""
    with CERROJO_ESTADO:
        j = TRABAJOS.get(job_id) if isinstance(job_id, str) else None
        if not j:
            return None
        return {"estado": j["estado"], "salida": j["salida"], "codigo": j["codigo"], "accion": j["accion"], "ruta": j["ruta"]}


def parar_tarea(raiz, usuario, job_id):
    with CERROJO_ESTADO:
        j = TRABAJOS.get(job_id) if isinstance(job_id, str) else None
        if not j or j["estado"] != "corriendo":
            return 404, {"error": tp("web_err_sin_tarea")}
        j["parada"] = "usuario"
        _matar(j["proc"], j.get("grupo"))  # bajo el cerrojo: el asa del grupo no se cierra mientras se usa
    anotar(raiz, usuario, "parar_tarea", j["ruta"], "pedida")
    return 200, {"ok": True}


CLONADO = {"github_simular_clonado": "simular", "github_clonar": "clonar", "github_parar_clonado": "parar",
            "github_simular_borrado": "simular_borrado", "github_borrar": "borrar"}  # acción -> función de clonar_repos.py


def _github(raiz, usuario, accion, datos=None):
    import github_login as gh  # perezoso: solo se carga si se usa
    esp = _ESPACIO.get()  # modo servidor (spec 099): todo se clona DENTRO de la carpeta del usuario, elija lo que elija el navegador
    try:
        if accion in CLONADO:
            import clonar_repos as cl
            datos = dict(datos) if isinstance(datos, dict) else {}
            if esp:
                datos["carpeta"] = esp[1]
            res = getattr(cl, CLONADO[accion])(datos)
        else:
            res = gh.contenido(datos.get("repo"), datos.get("ruta")) if accion == "github_contenido" else getattr(gh, GITHUB[accion])()
            if accion == "github_repos":
                import clonar_repos as cl
                res["carpeta"] = esp[1] if esp else cl.carpeta_sugerida()
                carp, regs = os.path.realpath(res["carpeta"]), [p["ruta"] for p in cargar_proyectos(raiz)]
                aqui = [] if esp else [os.path.dirname(os.path.abspath(raiz))] + cargar_buscar_en(raiz)  # en el servidor, solo su carpeta
                loc = cl.estados_locales(res["repos"], carp, regs, aqui)
                par = cl.carpetas_parecidas(res["repos"], carp, loc, regs, aqui)
                for r in res["repos"]:  # fase A: dónde está ya cada repositorio en este ordenador (None si no está) y, si no, una carpeta parecida
                    r["local"] = loc.get(r["nombre"])
                    r["parecida"] = par.get(r["nombre"])
                    r["sin_arnes"] = bool(r["local"]) and not os.path.isdir(os.path.join(r["local"], ".brain"))  # clon sin Cerebro Vivo instalado
                    # para la sección «De GitHub» de la pestaña Proyectos: solo se ofrece añadir lo que no es este repo ni está ya registrado
                    # en el servidor no se añade nada a mano: toda copia de su carpeta ya es un proyecto (spec 101, fase 1)
                    r["anadible"] = not esp and bool(r["local"]) and _clave(r["local"]) != _clave(raiz) and not _registrado(raiz, r["local"])
    except gh.ErrorGitHub as e:
        anotar(raiz, usuario, accion, "", "error: " + e.clave)
        return e.codigo, {"error": e.texto()}
    except Exception as e:  # nunca se anota el mensaje: podría llevar algo sensible
        anotar(raiz, usuario, accion, "", "error: " + type(e).__name__)
        return 500, {"error": tp("web_gh_err_respuesta")}
    if accion not in ("github_estado", "github_repos", "github_contenido"):
        anotar(raiz, usuario, accion, "", "ok")
    return 200, res


def _hay_registro():
    """¿Este ordenador se preparó con el instalador? Solo entonces la web ofrece «borrar todo»."""
    import borrar_todo as bt
    return os.path.isfile(bt.RUTA_REGISTRO)


def _borrar_todo(raiz, usuario, accion, datos):
    import borrar_todo as bt
    from github_login import ErrorGitHub
    try:
        if accion == "borrar_todo_real":
            anotar(raiz, usuario, accion, "", "lanzado")   # antes: después la web se cierra y su carpeta se borra
        res = getattr(bt, BORRAR_TODO[accion])(datos)
    except ErrorGitHub as e:
        anotar(raiz, usuario, accion, "", "error: " + e.clave)
        return e.codigo, {"error": e.texto()}
    except Exception as e:  # noqa: BLE001
        anotar(raiz, usuario, accion, "", "error: " + type(e).__name__)
        return 500, {"error": tp("web_gh_err_respuesta")}
    if accion == "simular_borrar_todo":
        anotar(raiz, usuario, accion, "", "ok")
    return 200, res


def estado_clonado(ident):
    """Solo mirar: cómo va un clonado en marcha. Sin token ni rutas ajenas."""
    import clonar_repos as cl
    return cl.estado(ident)


def _unidades():
    """Unidades de disco del ordenador (C:\\, F:\\…); fuera de Windows, la raíz."""
    if hasattr(os, "listdrives"):
        return [d for d in os.listdrives()]
    letras = ["%s:\\" % c for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ"]
    return [d for d in letras if os.path.isdir(d)] or [os.path.abspath(os.sep)]


def listar_carpetas(raiz, ruta=None, unidades=False):
    """Selector de carpetas de la web. Devuelve (ok, dict | clave de error). Solo lee nombres de carpetas; nada se crea ni se cambia.
    Sin ruta válida empieza en la carpeta que contiene este repo; `unidades` lista los discos."""
    e = _ESPACIO.get()
    if unidades and not e:
        return True, {"ruta": "", "padre": None, "carpetas": [{"nombre": d, "ruta": d} for d in _unidades()[:TOPE_CARPETAS]]}
    if not isinstance(ruta, str) or not ruta.strip() or len(ruta) > TOPE_RUTA or not os.path.isabs(ruta) or not os.path.isdir(ruta):
        ruta = e[1] if e else os.path.dirname(os.path.abspath(raiz))
    ruta = os.path.abspath(ruta)
    if e and not _dentro_del_limite(ruta):  # modo servidor: nunca se enseña nada fuera de la carpeta del usuario
        ruta = e[1]
    try:
        nombres = [n for n in os.listdir(ruta) if not n.startswith((".", "$")) and os.path.isdir(os.path.join(ruta, n))]
    except OSError:
        return False, "web_err_carpeta_sin_acceso"
    nombres.sort(key=str.lower)
    padre = os.path.dirname(ruta)
    if e and _clave(ruta) == _clave(e[1]):  # en la carpeta del usuario no se sube más arriba
        padre = ruta
    return True, {"ruta": ruta, "padre": padre if padre != ruta else "", "carpetas": [{"nombre": n, "ruta": os.path.join(ruta, n)} for n in nombres[:TOPE_CARPETAS]],
                  "mas": len(nombres) > TOPE_CARPETAS}


def ejecutar(raiz, usuario, accion, ruta=None, datos=None):
    """Única puerta de entrada. Devuelve (código HTTP, dict). Comprueba la acción y el permiso, y anota lo que no es solo mirar."""
    datos = datos if isinstance(datos, dict) else {}
    if accion not in ACCIONES:
        return 404, {"error": tp("web_err_accion")}
    if not permitido(usuario, accion):
        anotar(raiz, usuario, accion, ruta, "denegado")
        return 403, {"error": tp("web_err_permiso")}
    if accion == "listar_carpetas":
        ok, res = listar_carpetas(raiz, datos.get("ruta"), datos.get("unidades") is True)
        return (200, res) if ok else (400, {"error": tp(res)})
    if accion in GITHUB or accion in CLONADO or accion == "github_contenido":  # no depende de ningún proyecto; el token nunca se anota ni se devuelve
        return _github(raiz, usuario, accion, datos)
    if accion in BORRAR_TODO:
        return _borrar_todo(raiz, usuario, accion, datos)
    if accion == "copia_subir":  # spec 101, fase 4: solo en el servidor, dentro de la carpeta del usuario
        if not _ESPACIO.get():
            return 404, {"error": tp("web_err_accion")}
        try:
            codigo, res = subir_a_copia(datos)
        except OSError as e:
            codigo, res = 500, {"error": tp("web_pc_err_escribir") % type(e).__name__}
        nombre = datos.get("nombre") if isinstance(datos.get("nombre"), str) else ""
        anotar(raiz, usuario, accion, nombre[:TOPE_NOMBRE], "ok" if codigo == 200 else "error %d" % codigo)
        return codigo, res
    if accion == "poner_dispositivo":  # no depende de ningún proyecto
        ok, res = guardar_dispositivo(datos.get("nombre"))
        anotar(raiz, usuario, accion, "", "ok" if ok else res)
        return (200, {"nombre": res}) if ok else (400, {"error": tp(res)})
    if not es_repo_arnes(raiz):
        return 409, {"error": tp("web_err_no_repo")}
    try:
        if accion == "parar_tarea":
            return parar_tarea(raiz, usuario, datos.get("id"))
        if accion == "ver_proyectos":
            return 200, {"rol": usuario["rol"], "version_repo": _version_repo(raiz),
                         "proyectos": [info(raiz, p) for p in cargar_proyectos(raiz)], "buscar_en": cargar_buscar_en(raiz),
                         "borrar_todo": _hay_registro(), "servidor": bool(_ESPACIO.get()), "horas_copia": HORAS_COPIA}
        if accion == "registrar_proyecto":
            ok, res = registrar(raiz, datos.get("ruta"), datos.get("nombre"))
            anotar(raiz, usuario, accion, datos.get("ruta") if isinstance(datos.get("ruta"), str) else "", "ok" if ok else res)
            return (200, {"proyecto": res}) if ok else (400, {"error": tp(res)})
        if accion in ("buscar_en_anadir", "buscar_en_quitar"):
            ok, res = cambiar_buscar_en(raiz, datos.get("ruta"), accion == "buscar_en_quitar")
            anotar(raiz, usuario, accion, datos.get("ruta") if isinstance(datos.get("ruta"), str) else "", "ok" if ok else res)
            return (200, {"buscar_en": res}) if ok else (400, {"error": tp(res)})
        proyecto = _registrado(raiz, ruta)
        if not proyecto:
            anotar(raiz, usuario, accion, ruta if isinstance(ruta, str) else "", "proyecto no registrado")
            return 404, {"error": tp("web_err_no_registrado")}
        if not os.path.isdir(proyecto["ruta"]):
            return 404, {"error": tp("web_err_no_existe")}
        marcar_uso(proyecto["ruta"])  # servidor: usarla aleja su caducidad (spec 101, fase 1)
        if accion in TAREAS:
            return lanzar_tarea(raiz, usuario, accion, proyecto["ruta"], datos)
        es_instalar = accion in ("simular_instalar", "instalar_real")
        nivel = datos.get("nivel") if es_instalar else ""
        if es_instalar and nivel not in NIVELES:
            anotar(raiz, usuario, accion, proyecto["ruta"], "datos no válidos")
            return 400, {"error": tp("web_err_datos")}
        if accion in REALES:
            return _real(raiz, usuario, accion, proyecto["ruta"], nivel)
        clave = _clave(proyecto["ruta"])
        with CERROJO_ESTADO:  # una simulación también ocupa la carpeta: así ninguna acción real cambia el proyecto mientras se simula
            ocupado = clave in OCUPADOS
            if not ocupado:
                OCUPADOS.add(clave)
        if ocupado:
            anotar(raiz, usuario, accion, proyecto["ruta"], "ocupado")
            return 409, {"error": tp("web_err_ocupado")}
        try:
            texto = simular_actualizar(raiz, proyecto["ruta"]) if accion == "simular_actualizar" else simular_instalar(raiz, proyecto["ruta"], nivel)
            _anotar_simulada(proyecto["ruta"], accion, nivel)  # aún reservada: lo simulado describe el estado que de verdad había
        finally:
            with CERROJO_ESTADO:
                OCUPADOS.discard(clave)
        anotar(raiz, usuario, accion, proyecto["ruta"], "ok")
        return 200, {"texto": texto}
    except ValueError as e:  # el actualizador y el instalador explican en llano por qué no pueden (por ejemplo, manifiesto desfasado)
        anotar(raiz, usuario, accion, ruta if isinstance(ruta, str) else "", "rechazada: " + str(e)[:200])
        return 400, {"error": str(e)}
    except Exception as e:  # una simulación que falla se cuenta, no tumba el servidor
        anotar(raiz, usuario, accion, ruta if isinstance(ruta, str) else "", "error: " + type(e).__name__)
        return 500, {"error": tp("web_err_simulacion") % type(e).__name__}
