#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Spec 103, fase 1: descubrir procesos de negocio (entrevistas → hallazgos → BPMN e informe).

Núcleo sin red ni servidor: datos de cada proyecto de descubrimiento, guía de preguntas, esquema de hallazgos, versiones,
enlaces del cliente, token del PC de casa, BPMN 2.0 y el informe. La web (`web_descubrir.py`) y el programa de casa
(`descubrir_casa.py`) usan estas funciones; la IA va aparte (`descubrir_ia.py`).

Los datos de clientes viven FUERA del repositorio: en el servidor, en `CEREBRO_DATOS/descubrir`; en local, en la carpeta de
`CEREBRO_DESCUBRIR` o, si no está, en `~/.cerebro-vivo/descubrir`. Nunca en `.brain/`.
Solo librería estándar."""

import contextlib
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import shutil
import threading
import time

from textos import TEXTOS, idioma

TIPOS = ("participante", "paso", "regla", "dato", "sistema", "excepcion", "duda")
ESTADOS = ("confirmado", "inferido", "pendiente")
FASES = ("", "hoy", "propuesto")
FUENTES = ("respuesta", "nota", "audio", "transcripcion", "archivo")
RE_ID = re.compile(r"^[0-9a-f]{12}$")
TOPE_TEXTO = 200_000         # caracteres de una nota, transcripción o archivo de texto
TOPE_CAMPO = 4000            # caracteres de un campo de un hallazgo
TOPE_HALLAZGOS = 2000
TOPE_VERSIONES = 50          # copias de los hallazgos que se guardan por proyecto
TOPE_AUDIO = 200 * 1024 * 1024   # bytes de una grabación (unas 3 h en webm/opus)
EXT_AUDIO = {"audio/webm": ".webm", "audio/ogg": ".ogg", "audio/mp4": ".m4a", "audio/mpeg": ".mp3", "audio/wav": ".wav",
             "audio/x-wav": ".wav", "audio/aac": ".aac"}
VIDA_ENLACE_DIAS = 30        # el enlace del cliente caduca a los 30 días (se puede revocar antes)
_CERROJO = threading.RLock()

# Guía de preguntas base (spec 103 §4). Cada proyecto toma una copia y la puede cambiar.
GUIA = {
    "es": [
        ("contexto", "Contexto del negocio", ["¿A qué se dedica la empresa y cuántas personas trabajan?",
                                              "¿Qué proceso duele más y por qué?",
                                              "¿Qué se espera ganar: tiempo, menos errores, menos coste?"]),
        ("participantes", "Participantes", ["¿Quién interviene en el proceso y qué papel tiene?",
                                            "¿Quién decide y quién aprueba?"]),
        ("pasos", "Pasos de hoy", ["¿Cómo empieza el proceso?", "¿Qué pasa después, paso a paso?",
                                   "¿Cómo termina?", "¿Cuánto tarda y cuántas veces se repite (al día, a la semana)?"]),
        ("reglas", "Reglas y decisiones", ["¿Cuándo se hace una cosa u otra?",
                                           "¿Qué límites, importes o plazos hay?"]),
        ("datos", "Datos y documentos", ["¿Qué información entra y sale?", "¿En qué formato y dónde se guarda?"]),
        ("sistemas", "Sistemas", ["¿Qué programas, hojas de cálculo o correos se usan?",
                                  "¿Qué se copia a mano de un sitio a otro?"]),
        ("excepciones", "Excepciones y problemas", ["¿Qué sale mal y qué se hace entonces?", "¿Qué errores son frecuentes?"]),
        ("deseado", "Proceso deseado", ["¿Qué automatizaría?", "¿Qué no debe cambiar?", "¿Quién lo usaría?"]),
        ("dudas", "Dudas pendientes", ["¿Qué queda por aclarar en la siguiente visita?"]),
    ],
    "en": [
        ("contexto", "Business context", ["What does the company do and how many people work there?",
                                          "Which process hurts most and why?",
                                          "What should be gained: time, fewer errors, lower cost?"]),
        ("participantes", "Participants", ["Who takes part in the process and what is their role?",
                                           "Who decides and who approves?"]),
        ("pasos", "Steps today", ["How does the process start?", "What happens next, step by step?",
                                  "How does it end?", "How long does it take and how often is it repeated (per day, per week)?"]),
        ("reglas", "Rules and decisions", ["When is one thing done or another?",
                                           "What limits, amounts or deadlines apply?"]),
        ("datos", "Data and documents", ["What information comes in and goes out?", "In what format and where is it stored?"]),
        ("sistemas", "Systems", ["Which programs, spreadsheets or e-mails are used?",
                                 "What is copied by hand from one place to another?"]),
        ("excepciones", "Exceptions and problems", ["What goes wrong and what is done then?", "Which errors are frequent?"]),
        ("deseado", "Desired process", ["What would you automate?", "What must not change?", "Who would use it?"]),
        ("dudas", "Open questions", ["What is left to clarify on the next visit?"]),
    ],
}


def tx(lang, clave, *args):
    """Texto de `clave` en `lang` («es» o «en»)."""
    plantilla = TEXTOS["en" if lang == "en" else "es"].get(clave) or TEXTOS["es"][clave]
    return plantilla % args if args else plantilla


# ---------- dónde viven los datos ----------

def carpeta_base(config=None, env=None):
    """Carpeta de los proyectos de descubrimiento (se crea si falta). Nunca dentro de `.brain/`."""
    env = os.environ if env is None else env
    if config is not None:
        base = os.path.join(config.datos, "descubrir")
    else:
        base = env.get("CEREBRO_DESCUBRIR", "").strip() or os.path.join(os.path.expanduser("~"), ".cerebro-vivo", "descubrir")
    base = os.path.abspath(base)
    if os.sep + ".brain" + os.sep in base + os.sep:
        raise ValueError("desc_err_carpeta")
    os.makedirs(base, exist_ok=True)
    return base


def _ruta_proyecto(base, pid):
    if not isinstance(pid, str) or not RE_ID.match(pid):
        raise ValueError("desc_err_id")
    return os.path.join(base, pid)


def _escribir_json(ruta, datos):
    tmp = ruta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=1)
    os.replace(tmp, ruta)


def _leer_json(ruta, defecto=None):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defecto


def _ahora():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _texto(valor, tope=TOPE_CAMPO):
    return valor.strip()[:tope] if isinstance(valor, str) else ""


# ---------- proyectos ----------

def crear_proyecto(base, cliente, proceso, lang="es"):
    lang = "en" if lang == "en" else "es"
    cliente, proceso = _texto(cliente, 200), _texto(proceso, 200)
    if not cliente or not proceso:
        raise ValueError("desc_err_faltan")
    pid = secrets.token_hex(6)
    carpeta = _ruta_proyecto(base, pid)
    os.makedirs(os.path.join(carpeta, "audios"))
    os.makedirs(os.path.join(carpeta, "versiones"))
    guia = [{"id": b, "titulo": titulo, "preguntas": [{"id": "%s%d" % (b, i + 1), "texto": p, "respuesta": ""}
                                                       for i, p in enumerate(ps)]} for b, titulo, ps in GUIA[lang]]
    p = {"id": pid, "cliente": cliente, "proceso": proceso, "idioma": lang, "creado": _ahora(), "servicio": "",
         "consentimiento": None, "guia": guia, "fuentes": [], "hallazgos": [], "enlaces": [], "envios": []}
    _escribir_json(os.path.join(carpeta, "proyecto.json"), p)
    return p


def listar(base):
    res = []
    for nombre in sorted(os.listdir(base)):
        if RE_ID.match(nombre):
            p = _leer_json(os.path.join(base, nombre, "proyecto.json"))
            if p:
                res.append({"id": p["id"], "cliente": p["cliente"], "proceso": p["proceso"], "creado": p["creado"],
                            "hallazgos": len(p["hallazgos"]),
                            "por_transcribir": sum(1 for f in p["fuentes"] if f["tipo"] == "audio" and f.get("estado") == "por_transcribir")})
    return res


def leer(base, pid):
    p = _leer_json(os.path.join(_ruta_proyecto(base, pid), "proyecto.json"))
    if not p:
        raise KeyError(pid)
    return p


@contextlib.contextmanager
def cambiar(base, pid):
    """Lee el proyecto, deja cambiarlo y lo guarda (con cerrojo: dos peticiones a la vez no se pisan)."""
    with _CERROJO:
        p = leer(base, pid)
        yield p
        _escribir_json(os.path.join(_ruta_proyecto(base, pid), "proyecto.json"), p)


def borrar_proyecto(base, pid):
    with _CERROJO:
        shutil.rmtree(_ruta_proyecto(base, pid))


def ajustar(base, pid, servicio=None, idioma_informe=None):
    with cambiar(base, pid) as p:
        if servicio is not None:
            p["servicio"] = _texto(servicio, 40)
        if idioma_informe in ("es", "en"):
            p["idioma"] = idioma_informe
        return p


# ---------- guía y fuentes ----------

def responder(base, pid, pregunta, texto):
    with cambiar(base, pid) as p:
        for b in p["guia"]:
            for q in b["preguntas"]:
                if q["id"] == pregunta:
                    q["respuesta"] = _texto(texto, TOPE_CAMPO)
                    return q
    raise KeyError(pregunta)


def cambiar_guia(base, pid, bloque, texto, quitar=None):
    """Añade una pregunta al bloque o quita la que se indique (por id)."""
    with cambiar(base, pid) as p:
        for b in p["guia"]:
            if b["id"] == bloque:
                if quitar:
                    b["preguntas"] = [q for q in b["preguntas"] if q["id"] != quitar]
                    return b
                texto = _texto(texto, 500)
                if not texto:
                    raise ValueError("desc_err_faltan")
                b["preguntas"].append({"id": "%s_%s" % (bloque, secrets.token_hex(3)), "texto": texto, "respuesta": ""})
                return b
    raise KeyError(bloque)


def progreso_guia(p):
    total = sum(len(b["preguntas"]) for b in p["guia"])
    hechas = sum(1 for b in p["guia"] for q in b["preguntas"] if q["respuesta"].strip())
    return hechas, total


def nueva_fuente(base, pid, tipo, texto="", nombre=""):
    if tipo not in ("nota", "archivo", "transcripcion"):
        raise ValueError("desc_err_tipo")
    texto = texto if isinstance(texto, str) else ""
    if not texto.strip():
        raise ValueError("desc_err_faltan")
    if len(texto) > TOPE_TEXTO:
        raise ValueError("desc_err_grande")
    with cambiar(base, pid) as p:
        f = {"id": secrets.token_hex(4), "tipo": tipo, "fecha": _ahora(), "nombre": _texto(nombre, 120), "texto": texto}
        p["fuentes"].append(f)
        return f


def guardar_audio(base, pid, datos, tipo_mime, nombre=""):
    """Guarda una grabación como fuente «por transcribir». El audio no sale de esta carpeta salvo hacia el PC de casa."""
    ext = EXT_AUDIO.get((tipo_mime or "").split(";")[0].strip().lower())
    if not ext:
        raise ValueError("desc_err_tipo")
    if not datos or len(datos) > TOPE_AUDIO:
        raise ValueError("desc_err_grande")
    with cambiar(base, pid) as p:
        if not p.get("consentimiento"):
            raise PermissionError("desc_err_consentimiento")
        fid = secrets.token_hex(4)
        with open(os.path.join(_ruta_proyecto(base, pid), "audios", fid + ext), "wb") as f:
            f.write(datos)
        fuente = {"id": fid, "tipo": "audio", "fecha": _ahora(), "nombre": _texto(nombre, 120), "archivo": fid + ext,
                  "estado": "por_transcribir", "bytes": len(datos)}
        p["fuentes"].append(fuente)
        return fuente


def ruta_audio(base, pid, fid):
    p = leer(base, pid)
    for f in p["fuentes"]:
        if f["id"] == fid and f["tipo"] == "audio":
            return os.path.join(_ruta_proyecto(base, pid), "audios", f["archivo"]), f["archivo"]
    raise KeyError(fid)


def guardar_transcripcion(base, pid, fid, texto):
    """El PC de casa sube el texto de un audio (con sus marcas [mm:ss]); el audio pasa a «transcrito»."""
    if not isinstance(texto, str) or not texto.strip() or len(texto) > TOPE_TEXTO:
        raise ValueError("desc_err_faltan")
    with cambiar(base, pid) as p:
        audio = next((f for f in p["fuentes"] if f["id"] == fid and f["tipo"] == "audio"), None)
        if audio is None:
            raise KeyError(fid)
        audio["estado"] = "transcrito"
        t = {"id": secrets.token_hex(4), "tipo": "transcripcion", "fecha": _ahora(), "nombre": audio.get("nombre") or audio["archivo"],
             "texto": texto, "de_audio": fid}
        p["fuentes"].append(t)
        return t


def borrar_fuente(base, pid, fid):
    with cambiar(base, pid) as p:
        f = next((f for f in p["fuentes"] if f["id"] == fid), None)
        if f is None:
            raise KeyError(fid)
        if f["tipo"] == "audio":
            with contextlib.suppress(OSError):
                os.remove(os.path.join(_ruta_proyecto(base, pid), "audios", f["archivo"]))
        p["fuentes"].remove(f)


def registrar_consentimiento(base, pid, quien):
    with cambiar(base, pid) as p:
        p["consentimiento"] = {"fecha": _ahora(), "quien": _texto(quien, 120), "idioma": p["idioma"]}
        return p["consentimiento"]


# ---------- hallazgos: esquema y versiones ----------

def validar_hallazgo(h, fuentes_validas=None):
    """Lista de problemas (vacía si vale). La cita es obligatoria: sin ella no se sabe de dónde salió."""
    errores = []
    if not isinstance(h, dict):
        return ["no es un objeto"]
    if h.get("tipo") not in TIPOS:
        errores.append("tipo")
    if h.get("estado") not in ESTADOS:
        errores.append("estado")
    if h.get("fase", "") not in FASES:
        errores.append("fase")
    for campo in ("descripcion", "cita"):
        v = h.get(campo)
        if not isinstance(v, str) or not v.strip() or len(v) > TOPE_CAMPO:
            errores.append(campo)
    for campo in ("responsable", "comentario"):
        v = h.get(campo, "")
        if not isinstance(v, str) or len(v) > TOPE_CAMPO:
            errores.append(campo)
    if "orden" in h and h["orden"] is not None and (not isinstance(h["orden"], int) or isinstance(h["orden"], bool) or not 0 <= h["orden"] <= 10000):
        errores.append("orden")
    if "minuto" in h and h["minuto"] is not None and (not isinstance(h["minuto"], (int, float)) or isinstance(h["minuto"], bool) or not 0 <= h["minuto"] <= 24 * 60):
        errores.append("minuto")
    if fuentes_validas is not None and h.get("fuente") not in fuentes_validas:
        errores.append("fuente")
    return errores


def _limpio(h):
    return {"id": h.get("id") or secrets.token_hex(4), "tipo": h["tipo"], "descripcion": h["descripcion"].strip(),
            "responsable": (h.get("responsable") or "").strip(), "fuente": h.get("fuente", ""), "cita": h["cita"].strip(),
            "minuto": h.get("minuto"), "estado": h["estado"], "fase": h.get("fase", ""), "orden": h.get("orden"),
            "comentario": (h.get("comentario") or "").strip(), "cliente": h.get("cliente")}


def _guardar_version(base, p, motivo):
    carpeta = os.path.join(_ruta_proyecto(base, p["id"]), "versiones")
    os.makedirs(carpeta, exist_ok=True)
    nombre = "%s-%s.json" % (time.strftime("%Y%m%d-%H%M%S"), secrets.token_hex(2))
    _escribir_json(os.path.join(carpeta, nombre), {"fecha": _ahora(), "motivo": motivo, "hallazgos": p["hallazgos"]})
    viejas = sorted(os.listdir(carpeta))
    for v in viejas[:-TOPE_VERSIONES]:
        with contextlib.suppress(OSError):
            os.remove(os.path.join(carpeta, v))


def versiones(base, pid):
    carpeta = os.path.join(_ruta_proyecto(base, pid), "versiones")
    res = []
    for n in sorted(os.listdir(carpeta), reverse=True):
        v = _leer_json(os.path.join(carpeta, n), {})
        res.append({"nombre": n, "fecha": v.get("fecha"), "motivo": v.get("motivo"), "hallazgos": len(v.get("hallazgos", []))})
    return res


def anadir_hallazgos(base, pid, lista, origen):
    """Valida TODOS antes de guardar nada: si uno no cumple el esquema, no se guarda ninguno. Lo que propone una IA entra
    siempre como «inferido», diga lo que diga."""
    if not isinstance(lista, list) or not lista or len(lista) > TOPE_HALLAZGOS:
        raise ValueError("desc_err_esquema")
    with cambiar(base, pid) as p:
        if any(isinstance(h, dict) and h.get("fuente") == "guia" for h in lista):
            asegurar_fuente_guia(p)
        fuentes = {f["id"] for f in p["fuentes"]}
        nuevos = []
        for i, h in enumerate(lista):
            if isinstance(h, dict):
                h = dict(h, estado="inferido", id=None)
            errores = validar_hallazgo(h, fuentes)
            if errores:
                raise ValueError("desc_err_esquema", i, errores)
            nuevos.append(_limpio(h))
        if len(p["hallazgos"]) + len(nuevos) > TOPE_HALLAZGOS:
            raise ValueError("desc_err_grande")
        _guardar_version(base, p, "antes de: " + _texto(origen, 80))
        p["hallazgos"].extend(nuevos)
        return nuevos


def anadir_manual(base, pid, h):
    """Un hallazgo que escribe Darwin a mano: su fuente es «manual» y el estado lo elige él."""
    if not isinstance(h, dict):
        raise ValueError("desc_err_esquema", 0, ["objeto"])
    with cambiar(base, pid) as p:
        if not any(f["id"] == "manual" for f in p["fuentes"]):
            p["fuentes"].append({"id": "manual", "tipo": "respuesta", "fecha": _ahora(), "nombre": tx(p["idioma"], "desc_manual"), "texto": ""})
        h = dict(h, fuente="manual", id=None)
        if not (h.get("cita") or "").strip():
            h["cita"] = tx(p["idioma"], "desc_manual")
        errores = validar_hallazgo(h, {"manual"})
        if errores:
            raise ValueError("desc_err_esquema", 0, errores)
        _guardar_version(base, p, "manual")
        nuevo = _limpio(h)
        p["hallazgos"].append(nuevo)
        return nuevo


def editar_hallazgo(base, pid, hid, cambios, motivo="edicion"):
    """Darwin confirma, corrige, marca pendiente o borra (cambios=None)."""
    with cambiar(base, pid) as p:
        h = next((x for x in p["hallazgos"] if x["id"] == hid), None)
        if h is None:
            raise KeyError(hid)
        _guardar_version(base, p, motivo)
        if cambios is None:
            p["hallazgos"].remove(h)
            return None
        nuevo = dict(h)
        for k in ("tipo", "descripcion", "responsable", "estado", "fase", "orden", "comentario", "cita"):
            if k in cambios:
                nuevo[k] = cambios[k]
        errores = validar_hallazgo(nuevo, {f["id"] for f in p["fuentes"]} | {h["fuente"]})
        if errores:
            raise ValueError("desc_err_esquema", 0, errores)
        h.update(_limpio(nuevo))
        return h


# ---------- enlace del cliente ----------

def _huella(token):
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def nuevo_enlace(base, pid, dias=VIDA_ENLACE_DIAS):
    """Token de 32 bytes al azar. Solo se guarda su huella: quien lea el disco no puede reconstruir el enlace."""
    token = secrets.token_urlsafe(32)
    with cambiar(base, pid) as p:
        p["enlaces"].append({"huella": _huella(token), "creado": _ahora(), "vence": time.time() + dias * 86400, "revocado": False})
    return pid + "." + token


def revocar_enlaces(base, pid):
    with cambiar(base, pid) as p:
        for e in p["enlaces"]:
            e["revocado"] = True


def proyecto_de_enlace(base, enlace, ahora=None):
    """El id del proyecto si el enlace es bueno (existe, no caducó, no está revocado); si no, None."""
    if not isinstance(enlace, str) or "." not in enlace:
        return None
    pid, token = enlace.split(".", 1)
    if not RE_ID.match(pid) or not token:
        return None
    try:
        p = leer(base, pid)
    except (KeyError, ValueError):
        return None
    ahora = time.time() if ahora is None else ahora
    h = _huella(token)
    ok = any(hmac.compare_digest(e["huella"], h) and not e["revocado"] and e["vence"] > ahora for e in p["enlaces"])
    return pid if ok else None


def vista_cliente(p):
    """Lo que ve el cliente: solo los hallazgos, sin fuentes completas ni ajustes."""
    return {"cliente": p["cliente"], "proceso": p["proceso"], "idioma": p["idioma"],
            "hallazgos": [{k: h[k] for k in ("id", "tipo", "descripcion", "responsable", "cita", "estado", "fase", "cliente")}
                          for h in p["hallazgos"]]}


def respuesta_cliente(base, pid, hid, veredicto, comentario=""):
    """El cliente confirma, corrige o dice «no es así». Su respuesta queda aparte; «confirmo» pasa el hallazgo a confirmado."""
    if veredicto not in ("confirmo", "corrijo", "no_es_asi"):
        raise ValueError("desc_err_tipo")
    with cambiar(base, pid) as p:
        h = next((x for x in p["hallazgos"] if x["id"] == hid), None)
        if h is None:
            raise KeyError(hid)
        _guardar_version(base, p, "cliente: " + veredicto)
        h["cliente"] = {"veredicto": veredicto, "comentario": _texto(comentario, TOPE_CAMPO), "fecha": _ahora()}
        h["estado"] = "confirmado" if veredicto == "confirmo" else "pendiente"
        return h


# ---------- token del PC de casa ----------

def _archivo_casa(base):
    return os.path.join(base, "casa.json")


def nuevo_token_casa(base):
    """Un solo token vigente: crear uno nuevo anula el anterior. Se muestra una vez; se guarda solo su huella."""
    token = "cvc_" + secrets.token_urlsafe(32)
    with _CERROJO:
        _escribir_json(_archivo_casa(base), {"huella": _huella(token), "creado": _ahora()})
    return token


def revocar_token_casa(base):
    with _CERROJO, contextlib.suppress(OSError):
        os.remove(_archivo_casa(base))


def token_casa_valido(base, token):
    d = _leer_json(_archivo_casa(base))
    return bool(d) and isinstance(token, str) and hmac.compare_digest(d["huella"], _huella(token))


def estado_token_casa(base):
    d = _leer_json(_archivo_casa(base))
    return {"activo": bool(d), "creado": d.get("creado") if d else None}


def pendientes_casa(base):
    """Lo que el PC de casa tiene que hacer: audios por transcribir y análisis encargados a la IA local o a Claude en el PC."""
    res = {"audios": [], "analisis": []}
    for item in listar(base):
        p = leer(base, item["id"])
        for f in p["fuentes"]:
            if f["tipo"] == "audio" and f.get("estado") == "por_transcribir":
                res["audios"].append({"proyecto": p["id"], "fuente": f["id"], "archivo": f["archivo"], "idioma": p["idioma"]})
        for e in p["envios"]:
            if e.get("estado") == "por_analizar":
                res["analisis"].append({"proyecto": p["id"], "envio": e["id"], "servicio": e["servicio"], "idioma": p["idioma"],
                                        "fuentes": e["fuentes"]})
    return res


# ---------- texto que se analiza ----------

def texto_para_analizar(p, fuentes=None):
    """El texto exacto que saldría hacia la IA: respuestas de la guía, notas, archivos y transcripciones, cada trozo con su id."""
    lang = p["idioma"]
    trozos = []
    respuestas = [(b["titulo"], q) for b in p["guia"] for q in b["preguntas"] if q["respuesta"].strip()]
    if respuestas and (fuentes is None or "guia" in fuentes):
        lineas = ["- %s / %s\n  %s" % (t, q["texto"], q["respuesta"]) for t, q in respuestas]
        trozos.append("### [fuente: guia] %s\n%s" % (tx(lang, "desc_guia"), "\n".join(lineas)))
    for f in p["fuentes"]:
        if f["tipo"] not in ("audio", "respuesta") and (fuentes is None or f["id"] in fuentes):
            trozos.append("### [fuente: %s] %s %s\n%s" % (f["id"], f["tipo"], f.get("nombre", ""), f["texto"]))
    return "\n\n".join(trozos)


def fuentes_analizables(p):
    ids = ["guia"] if any(q["respuesta"].strip() for b in p["guia"] for q in b["preguntas"]) else []
    return ids + [f["id"] for f in p["fuentes"] if f["tipo"] not in ("audio", "respuesta")]


def asegurar_fuente_guia(p):
    """La guía cuenta como fuente «guia» para las citas; se da de alta la primera vez que se analiza."""
    if not any(f["id"] == "guia" for f in p["fuentes"]):
        p["fuentes"].append({"id": "guia", "tipo": "respuesta", "fecha": _ahora(), "nombre": tx(p["idioma"], "desc_guia"), "texto": ""})


# ---------- BPMN 2.0 ----------

ANCHO_TAREA, ALTO_TAREA, PASO_X, ALTO_CARRIL, X0 = 120, 60, 170, 120, 150


def _pasos(p, fase):
    pasos = [h for h in p["hallazgos"] if h["tipo"] == "paso" and h["estado"] == "confirmado" and (h["fase"] or "hoy") == fase]
    return sorted(pasos, key=lambda h: (h["orden"] if h["orden"] is not None else 10_000, p["hallazgos"].index(h)))


def disposicion(p, fase):
    """Carriles (uno por responsable) y cajas en orden. La comparten el BPMN y la vista de la web."""
    pasos = _pasos(p, fase)
    carriles = []
    for h in pasos:
        r = h["responsable"] or "—"
        if r not in carriles:
            carriles.append(r)
    cajas = []
    for i, h in enumerate(pasos):
        fila = carriles.index(h["responsable"] or "—")
        cajas.append({"id": "Tarea_%d" % (i + 1), "texto": h["descripcion"], "x": X0 + i * PASO_X,
                      "y": fila * ALTO_CARRIL + (ALTO_CARRIL - ALTO_TAREA) // 2, "carril": fila})
    ancho = X0 + max(len(cajas), 1) * PASO_X + 120
    return {"carriles": carriles, "cajas": cajas, "ancho": ancho, "alto": max(len(carriles), 1) * ALTO_CARRIL}


def bpmn(p, fase):
    """BPMN 2.0 XML con su dibujo (BPMNDI), para abrirlo en cualquier editor BPMN (bpmn.io, Camunda Modeler…)."""
    d = disposicion(p, fase)
    e = lambda s: html.escape(s, quote=True)  # noqa: E731
    nombre = "%s · %s (%s)" % (p["cliente"], p["proceso"], tx(p["idioma"], "desc_fase_" + fase))
    proc, dibujo = [], []
    carril_y = lambda f: f * ALTO_CARRIL  # noqa: E731
    lanes = []
    for i, c in enumerate(d["carriles"]):
        refs = "".join('<bpmn:flowNodeRef>%s</bpmn:flowNodeRef>' % b["id"] for b in d["cajas"] if b["carril"] == i)
        if i == 0:
            refs = '<bpmn:flowNodeRef>Inicio</bpmn:flowNodeRef>' + refs
        if i == (d["cajas"][-1]["carril"] if d["cajas"] else 0):
            refs += '<bpmn:flowNodeRef>Fin</bpmn:flowNodeRef>'
        lanes.append('<bpmn:lane id="Carril_%d" name="%s">%s</bpmn:lane>' % (i + 1, e(c), refs))
        dibujo.append('<bpmndi:BPMNShape id="Carril_%d_di" bpmnElement="Carril_%d" isHorizontal="true"><dc:Bounds x="30" y="%d" width="%d" height="%d"/></bpmndi:BPMNShape>'
                      % (i + 1, i + 1, carril_y(i), d["ancho"], ALTO_CARRIL))
    nodos = ["Inicio"] + [b["id"] for b in d["cajas"]] + ["Fin"]
    proc.append('<bpmn:startEvent id="Inicio"/>')
    for b in d["cajas"]:
        proc.append('<bpmn:task id="%s" name="%s"/>' % (b["id"], e(b["texto"])))
    proc.append('<bpmn:endEvent id="Fin"/>')
    yc0 = (d["cajas"][0]["y"] + ALTO_TAREA // 2) if d["cajas"] else ALTO_CARRIL // 2
    ycf = (d["cajas"][-1]["y"] + ALTO_TAREA // 2) if d["cajas"] else ALTO_CARRIL // 2
    xf = X0 + len(d["cajas"]) * PASO_X
    dibujo.append('<bpmndi:BPMNShape id="Inicio_di" bpmnElement="Inicio"><dc:Bounds x="72" y="%d" width="36" height="36"/></bpmndi:BPMNShape>' % (yc0 - 18))
    for b in d["cajas"]:
        dibujo.append('<bpmndi:BPMNShape id="%s_di" bpmnElement="%s"><dc:Bounds x="%d" y="%d" width="%d" height="%d"/></bpmndi:BPMNShape>'
                      % (b["id"], b["id"], b["x"], b["y"], ANCHO_TAREA, ALTO_TAREA))
    dibujo.append('<bpmndi:BPMNShape id="Fin_di" bpmnElement="Fin"><dc:Bounds x="%d" y="%d" width="36" height="36"/></bpmndi:BPMNShape>' % (xf, ycf - 18))
    centro = {"Inicio": (108, yc0), "Fin": (xf, ycf)}
    for b in d["cajas"]:
        centro[b["id"]] = (b["x"], b["y"] + ALTO_TAREA // 2)
    for i in range(len(nodos) - 1):
        a, z = nodos[i], nodos[i + 1]
        fid = "Flujo_%d" % (i + 1)
        proc.append('<bpmn:sequenceFlow id="%s" sourceRef="%s" targetRef="%s"/>' % (fid, a, z))
        xa = centro[a][0] + (ANCHO_TAREA if a.startswith("Tarea") else 0)
        dibujo.append('<bpmndi:BPMNEdge id="%s_di" bpmnElement="%s"><di:waypoint x="%d" y="%d"/><di:waypoint x="%d" y="%d"/></bpmndi:BPMNEdge>'
                      % (fid, fid, xa, centro[a][1], centro[z][0], centro[z][1]))
    lane_set = '<bpmn:laneSet id="Carriles">%s</bpmn:laneSet>' % "".join(lanes) if lanes else ""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<bpmn:definitions xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
            'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" '
            'xmlns:di="http://www.omg.org/spec/DD/20100524/DI" id="Definiciones" targetNamespace="https://cerebrovivo.eu/descubrir">\n'
            '<bpmn:collaboration id="Colaboracion"><bpmn:participant id="Participante" name="%s" processRef="Proceso"/></bpmn:collaboration>\n'
            '<bpmn:process id="Proceso" isExecutable="false">%s%s</bpmn:process>\n'
            '<bpmndi:BPMNDiagram id="Diagrama"><bpmndi:BPMNPlane id="Plano" bpmnElement="Colaboracion">'
            '<bpmndi:BPMNShape id="Participante_di" bpmnElement="Participante" isHorizontal="true"><dc:Bounds x="0" y="0" width="%d" height="%d"/></bpmndi:BPMNShape>'
            '%s</bpmndi:BPMNPlane></bpmndi:BPMNDiagram>\n</bpmn:definitions>\n'
            % (e(nombre), lane_set, "".join(proc), d["ancho"] + 30, d["alto"], "".join(dibujo)))


def svg(p, fase):
    """El mismo diagrama en SVG, para verlo en la web y en el informe (sin librerías)."""
    d = disposicion(p, fase)
    e = lambda s: html.escape(s, quote=True)  # noqa: E731
    if not d["cajas"]:
        return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 360 40" width="360" height="40" font-family="system-ui,sans-serif" '
                'font-size="13"><text x="8" y="24" fill="#666">%s</text></svg>' % e(tx(p["idioma"], "desc_sin_pasos")))
    partes = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" font-family="system-ui,sans-serif" font-size="12">'
              % (d["ancho"] + 30, d["alto"] + 2, d["ancho"] + 30, d["alto"] + 2),
              '<defs><marker id="f" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="#555"/></marker></defs>']
    for i, c in enumerate(d["carriles"]):
        y = i * ALTO_CARRIL
        partes.append('<rect x="1" y="%d" width="%d" height="%d" fill="none" stroke="#888"/>' % (y + 1, d["ancho"] + 28, ALTO_CARRIL))
        partes.append('<text x="8" y="%d" font-weight="600" fill="#333">%s</text>' % (y + 18, e(c[:22])))
    puntos = []
    for b in d["cajas"]:
        partes.append('<rect x="%d" y="%d" width="%d" height="%d" rx="8" fill="#eef4f1" stroke="#2f5d50"/>' % (b["x"], b["y"], ANCHO_TAREA, ALTO_TAREA))
        palabras, lineas, actual = b["texto"].split(), [], ""
        for w in palabras:
            if len(actual) + len(w) + 1 > 18 and actual:
                lineas.append(actual)
                actual = w
            else:
                actual = (actual + " " + w).strip()
        lineas.append(actual)
        lineas = lineas[:3] if len(lineas) <= 3 else lineas[:2] + [lineas[2][:15] + "…"]
        for j, l in enumerate(lineas):
            partes.append('<text x="%d" y="%d" text-anchor="middle" fill="#1d1d1b">%s</text>' % (b["x"] + ANCHO_TAREA // 2, b["y"] + 20 + j * 14, e(l)))
        puntos.append((b["x"], b["y"] + ALTO_TAREA // 2))
    for i in range(len(puntos) - 1):
        (x1, y1), (x2, y2) = puntos[i], puntos[i + 1]
        partes.append('<path d="M%d,%d L%d,%d" stroke="#555" fill="none" marker-end="url(#f)"/>' % (x1 + ANCHO_TAREA, y1, x2, y2))
    partes.append("</svg>")
    return "".join(partes)


# ---------- informe ----------

def informe(p, lang=None):
    """Informe para el cliente (HTML que se imprime a PDF). Los hallazgos «inferido» solo salen en la sección de dudas.
    Las etiquetas van en el idioma elegido; el contenido, tal como se escribió (no se traduce)."""
    lang = lang if lang in ("es", "en") else p["idioma"]
    e = html.escape
    conf = [h for h in p["hallazgos"] if h["estado"] == "confirmado"]
    por_tipo = lambda t: [h for h in conf if h["tipo"] == t]  # noqa: E731
    dudas = [h for h in p["hallazgos"] if h["estado"] != "confirmado" or h["tipo"] == "duda"]
    partes = ['<!doctype html><html lang="%s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
              '<title>%s</title><style>body{font:15px/1.55 system-ui,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;color:#1d1d1b}'
              'h1{font-size:24px}h2{font-size:18px;border-bottom:1px solid #ccc;padding-bottom:4px;margin-top:28px}'
              'li{margin:4px 0}.m{color:#666;font-size:13px}.d{border:1px solid #ddd;border-radius:6px;padding:6px}'
              '.d svg{width:100%%;height:auto}</style></head><body>' % (lang, e(tx(lang, "desc_inf_titulo"))),
              "<h1>%s</h1><p><b>%s</b> · %s</p><p class=m>%s %s</p>" % (e(tx(lang, "desc_inf_titulo")), e(p["cliente"]), e(p["proceso"]),
                                                                       e(tx(lang, "desc_inf_fecha")), time.strftime("%Y-%m-%d"))]
    contexto = [q for b in p["guia"] if b["id"] == "contexto" for q in b["preguntas"] if q["respuesta"].strip()]
    if contexto:
        partes.append("<h2>%s</h2><ul>%s</ul>" % (e(tx(lang, "desc_inf_resumen")),
                                                  "".join("<li><b>%s</b> %s</li>" % (e(q["texto"]), e(q["respuesta"])) for q in contexto)))
    secciones = [("participante", "desc_inf_participantes"), ("regla", "desc_inf_reglas"), ("dato", "desc_inf_datos"),
                 ("sistema", "desc_inf_sistemas"), ("excepcion", "desc_inf_excepciones")]
    for fase, clave in (("hoy", "desc_inf_hoy"), ("propuesto", "desc_inf_propuesto")):
        pasos = _pasos(p, fase)
        if pasos:
            partes.append("<h2>%s</h2><div class=d>%s</div><ol>%s</ol>" % (
                e(tx(lang, clave)), svg(p, fase),
                "".join("<li>%s%s</li>" % (e(h["descripcion"]), (" <span class=m>(%s)</span>" % e(h["responsable"])) if h["responsable"] else "") for h in pasos)))
    for tipo, clave in secciones:
        hs = por_tipo(tipo)
        if hs:
            partes.append("<h2>%s</h2><ul>%s</ul>" % (e(tx(lang, clave)), "".join(
                "<li>%s%s</li>" % (e(h["descripcion"]), (" <span class=m>(%s)</span>" % e(h["responsable"])) if h["responsable"] else "") for h in hs)))
    if dudas:
        partes.append("<h2>%s</h2><p class=m>%s</p><ul>%s</ul>" % (e(tx(lang, "desc_inf_dudas")), e(tx(lang, "desc_inf_dudas_nota")),
                                                                  "".join("<li>%s</li>" % e(h["descripcion"]) for h in dudas)))
    partes.append("</body></html>")
    return "".join(partes)


def texto_consentimiento(lang):
    return tx(lang, "desc_consentimiento")


if __name__ == "__main__":  # no es un programa: lo usan la web y el programa de casa
    print(tx(idioma(), "desc_modulo"))
