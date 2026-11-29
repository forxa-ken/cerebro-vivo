#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Spec 103, fase 1: el programa del PC de casa (Whisper, IA local y «Claude en tu PC»).

Habla con la web por HTTPS con el token personal (variable CEREBRO_CASA_TOKEN; se crea y se revoca en la web) y la dirección
de CEREBRO_CASA_URL. El audio solo viaja entre la web de Darwin y este PC; nunca a un servicio externo.

  python descubrir_casa.py pendientes                 qué hay por hacer
  python descubrir_casa.py transcribir [--modelo small]  baja los audios pendientes, los pasa a texto con Whisper y lo sube
  python descubrir_casa.py bajar ENVIO CARPETA        («Claude en tu PC») guarda el texto aprobado y las instrucciones
  python descubrir_casa.py subir ENVIO ARCHIVO.json   sube los hallazgos de ese encargo (la web los valida)
  python descubrir_casa.py local [--modelo NOMBRE]    analiza los encargos «IA local» con Ollama en este PC

Whisper: usa `faster-whisper` si está instalado (o, si no, `whisper`). Sin ninguno, avisa y no toca nada.
Toda llamada lleva tiempo máximo (regla 8). Solo librería estándar (más Whisper u Ollama, si se usan)."""

import json
import os
import sys
import tempfile
import urllib.error
import urllib.request

from textos import t

TIEMPO = 60
TIEMPO_AUDIO = 600
TIEMPO_OLLAMA = 900
OLLAMA = "http://localhost:11434/api/chat"


def _cfg(env=None):
    env = os.environ if env is None else env
    url, token = env.get("CEREBRO_CASA_URL", "").strip().rstrip("/"), env.get("CEREBRO_CASA_TOKEN", "").strip()
    if not url or not token:
        raise SystemExit(t(None, "desc_casa_sin_config"))
    return url, token


def pedir(ruta, datos=None, crudo=False, tiempo=TIEMPO, env=None, abrir=None):
    url, token = _cfg(env)
    cab = {"Authorization": "Bearer " + token}
    cuerpo = None
    if datos is not None:
        cuerpo = json.dumps(datos).encode("utf-8")
        cab["Content-Type"] = "application/json"
    req = urllib.request.Request(url + ruta, data=cuerpo, headers=cab, method="POST" if datos is not None else "GET")
    with (abrir or urllib.request.urlopen)(req, timeout=tiempo) as r:
        contenido = r.read()
    return contenido if crudo else json.loads(contenido.decode("utf-8"))


def _mmss(segundos):
    s = int(segundos)
    return "[%02d:%02d]" % (s // 60, s % 60)


def transcribir_archivo(ruta, modelo="small", lang="es"):
    """Texto con una marca [mm:ss] por trozo. Lanza ImportError si no hay Whisper."""
    try:
        from faster_whisper import WhisperModel  # type: ignore
        m = WhisperModel(modelo, device="auto", compute_type="int8")
        trozos, _info = m.transcribe(ruta, language=lang)
        return "\n".join("%s %s" % (_mmss(s.start), s.text.strip()) for s in trozos)
    except ImportError:
        import whisper  # type: ignore
        res = whisper.load_model(modelo).transcribe(ruta, language=lang)
        return "\n".join("%s %s" % (_mmss(s["start"]), s["text"].strip()) for s in res["segments"])


def _pendientes():
    return pedir("/api/casa/pendientes")


def cmd_pendientes():
    p = _pendientes()
    print(t(None, "desc_casa_pendientes", len(p["audios"]), len(p["analisis"])))
    for a in p["audios"]:
        print(t(None, "desc_casa_audio", a["fuente"], a["proyecto"]))
    for e in p["analisis"]:
        print(t(None, "desc_casa_envio", e["envio"], e["proyecto"], e["servicio"]))
    return 0


def cmd_transcribir(modelo):
    p = _pendientes()
    for a in p["audios"]:
        print(t(None, "desc_casa_transcribiendo", a["archivo"]), flush=True)
        datos = pedir("/api/casa/audio?p=%s&f=%s" % (a["proyecto"], a["fuente"]), crudo=True, tiempo=TIEMPO_AUDIO)
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, a["archivo"])
            with open(ruta, "wb") as f:
                f.write(datos)
            try:
                texto = transcribir_archivo(ruta, modelo, a.get("idioma", "es"))
            except ImportError:
                print(t(None, "desc_casa_sin_whisper"))
                return 1
        pedir("/api/casa/transcripcion", {"proyecto": a["proyecto"], "fuente": a["fuente"], "texto": texto})
        print(t(None, "desc_casa_transcrito", a["archivo"]), flush=True)
    return 0


def _buscar_envio(eid):
    for e in _pendientes()["analisis"]:
        if e["envio"] == eid:
            return e
    raise SystemExit(t(None, "desc_casa_error", eid))


def cmd_bajar(eid, carpeta):
    e = _buscar_envio(eid)
    d = pedir("/api/casa/envio?p=%s&e=%s" % (e["proyecto"], eid))
    os.makedirs(carpeta, exist_ok=True)
    with open(os.path.join(carpeta, "texto.md"), "w", encoding="utf-8") as f:
        f.write(d["texto"])
    with open(os.path.join(carpeta, "instrucciones.md"), "w", encoding="utf-8") as f:
        f.write(d["instrucciones"])
    print(t(None, "desc_casa_bajado", eid, os.path.abspath(carpeta)))
    return 0


def cmd_subir(eid, archivo):
    e = _buscar_envio(eid)
    with open(archivo, encoding="utf-8") as f:
        datos = json.load(f)
    lista = datos.get("hallazgos") if isinstance(datos, dict) else datos
    r = pedir("/api/casa/hallazgos", {"proyecto": e["proyecto"], "envio": eid, "hallazgos": lista})
    print(t(None, "desc_casa_subido", r["hallazgos"]))
    return 0


def ollama(modelo, sistema, texto, abrir=None):
    cuerpo = {"model": modelo, "stream": False, "format": "json",
              "messages": [{"role": "system", "content": sistema}, {"role": "user", "content": texto}]}
    req = urllib.request.Request(OLLAMA, data=json.dumps(cuerpo).encode("utf-8"), headers={"Content-Type": "application/json"}, method="POST")
    with (abrir or urllib.request.urlopen)(req, timeout=TIEMPO_OLLAMA) as r:
        return json.loads(r.read().decode("utf-8"))["message"]["content"]


def cmd_local(modelo):
    for e in [x for x in _pendientes()["analisis"] if x["servicio"] == "local"]:
        d = pedir("/api/casa/envio?p=%s&e=%s" % (e["proyecto"], e["envio"]))
        try:
            contenido = ollama(modelo, d["instrucciones"], d["texto"])
        except (urllib.error.URLError, OSError):
            print(t(None, "desc_casa_sin_ollama", OLLAMA))
            return 1
        lista = json.loads(contenido).get("hallazgos", [])
        r = pedir("/api/casa/hallazgos", {"proyecto": e["proyecto"], "envio": e["envio"], "hallazgos": lista})
        print(t(None, "desc_casa_subido", r["hallazgos"]))
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    a = list(sys.argv[1:] if argv is None else argv)
    modelo = None
    if "--modelo" in a:
        i = a.index("--modelo")
        modelo = a[i + 1] if i + 1 < len(a) else None
        del a[i:i + 2]
    try:
        if a == ["pendientes"]:
            return cmd_pendientes()
        if a == ["transcribir"]:
            return cmd_transcribir(modelo or "small")
        if len(a) == 3 and a[0] == "bajar":
            return cmd_bajar(a[1], a[2])
        if len(a) == 3 and a[0] == "subir":
            return cmd_subir(a[1], a[2])
        if a == ["local"]:
            return cmd_local(modelo or "qwen2.5:7b")
    except urllib.error.HTTPError as e:
        cuerpo = e.read().decode("utf-8", "replace")[:300]
        print(t(None, "desc_casa_red", "%s %s" % (e.code, cuerpo)))
        return 1
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as e:
        print(t(None, "desc_casa_red", type(e).__name__))
        return 1
    print(t(None, "desc_casa_uso"))
    return 2


if __name__ == "__main__":
    sys.exit(main())
