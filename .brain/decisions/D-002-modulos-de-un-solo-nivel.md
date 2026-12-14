# D-002 · Proyectos por módulos de un solo nivel

- **Fecha:** 2026-12-14 · **Estado:** vigente (arnés 1.106.0, spec 109)
- **Decisión:** los proyectos se dividen en módulos, uno por funcionalidad (no por función del código), con un mapa en `architecture/modulos.md`. Sin módulos dentro de módulos y sin subchats ni otra IA por módulo.
- **Por qué:** Darwin quiere aislar los errores para corregirlos con facilidad. Descartó los submódulos y el trabajo en paralelo para no volver a la fábrica (D-001).
- **Consecuencias:** la prueba del mapa comprueba carpetas y pruebas; que un módulo no toque el interior de otro solo lo mira quien revisa.
- **Relacionado:** spec 109, D-001.
