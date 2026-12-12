# Spec 108: lo que falta dentro de `.claude/` (la sesión #77 no puede editarlo)

Lo debe aplicar un chat abierto por Darwin directamente en esta carpeta.

> **APLICADO el 2026-12-12 (chat #78):** pasos 1 a 6 hechos; v1.105.0, 970 pruebas OK, simulación de `empresa-virtual-sim` correcta. Queda en `pendientes.md`, punto 75.

1. Copiar cada `NOMBRE.md` de aquí a `.claude/skills/NOMBRE/SKILL.md`, y cada `NOMBRE.en.md` a `.claude/skills/NOMBRE/SKILL.en.md` (revisor-independiente, prueba-de-uso-real, revisor-de-consumo).
2. `auditor/SKILL.md` y `SKILL.en.md`: en el paso 1, el modo `spec` es «cierre de spec» (sin «de la fábrica», sin encargos ni directora); en el paso 7, quitar «o un encargo de la fábrica». En la línea 8, quitar «sin fábrica».
3. `colabora/SKILL.md` y `SKILL.en.md`, paso 5: dejar solo «No abre ningún chat nuevo.» / «It opens no new chat.»
4. `seguridad-en-sistemas-reales/SKILL.md` y `SKILL.en.md`, paso 7: quitar el paréntesis sobre la fábrica de IA.
5. `python .brain/guardianes/medir.py --skills` no hace falta; sí revisar la tabla de skills si el proyecto la tiene.
6. Después: `VERSION` 1.105.0, línea en `CAMBIOS.md`, `python generar_manifiesto.py`, pruebas, simular `python actualizar.py RUTA --simular` en `empresa-virtual-sim`, y cerrar la memoria (ficha de decisión; pendientes 54, 56, 57, 59, 60, 62 y spec 105 descartados; ajustar 67 y 73).

Ya hecho fuera de `.claude/`: guardián, plantillas, pruebas, código, textos, manuales CEREBRO_VIVO e índice `.brain/experiencia/indice.md`. `manifiesto.json` se deja sin regenerar a propósito: así nadie puede actualizar un proyecto a medias (por eso las pruebas del manifiesto salen en rojo hasta el paso 6). Al simular sobre `empresa-virtual-sim` salen 11 retirados; ese proyecto tiene cambios sin confirmar. Las skills `fabrica`, `directora-de-fabrica` y `revisor-de-spec` ya se borraron con `git rm` (sin commit).
