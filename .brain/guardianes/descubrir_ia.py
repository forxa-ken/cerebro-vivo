#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Spec 103, fase 1: la IA que analiza el texto de las entrevistas, con el servicio a elegir.

- Servicios por API (DeepSeek, Mistral, OpenAI, Claude): la llamada sale del servidor con la clave de su variable de entorno
  (nunca del navegador ni del repositorio), con tiempo máximo, un reintento y un tope de gasto al mes.
- Servicios del PC de casa (IA local con Ollama, y «Claude en tu PC»): el encargo queda «por analizar» y lo recoge
  `descubrir_casa.py`.
- Antes de enviar, Darwin ve el texto exacto y lo aprueba: la petición lleva la huella de ese texto, y si no coincide con la
  que se calcula aquí, no sale nada.
- La respuesta se valida contra el esquema de `descubrir.py`; si un hallazgo no lo cumple, no se guarda ninguno.
Solo librería estándar."""

import hashlib
import json
import os
import re
import secrets
import time
import urllib.error
import urllib.request

import descubrir as D
from textos import idioma

TIEMPO_MAX = 180     # segundos por llamada (regla 8)
TOPE_MES_DEFECTO = 5.0   # dólares al mes si no se dice otra cosa en CEREBRO_IA_TOPE_MES

# precio aproximado en dólares por millón de tokens (entrada, salida); consultado el 2026-11-29, puede cambiar
SERVICIOS = {
    "deepseek": {"nombre": "DeepSeek", "pais": "desc_pais_cn", "tipo": "openai", "url": "https://api.deepseek.com/chat/completions",
                 "clave": "DEEPSEEK_API_KEY", "modelo": "deepseek-chat", "precio": (0.28, 0.42)},
    "mistral": {"nombre": "Mistral", "pais": "desc_pais_ue", "tipo": "openai", "url": "https://api.mistral.ai/v1/chat/completions",
                "clave": "MISTRAL_API_KEY", "modelo": "mistral-large-latest", "precio": (0.5, 1.5)},
    "openai": {"nombre": "OpenAI", "pais": "desc_pais_us", "tipo": "openai", "url": "https://api.openai.com/v1/chat/completions",
               "clave": "OPENAI_API_KEY", "modelo": "gpt-4o-mini", "precio": (0.15, 0.6)},
    "claude": {"nombre": "Claude (API)", "pais": "desc_pais_us", "tipo": "anthropic", "url": "https://api.anthropic.com/v1/messages",
               "clave": "ANTHROPIC_API_KEY", "modelo": "claude-sonnet-5-5", "precio": (3.0, 15.0)},
    "local": {"nombre": "IA local (Ollama)", "pais": "desc_pais_casa", "tipo": "casa", "precio": (0, 0)},
    "claude_pc": {"nombre": "Claude en tu PC", "pais": "desc_pais_us_pc", "tipo": "casa", "precio": (0, 0)},
}


def huella(texto):
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def disponibles(env=None):
    """Servicios que se pueden elegir: los de API solo si su clave está puesta; los de casa, siempre."""
    env = os.environ if env is None else env
    res = []
    for sid, s in SERVICIOS.items():
        if s["tipo"] == "casa" or env.get(s["clave"], "").strip():
            res.append({"id": sid, "nombre": s["nombre"], "pais": s["pais"], "precio": s["precio"],
                        "modelo": env.get("CEREBRO_IA_MODELO_" + sid.upper(), "").strip() or s.get("modelo", "")})
    return res


def servicio_por_defecto(env=None):
    env = os.environ if env is None else env
    ids = [s["id"] for s in disponibles(env)]
    pedido = env.get("CEREBRO_IA_DEFECTO", "").strip()
    return pedido if pedido in ids else ids[0]


def estimar_tokens(texto):
    return max(1, len(texto) // 4)


def coste(sid, tokens_entrada, tokens_salida):
    pe, ps = SERVICIOS[sid]["precio"]
    return (tokens_entrada * pe + tokens_salida * ps) / 1_000_000


# ---------- gasto del mes ----------

def _archivo_gasto(base):
    return os.path.join(base, "gasto.json")


def gasto_mes(base):
    d = D._leer_json(_archivo_gasto(base), {})
    return float(d.get(time.strftime("%Y-%m"), 0.0))


def tope_mes(env=None):
    env = os.environ if env is None else env
    try:
        return max(0.0, float(env.get("CEREBRO_IA_TOPE_MES", TOPE_MES_DEFECTO)))
    except ValueError:
        return TOPE_MES_DEFECTO


def _anotar_gasto(base, dolares):
    with D._CERROJO:
        d = D._leer_json(_archivo_gasto(base), {})
        mes = time.strftime("%Y-%m")
        d[mes] = round(float(d.get(mes, 0.0)) + dolares, 6)
        D._escribir_json(_archivo_gasto(base), d)


# ---------- instrucciones ----------

INSTRUCCIONES = {
    "es": """Eres analista de procesos de negocio. Lee el material de una entrevista de descubrimiento y extrae hallazgos.
