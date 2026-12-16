# Spec 110: mapa interactivo de los módulos de cada proyecto

- **Estado:** **implementada (v1.107.0, 2026-12-15)**, aprobada por Darwin el 2026-12-15 con las tres recomendaciones de §7. Falta la prueba de Darwin en un proyecto real.
- **Fecha:** 2026-12-15
- **Origen:** Darwin vio el video «Hice un NIVEL de BACKROOMS» (canal Maximus), donde sale un artefacto de Claude: un «Mapamundi» interactivo con tarjetas, líneas entre ellas, buscador y una ficha lateral. Pidió (2026-12-15): «quiero poder construir mapas como ese de cada proyecto». Decidió (2026-12-15) que el mapa lo dibuje el arnés solo, a partir de los módulos de cada proyecto (spec 109), y no como artefacto pedido a mano proyecto por proyecto.

## 1. Objetivo
Un comando del arnés que lea el mapa de módulos de un proyecto (`.brain/architecture/modulos.md`, spec 109) y genere **una página web interactiva en un solo archivo**, que Darwin abre en el navegador de su PC para ver cómo está hecho el proyecto sin leer código.

Qué se ve (copia de lo bueno del video):
- Una **tarjeta por módulo** y **líneas** de «quién usa a quién» (la columna «Usa» del mapa). Los módulos que no usan a nadie van en una columna y los que dependen de ellos en la siguiente.
- **Arrastrar** el mapa, **ampliar** con la rueda, botones `+`, `−` y «ver todo».
- **Buscador** de módulos (por nombre o por lo que hace).
- Al pasar el ratón por una tarjeta se resaltan sus líneas y se atenúa el resto.
- Al pulsar una tarjeta, **ficha a la derecha**: qué hace, carpeta, entrada (cómo la usan los demás), a quién usa y quién la usa (pulsables para saltar), sus pruebas y su estado.
- **Estado por color**, sacado solo de lo que ya comprueba el guardián de módulos: completo, sin pruebas, sin carpeta propia (código mezclado) o «(por crear)».
- **Leyenda** de colores y de tipos de línea.

Por qué un archivo del arnés y no un artefacto: se genera sin gastar cupo de Claude, sale igual en todos los proyectos, se rehace en un segundo cuando cambia el mapa y llega a cada proyecto con la actualización del arnés.

## 2. En alcance
- [x] **R1. Ampliar `leer_mapa` en `modulos.py`.** Hoy devuelve nombre, rutas, pruebas y «por crear». Se le añaden `que_hace`, `entrada` y `usa` (lista de nombres), **sin cambiar ni quitar lo que ya devuelve**, para que el guardián y su prueba no se enteren.
- [x] **R2. Herramienta nueva `.brain/guardianes/mapa.py`** (solo librería estándar, como `diapositivas.py`):
  - `python .brain/guardianes/mapa.py` escribe `.brain/mapa/mapa.html` y dice dónde; con `--abrir` lo abre en el navegador.
  - Sin `modulos.md` o con la tabla vacía **no genera nada**: dice «este proyecto aún no tiene mapa de módulos; pide a la IA que lo proponga» y sale sin error.
  - Distribución en capas reutilizando `_capas` de `diagramas.py` (que ya aguanta ciclos). Una dependencia circular se dibuja con línea discontinua y se avisa en la ficha.
  - Un nombre de «Usa» que no es un módulo del mapa se dibuja como tarjeta punteada «fuera del mapa» y sale en la lista de avisos; no es un fallo.
  - Estado de cada módulo reutilizando lo que ya calcula `modulos.revisar` (no se duplica la lógica).
  - Más de 40 módulos: se genera igual, pero el aviso dice que quizá conviene partir el proyecto.
- [x] **R3. La página es un solo archivo sin dependencias:** HTML, CSS y JavaScript dentro, sin descargar nada de internet (sin CDN, sin fuentes externas, sin imágenes remotas) y con política de contenido que prohíbe cualquier petición de red (`default-src 'none'`). Funciona sin conexión.
- [x] **R4. Seguridad del contenido.** El texto del mapa lo escribe una IA o una persona: se mete en la página como **texto** (nunca como HTML) y los datos incrustados escapan `</` para que ninguna celda pueda cerrar la etiqueta de script. Hay prueba para eso (una celda con `<script>` y `</script>`).
- [x] **R5. Idioma:** los textos de la página y los mensajes del comando salen en el idioma del proyecto (es/en) desde `textos.py`; la prueba de paridad los vigila.
- [x] **R6. Comando y skill `/mapa`** (skill `mapa`, es/en): «Use when Darwin types /mapa or asks to see the map of the project». Lanza el comando, dice dónde quedó el archivo y, si el proyecto no tiene mapa, ofrece pedir el reparto de módulos (spec 109) en vez de inventarlo.
- [x] **R7. Llega a los proyectos de nivel completo** por `actualizar_arnes.py` (entra en `manifiesto.json`) y el instalador. `.brain/mapa/` va al `.gitignore` de los proyectos y de este repo, porque el archivo se regenera y no debe subirse a GitHub.
- [x] **R8. Documentación y cierre del arnés:** un párrafo en `CEREBRO_VIVO.md` (es/en) junto al de módulos; `VERSION` nueva, `CAMBIOS.md`, `python generar_manifiesto.py`, `python -m unittest discover tests` en verde y ficha `D-003` (mapa generado por el arnés y no por artefacto: por qué).

