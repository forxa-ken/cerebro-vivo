#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Guardián de Cerebro Vivo · mapa de módulos (spec 109).

Lee la tabla de `.brain/architecture/modulos.md` (por posición de columna, para que valga en español y en inglés:
módulo, qué hace, carpeta, entrada, usa, pruebas). La columna de carpeta admite una carpeta o varios archivos.

Fallos (ponen la prueba en rojo):
  - una carpeta o un archivo citado que no existe o que sale del proyecto;
  - un módulo dentro de otro, o dos que citan lo mismo (un solo nivel);
  - si `modulos_raiz` de guardianes.json tiene una carpeta, una subcarpeta suya que no está en el mapa.
Avisos (se listan, no fallan): módulo aún sin separar (sin carpeta ni archivos), sin pruebas, dos módulos con el mismo
archivo de pruebas, o módulo marcado «(por crear)», al que no se le exige todavía que exista nada.
Sin mapa, o con la tabla vacía, no comprueba nada. No lee el código. Solo lectura, solo librería estándar.
Uso:  python modulos.py        lista los módulos, los fallos y los avisos"""
import json
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from textos import tp  # noqa: E402  (spec 024: mensajes en es/en)

MAPA = ".brain/architecture/modulos.md"
SIN_VALOR = ("", "-", "—", "nada", "nothing", "ninguna", "none")
POR_CREAR = re.compile(r"[(\[]?\b(?:por crear|to be created)\b[)\]]?", re.I)


def cargar_config():
    with open(os.path.join(AQUI, "guardianes.json"), encoding="utf-8") as f:
        return json.load(f)


def _celda(texto):
    """Contenido de una celda sin comillas de código ni formato de enlace."""
    texto = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", texto)
    return texto.replace("\\|", "|").replace("`", "").replace("**", "").strip()


def _fila(linea):
    """Celdas de una línea de tabla; `\\|` es una barra escrita dentro de la celda, no un corte de columna."""
    partes = re.split(r"(?<!\\)\|", linea)[1:]
    if partes and not partes[-1].strip():
        partes.pop()
    return [_celda(c) for c in partes]


def _ruta(texto):
    return texto.replace("\\", "/").strip().strip("/")


def _rutas(celda):
    """Las rutas de una celda, separadas por comas."""
    rutas = [_ruta(p) for p in re.split(r"[,;]|<br\s*/?>", celda)]
    return [p for p in rutas if p.lower() not in SIN_VALOR]


def leer_mapa(raiz):
    """Lista de {nombre, rutas, pruebas, por_crear, que_hace, entrada, usa, zona} de la primera tabla del mapa; [] si no hay mapa o está vacío."""
    try:
        with open(os.path.join(raiz, *MAPA.split("/")), encoding="utf-8-sig") as f:
            lineas = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    filas = []
    for linea in lineas:
        linea = linea.strip()
        if not linea.startswith("|"):
            if filas:
                break
            continue
        filas.append(_fila(linea))
    modulos = []
    for celdas in filas[2:]:  # cabecera y separador
        celdas += [""] * (7 - len(celdas))
        if not celdas[0]:
            continue
        modulos.append({"nombre": celdas[0], "por_crear": bool(POR_CREAR.search(celdas[2])),
                        "rutas": _rutas(POR_CREAR.sub("", celdas[2])), "pruebas": _rutas(celdas[5]),
                        # spec 110: lo que dibuja el mapa; no cambia lo anterior
                        "que_hace": celdas[1], "entrada": celdas[3], "usa": _nombres(celdas[4]),
                        # spec 111: séptima columna opcional «Zona» (vacía si no existe)
                        "zona": celdas[6]})
    return modulos


def _nombres(celda):
    """Los nombres de módulo de una celda «Usa», separados por comas; sin «nada» ni repetidos."""
    vistos, res = set(), []
    for p in re.split(r"[,;]|<br\s*/?>", celda):
        p = p.strip()
        if p.lower() not in SIN_VALOR and p.lower() not in vistos:
            vistos.add(p.lower())
            res.append(p)
    return res


def _dentro(raiz, rel):
    """La ruta de `rel` si queda dentro del proyecto; si no, None."""
    ruta = os.path.normpath(os.path.join(raiz, rel))
    try:
        dentro = os.path.commonpath([os.path.normcase(ruta), os.path.normcase(os.path.normpath(raiz))]) == os.path.normcase(os.path.normpath(raiz))
    except ValueError:
        return None
    return ruta if dentro else None


def _se_pisan(a, b):
    return a == b or b.startswith(a + os.sep) or a.startswith(b + os.sep) or "." in (a, b)


def revisar(raiz, cfg):
    """(fallos, avisos) del mapa, con el texto ya traducido; dos listas vacías si no hay mapa."""
    modulos = leer_mapa(raiz)
    fallos, avisos, ocupadas = [], [], []
    if not modulos:
        return fallos, avisos
    for m in modulos:
        nombre, por_crear = m["nombre"], m["por_crear"]
        if por_crear:
            avisos.append(tp("modulos_por_crear") % nombre)
        else:
            if not m["rutas"]:
                avisos.append(tp("modulos_sin_carpeta") % nombre)
            if not m["pruebas"]:
                avisos.append(tp("modulos_sin_pruebas") % nombre)
        for p in m["rutas"]:
            ruta = _dentro(raiz, p)
            if ruta is None or not (por_crear or os.path.exists(ruta)):
                fallos.append(tp("modulos_carpeta_falta") % (nombre, p))
        for p in m["pruebas"]:
            ruta = _dentro(raiz, p)
            if ruta is None or not (por_crear or os.path.isfile(ruta)):
                fallos.append(tp("modulos_prueba_falta") % (nombre, p))
        ocupadas.append((nombre, [os.path.normcase(os.path.normpath(p)) for p in m["rutas"]]))
    pruebas = [(m["nombre"], {os.path.normcase(os.path.normpath(p)) for p in m["pruebas"]}) for m in modulos]
    for i, (a, de_a) in enumerate(pruebas):
        for b, de_b in pruebas[i + 1:]:
            if de_a & de_b:
                avisos.append(tp("modulos_pruebas_compartidas") % (a, b))
    for i, (a, rutas_a) in enumerate(ocupadas):
        for b, rutas_b in ocupadas[i + 1:]:
            if any(_se_pisan(x, y) for x in rutas_a for y in rutas_b):
                fallos.append(tp("modulos_dentro_de_otro") % (a, b))
    base = _ruta(str(cfg.get("modulos_raiz") or ""))
    if base:
        ruta_base = _dentro(raiz, base)
        if ruta_base is None or not os.path.isdir(ruta_base):
            fallos.append(tp("modulos_raiz_falta") % base)
        else:
            en_mapa = [r for _, rutas in ocupadas for r in rutas]
            for n in sorted(os.listdir(ruta_base)):
                if n.startswith((".", "__")) or not os.path.isdir(os.path.join(ruta_base, n)):
                    continue
                rel = base + "/" + n
                carpeta = os.path.normcase(os.path.normpath(rel))
                if not any(r == carpeta or r.startswith(carpeta + os.sep) for r in en_mapa):
                    fallos.append(tp("modulos_fuera_del_mapa") % rel)
    return fallos, avisos


def analizar(raiz, cfg):
    """Solo los fallos: es lo que mira la prueba."""
    return revisar(raiz, cfg)[0]


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    modulos = leer_mapa(RAIZ)
    if not modulos:
        print(tp("modulos_sin_mapa") % MAPA)
        return 0
    for m in modulos:
        print("- %s: %s" % (m["nombre"], ", ".join(m["rutas"]) or "-"))
    fallos, avisos = revisar(RAIZ, cargar_config())
    for f in fallos:
        print("  ! " + f)
    for a in avisos:
        print("  · " + a)
    if not fallos:
        print(tp("modulos_todo_cuadra"))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
