#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Guardián 13 de Cerebro Vivo · aviso de notas de chats auxiliares en un chat ya abierto (spec 081).

Se ejecuta como hook `UserPromptSubmit` de Claude Code: cuando Darwin envía un mensaje, si hay
notas nuevas en `.brain/notas-chats/` que ESTE chat aún no ha recibido, las imprime (Claude las
lee como contexto). No mueve ni borra nada (el archivado es del arranque, spec 080).
Además recuerda en una línea el idioma del proyecto (orden de Darwin, 2026-11-25; se apaga con `recordar_idioma: false`).
Sin notas nuevas solo imprime esa línea; ante cualquier fallo calla. Solo librería estándar.

Spec 082: también lo lanza el hook `PreInvocation` de Antigravity (`.agents/hooks.json`): entrada con `conversationId`,
solo actúa en `invocationNum == 1` y responde un JSON con `injectSteps` (formato según Gemini, sin comprobar en vivo)."""

import argparse
import datetime
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from textos import tp  # noqa: E402  (spec 024: mensajes en es/en)
CARPETA = os.path.join(".brain", "notas-chats")
ESTADO = ".avisadas.json"
MAX_NOTAS = 3
MAX_CARACTERES = 600
CERRADOS = "chats_cerrados_estado.json"  # chats ya traspasados (spec 104); ignorado por Git


def _leer_estado(carpeta):
    try:
        with open(os.path.join(carpeta, ESTADO), encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, dict) else {}
    except Exception:
        return {}


def avisar(raiz, sesion):
    """Líneas de aviso con las notas que `sesion` aún no ha recibido; las marca como avisadas."""
    carpeta = os.path.join(raiz, CARPETA)
    try:
        nombres = sorted(n for n in os.listdir(carpeta) if n.endswith(".md"))
    except Exception:
        return []
    estado = _leer_estado(carpeta)
    vistas = set(estado.get(sesion, []))
    nuevas = [n for n in nombres if n not in vistas]
    if not nuevas:
        return []
    lineas = [tp("notas_abiertas_nota_nueva_chat")]
    for n in nuevas[:MAX_NOTAS]:
        try:
            with open(os.path.join(carpeta, n), encoding="utf-8") as f:
                texto = f.read().strip()
        except Exception:
            continue
        if len(texto) > MAX_CARACTERES:
            texto = texto[:MAX_CARACTERES] + "…"
        lineas.append("— " + n + "\n" + texto)
    if len(nuevas) > MAX_NOTAS:
        lineas.append(tp("notas_abiertas_mas_brain_notas") % (len(nuevas) - MAX_NOTAS))
    estado[sesion] = sorted(vistas | set(nuevas))
    try:
        with open(os.path.join(carpeta, ESTADO), "w", encoding="utf-8") as f:
            json.dump(estado, f)
    except Exception:
        pass
    return lineas


def recordatorio_idioma(raiz):
    """Una línea que recuerda el idioma del proyecto en cada mensaje de Darwin (la IA se pasaba al inglés en
    tareas largas). Se apaga con `"recordar_idioma": false` en guardianes.json."""
    try:
        with open(os.path.join(raiz, ".brain", "guardianes", "guardianes.json"), encoding="utf-8") as f:
            cfg = json.load(f)
    except Exception:
        cfg = {}
    if isinstance(cfg, dict) and cfg.get("recordar_idioma", True) is False:
        return ""
    return tp("notas_abiertas_idioma")


def _ruta_cerrados(raiz):
    return os.path.join(raiz, ".brain", "guardianes", CERRADOS)


def _leer_cerrados(raiz):
    try:
        with open(_ruta_cerrados(raiz), encoding="utf-8") as f:
            datos = json.load(f)
        return datos if isinstance(datos, dict) else {}
    except Exception:
        return {}


def cerrar_chat(raiz, sesion, siguiente=""):
    """Marca el chat `sesion` como cerrado por traspaso (spec 104): desde ya, cada mensaje que se escriba en él se rechaza."""
    cerrados = _leer_cerrados(raiz)
    cerrados[sesion] = {"siguiente": siguiente, "fecha": datetime.datetime.now().isoformat(timespec="seconds")}
    for viejo in list(cerrados)[:-50]:
        del cerrados[viejo]
    with open(_ruta_cerrados(raiz), "w", encoding="utf-8") as f:
        json.dump(cerrados, f, ensure_ascii=False)


def reabrir_chat(raiz, sesion):
    """Quita la marca de cerrado (salida de emergencia). Devuelve True si había marca."""
    cerrados = _leer_cerrados(raiz)
    if sesion not in cerrados:
        return False
    del cerrados[sesion]
    with open(_ruta_cerrados(raiz), "w", encoding="utf-8") as f:
        json.dump(cerrados, f, ensure_ascii=False)
    return True


def bloqueo(datos, raiz=RAIZ):
    """JSON de bloqueo del mensaje si el chat de `datos` ya se cerró por traspaso; si no, cadena vacía."""
    if "conversationId" in datos:
        return ""  # Antigravity: no hay forma de rechazar el mensaje desde el hook
    sesion = str(datos.get("session_id") or "")
    marca = _leer_cerrados(raiz).get(sesion) if sesion else None
    if not marca:
        return ""
    siguiente = marca.get("siguiente") or tp("chat_cerrado_siguiente_desconocido")
    return json.dumps({"decision": "block", "reason": tp("chat_cerrado_bloqueo", siguiente)}, ensure_ascii=False)


def decidir(datos):
    """Devuelve (modo, sesion) según quién llama: Antigravity manda `conversationId`; Claude Code y Codex, `session_id`."""
    if "conversationId" in datos:
        return "antigravity", str(datos.get("conversationId") or "sin-sesion")
    return "texto", str(datos.get("session_id") or "sin-sesion")


def salida(datos, raiz=RAIZ):
    """Texto que se imprime para este hook (vacío si no hay nada que avisar). Spec 081 y 082."""
    modo, sesion = decidir(datos)
    if modo == "antigravity" and datos.get("invocationNum") != 1:
        return ""  # PreInvocation salta antes de cada llamada al modelo: solo la primera tras el mensaje de Darwin
    lineas = avisar(raiz, sesion)
    idioma = recordatorio_idioma(raiz)
    if idioma:
        lineas.append(idioma)
    if not lineas:
        return ""
    texto = "\n".join(lineas) + "\n"
    if modo == "antigravity":
        return json.dumps({"injectSteps": [{"ephemeralMessage": texto}]}, ensure_ascii=False)
    return texto


def _cli(argv):
    """`--cerrar-chat [NOMBRE]` / `--reabrir`: lo usa la IA como último paso del traspaso automático (sesión en CLAUDE_CODE_SESSION_ID)."""
    ap = argparse.ArgumentParser(description="Cierra (o reabre) el chat actual tras un traspaso (spec 104).")
    ap.add_argument("--cerrar-chat", nargs="?", const="", metavar="NOMBRE_DEL_CHAT_NUEVO")
    ap.add_argument("--reabrir", action="store_true")
    ap.add_argument("--sesion", default=os.environ.get("CLAUDE_CODE_SESSION_ID", ""))
    args = ap.parse_args(argv)
    if not args.sesion:
        print(tp("chat_cerrado_sin_sesion"))
        return 1
    if args.reabrir:
        print(tp("chat_cerrado_reabierto") if reabrir_chat(RAIZ, args.sesion) else tp("chat_cerrado_no_estaba"))
        return 0
    cerrar_chat(RAIZ, args.sesion, args.cerrar_chat or "")
    print(tp("chat_cerrado_ok"))
    return 0


def main():
    if len(sys.argv) > 1:
        return _cli(sys.argv[1:])
    try:
        datos = json.loads(sys.stdin.read() or "{}")
        bl = bloqueo(datos)
        if bl:
            sys.stdout.buffer.write(bl.encode("utf-8"))
            return 0
        texto = salida(datos)
        if texto:
            sys.stdout.buffer.write(texto.encode("utf-8"))
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
