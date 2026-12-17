---
name: mapa
description: Use when Darwin types /mapa or asks to see the map of the project (its modules and who uses whom).
---

# /mapa — the project's module map

Draws what `.brain/architecture/modulos.md` says; it changes neither code nor the map.

## How (steps)
1. Run `python .brain/guardianes/mapa.py` (with `--abrir` to open it in the computer's browser).
2. Say where it is (`.brain/mapa/mapa.html`) and how many modules it has; if there are failures or warnings, tell them in plain words. If the app has its own browser, show it there.
3. If there is no map or the table is empty, do not invent one: offer to propose the split into modules (spec 109). Darwin approves it before the table is written, and no code is moved.
4. The file is not pushed to Git: it is rebuilt whenever wanted.
5. Spec 111: double-click a card to enter the module (its files, without opening them); the sheet carries specs and progress; the optional "Zone" column of `modulos.md` groups cards; an image in `.brain/architecture/mapa-imagenes/` shows in the sheet. The file shows real paths: warn before sending it.

## Error it prevents (real case)
- `/mapa` was asked in a project without a module table: the program generates nothing, and the split has to be proposed first, not drawn from memory.

## Where it lives in the repo
- `.claude/skills/mapa`, `.brain/guardianes/mapa.py`, `modulos.py`, specs 109, 110 and 111.

## Source
- Spec 110, D-003

## Used
- Real use: `python .brain/guardianes/medir.py --skills` (not logged here) (created on 2026-12-16)
