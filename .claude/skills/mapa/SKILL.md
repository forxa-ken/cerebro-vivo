---
name: mapa
description: Use when Darwin types /mapa or asks to see the map of the project (its modules and who uses whom).
---

# /mapa — el mapa de módulos del proyecto

Dibuja lo que dice `.brain/architecture/modulos.md`; no cambia código ni el mapa.

## Cómo (pasos)
1. Lanzar `python .brain/guardianes/mapa.py` (con `--abrir` para abrirlo en el navegador del ordenador).
2. Decir dónde quedó (`.brain/mapa/mapa.html`) y cuántos módulos tiene; si salen fallos o avisos, contarlos en llano. Si la app tiene navegador propio, enseñarlo ahí.
3. Si no hay mapa o la tabla está vacía, no inventarlo: ofrecer proponer el reparto en módulos (spec 109). Darwin lo aprueba antes de escribir la tabla, y no se mueve código.
4. El archivo no se sube a Git: se rehace cuando se quiera.
5. Spec 111: doble clic en una tarjeta entra en el módulo (sus archivos, sin abrirlos); la ficha trae specs y avance; la columna opcional «Zona» de `modulos.md` agrupa; una imagen en `.brain/architecture/mapa-imagenes/` sale en la ficha. El archivo enseña rutas reales: avisar antes de enviarlo.

## Error que evita (caso real)
- `/mapa` se pidió en un proyecto sin tabla de módulos: el programa no genera nada y hay que proponer antes el reparto, no dibujarlo de memoria.

## Dónde está en el repo
- `.claude/skills/mapa`, `.brain/guardianes/mapa.py`, `modulos.py`, specs 109, 110 y 111.

## Fuente
- Spec 110, D-003

## Usada
- Uso real: `python .brain/guardianes/medir.py --skills` (no se anota aquí) (creada el 2026-12-16)