## 3. Fuera de alcance
- **Que el mapa se rellene solo leyendo el código.** Solo dibuja lo que dice `modulos.md`; si la tabla miente, el mapa miente (lo mismo que ya pasa con la spec 109).
- **Editar desde el mapa** (cambiar módulos, aprobar). Es solo lectura.
- **Fase 2, si Darwin la pide tras probar la fase 1:** colorear por avance (hecho, por programar, esperando prueba) y mostrar en la ficha las specs y pendientes que citan ese módulo, leyendo «Módulos que toca» de las specs y `pendientes.md`.
- **Fase 3, también después:** meter el mapa en la web local del cerebro (spec 090, que ya preveía un grafo) con un botón por proyecto registrado, y un modo `--proyecto RUTA` para dibujar el de otro proyecto sin entrar en él.
- **Publicarlo como artefacto de Claude** o en la página pública. El archivo es autónomo y se podría pasar a un artefacto, pero **no está probado** y no entra aquí.
- Proyectos de nivel ligero o medio (no tienen mapa de módulos).
- No se actualiza ningún proyecto, no se sube a GitHub, no se toca la página pública ni el ZIP de Mac.

## 4. Módulos que toca
Este repo (cerebro-vivo) **no tiene `modulos.md`**; se anota para dejar constancia:
- **Cambian:** `modulos.py` (R1, solo añade campos), `textos.py` (mensajes nuevos), `actualizar_arnes.py` e instalador (solo la lista de archivos que reparten y el `.gitignore`).
- **Nuevo:** `mapa.py` (R2).
- **Reutiliza sin cambiar:** `diagramas._capas`.
- **¿Cambia la entrada de algún módulo?** No: `leer_mapa` conserva todo lo que devolvía.

## 5. Riesgos
- **Mapa vacío = herramienta inútil.** Hoy ningún proyecto tiene la tabla rellena (el punto 76 de pendientes espera tu prueba de módulos). El mapa gana valor cuando haya tablas reales; por eso la prueba de Darwin sirve a las dos specs a la vez.
- **«Usa» mal rellenado.** Si la IA olvida una dependencia, falta una línea. Se puede añadir después un aviso en el guardián de módulos; no entra aquí.
- **Aspecto distinto del video.** El del video lo diseñó Claude a medida para un juego; este es genérico. Se parecerá en lo que hace, no en el dibujo.
- **Distribución automática de tarjetas:** con muchos módulos muy conectados puede quedar apretada. Mitigación: ampliar, buscar y el aviso de R2; se mira en la prueba de uso real.
- **Contenido de la tabla incrustado en una página:** cubierto por R3 y R4.

## 6. Verificación
- `python -m unittest discover tests` en verde, con pruebas nuevas: sin mapa y mapa vacío (no genera, sin error); dos módulos con dependencia (el archivo contiene ambas tarjetas y la línea); ciclo; nombre desconocido en «Usa»; celda con `<script>` y `</script>` (no aparece como etiqueta); archivo sin ninguna dirección `http`; paridad es/en; `leer_mapa` sigue devolviendo lo de antes.
- **Prueba de uso real** (skill `prueba-de-uso-real`, con capturas guardadas): generar el mapa de una copia temporal de un proyecto con módulos de prueba, abrirlo en el navegador de la app y comprobar arrastrar, ampliar, buscar, pasar el ratón, ficha y leyenda. Lo no comprobado se dice.
- **Prueba de Darwin:** en un proyecto real con el mapa de módulos aprobado, lanzar `/mapa` y decir si el dibujo ayuda a entender el proyecto.

## 7. Preguntas resueltas (Darwin aprobó las recomendaciones, 2026-12-15)
1. `.brain/mapa/` fuera de Git: **sí** (se regenera y no aporta nada en GitHub).
2. Fase 2 (avance y specs por módulo): **tras la prueba de Darwin de la fase 1**.
3. Nombre del comando: **`/mapa`**.

## 8. Cierre
- [x] Spec aprobada por Darwin antes de programar (2026-12-15)
- [x] Línea en `decisions.log` y ficha `D-003`
- [x] Punto 77 en `pendientes.md` («Esperando tu prueba»)
- [x] Skill `mapa` (es/en) en `.claude/skills/mapa/` y manifiesto regenerado (2026-12-16)
