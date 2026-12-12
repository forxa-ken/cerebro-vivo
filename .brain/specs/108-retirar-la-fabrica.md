# Spec 108: retirar la fábrica y dejar los revisores sueltos

- **Estado:** implementada (v1.105.0, 2026-12-12; aprobada por Darwin el 2026-12-12). Sin probar en un proyecto real.
- **Fecha:** 2026-12-12

## 1. Objetivo
Quitar del arnés el modo fábrica (directora que no programa): encarece y alarga sin ventaja demostrada (Guild Control Forever: 12 h y 6 M de tokens; nunca se comparó con el modo normal). Conservar lo que mejora la calidad sin montar una fábrica.

## 2. En alcance
- [x] R1. Retirar las skills `fabrica`, `directora-de-fabrica` y `revisor-de-spec` (0 usos; depende entera de la fábrica).
- [x] R2. Retirar `fabrica.py`, `PLANTILLAS_FABRICA` y `CARTA_EJECUTORA` (es/en) y sus pruebas.
- [x] R3. Quitar las menciones en `arranque.py`, `longitud.py`, `medir.py` (`--fabrica`), `web.py`, `textos.py`, `guardianes.json`, `instalar.py`, manuales y demás skills.
- [x] R4. `revisor-independiente`, `prueba-de-uso-real` y `revisor-de-consumo` quedan sueltas (es/en): sin directora, sin `fabrica.py` y con la evidencia en `.brain/evidencia/`. La prueba de uso real incluye su plantilla dentro de la skill.
- [x] R5. Versión 1.105.0, `CAMBIOS.md` y manifiesto: lo retirado entra en `retirados` y el actualizador lo quita de cada proyecto (lo modificado a mano no se toca).
- [x] R6. Memoria: ficha de decisión; cerrar como descartados los pendientes 54, 56, 57, 59, 60 y 62 y la spec 105; ajustar 67 y 73.

## 3. Fuera de alcance
- Los datos de cada proyecto (`.brain/fabrica/`) no se borran.
- No se actualiza ningún proyecto, no se sube a GitHub, no se toca la página pública ni el ZIP de Mac.
- No se borran las specs antiguas de la fábrica: son historia.

## 4. Lo que se pierde
- Las comprobaciones automáticas de alcance (`alcance`) y de evidencia (`entregar`): los revisores las hacen leyendo, sin guardián que lo fuerce.
- `empresa-virtual-sim` y `vmware-automatizacion-fase6` tienen la fábrica encendida: al actualizarlos pasan a trabajar en modo normal.

## 5. Verificación
- `python -m unittest discover tests` en verde.
- Simular la actualización en un proyecto con la fábrica encendida (`actualizar.py RUTA --simular`) y comprobar que lista lo retirado.

## 6. Cierre
- [x] Spec aprobada por Darwin antes de programar
- [ ] Línea en `decisions.log`
