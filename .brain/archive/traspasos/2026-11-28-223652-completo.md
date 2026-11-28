# Traspaso completo del chat #62 (2026-11-28)

IA que lo escribe: Claude · IA que sigue: Claude (chat nuevo)

## Qué pasó en este chat
1. Entré con traspaso-in (venía del #61), me separé del chat padre con detach_session y conté el estado.
2. Darwin probó en dos PC: el nombre del dispositivo era **general** (el otro PC puso «Pc Patty» y el suyo también lo mostraba). Causa: en el servidor el nombre se guardaba en la carpeta de datos del servicio, común a todos los navegadores.
3. **v1.96.1:** en el servidor (`GET /api/dispositivo` devuelve `servidor: true`) el nombre vive en `localStorage` (`cv_dispositivo`) de cada navegador y no se propone el nombre del servidor. En local sigue en `~/.cerebro-vivo/dispositivo.json`. La acción `poner_dispositivo` del servidor queda sin uso desde la web en modo servidor (sigue en el código y probada). Desplegada con `desplegar_servidor.py` tras su «Sí, despliega»; comprobó que se ve «Estás en: Pc Darwin».
4. Darwin vio que al pulsar Clonar en Duoplanning salía la lista de todos los repos. **v1.96.2:** en `github(elegido)` (web.py) con `elegido` texto, `solo` oculta las demás filas; botón «Mostrar todos» (reusa `T.web_gh_filtro_todos`) las vuelve a enseñar y deja marcado solo el elegido; un fork/archivado elegido sigue visible. 1013 pruebas OK. **No desplegada.**

## Estado
- Versión 1.96.2, manifiesto regenerado, CAMBIOS.md anotado, línea en decisions.log.
- Sin verificar en navegador real: v1.96.2.
- Sin commit: v1.93.0 a v1.96.2 (ver traspaso corto).

## Descartado / lecciones
- Guardar el nombre en el servidor para «recordar cada PC» no vale: el servidor no distingue navegadores; hace falta algo del lado del navegador (localStorage) o una cookie por dispositivo. Fase 2 (marca dentro de `.git` de cada clon) es otra cosa y sigue pendiente.
- Nota: las pruebas dependen de que el manifiesto esté regenerado: tras tocar web.py fallan ~30 pruebas del kit hasta `python generar_manifiesto.py`.
