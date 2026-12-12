# D-001 · Retirar la fábrica y dejar los revisores sueltos

- **Fecha:** 2026-12-12 · **Estado:** vigente (arnés 1.105.0, spec 108)
- **Decisión:** sale del arnés el modo fábrica (directora que no programa): skills `fabrica`, `directora-de-fabrica` y `revisor-de-spec`, guardián `fabrica.py`, `PLANTILLAS_FABRICA` y `CARTA_EJECUTORA`. Quedan sueltas `revisor-independiente`, `prueba-de-uso-real` y `revisor-de-consumo`, con la evidencia en `.brain/evidencia/`.
- **Por qué:** encarecía y alargaba el trabajo sin ventaja demostrada (Guild Control Forever: 12 h y 6 M de tokens para un resultado que nunca se comparó con el modo normal). Lo que da calidad son los revisores, y funcionan sin fábrica.
- **Consecuencias:** se pierden las comprobaciones automáticas de alcance y de evidencia (ahora las hace el revisor leyendo). Los proyectos con la fábrica encendida (`empresa-virtual-sim`, `vmware-automatizacion-fase6`) pasan a modo normal al actualizarse; sus datos de `.brain/fabrica/` no se borran. Se descartan los pendientes 54, 56, 57, 59, 60 y 62 y la spec 105.
- **Relacionado:** spec 108; specs 035, 050, 088 y 089 (historia).