Devuelve SOLO un objeto JSON, sin texto alrededor: {"hallazgos": [ ... ]}. Cada hallazgo:
- "tipo": uno de participante, paso, regla, dato, sistema, excepcion, duda
- "descripcion": frase corta y concreta
- "responsable": quién lo hace o qué sistema (vacío si no aplica)
- "fuente": el id que aparece en la cabecera «[fuente: ID]» del trozo de donde sale
- "cita": las palabras exactas del material que lo justifican (obligatorio)
- "minuto": si la cita viene de una transcripción con marcas [mm:ss], el minuto como número; si no, null
- "fase": para los pasos, "hoy" (cómo se hace ahora) o "propuesto" (cómo se querría); vacío en los demás tipos
- "orden": para los pasos, número de orden dentro de su fase; null en los demás
- "estado": "inferido"
No inventes nada que no esté en el material; si algo no está claro, crea un hallazgo de tipo duda.""",
    "en": """You are a business process analyst. Read the material from a discovery interview and extract findings.
Return ONLY a JSON object, with no surrounding text: {"hallazgos": [ ... ]}. Each finding:
- "tipo": one of participante, paso, regla, dato, sistema, excepcion, duda (participant, step, rule, data, system, exception, question)
- "descripcion": short, concrete sentence
- "responsable": who does it or which system (empty if not applicable)
- "fuente": the id shown in the "[fuente: ID]" header of the chunk it comes from
- "cita": the exact words from the material that support it (required)
- "minuto": if the quote comes from a transcript with [mm:ss] marks, the minute as a number; otherwise null
- "fase": for steps, "hoy" (how it is done now) or "propuesto" (how it should be); empty for other types
- "orden": for steps, order number within its phase; null otherwise
- "estado": "inferido"
Do not invent anything that is not in the material; if something is unclear, create a finding of type duda.""",
}


def instrucciones(lang):
    return INSTRUCCIONES["en" if lang == "en" else "es"]


def preparar(p, fuentes=None):
    """Lo que se le enseña a Darwin antes de enviar: el texto exacto, su huella y los tokens que se calculan."""
    texto = D.texto_para_analizar(p, fuentes)
    if not texto.strip():
        raise ValueError("desc_err_nada")
    entrada = estimar_tokens(instrucciones(p["idioma"]) + texto)
    return {"texto": texto, "huella": huella(texto), "tokens": entrada,
            "servicios": [dict(s, coste=round(coste(s["id"], entrada, entrada // 2), 4)) for s in disponibles()]}


def extraer_json(contenido):
    """La lista de hallazgos de la respuesta de la IA (acepta que venga entre ```json … ```). Algo raro → ValueError."""
    if not isinstance(contenido, str):
        raise ValueError("desc_err_respuesta")
    m = re.search(r"\{.*\}", contenido, re.S)
    if not m:
        raise ValueError("desc_err_respuesta")
    datos = json.loads(m.group(0))
    lista = datos.get("hallazgos") if isinstance(datos, dict) else None
    if not isinstance(lista, list):
        raise ValueError("desc_err_respuesta")
    return lista


def _peticion(s, modelo, clave, sistema, texto):
    if s["tipo"] == "anthropic":
        cuerpo = {"model": modelo, "max_tokens": 8000, "system": sistema, "messages": [{"role": "user", "content": texto}]}
        cab = {"x-api-key": clave, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    else:
        cuerpo = {"model": modelo, "temperature": 0.1, "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": texto}]}
        cab = {"Authorization": "Bearer " + clave, "Content-Type": "application/json"}
    return urllib.request.Request(s["url"], data=json.dumps(cuerpo).encode("utf-8"), headers=cab, method="POST")


def _leer_respuesta(s, datos):
    if s["tipo"] == "anthropic":
        texto = "".join(b.get("text", "") for b in datos.get("content", []) if isinstance(b, dict))
        uso = datos.get("usage", {})
        return texto, uso.get("input_tokens"), uso.get("output_tokens")
    texto = datos["choices"][0]["message"]["content"]
    uso = datos.get("usage", {})
    return texto, uso.get("prompt_tokens"), uso.get("completion_tokens")


def llamar(sid, sistema, texto, env=None, abrir=None):
    """(contenido, tokens_entrada, tokens_salida). Tiempo máximo y un reintento si falla la red; un 4xx no se repite."""
    env = os.environ if env is None else env
    s = SERVICIOS[sid]
    clave = env.get(s["clave"], "").strip()
    if not clave:
        raise ValueError("desc_err_sin_clave")
    modelo = env.get("CEREBRO_IA_MODELO_" + sid.upper(), "").strip() or s["modelo"]
    abrir = abrir or urllib.request.urlopen
    ultimo = None
    for intento in range(2):
        try:
            with abrir(_peticion(s, modelo, clave, sistema, texto), timeout=TIEMPO_MAX) as r:
                return _leer_respuesta(s, json.loads(r.read().decode("utf-8")))
        except urllib.error.HTTPError as e:
            if 400 <= e.code < 500 and e.code != 429:
                raise ValueError("desc_err_servicio") from e
            ultimo = e
        except (urllib.error.URLError, TimeoutError, OSError, KeyError, IndexError, ValueError) as e:
            ultimo = e
        if intento == 0:
            time.sleep(2)
    raise ValueError("desc_err_servicio") from ultimo


def analizar(base, pid, sid, huella_aprobada, fuentes=None, env=None, abrir=None):
    """Envía el texto aprobado al servicio elegido. Con un servicio de casa, deja el encargo «por analizar».
    Devuelve {"estado": "hecho", "hallazgos": n} o {"estado": "por_analizar"}."""
    env = os.environ if env is None else env
    if sid not in {s["id"] for s in disponibles(env)}:
        raise ValueError("desc_err_servicio_no")
    p = D.leer(base, pid)
    texto = D.texto_para_analizar(p, fuentes)
    if not texto.strip():
        raise ValueError("desc_err_nada")
    if not isinstance(huella_aprobada, str) or huella(texto) != huella_aprobada:
        raise PermissionError("desc_err_no_aprobado")  # el texto cambió desde que se enseñó: hay que volver a verlo
    fuentes_usadas = fuentes if fuentes is not None else D.fuentes_analizables(p)
    envio = {"id": secrets.token_hex(4), "servicio": sid, "fecha": D._ahora(), "fuentes": fuentes_usadas,
             "huella": huella_aprobada, "tokens": estimar_tokens(texto)}
    if SERVICIOS[sid]["tipo"] == "casa":
        with D.cambiar(base, pid) as q:
            q["envios"].append(dict(envio, estado="por_analizar"))
        return {"estado": "por_analizar", "envio": envio["id"]}
    sistema = instrucciones(p["idioma"])
    previsto = coste(sid, estimar_tokens(sistema + texto), estimar_tokens(texto) // 2)
    if gasto_mes(base) + previsto > tope_mes(env):
        raise PermissionError("desc_err_tope")
    contenido, te, ts = llamar(sid, sistema, texto, env, abrir)
    gastado = coste(sid, te or estimar_tokens(sistema + texto), ts or estimar_tokens(contenido or ""))
    _anotar_gasto(base, gastado)
    try:
        lista = extraer_json(contenido)
        nuevos = D.anadir_hallazgos(base, pid, lista, "IA " + sid)
    except ValueError:
        with D.cambiar(base, pid) as q:
            q["envios"].append(dict(envio, estado="error", coste=round(gastado, 5)))
        raise
    with D.cambiar(base, pid) as q:
        q["envios"].append(dict(envio, estado="hecho", coste=round(gastado, 5), hallazgos=len(nuevos)))
    return {"estado": "hecho", "hallazgos": len(nuevos), "coste": round(gastado, 5)}


def texto_de_envio(base, pid, eid):
    """Para el PC de casa: el texto exacto que se aprobó (si ya no coincide con su huella, no se entrega)."""
    p = D.leer(base, pid)
    e = next((x for x in p["envios"] if x["id"] == eid and x.get("estado") == "por_analizar"), None)
    if e is None:
        raise KeyError(eid)
    texto = D.texto_para_analizar(p, e["fuentes"])
    if huella(texto) != e["huella"]:
        raise PermissionError("desc_err_no_aprobado")
    return {"texto": texto, "instrucciones": instrucciones(p["idioma"]), "servicio": e["servicio"], "idioma": p["idioma"]}


def resultado_de_casa(base, pid, eid, lista):
    """El PC de casa sube los hallazgos de un encargo; se validan como los de cualquier IA."""
    p = D.leer(base, pid)
    e = next((x for x in p["envios"] if x["id"] == eid and x.get("estado") == "por_analizar"), None)
    if e is None:
        raise KeyError(eid)
    nuevos = D.anadir_hallazgos(base, pid, lista, "casa " + e["servicio"])
    with D.cambiar(base, pid) as q:
        for x in q["envios"]:
            if x["id"] == eid:
                x.update(estado="hecho", hallazgos=len(nuevos))
    return len(nuevos)


if __name__ == "__main__":
    print(D.tx(idioma(), "desc_modulo"))
