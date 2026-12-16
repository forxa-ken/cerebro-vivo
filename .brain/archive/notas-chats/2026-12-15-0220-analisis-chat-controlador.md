# Nota de análisis «chat controlador» (2026-12-15)
- Tarea: qué implica que el chat principal solo reparta y cada tarea vaya a otro chat. Solo análisis; nada programado.
- Recomendación (sin decidir): probarlo sin código en un proyecto (no en el arnés), un chat de tarea a la vez, y medir con `medir.py --comparar`; si convence, spec.
- Proyectos de Claude (nube): los guardianes no corren, pide GitHub y sube ramas (regla 9). Fuente: https://code.claude.com/docs/en/claude-projects
- Si se programa: `arranque.py` archiva traspaso y notas en cualquier chat (un hijo se los quita al principal); chats hijos bloqueados en `.claude`; choques en VERSION, CAMBIOS.md, manifiesto, `decisions.log`, `pendientes.md`.
- Relacionado: D-001, D-002, spec 109 (§3: medir antes), `/colabora`.
