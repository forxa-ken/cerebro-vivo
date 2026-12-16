# D-003 · El mapa del proyecto lo genera el arnés, no un artefacto de Claude

- **Fecha:** 2026-12-15 · **Estado:** vigente (arnés 1.107.0, spec 110)
- **Decisión:** el mapa interactivo de módulos lo dibuja `mapa.py` a partir de `modulos.md` y queda en `.brain/mapa/mapa.html`, un archivo local sin red; no se pide como artefacto de Claude proyecto por proyecto.
- **Por qué:** se genera sin gastar cupo de Claude, sale igual en todos los proyectos, se rehace en un segundo cuando cambia la tabla y llega a cada proyecto con la actualización del arnés. Darwin lo pidió tras ver un artefacto parecido en un video.
- **Consecuencias:** el mapa solo es tan bueno como la tabla de módulos (si miente, miente). No se sube a Git (`.brain/mapa/` ignorada). Fase 2 (avance y specs por módulo) solo tras la prueba de Darwin.
- **Relacionado:** spec 110, D-002.
