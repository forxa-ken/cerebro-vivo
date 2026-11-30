# Spec 094: `/sincronizar up`, subir antes de irse (pareja de `/sincronizar down`)

- **Estado:** implementada en v1.101.0. Falta que Darwin la pruebe (subir en casa, bajar en el otro ordenador).
- **Fecha:** 2026-11-30
- **Origen:** Darwin: «¿no tendría que ser sincronizar up y sincronizar down?» (trabaja en dos ordenadores).

## 1. Qué hace
- `sincronizar.py up` (skill `/sincronizar up`): `git fetch`; si GitHub tiene cambios que aquí no están, **no sube** y manda a bajar primero.
- Si hay archivos sin commitear y no se da `--mensaje`, sale con código 2 y los lista; con `--mensaje "..."` hace `git add -A` (lo ignorado por git no entra), commit y `git push`. Nunca `--force`.
- `--simular` cuenta lo que haría. `down` (o sin palabra) sigue igual que en la spec 093.

## 2. Regla 9
- Escribir `/sincronizar up` es la orden expresa de subir. Commitear archivos sueltos requiere además el «sí» de Darwin tras ver la lista (lo hace la skill, no el script).

## 3. Fuera de alcance
- No hace `merge`, `rebase`, `stash` ni `reset`; rama separada = se para y se explica.

## 4. Pruebas
- `tests/test_sincronizar.py`: sube commits, nada que subir, sucio sin mensaje (código 2), sucio con mensaje, simular, GitHub con novedades, sin remoto; paridad es/en.
