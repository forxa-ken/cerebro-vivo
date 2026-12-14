# P-001: revisión independiente de la spec 109 (módulos, v1.106.0)

- **Fecha:** 2026-12-14 · **Quién:** Claude (cerebro-vivo #81) · **Resultado:** apto con reparos; el 1 y el 2 piden decisión de Darwin.

## Qué se probó y cómo
Diff contra la spec 109, 987 pruebas OK (9 saltadas) y proyectos desechables: instalados con la 1.105.1, actualizados y migrados (completo en español y en inglés, y nivel medio). La regla y el mapa salen en su idioma, se añade `modulos_raiz`, la prueba del mapa llega y el nivel medio no recibe nada. Las 2 pruebas de secretos que fallan en esas carpetas ya fallaban con la 1.105.1 (no tienen Git).

## Hallazgos
- [x] (arreglado el 2026-12-14: marca «(por crear)»; 992 pruebas OK) 1. Apuntar un módulo antes de programarlo (lo pide la regla, R1 y R2) pone las pruebas en rojo: su carpeta y sus pruebas aún no existen (`modulos.py`, `analizar`; comprobado). Hueco de la spec: R4 exige que existan. Decide Darwin.
- [x] (arreglado el 2026-12-14: admite archivos; sin carpeta o sin pruebas solo avisa) 2. El mapa de un proyecto ya hecho y sin una carpeta por funcionalidad da rojo (archivo suelto, carpeta compartida o sin pruebas; comprobado), contra el §3 de la spec («solo se dibuja el mapa de lo que hay»). Fallar por «sin pruebas» o «sin carpeta» no lo pedía R4. Decide Darwin.
- [x] (arreglado el 2026-12-14 en `_fila`, con prueba) 3. Un `\|` dentro de una celda (p. ej. `str \| None` en la entrada) corre las columnas y da un fallo falso «no tiene pruebas» (`modulos.py`, `leer_mapa`; comprobado).
- [x] (arreglado el 2026-12-14: paso añadido en los dos idiomas) 4. R6 sin terminar: la skill `spec-antes-de-programar` no pide decir qué módulos toca. Desde un chat nacido de otro la app no deja editar `.claude`. Añadir, sangrado, antes del paso 2:
  - `SKILL.md`: «**Di qué módulos toca** (apartado «Módulos que toca»; si el proyecto no tiene `.brain/architecture/modulos.md`, se borra): cuáles cambian; si crea uno, su fila en el mapa con «(por crear)»; y si cambia la entrada de alguno, dicho aparte, porque afecta a quienes la usan.»
  - `SKILL.en.md`: «**Say which modules it touches** (section "Modules touched"; if the project has no `.brain/architecture/modulos.md`, delete it): which ones change; if it creates one, its row in the map with "(to be created)"; and whether the entry of any module changes, said separately, because it affects those who use it.»
- [x] (arreglado el 2026-12-14: dos módulos con el mismo archivo de pruebas dan aviso, no fallo) 5. «Sus propias pruebas» no se comprobaba.
