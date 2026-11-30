#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Sincronizar (spec 093): deja este ordenador al día con GitHub y listo para trabajar.

Uso:  python .brain/guardianes/sincronizar.py [down|up] [--simular] [--sin-arranque] [--mensaje "texto"]
Modo `up` (spec 094): sube a GitHub lo hecho aquí (commitea lo pendiente solo con --mensaje; nunca --force).
Modo `down` (por defecto) hace: git fetch, git pull --ff-only (solo avanza; nunca mezcla, nunca pisa, nunca sube nada), y luego enseña el
resumen de arranque (estado, traspaso). Si hay cambios locales que chocan o la rama se ha separado de GitHub,
lo dice y no toca nada. Con --simular solo cuenta lo que haría. Solo librería estándar."""

import argparse
import json
import os
import subprocess
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from textos import t  # noqa: E402  (spec 024: mensajes en es/en)


def git(raiz, *args):
    return subprocess.run(["git", "-c", "core.quotepath=false"] + list(args), cwd=raiz, capture_output=True,
                          text=True, encoding="utf-8", errors="replace")


def sincronizar(raiz, simular=False, lengua=None):
    """Devuelve (lineas, ok). `ok` es False si algo impide dejar el proyecto al día (la IA debe decírselo a Darwin)."""
    out = []
    r = git(raiz, "rev-parse", "--is-inside-work-tree")
    if r.returncode != 0 or r.stdout.strip() != "true":
        return [t(lengua, "sync_no_git")], False
    r = git(raiz, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if r.returncode != 0:
        return [t(lengua, "sync_sin_remoto")], False
    remoto = r.stdout.strip()
    r = git(raiz, "fetch", "--quiet")
    if r.returncode != 0:
        return [t(lengua, "sync_fetch_error", (r.stderr or r.stdout).strip()[:200])], False
    r = git(raiz, "rev-list", "--left-right", "--count", "HEAD...@{u}")
    try:
        adelante, atras = [int(x) for x in r.stdout.split()]
    except ValueError:
        return [t(lengua, "sync_fetch_error", r.stderr.strip()[:200])], False
    ok = True
    if atras == 0:
        out.append(t(lengua, "sync_al_dia", remoto))
    elif adelante > 0:
        out.append(t(lengua, "sync_divergido", adelante, atras, remoto))
        ok = False
    elif simular:
        out.append(t(lengua, "sync_bajaria", atras, remoto))
    else:
        p = git(raiz, "pull", "--ff-only", "--quiet")
        if p.returncode == 0:
            out.append(t(lengua, "sync_baja_ok", atras, remoto))
        else:
            out.append(t(lengua, "sync_conflicto", (p.stderr or p.stdout).strip()[:300]))
            ok = False
    if adelante > 0 and atras == 0:
        out.append(t(lengua, "sync_adelantado", adelante))
    sucios = [x for x in git(raiz, "status", "--porcelain").stdout.splitlines() if x.strip()]
    if sucios:
        out.append(t(lengua, "sync_sucio", len(sucios), "; ".join(x.strip() for x in sucios[:6]) + ("…" if len(sucios) > 6 else "")))
    return out, ok


def subir(raiz, simular=False, mensaje=None, lengua=None):
    """Modo `up`: sube a GitHub lo hecho aquí. Devuelve (lineas, codigo): 0 ok, 1 error, 2 faltan decisiones de Darwin
    (hay archivos sin commitear y no se dio --mensaje). Nunca pisa: sin --force, y si GitHub tiene cosas nuevas, no sube."""
    r = git(raiz, "rev-parse", "--is-inside-work-tree")
    if r.returncode != 0 or r.stdout.strip() != "true":
        return [t(lengua, "sync_no_git")], 1
    r = git(raiz, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
    if r.returncode != 0:
        return [t(lengua, "sync_up_sin_remoto")], 1
    remoto = r.stdout.strip()
    r = git(raiz, "fetch", "--quiet")
    if r.returncode != 0:
        return [t(lengua, "sync_fetch_error", (r.stderr or r.stdout).strip()[:200])], 1
    r = git(raiz, "rev-list", "--left-right", "--count", "HEAD...@{u}")
    try:
        adelante, atras = [int(x) for x in r.stdout.split()]
    except ValueError:
        return [t(lengua, "sync_fetch_error", r.stderr.strip()[:200])], 1
    if atras > 0:
        return [t(lengua, "sync_up_atras", atras, remoto)], 1
    out = []
    sucios = [x for x in git(raiz, "status", "--porcelain").stdout.splitlines() if x.strip()]
    if sucios:
        lista = "; ".join(x.strip() for x in sucios[:8]) + ("…" if len(sucios) > 8 else "")
        if not mensaje:
            return [t(lengua, "sync_up_sucio", len(sucios), lista)], 2
        if simular:
            out.append(t(lengua, "sync_up_commitearia", len(sucios), lista))
            adelante += 1
        else:
            if git(raiz, "add", "-A").returncode != 0:
                return [t(lengua, "sync_up_error", "git add")], 1
            c = git(raiz, "commit", "-m", mensaje)
            if c.returncode != 0:
                return [t(lengua, "sync_up_error", (c.stderr or c.stdout).strip()[:300])], 1
            out.append(t(lengua, "sync_up_commit_ok", len(sucios)))
            adelante += 1
    if adelante == 0:
        out.append(t(lengua, "sync_up_nada", remoto))
        return out, 0
    if simular:
        out.append(t(lengua, "sync_up_subiria", adelante, remoto))
        return out, 0
    p = git(raiz, "push", "--quiet")
    if p.returncode != 0:
        out.append(t(lengua, "sync_up_error", (p.stderr or p.stdout).strip()[:300]))
        return out, 1
    out.append(t(lengua, "sync_up_ok", adelante, remoto))
    return out, 0


def resumen_arranque(raiz):
    """Lanza arranque.py --manual (ya con lo recién bajado) y devuelve su texto, o cadena vacía si no existe."""
    ruta = os.path.join(raiz, ".brain", "guardianes", "arranque.py")
    if not os.path.isfile(ruta):
        return ""
    r = subprocess.run([sys.executable, ruta, "--manual"], cwd=raiz, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    try:
        datos = json.loads(r.stdout)
        return datos.get("hookSpecificOutput", {}).get("additionalContext") or datos.get("systemMessage", "")
    except Exception:
        return r.stdout.strip()


def main(argv=None):
    ap = argparse.ArgumentParser(description="Deja este ordenador al día con GitHub (solo baja, nunca sube).")
    ap.add_argument("modo", nargs="?", choices=["down", "up"], default="down",
                    help="down (por defecto): baja de GitHub; up: sube lo hecho aquí (spec 094)")
    ap.add_argument("--mensaje", help="solo con up: mensaje del commit si hay archivos sin commitear")
    ap.add_argument("--simular", action="store_true", help="solo cuenta lo que haría")
    ap.add_argument("--sin-arranque", action="store_true", help="no enseña el resumen de arranque al final")
    a = ap.parse_args(argv)
    for flujo in (sys.stdout, sys.stderr):
        try:
            flujo.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if a.modo == "up":
        lineas, codigo = subir(RAIZ, a.simular, a.mensaje)
        print(t(None, "sync_up_titulo"))
        for x in lineas:
            print("- " + x)
        return codigo
    lineas, ok = sincronizar(RAIZ, a.simular)
    print(t(None, "sync_titulo"))
    for x in lineas:
        print("- " + x)
    if ok and not a.simular and not a.sin_arranque:
        texto = resumen_arranque(RAIZ)
        if texto:
            print("\n" + texto)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
