#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Actualizador del meta-arnés de Cerebro Vivo (spec 087).

Trae a un proyecto las mejoras del arnés (guardianes, skills, manual, kits, pruebas del método) desde el repo `cerebro-vivo`.

Uso dentro de un proyecto (este archivo vive en `.brain/guardianes/actualizar_arnes.py`):
    python .brain/guardianes/actualizar_arnes.py --simular          # solo muestra qué cambiaría
    python .brain/guardianes/actualizar_arnes.py                    # actualiza (copia de seguridad antes)
Uso desde el repo del arnés (`actualizar.py` en su raíz):
    python actualizar.py RUTA_DEL_PROYECTO [--simular]

Reglas: solo toca los archivos del manifiesto (`manifiesto.json`); si el proyecto modificó a mano uno de ellos NO lo pisa
(se lista; `--forzar RUTA` lo pisa tras guardar copia); nunca toca pendientes, specs, decisiones, registro ni `guardianes.json`
(si el arnés trae claves nuevas de configuración, las AÑADE sin tocar las que ya hay; anota `arnes_repo` si falta y es una
carpeta local; y añade a la ficha de skills `.brain/experiencia/indice.md` las filas de las skills nuevas). Spec 019: el arranque
avisa cuando el repo del arnés tiene una versión más nueva (`aviso_arnes`), y la skill `/actualizar` lo hace todo.
Spec 021: lo retirado del arnés (`retirados` del manifiesto) pasa a la copia de seguridad si no se modificó; cada archivo se escribe
de forma atómica; la versión se anota con lo que quedó sin aplicar (`sin_aplicar`); se comprueba la huella del manifiesto antes de
escribir; y un proyecto de nivel ligero o medio no recibe nada. Solo librería estándar."""

import argparse
import ast
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from textos import tp  # noqa: E402  (spec 024: mensajes en es/en)
RAIZ_PROPIA = os.path.abspath(os.path.join(AQUI, "..", ".."))
MANIFIESTO = "manifiesto.json"
REGISTRO = os.path.join(".brain", "arnes_instalado.json")
COPIAS = os.path.join(".brain", "copias_arnes")
INDICE_SKILLS = os.path.join(".brain", "experiencia", "indice.md")
TEXTO = (".py", ".md", ".txt")
DUENO_ORIGINAL = "Dar" + "win"  # partido a propósito: el kit cambia el nombre del dueño en los textos y no debe cambiar este


def _normalizar(datos, rel):
    """Bytes con saltos de línea unificados (en texto), para que Windows y Linux den la misma huella."""
    return datos.replace(b"\r\n", b"\n") if rel.lower().endswith(TEXTO + (".json", ".js", ".ts", ".tsx", ".html", ".bat", ".command", ".sh")) else datos


def huella(datos):
    return hashlib.sha256(datos).hexdigest()


def leer_bytes(ruta):
    with open(ruta, "rb") as f:
        return f.read()


def ruta_segura(base, rel):
    """Ruta absoluta de `rel` dentro de `base`, o None si intenta salirse de la carpeta."""
    base = os.path.abspath(base)
    ruta = os.path.abspath(os.path.join(base, rel))
    if os.path.isabs(rel) or not (ruta + os.sep).startswith(base + os.sep) or ruta == base:
        return None
    return ruta


def cargar_manifiesto(repo):
    with open(os.path.join(repo, MANIFIESTO), encoding="utf-8") as f:
        m = json.load(f)
    if not isinstance(m.get("archivos"), dict):
        raise ValueError(tp("actualizar_arnes_manifiesto_tiene_lista"))
    return m


def cargar_registro(proyecto):
    try:
        with open(os.path.join(proyecto, REGISTRO), encoding="utf-8") as f:
            r = json.load(f)
        return r if isinstance(r, dict) else {}
    except Exception:
        return {}


def escribir_atomico(ruta, datos):
    """Spec 021: escribe en un temporal de la misma carpeta y lo cambia de golpe; un corte deja el archivo viejo o el nuevo, entero."""
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    temporal = "%s.%d.tmp" % (ruta, os.getpid())
    try:
        with open(temporal, "wb") as f:
            f.write(datos)
            f.flush()
            os.fsync(f.fileno())
        if os.path.exists(ruta):
            shutil.copymode(ruta, temporal)  # instalar_kit.command debe seguir siendo ejecutable
        os.replace(temporal, ruta)
    except BaseException:
        try:
            os.remove(temporal)
        except OSError:
            pass
        raise


def guardar_registro(proyecto, registro):
    texto = json.dumps(registro, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    escribir_atomico(os.path.join(proyecto, REGISTRO), texto.encode("utf-8"))


def comprobar_manifiesto(repo, manifiesto=None):
    """Spec 021: cada archivo del manifiesto debe existir en el repo con su huella. Si no, ValueError antes de escribir nada."""
    manifiesto = manifiesto or cargar_manifiesto(repo)
    mal = []
    for rel, esperada in sorted(manifiesto["archivos"].items()):
        ruta = ruta_segura(repo, rel)
        if ruta is None:
            raise ValueError(tp("actualizar_arnes_ruta_permitida_manifiesto") % rel)
        if not os.path.isfile(ruta) or huella(_normalizar(leer_bytes(ruta), rel)) != esperada:
            mal.append(rel)
    if mal:
        raise ValueError(tp("actualizar_arnes_manifiesto_coincide_archivos") % (len(mal), ", ".join(mal[:5]) + (", …" if len(mal) > 5 else "")))


def esperado(repo, rel, dueno):
    """Contenido que debe tener `rel` en el proyecto: el del repo, con el nombre del dueño cambiado en los textos."""
    datos = _normalizar(leer_bytes(os.path.join(repo, rel)), rel)
    if dueno and dueno != DUENO_ORIGINAL and rel.lower().endswith(TEXTO):
        datos = datos.replace(DUENO_ORIGINAL.encode("utf-8"), dueno.encode("utf-8"))
    return datos


def claves_nuevas(repo, proyecto):
    """Claves de primer nivel que el arnés trae en `guardianes.json` y el proyecto aún no tiene (`completar_configuracion` las añade)."""
    try:
        with open(os.path.join(repo, ".brain", "guardianes", "guardianes.json"), encoding="utf-8") as f:
            del_arnes = json.load(f)
        with open(os.path.join(proyecto, ".brain", "guardianes", "guardianes.json"), encoding="utf-8") as f:
            del_proyecto = json.load(f)
    except Exception:
        return {}
    return {k: v for k, v in del_arnes.items() if k not in del_proyecto and k not in ("_ayuda", "arnes_repo")}


# Spec 094: lo que es de cada ordenador (rutas y estados) no viaja con git. `arnes_repo` va en guardianes.local.json.
LOCAL_CFG = "guardianes.local.json"
ESTADO_LOCAL = ["/.brain/guardianes/librerias_estado.json", "/.brain/guardianes/longitud_estado.json",
                "/.brain/guardianes/secretos_estado.json", "/.brain/guardianes/eventos_chat_estado.json",
                "/.brain/guardianes/arranque_estado.json", "/.brain/guardianes/cierre_estado.json",
                "/.brain/guardianes/auditor_pendiente.json", "/.brain/guardianes/" + LOCAL_CFG,
                "/.brain/mapa/"]


def _ruta_local(proyecto):
    return os.path.join(proyecto, ".brain", "guardianes", LOCAL_CFG)


def leer_local(proyecto):
    try:
        with open(_ruta_local(proyecto), encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, dict) else {}
    except Exception:
        return {}


def arnes_repo_de(proyecto, cfg=None):
    """Dónde está el repo del arnés EN ESTE ORDENADOR: `guardianes.local.json` primero; si no, `arnes_repo` de guardianes.json
    (proyectos anteriores a la 1.62.0). Vacío si no hay ninguno."""
    return leer_local(proyecto).get("arnes_repo") or (cfg or {}).get("arnes_repo") or ""


def guardar_local(proyecto, **valores):
    datos = leer_local(proyecto)
    datos.update(valores)
    escribir_atomico(_ruta_local(proyecto), (json.dumps(datos, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))


def asegurar_estado_local(proyecto, simular=False):
    """Spec 094: añade a .gitignore lo que es de cada ordenador y saca del índice de git (sin borrar el archivo) lo que ya estuviera
    subido. No hace commit. Devuelve la lista de líneas añadidas y de archivos sacados del índice."""
    hecho = []
    ignorar = os.path.join(proyecto, ".gitignore")
    try:
        with open(ignorar, encoding="utf-8") as f:
            previo = f.read()
    except OSError:
        previo = ""
    faltan = [l for l in ESTADO_LOCAL if l not in previo.splitlines() and l.lstrip("/") not in previo.splitlines()]
    if faltan:
        hecho += faltan
        if not simular:
            with open(ignorar, "a", encoding="utf-8", newline="\n") as f:
                f.write(("" if not previo or previo.endswith("\n") else "\n") + "\n".join(faltan) + "\n")
    if os.path.isdir(os.path.join(proyecto, ".git")):
        for l in ESTADO_LOCAL:
            rel = l.lstrip("/")
            try:
                sub = subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=proyecto, capture_output=True, timeout=30)
                if sub.returncode == 0:
                    hecho.append("git rm --cached " + rel)
                    if not simular:
                        subprocess.run(["git", "rm", "--cached", "-q", rel], cwd=proyecto, capture_output=True, timeout=30)
            except Exception:
                pass
    return hecho


def completar_configuracion(repo, proyecto, simular=False):
    """Spec 019: añade a `guardianes.json` las claves que le faltan (nunca cambia una que ya existe). Spec 094: `arnes_repo` ya no
    va ahí sino en `guardianes.local.json` (de cada ordenador); si un proyecto antiguo lo trae en guardianes.json, se mueve.
    Devuelve las claves añadidas (o que se añadirían)."""
    ruta = os.path.join(proyecto, ".brain", "guardianes", "guardianes.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:
        return {}
    nuevas = dict(claves_nuevas(repo, proyecto))
    local = leer_local(proyecto)
    viejo = cfg.get("arnes_repo")
    if not local.get("arnes_repo"):
        origen = viejo or (os.path.abspath(repo) if os.path.isabs(repo) else "")
        if origen:
            nuevas["arnes_repo"] = origen
            if not simular:
                guardar_local(proyecto, arnes_repo=origen)
    if "arnes_repo" in cfg and not simular:  # se quita de guardianes.json (no debe viajar con git)
        del cfg["arnes_repo"]
        cfg.update({k: v for k, v in nuevas.items() if k != "arnes_repo"})
        escribir_atomico(ruta, (json.dumps(cfg, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    elif nuevas and not simular:
        cfg.update({k: v for k, v in nuevas.items() if k != "arnes_repo"})
        escribir_atomico(ruta, (json.dumps(cfg, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return nuevas


def _version_tupla(v):
    try:
        return tuple(int(x) for x in str(v).strip().split("."))
    except (TypeError, ValueError):
        return None


MIGRACION_AUDITOR = (1, 60, 9)  # 1.60.9: Codex audita siempre; el valor antiguo «general-y-spec» pasa a «siempre» una sola vez


def migrar_auditor(proyecto, version_antes, version_nueva, simular=False):
    """1.60.9: pasa `auditor_externo` de «general-y-spec» (el valor de antes) a «siempre» una sola vez, al subir de una versión
    anterior a la 1.60.9. No distingue si ese valor era el de fábrica o una elección, así que avisa y se puede volver atrás con
    `/auditor externo general-y-spec` (esa vez ya no se toca, porque el proyecto ya no viene de una versión anterior).
    Devuelve {'auditor_externo': ('general-y-spec', 'siempre')} si cambia (o cambiaría); {} si no."""
    antes, nueva = _version_tupla(version_antes), _version_tupla(version_nueva)
    if not antes or not nueva or antes >= MIGRACION_AUDITOR or nueva < MIGRACION_AUDITOR:
        return {}
    ruta = os.path.join(proyecto, ".brain", "guardianes", "guardianes.json")
    try:
        with open(ruta, encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:
        return {}
    if not isinstance(cfg, dict) or str(cfg.get("auditor_externo", "")).strip().lower() != "general-y-spec":
        return {}
    if not simular:
        cfg["auditor_externo"] = "siempre"
        escribir_atomico(ruta, (json.dumps(cfg, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return {"auditor_externo": ("general-y-spec", "siempre")}


def completar_hooks(repo, proyecto, simular=False, ahora=None):
    """Punto 3.1 del informe 028: añade a `.claude/settings.json` del proyecto los hooks del arnés que le faltan (p. ej. el de un guardián
    nuevo), tomándolos de `.claude/settings.json` del repo. Nunca quita ni cambia un hook que ya exista y respeta el intérprete
    (`python`/`python3`/ruta del venv) que el proyecto ya usa. Si el archivo no existe o no se puede leer, no lo toca.
    Devuelve las rutas de guardianes cuyo hook se añadió (o se añadiría)."""
    ruta = os.path.join(proyecto, ".claude", "settings.json")
    try:
        with open(os.path.join(repo, ".claude", "settings.json"), encoding="utf-8") as f:
            del_arnes = json.load(f).get("hooks") or {}
        with open(ruta, encoding="utf-8") as f:
            ajustes = json.load(f)
        hooks = ajustes.get("hooks", {})
        if not isinstance(ajustes, dict) or not isinstance(hooks, dict) or any(not isinstance(v, list) for v in hooks.values()):
            return []
    except Exception:
        return []
    prefijo = "python"
    for entradas in hooks.values():
        for e in entradas:
            for h in (e.get("hooks") or []) if isinstance(e, dict) else []:
                m = re.match(r'^(.*?)\s*"\$CLAUDE_PROJECT_DIR/\.brain/', str(h.get("command", "")))  # el intérprete puede ir entre comillas (venv)
                if m and m.group(1).strip():
                    prefijo = m.group(1).strip()
    anadidos = []
    for evento, entradas in del_arnes.items():
        for entrada in entradas:
            comandos = [h.get("command", "") for h in entrada.get("hooks", []) if isinstance(h, dict)]
            guardian = next((m.group(1) + ".py" for m in (re.search(r"([a-z_]+)\.py", c) for c in comandos) if m), None)
            if not guardian or not os.path.exists(os.path.join(proyecto, ".brain", "guardianes", guardian)) and not os.path.exists(os.path.join(repo, ".brain", "guardianes", guardian)):
                continue
            ya = any(guardian in h.get("command", "") for e in hooks.get(evento, []) if isinstance(e, dict) for h in e.get("hooks", []) if isinstance(h, dict))
            if ya:
                continue
            nueva = json.loads(json.dumps(entrada))
            for h in nueva.get("hooks", []):
                h["command"] = re.sub(r'^.*?(\s*"\$CLAUDE_PROJECT_DIR/\.brain/)', lambda m: prefijo + m.group(1), h.get("command", ""), count=1)
            hooks.setdefault(evento, []).append(nueva)
            anadidos.append(guardian)
    if anadidos and not simular:
        sello = (ahora or datetime.datetime.now()).strftime("%Y%m%d-%H%M%S")
        copia = os.path.join(proyecto, COPIAS, sello, ".claude", "settings.json")
        os.makedirs(os.path.dirname(copia), exist_ok=True)
        shutil.copyfile(ruta, copia)
        ajustes["hooks"] = hooks
        escribir_atomico(ruta, (json.dumps(ajustes, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    return anadidos


def completar_fichas_skills(repo, proyecto, simular=False, llegan=(), salen=()):
    """Spec 019: las skills que hay en `.claude/skills/` sin fila en `.brain/experiencia/indice.md` reciben la fila del arnés
    (una prueba lo exige). Devuelve los nombres añadidos (o que se añadirían). `llegan` y `salen`: skills que la simulación
    daría por copiadas o retiradas (spec 021)."""
    indice = os.path.join(proyecto, ".brain", "experiencia", "indice.md")
    fuente = os.path.join(repo, ".brain", "experiencia", "indice.md")
    carpeta = os.path.join(proyecto, ".claude", "skills")
    if not (os.path.isfile(indice) and os.path.isfile(fuente)):
        return []
    presentes = {n for n in (os.listdir(carpeta) if os.path.isdir(carpeta) else []) if os.path.isfile(os.path.join(carpeta, n, "SKILL.md"))}
    presentes = (presentes | set(llegan)) - set(salen)
    texto = leer_bytes(indice).decode("utf-8")
    hay = set(re.findall(r"skills/([^/]+)/SKILL\.md\)", texto))
    filas_arnes = leer_bytes(fuente).decode("utf-8").splitlines()
    anadir, nombres = [], []
    for n in sorted(presentes):
        if n in hay:
            continue
        fila = next((l for l in filas_arnes if "skills/%s/SKILL.md)" % n in l), None)
        if fila:
            anadir.append(fila)
            nombres.append(n)
    if anadir and not simular:
        fin = "\r\n" if "\r\n" in texto else "\n"
        if not texto.endswith(fin):
            texto += fin
        escribir_atomico(indice, (texto + fin.join(anadir) + fin).encode("utf-8"))
    return nombres


def _skill_de(rel):
    """Nombre de la skill si `rel` es su `SKILL.md` (de Claude o de Codex); si no, None."""
    m = re.fullmatch(r"\.(?:claude|agents)/skills/([^/]+)/SKILL\.md", rel)
    return m.group(1) if m else None


def filas_de_retiradas(manifiesto, proyecto, salen):
    """Spec 021: skills retiradas que ya no estarán en `.claude/skills/` y siguen con fila en el índice. `salen`: las que se van ahora."""
    indice = os.path.join(proyecto, INDICE_SKILLS)
    if not os.path.isfile(indice):
        return []
    texto = leer_bytes(indice).decode("utf-8")
    res = []
    for rel in manifiesto.get("retirados") or []:
        n = _skill_de(rel)
        if n and n not in res and "skills/%s/SKILL.md)" % n in texto and (n in salen or not os.path.isfile(os.path.join(proyecto, ".claude", "skills", n, "SKILL.md"))):
            res.append(n)
    return sorted(res)


def quitar_filas(proyecto, nombres):
    """Quita del índice de skills las filas de `nombres`, para no dejar enlaces rotos."""
    indice = os.path.join(proyecto, INDICE_SKILLS)
    lineas = leer_bytes(indice).decode("utf-8").splitlines(True)
    escribir_atomico(indice, "".join(l for l in lineas if not any("skills/%s/SKILL.md)" % n in l for n in nombres)).encode("utf-8"))


def version_disponible(proyecto, cfg=None):
    """Spec 019: (versión instalada, versión del repo del arnés) si el repo es una carpeta local con una versión MÁS NUEVA; si no, None.
    Solo lee dos archivos pequeños: sin red."""
    try:
        if cfg is None:
            with open(os.path.join(proyecto, ".brain", "guardianes", "guardianes.json"), encoding="utf-8") as f:
                cfg = json.load(f)
        origen = arnes_repo_de(proyecto, cfg)
        if not origen or origen.startswith(("http://", "https://", "git@", "ssh://")) or origen.endswith(".git"):
            return None
        carpeta = origen if os.path.isabs(origen) else os.path.join(proyecto, origen)
        with open(os.path.join(carpeta, "VERSION"), encoding="utf-8") as f:
            nueva = f.read().strip()
        actual = (cargar_registro(proyecto).get("version") or "").strip()
        if not actual or not nueva or os.path.abspath(carpeta) == os.path.abspath(proyecto):
            return None
        clave = lambda v: tuple(int(x) for x in v.split("."))
        return (actual, nueva) if clave(nueva) > clave(actual) else None
    except Exception:
        return None


EDICION_EN = re.compile(r"^(.*)\.en(\.[^./]+)$")


def base_de_edicion(rel, archivos):
    """Spec 024 fase 3: `X.en.md` es la edición inglesa de `X.md` si las dos están en el manifiesto; devuelve `X.md`, o None."""
    m = EDICION_EN.match(rel)
    base = (m.group(1) + m.group(2)) if m else None
    return base if base and base in archivos else None


def es_edicion_del_kit(rel):
    """Las ediciones `.en` del kit de arranque se copian siempre: el kit las usa para instalar en inglés aunque el proyecto sea «es»."""
    return rel.startswith(".brain/biblioteca/kit-arranque/")


def ediciones_en_sobrantes(manifiesto, proyecto):
    """Rutas `X.en.md` que un proyecto en español ya no debe tener (se copiaban antes de la spec 024 fase 3) y su copia de Codex en `.agents/skills/`.
    Con idioma `en` no sobra ninguna; las del kit de arranque tampoco."""
    if idioma_del_proyecto(proyecto) == "en":
        return []
    archivos = manifiesto["archivos"]
    res = []
    for rel in sorted(archivos):
        if base_de_edicion(rel, archivos) and not es_edicion_del_kit(rel):
            res.append(rel)
            if rel.startswith(".claude/skills/"):
                res.append(".agents/skills/" + rel[len(".claude/skills/"):])
    return res


def idioma_del_proyecto(proyecto):
    """`idioma` de `guardianes.json` del proyecto («es» por defecto; solo «en» cambia algo)."""
    try:
        with open(os.path.join(proyecto, ".brain", "guardianes", "guardianes.json"), encoding="utf-8") as f:
            return "en" if str(json.load(f).get("idioma", "es")).lower().startswith("en") else "es"
    except Exception:
        return "es"


def destinos(manifiesto, proyecto):
    """Pares (ruta en el repo, ruta en el proyecto). Con `AGENTS.md` (Codex) las skills de `.claude/skills/` también van a `.agents/skills/`.
    Spec 024 fase 3: un proyecto con `idioma: en` recibe la edición `X.en.md` en el sitio de `X.md`; en español, las `.en` no se copian."""
    archivos = manifiesto["archivos"]
    en = idioma_del_proyecto(proyecto) == "en"
    pares = []
    for rel in sorted(archivos):
        base = base_de_edicion(rel, archivos)
        if base:
            if en:
                pares.append((rel, base))
            if es_edicion_del_kit(rel):
                pares.append((rel, rel))  # el kit de arranque instala en inglés con sus plantillas `.en`, sea cual sea el idioma del proyecto
        elif not (en and any(base_de_edicion(o, archivos) == rel for o in archivos)):
            pares.append((rel, rel))
    if os.path.isfile(os.path.join(proyecto, "AGENTS.md")):
        pares += [(f, ".agents/skills/" + d[len(".claude/skills/"):]) for f, d in list(pares) if d.startswith(".claude/skills/")]
    return pares


def destinos_retirados(manifiesto):
    """Rutas retiradas del arnés que pueden seguir en el proyecto, con su copia de Codex en `.agents/skills/` (spec 021)."""
    res = []
    for rel in sorted(set(manifiesto.get("retirados") or []) - set(manifiesto["archivos"])):
        res.append(rel)
        if rel.startswith(".claude/skills/"):
            res.append(".agents/skills/" + rel[len(".claude/skills/"):])
    return res


def quitar_carpetas_vacias(proyecto, ruta):
    """Sube desde el archivo retirado borrando las carpetas que quedan vacías, sin salir del proyecto."""
    carpeta = os.path.dirname(ruta)
    while os.path.abspath(carpeta) != os.path.abspath(proyecto):
        try:
            os.rmdir(carpeta)
        except OSError:
            return
        carpeta = os.path.dirname(carpeta)


TEXTOS_REL = ".brain/guardianes/textos.py"
_MARCADORES = re.compile(r"%(?:\([^)]*\))?[-#0 +]*\d*(?:\.\d+)?[a-zA-Z%]")


def _leer_textos(fuente):
    """Spec 107: lee por estructura el dict `TEXTOS` de un `textos.py` (texto con saltos `\\n`).
    Devuelve (lineas, {idioma: (entradas, linea_de_cierre)}, (primera, ultima línea de TEXTOS)); `entradas` = {clave: (ini, fin, valor)}.
    ValueError si no compila, no hay `TEXTOS` con `es` y `en`, o el cierre de un idioma no está en su propia línea."""
    try:
        arbol = ast.parse(fuente)
    except (SyntaxError, ValueError) as e:
        raise ValueError(tp("actualizar_arnes_textos_no_compila")) from e
    lineas = fuente.split("\n")
    for nodo in arbol.body:
        if isinstance(nodo, ast.Assign) and isinstance(nodo.value, ast.Dict) and any(isinstance(t, ast.Name) and t.id == "TEXTOS" for t in nodo.targets):
            break
    else:
        raise ValueError(tp("actualizar_arnes_textos_no_compila"))
    idiomas = {}
    for k, v in zip(nodo.value.keys, nodo.value.values):
        if isinstance(k, ast.Constant) and k.value in ("es", "en") and isinstance(v, ast.Dict):
            entradas = {}
            for kk, vv in zip(v.keys, v.values):
                if not (isinstance(kk, ast.Constant) and isinstance(kk.value, str) and isinstance(vv, ast.Constant)):
                    raise ValueError(tp("actualizar_arnes_textos_no_compila"))
                entradas[kk.value] = (kk.lineno, vv.end_lineno, vv.value)
            idiomas[k.value] = (entradas, v.end_lineno)
    if set(idiomas) != {"es", "en"}:
        raise ValueError(tp("actualizar_arnes_textos_no_compila"))
    return lineas, idiomas, (nodo.lineno, nodo.end_lineno)


def _claves_por_texto(texto):
    """Plan B cuando `textos.py` no compila: claves `"nombre": ` encontradas a ojo, sin distinguir idioma."""
    return set(re.findall(r'^\s*"([^"\n]+)"\s*:', texto, re.M))


def faltan_en_textos(nuevo, actual):
    """Claves del `textos.py` del arnés (bytes normalizados) que el del proyecto no tiene: lista de claves únicas, ordenada.
    Con un archivo que no compila usa la lectura a ojo."""
    nuevo, actual = nuevo.decode("utf-8"), actual.decode("utf-8", errors="replace").replace("\r\n", "\n")
    _, ide_nuevo, _ = _leer_textos(nuevo)
    try:
        _, ide_act, _ = _leer_textos(actual)
        propias = {i: set(ide_act[i][0]) for i in ide_act}
    except ValueError:
        propias = {i: _claves_por_texto(actual) for i in ide_nuevo}
    return sorted({c for i in ide_nuevo for c in ide_nuevo[i][0] if c not in propias[i]})


def fusionar_textos(nuevo, actual):
    """Spec 107: añade al final de `es` y de `en` del `textos.py` del proyecto (`actual`, bytes) las claves que solo trae el del arnés (`nuevo`).
    No toca claves existentes ni propias ni el resto del archivo. Devuelve {'datos', 'añadidas': {'es': [...], 'en': [...]},
    'formato': [claves con distintos %], 'resto_distinto': bool}; `datos` ya viene comprobado (compila, no pierde ni cambia claves,
    trae todas las del arnés). ValueError si no se puede con seguridad."""
    crlf = b"\r\n" in actual
    texto_nuevo, texto_act = nuevo.decode("utf-8"), actual.decode("utf-8").replace("\r\n", "\n")
    lin_nuevo, ide_nuevo, bloque_nuevo = _leer_textos(texto_nuevo)
    lin_act, ide_act, bloque_act = _leer_textos(texto_act)
    anadidas, formato = {}, set()
    for idioma in ("en", "es"):  # de abajo arriba, para que los números de línea de arriba sigan valiendo
        entradas_n, entradas_a = ide_nuevo[idioma][0], ide_act[idioma][0]
        faltan = [c for c in sorted(entradas_n, key=lambda c: entradas_n[c][0]) if c not in entradas_a]
        anadidas[idioma] = faltan
        for c in entradas_a:
            if c in entradas_n and isinstance(entradas_n[c][2], str) and isinstance(entradas_a[c][2], str) \
                    and sorted(_MARCADORES.findall(entradas_n[c][2])) != sorted(_MARCADORES.findall(entradas_a[c][2])):
                formato.add(c)
        if not faltan:
            continue
        cierre = ide_act[idioma][1]
        if lin_act[cierre - 1].strip() not in ("}", "},"):
            raise ValueError(tp("actualizar_arnes_textos_no_fusionable"))
        if entradas_a:
            ultima = max(e[1] for e in entradas_a.values())
            if not lin_act[ultima - 1].rstrip().endswith(","):
                raise ValueError(tp("actualizar_arnes_textos_no_fusionable"))
        bloque = ["        # añadidas por el actualizador del arnés (spec 107)"]
        for c in faltan:
            ini, fin, _ = entradas_n[c]
            bloque += lin_nuevo[ini - 1:fin]
        lin_act[cierre - 1:cierre - 1] = bloque
    fusionado = "\n".join(lin_act)
    # Comprobación antes de escribir: compila, no pierde ni cambia nada de lo que había y trae todo lo del arnés.
    _, ide_fus, _ = _leer_textos(fusionado)
    for idioma in ("es", "en"):
        ef = ide_fus[idioma][0]
        if any(c not in ef or ef[c][2] != e[2] for c, e in ide_act[idioma][0].items()) or any(c not in ef for c in ide_nuevo[idioma][0]):
            raise ValueError(tp("actualizar_arnes_textos_no_fusionable"))
    def resto(lineas, bloque):
        return [l.rstrip() for n, l in enumerate(lineas, 1) if not bloque[0] <= n <= bloque[1]]
    resto_distinto = resto(lin_nuevo, bloque_nuevo) != resto(texto_act.split("\n"), bloque_act)
    datos = fusionado.replace("\n", "\r\n") if crlf else fusionado
    return {"datos": datos.encode("utf-8"), "añadidas": anadidas, "formato": sorted(formato), "resto_distinto": resto_distinto}


def sincronizar(repo, proyecto, dueno=None, simular=False, forzar=(), adoptar=(), ahora=None, forzar_todo=False):
    """Compara el proyecto con el repo y (si no es simulación) copia lo que toca.
    Devuelve {'version_antes', 'version', 'nuevos', 'actualizados', 'sin_cambios', 'a_mano', 'forzados', 'retirados', 'retirados_a_mano',
    'filas_quitadas', 'sin_aplicar', 'fichas', 'copia', 'claves_nuevas', 'claves_escritas'}. La simulación anuncia lo mismo que hace la ejecución real.
    `adoptar`: rutas absolutas que el kit de arranque acaba de crear (se tratan como no modificadas a mano).
    `forzar_todo`: pisa (con copia de seguridad) también todo lo modificado a mano; para la primera adopción de un proyecto antiguo."""
    repo, proyecto = os.path.abspath(repo), os.path.abspath(proyecto)
    if repo == proyecto:
        raise ValueError(tp("actualizar_arnes_proyecto_repo_arnes"))
    manifiesto = cargar_manifiesto(repo)
    comprobar_manifiesto(repo, manifiesto)
    registro = cargar_registro(proyecto)
    dueno = dueno or registro.get("dueno")
    archivos_reg = dict(registro.get("archivos") or {})
    adoptar = {os.path.normcase(os.path.abspath(a)) for a in adoptar}
    forzar = {f.replace("\\", "/") for f in forzar}
    res = {"version_antes": registro.get("version"), "version": manifiesto.get("version"), "nuevos": [], "actualizados": [],
           "sin_cambios": [], "a_mano": [], "forzados": [], "copia": None, "claves_nuevas": claves_nuevas(repo, proyecto),
           "claves_escritas": {}, "valores_migrados": {}, "hooks_nuevos": [], "fichas": [], "retirados": [], "retirados_a_mano": [], "filas_quitadas": [], "sin_aplicar": [],
           "fusionados": {}, "codigo_a_mano": [], "bloqueo": None}
    por_escribir = []  # (rel, destino, contenido, existia)
    for fuente, rel in destinos(manifiesto, proyecto):
        destino = ruta_segura(proyecto, rel)
        if destino is None or ruta_segura(repo, fuente) is None:
            raise ValueError(tp("actualizar_arnes_ruta_permitida_manifiesto2") % rel)
        nuevo = esperado(repo, fuente, dueno)
        h_nuevo = huella(nuevo)
        if not os.path.exists(destino):
            res["nuevos"].append(rel)
            por_escribir.append((rel, destino, nuevo, False))
            archivos_reg[rel] = h_nuevo
            continue
        h_actual = huella(_normalizar(leer_bytes(destino), rel))
        if h_actual == h_nuevo:
            res["sin_cambios"].append(rel)
            archivos_reg[rel] = h_nuevo
        elif archivos_reg.get(rel) == h_actual or os.path.normcase(destino) in adoptar:
            res["actualizados"].append(rel)
            por_escribir.append((rel, destino, nuevo, True))
            archivos_reg[rel] = h_nuevo
        elif rel in forzar or forzar_todo:
            res["forzados"].append(rel)
            por_escribir.append((rel, destino, nuevo, True))
            archivos_reg[rel] = h_nuevo
        elif rel == TEXTOS_REL:
            # Spec 107: el diccionario de textos se fusiona (claves nuevas del arnés) en vez de dejarlo viejo; el registro no cambia
            # (sigue «modificado a mano»), así la próxima vez vuelve a fusionar y no pisa lo propio.
            try:
                fus = fusionar_textos(nuevo, leer_bytes(destino))
            except ValueError as e:
                try:
                    faltan = faltan_en_textos(nuevo, leer_bytes(destino))
                except ValueError:
                    faltan = []
                res["a_mano"].append(rel)
                if faltan or str(e) == tp("actualizar_arnes_textos_no_compila"):
                    res["bloqueo"] = {"archivo": rel, "motivo": str(e), "faltan": faltan}
                continue
            nuevas = fus["añadidas"]
            if nuevas["es"] or nuevas["en"]:
                res["fusionados"] = {"es": nuevas["es"], "en": nuevas["en"], "formato": fus["formato"], "resto_distinto": fus["resto_distinto"]}
                por_escribir.append((rel, destino, fus["datos"], True))
            else:
                res["a_mano"].append(rel)  # ya trae todas las claves: nada que fusionar
        else:
            res["a_mano"].append(rel)  # modificado a mano (o sin registro previo): no se pisa
    if res["bloqueo"]:
        # Spec 107: sin las claves que trae el textos.py nuevo, el código nuevo fallaría; no se aplica nada y el proyecto queda como estaba.
        res.update({"nuevos": [], "actualizados": [], "forzados": [], "sin_cambios": [], "claves_nuevas": []})
        res["sin_aplicar"] = sorted(res["a_mano"])
        return res
    por_retirar = []  # (rel, destino)
    for rel in destinos_retirados(manifiesto) + ediciones_en_sobrantes(manifiesto, proyecto):
        destino = ruta_segura(proyecto, rel)
        if destino is None:
            raise ValueError(tp("actualizar_arnes_ruta_permitida_manifiesto3") % rel)
        if not os.path.exists(destino):
            archivos_reg.pop(rel, None)
        elif archivos_reg.get(rel) == huella(_normalizar(leer_bytes(destino), rel)) or rel in forzar or forzar_todo:
            res["retirados"].append(rel)
            por_retirar.append((rel, destino))
            archivos_reg.pop(rel, None)
        else:
            res["retirados_a_mano"].append(rel)  # modificado a mano o sin registro: no se toca
    res["sin_aplicar"] = sorted(res["a_mano"] + res["retirados_a_mano"])
    res["codigo_a_mano"] = [r for r in res["a_mano"] if r.endswith(".py") and (r.startswith(".brain/guardianes/") or r.startswith("tests/"))]
    salen = {_skill_de(rel) for rel in res["retirados"] if rel.startswith(".claude/")} - {None}
    res["filas_quitadas"] = filas_de_retiradas(manifiesto, proyecto, salen)
    if simular:
        res["claves_escritas"] = completar_configuracion(repo, proyecto, simular=True)
        res["estado_local"] = asegurar_estado_local(proyecto, simular=True)
        res["valores_migrados"] = migrar_auditor(proyecto, res["version_antes"], res["version"], simular=True)
        res["hooks_nuevos"] = completar_hooks(repo, proyecto, simular=True)
        llegan = [_skill_de(rel) for rel in res["nuevos"] if rel.startswith(".claude/") and _skill_de(rel)]
        res["fichas"] = completar_fichas_skills(repo, proyecto, simular=True, llegan=llegan, salen=salen)
        return res
    respaldos = [(p[0], p[1]) for p in por_escribir if p[3] and os.path.normcase(p[1]) not in adoptar] + por_retirar  # lo que acaba de crear el kit no necesita copia
    if res["filas_quitadas"]:
        respaldos.append((INDICE_SKILLS, os.path.join(proyecto, INDICE_SKILLS)))
    if respaldos:
        sello = (ahora or datetime.datetime.now()).strftime("%Y%m%d-%H%M%S")
        res["copia"] = os.path.join(COPIAS, sello)
        for rel, destino in respaldos:
            copia = os.path.join(proyecto, res["copia"], rel)
            os.makedirs(os.path.dirname(copia), exist_ok=True)
            shutil.copyfile(destino, copia)
    for rel, destino, contenido, _ in por_escribir:
        escribir_atomico(destino, contenido)
    for rel, destino in por_retirar:
        os.remove(destino)  # ya está en la copia de seguridad
        quitar_carpetas_vacias(proyecto, destino)
    if res["filas_quitadas"]:
        quitar_filas(proyecto, res["filas_quitadas"])
    guardar_registro(proyecto, {"version": manifiesto.get("version"), "dueno": dueno, "archivos": archivos_reg,
                                "nivel": "completo", "sin_aplicar": res["sin_aplicar"]})
    res["claves_escritas"] = completar_configuracion(repo, proyecto)
    res["estado_local"] = asegurar_estado_local(proyecto)
    res["estado_local"] = asegurar_estado_local(proyecto)
    res["valores_migrados"] = migrar_auditor(proyecto, res["version_antes"], res["version"])
    res["hooks_nuevos"] = completar_hooks(repo, proyecto, ahora=ahora)
    res["fichas"] = completar_fichas_skills(repo, proyecto)
    return res


def correr_pruebas(repo, proyecto):
    """Pasa las pruebas del método que el proyecto tiene. Devuelve (ok, texto) o (None, aviso) si no hay ninguna."""
    modulos = [m for m in cargar_manifiesto(repo).get("pruebas", []) if os.path.exists(os.path.join(proyecto, *m.split(".")) + ".py")]
    if not modulos:
        return None, tp("actualizar_arnes_proyecto_tiene_pruebas")
    env = dict(os.environ, CEREBRO_SIN_PODA="1", PYTHONIOENCODING="utf-8")
    r = subprocess.run([sys.executable, "-m", "unittest"] + modulos, cwd=proyecto, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env, stdin=subprocess.DEVNULL, timeout=900)
    return r.returncode == 0, (r.stderr or r.stdout).strip()[-600:]


def localizar_repo(proyecto, indicado):
    """(carpeta del repo, carpeta temporal a borrar o None). Acepta carpeta local o dirección git."""
    origen = indicado or os.environ.get("CEREBRO_ARNES_REPO")
    if not origen:
        try:
            with open(os.path.join(proyecto, ".brain", "guardianes", "guardianes.json"), encoding="utf-8") as f:
                origen = arnes_repo_de(proyecto, json.load(f))
        except Exception:
            origen = leer_local(proyecto).get("arnes_repo")
    if not origen:
        raise ValueError(tp("actualizar_arnes_donde_esta_repo"))
    if origen.startswith(("http://", "https://", "git@", "ssh://")) or origen.endswith(".git"):
        tmp = tempfile.mkdtemp(prefix="cerebro-vivo-")
        r = subprocess.run(["git", "clone", "--depth", "1", "-q", origen, tmp], capture_output=True, text=True, timeout=180)
        if r.returncode != 0:
            shutil.rmtree(tmp, ignore_errors=True)
            raise ValueError(tp("actualizar_arnes_pude_bajar_repo") % r.stderr.strip()[-200:])
        return tmp, tmp
    carpeta = origen if os.path.isabs(origen) else os.path.join(proyecto, origen)
    return os.path.abspath(carpeta), None


OBJETIVO = os.path.join(".brain", "architecture", "objetivo.md")
PLANTILLA_OBJETIVO = os.path.join(".brain", "biblioteca", "kit-arranque", "plantillas", "objetivo.md")
MAPA_MODULOS = os.path.join(".brain", "architecture", "modulos.md")
INDICES_ENTRADA = ("CLAUDE.md", "GEMINI.md", "AGENTS.md")
LINEA_OBJETIVO = "* **Objetivo del proyecto (leer primero):** [`.brain/architecture/objetivo.md`](.brain/architecture/objetivo.md)."


def indices_ajenos(proyecto):
    """Spec 042 (R12): nombres de índices que `guardianes.json` del proyecto marca como ajenos (no se tocan)."""
    try:
        datos = json.loads(leer_bytes(os.path.join(proyecto, ".brain", "guardianes", "guardianes.json")).decode("utf-8")).get("indices_ajenos", [])
    except (OSError, ValueError, AttributeError):
        return set()
    return {str(x) for x in datos} if isinstance(datos, list) else set()


def migrar_objetivo(proyecto, simular=False, ahora=None):
    """Spec 008: en un proyecto ya instalado crea `objetivo.md`, lo enlaza en los índices de entrada y añade la regla a la constitución.
    Idempotente; no pisa nada (solo añade) y guarda copia de lo que modifica. Devuelve {'creados', 'modificados', 'avisos'}."""
    proyecto = os.path.abspath(proyecto)
    res = {"creados": [], "modificados": [], "avisos": []}
    dueno = cargar_registro(proyecto).get("dueno") or DUENO_ORIGINAL
    cambios = []  # (ruta relativa, texto nuevo)
    ruta_obj = os.path.join(proyecto, OBJETIVO)
    if not os.path.exists(ruta_obj):
        plantilla = os.path.join(proyecto, PLANTILLA_OBJETIVO)
        if os.path.isfile(plantilla):
            texto = leer_bytes(plantilla).decode("utf-8").replace("{{NOMBRE}}", os.path.basename(proyecto)).replace("{{DUENO}}", dueno)
            res["creados"].append(OBJETIVO)
            cambios.append((OBJETIVO, texto))
        else:
            res["avisos"].append(tp("actualizar_arnes_falta_plantilla_objetivo"))
    ajenos = indices_ajenos(proyecto)  # spec 042 (R12): índices que su dueño no quiere tocados
    for nombre in INDICES_ENTRADA:
        ruta = os.path.join(proyecto, nombre)
        if not os.path.isfile(ruta) or nombre in ajenos:
            continue
        texto = leer_bytes(ruta).decode("utf-8")
        if "architecture/objetivo.md" in texto:
            continue
        salto = "\r\n" if "\r\n" in texto else "\n"
        lineas = texto.split(salto)
        donde = next((i for i, l in enumerate(lineas) if l.lstrip().startswith("* **Pendientes:**")), None)
        if donde is None:
            res["avisos"].append(tp("actualizar_arnes_encuentro_donde_insertarlo") % (nombre, LINEA_OBJETIVO))
            continue
        lineas.insert(donde, LINEA_OBJETIVO)
        res["modificados"].append(nombre)
        cambios.append((nombre, salto.join(lineas)))
    ruta = os.path.join(proyecto, ".brain", "constitution.md")
    if os.path.isfile(ruta):
        texto = leer_bytes(ruta).decode("utf-8")
        if "objetivo.md" not in texto:
            salto = "\r\n" if "\r\n" in texto else "\n"
            numeros = [int(m) for m in re.findall(r"^(\d+)\.", texto, re.M)]
            regla = ("%d. **El objetivo se escribe:** todo objetivo o cambio de objetivo que %s dé en un chat se anota en "
                     "`.brain/architecture/objetivo.md` en esa misma respuesta; lo que solo está en el chat se pierde.") % (max(numeros, default=0) + 1, dueno)
            res["modificados"].append(os.path.join(".brain", "constitution.md"))
            cambios.append((os.path.join(".brain", "constitution.md"), texto.rstrip("\r\n") + salto + regla + salto))
    else:
        res["avisos"].append(tp("actualizar_arnes_brain_constitution_anadio"))
    if not simular:
        aplicar_cambios(proyecto, cambios, ahora)
    return res


def aplicar_cambios(proyecto, cambios, ahora=None):
    """Escribe cada (ruta relativa, texto) de una migración, con copia previa de lo que ya existía."""
    sello = (ahora or datetime.datetime.now()).strftime("%Y%m%d-%H%M%S")
    for rel, texto in cambios:
        destino = os.path.join(proyecto, rel)
        if os.path.exists(destino):
            copia = os.path.join(proyecto, COPIAS, sello, rel)
            os.makedirs(os.path.dirname(copia), exist_ok=True)
            shutil.copyfile(destino, copia)
        escribir_atomico(destino, texto.encode("utf-8"))


def migrar_modulos(proyecto, simular=False, ahora=None):
    """Spec 109: en un proyecto ya instalado añade la regla de módulos a la constitución y crea el mapa vacío.
    La regla sale de la plantilla de constitución del propio proyecto (así va en su idioma). No mueve código.
    Idempotente; solo añade y guarda copia. Devuelve {'creados', 'modificados', 'avisos'}."""
    proyecto = os.path.abspath(proyecto)
    res = {"creados": [], "modificados": [], "avisos": []}
    dueno = cargar_registro(proyecto).get("dueno") or DUENO_ORIGINAL
    ruta = os.path.join(proyecto, ".brain", "constitution.md")
    plantillas = os.path.join(proyecto, os.path.dirname(PLANTILLA_OBJETIVO))

    def plantilla(nombre):
        try:
            texto = leer_bytes(os.path.join(plantillas, nombre)).decode("utf-8")
        except OSError:
            return ""
        return texto.replace("{{NOMBRE}}", os.path.basename(proyecto)).replace("{{DUENO}}", dueno)

    regla = next((l for l in plantilla("constitution.md").splitlines() if "architecture/modulos.md" in l), "")
    mapa = plantilla("modulos.md")
    if not os.path.isfile(ruta) or not regla or not mapa:  # sin las tres cosas no se deja el proyecto a medias
        res["avisos"].append(tp("actualizar_arnes_falta_para_modulos"))
        return res
    cambios = []
    if not os.path.exists(os.path.join(proyecto, MAPA_MODULOS)):
        res["creados"].append(MAPA_MODULOS)
        cambios.append((MAPA_MODULOS, mapa))
    texto = leer_bytes(ruta).decode("utf-8")
    if "architecture/modulos.md" not in texto:
        salto = "\r\n" if "\r\n" in texto else "\n"
        numeros = [int(m) for m in re.findall(r"^(\d+)\.", texto, re.M)]
        regla = re.sub(r"^\d+\.", "%d." % (max(numeros, default=0) + 1), regla)
        res["modificados"].append(os.path.join(".brain", "constitution.md"))
        cambios.append((os.path.join(".brain", "constitution.md"), texto.rstrip("\r\n") + salto + regla + salto))
    if not simular:
        aplicar_cambios(proyecto, cambios, ahora)
    return res


def informe_migracion(res, simular, titulo="actualizar_arnes_migracion_objetivo"):
    L = [tp(titulo) % (tp("actualizar_arnes_simulacion_escribio_nada") if simular else tp("actualizar_arnes_aplicada"))]
    L += ["  + creado %s" % r for r in res["creados"]] + ["  ~ modificado %s" % r for r in res["modificados"]]
    if not res["creados"] and not res["modificados"]:
        modulos = titulo == "actualizar_arnes_migracion_modulos"
        L.append(tp("actualizar_arnes_nada_cambiar_modulos") if modulos else tp("actualizar_arnes_nada_cambiar_proyecto"))
    L += ["  ⚠ " + a for a in res["avisos"]]
    return "\n".join(L)


def informe(res, simular):
    if res.get("bloqueo"):
        b = res["bloqueo"]
        return tp("actualizar_arnes_textos_bloqueo") % (b["motivo"], len(b["faltan"]), ", ".join(b["faltan"]) or "?")
    L = [tp("actualizar_arnes_arnes") % (res["version_antes"] or tp("actualizar_arnes_sin_registrar"), res["version"], tp("actualizar_arnes_simulacion_escribio_nada2") if simular else "")]
    for clave, titulo in (("nuevos", tp("actualizar_arnes_archivos_nuevos")), ("actualizados", tp("actualizar_arnes_archivos_actualizan")), ("forzados", tp("actualizar_arnes_archivos_pisados_forzar"))):
        if res[clave]:
            L.append("%s (%d):" % (titulo, len(res[clave])))
            L += ["  + " + r for r in res[clave]]
    if res.get("retirados"):
        L.append(tp("actualizar_arnes_retirados_arnes_copia") % (tp("actualizar_arnes_irian") if simular else tp("actualizar_arnes_movidos"), len(res["retirados"])))
        L += ["  - " + r for r in res["retirados"]]
    L.append(tp("actualizar_arnes_sin_cambios_archivo") % len(res["sin_cambios"]))
    if res["a_mano"]:
        L.append(tp("actualizar_arnes_modificados_mano_sin") % len(res["a_mano"]))
        L += ["  ! " + r for r in res["a_mano"]]
    if res.get("codigo_a_mano"):
        L.append(tp("actualizar_arnes_codigo_a_mano") % (len(res["codigo_a_mano"]), ", ".join(res["codigo_a_mano"])))
    if res.get("fusionados"):
        f = res["fusionados"]
        todas = sorted(set(f["es"]) | set(f["en"]))
        L.append(tp("actualizar_arnes_textos_fusionados") % (tp("actualizar_arnes_textos_irian") if simular else tp("actualizar_arnes_textos_hechas"),
                                                              len(todas), len(f["es"]), len(f["en"]), ", ".join(todas)))
        if f["formato"]:
            L.append(tp("actualizar_arnes_textos_aviso_formato") % (len(f["formato"]), ", ".join(f["formato"])))
        if f["resto_distinto"]:
            L.append(tp("actualizar_arnes_textos_aviso_resto"))
    if res.get("retirados_a_mano"):
        L.append(tp("actualizar_arnes_retirados_arnes_pero") % len(res["retirados_a_mano"]))
        L += ["  ! " + r for r in res["retirados_a_mano"]]
    if res.get("sin_aplicar"):
        L.append(tp("actualizar_arnes_version_aplicada_salvo") % (res["version"], len(res["sin_aplicar"])))
    if res.get("claves_escritas"):
        L.append(tp("actualizar_arnes_configuracion_clave_nueva") % (
            tp("actualizar_arnes_anadirian2") if simular else tp("actualizar_arnes_anadieron"), len(res["claves_escritas"]), ", ".join(sorted(res["claves_escritas"]))))
    for clave, (viejo, nuevo) in sorted((res.get("valores_migrados") or {}).items()):
        L.append(tp("actualizar_arnes_valor_migrado") % (tp("actualizar_arnes_cambiaria") if simular else tp("actualizar_arnes_cambio"), clave, viejo, nuevo))
    if res.get("hooks_nuevos"):
        L.append(tp("actualizar_arnes_hooks_nuevos") % (tp("actualizar_arnes_anadirian") if simular else tp("actualizar_arnes_anadidas"), ", ".join(res["hooks_nuevos"])))
    if res.get("fichas"):
        L.append(tp("actualizar_arnes_fichas_skills_brain") % (tp("actualizar_arnes_anadirian") if simular else tp("actualizar_arnes_anadidas"), ", ".join(res["fichas"])))
    if res.get("filas_quitadas"):
        L.append(tp("actualizar_arnes_filas_skills_retiradas") % (tp("actualizar_arnes_quitarian") if simular else tp("actualizar_arnes_quitadas"), ", ".join(res["filas_quitadas"])))
    if res["copia"]:
        L.append(tp("actualizar_arnes_copia_seguridad_sustituido") % res["copia"])
    return "\n".join(L)


def nivel_sin_arnes(proyecto, forzar_todo=False):
    """Spec 021 (punto 14): el motivo para no actualizar un proyecto sin guardianes, o None si se puede. Un proyecto antiguo sin
    nivel anotado se adopta a propósito con `--forzar-todo`; uno de nivel ligero o medio sube con el kit."""
    nivel = cargar_registro(proyecto).get("nivel")
    if nivel:
        return None if nivel == "completo" else tp("actualizar_arnes_esta_nivel") % nivel
    if forzar_todo or os.path.isfile(os.path.join(proyecto, ".brain", "guardianes", "guardianes.json")):
        return None
    return tp("actualizar_arnes_tiene_guardianes_brain")


def main(argv=None, repo=None):
    """`repo` indica que se lanza desde el repo del arnés (entonces el proyecto es un argumento)."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=tp("ayuda_actualizar_descripcion"))
    if repo:
        ap.add_argument("proyecto", help=tp("ayuda_actualizar_proyecto"))
    else:
        ap.add_argument("--repo", help=tp("ayuda_actualizar_repo"))
    ap.add_argument("--simular", action="store_true", help=tp("ayuda_actualizar_simular"))
    ap.add_argument("--forzar", action="append", default=[], metavar="RUTA", help=tp("ayuda_actualizar_forzar"))
    ap.add_argument("--forzar-todo", action="store_true", help=tp("ayuda_actualizar_forzar_todo"))
    ap.add_argument("--dueno", help=tp("ayuda_actualizar_dueno"))
    ap.add_argument("--migrar-objetivo", action="store_true", help=tp("ayuda_actualizar_migrar_objetivo"))
    ap.add_argument("--migrar-modulos", action="store_true", help=tp("ayuda_actualizar_migrar_modulos"))
    ap.add_argument("--sin-pruebas", action="store_true", help=tp("ayuda_actualizar_sin_pruebas"))
    a = ap.parse_args(argv)
    proyecto = os.path.abspath(a.proyecto if repo else RAIZ_PROPIA)
    temporal = None
    if a.migrar_objetivo:
        if not os.path.isdir(proyecto):
            print(tp("actualizar_arnes_existe_carpeta_proyecto") % proyecto)
            return 2
        print(informe_migracion(migrar_objetivo(proyecto, simular=a.simular), a.simular))
        return 0
    if a.migrar_modulos:
        if not os.path.isdir(proyecto):
            print(tp("actualizar_arnes_existe_carpeta_proyecto") % proyecto)
            return 2
        print(informe_migracion(migrar_modulos(proyecto, simular=a.simular), a.simular, "actualizar_arnes_migracion_modulos"))
        return 0
    try:
        if not repo:
            repo, temporal = localizar_repo(proyecto, a.repo)
        if not os.path.isfile(os.path.join(repo, MANIFIESTO)):
            print(tp("actualizar_arnes_repo_arnes_falta") % (repo, MANIFIESTO))
            return 2
        if not os.path.isdir(proyecto):
            print(tp("actualizar_arnes_existe_carpeta_proyecto2") % proyecto)
            return 2
        motivo = nivel_sin_arnes(proyecto, a.forzar_todo)
        if motivo:
            print(tp("actualizar_arnes_copia_nada_este") % (motivo, proyecto))
            return 0
        res = sincronizar(repo, proyecto, dueno=a.dueno, simular=a.simular, forzar=a.forzar, forzar_todo=a.forzar_todo)
        print(informe(res, a.simular))
        if res.get("bloqueo"):
            return 1
        if a.simular or a.sin_pruebas:
            return 0
        ok, texto = correr_pruebas(repo, proyecto)
        if ok is None:
            print("ℹ️ " + texto)
        elif ok:
            print(tp("actualizar_arnes_pruebas_metodo_proyecto"))
        else:
            print(tp("actualizar_arnes_pruebas_metodo_fallan") + texto)
            return 1
        return 0
    except (ValueError, OSError, subprocess.SubprocessError) as e:
        print("❌ %s" % e)
        return 2
    finally:
        if temporal:
            shutil.rmtree(temporal, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
