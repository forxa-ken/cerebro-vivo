# Spec 098: web local con tres columnas (índice, subíndice, contenido)

- **Estado:** **APROBADA por Darwin el 2026-11-28** (con las dos propuestas por defecto: columnas apiladas en ventana pequeña; en Nube, ficha del repo + botón clonar). **Implementada en v1.82.0 (2026-11-28)**, 914 pruebas en verde y recorrida en pantalla (Cerebro, Proyectos, Disco, Nube); falta que Darwin la pruebe.
- **Fecha:** 2026-11-28
- **Origen:** Darwin: «tenemos un problema de legibilidad en el sitio web» y dos bocetos propios (chat #54).
- **Se apoya en:** spec 090 (web local) y spec 097 (proyectos de GitHub, clonado, selector de carpetas).

## 1. Objetivo
Que cada cosa tenga un sitio fijo en la web local y se vea de un vistazo dónde se está y qué se lee. Hoy la barra superior, la barra de secciones, el panel lateral y el cuerpo cambian de forma según la pantalla; el boceto de Darwin lo ordena siempre igual.

## 2. Diseño (según los bocetos de Darwin)
**Estructura común:** título «Cerebro» arriba; debajo, dos botones de modo: **Cerebro** y **Proyectos** (el activo se ve pulsado).

**Estilo de índice (decidido por Darwin, 2026-11-28): como Obsidian.** Un solo árbol por columna: al pulsar un elemento se despliega **dentro de la misma columna** lo que contiene (carpetas, documentos). Por eso el modo Cerebro no necesita columna de subíndice.

**Modo Cerebro (boceto 3, dos columnas):**
- Columna 1: arriba el cuadro de **búsqueda**; debajo el índice del cerebro en árbol (Inicio, decisiones, lecciones, specs, biblioteca, respuestas, medir), cada sección con sus documentos desplegables dentro.
- Columna 2 (ancha): el documento abierto.

**Modo Proyectos (boceto 4, tres columnas)**, con la franja «Mis Proyectos» bajo los botones de modo:
- Columna 1: dos botones, **Disco** y **Nube**. Debajo, el bloque «Añadir directorio» con el botón **Cargar** (el actual «Buscar carpeta…»), y debajo el índice de proyectos.
  - **Disco:** los proyectos que ya están en este ordenador.
  - **Nube:** lo que está en GitHub y **todavía no está clonado** en este dispositivo (con su «ver» y el clonado de la spec 097). Al clonar, el proyecto pasa a Disco.
- El índice (columna 1) es **solo la lista de proyectos**; elegir uno no despliega nada ahí.
- Columna 2: arriba el cuadro de **búsqueda**; debajo el subíndice: **el contenido del proyecto elegido en árbol estilo Obsidian** (aclarado por Darwin, 2026-11-28): resumen, pendientes, actualizar, instalar, tareas y los documentos de su `.brain/`, cada carpeta desplegable dentro de la misma columna.
- Columna 3 (ancha): contenido.

## 3. En alcance
- [ ] Reorganizar la interfaz de `web.py` en las tres columnas, para ambos modos.
- [ ] Reutilizar lo que ya existe sin cambiar su comportamiento: lectura de documentos, buscador, vista previa de repos, clonado y borrado de clones con confirmación, selector de carpetas, simulaciones.
- [ ] Textos nuevos en español e inglés (`textos.py`), incluidos «Disco», «Nube», «Añadir directorio», «Cargar», «Mis Proyectos».
- [ ] Pruebas de `tests/test_web.py` actualizadas a la nueva estructura.

## 4. Fuera de alcance
- No tocar la API ni las reglas de seguridad de la web (origen, token anti-falsificación, escucha solo local).
- No añadir funciones nuevas (el árbol de archivos de proyectos locales, fase B, es otra tarea).
- No cambiar colores ni tipografía salvo lo que exija el relieve ya hecho; si la legibilidad exige más, se pide a Darwin.
- No empezar la fase 4 de la spec 097. No subir nada a GitHub.

## 5. Preguntas abiertas para Darwin
Respondidas por Darwin (2026-11-28):
1. Índice en árbol estilo Obsidian, que se despliega por dentro (ahorra la columna de subíndice en Cerebro). **Resuelta.**
2. Nube = lo que está en GitHub sin clonar en el dispositivo. **Resuelta.**
3. Pantalla estrecha: no entendió la pregunta. Se decide por defecto (propuesta, Darwin puede cambiarla): en una ventana pequeña las columnas pasan una debajo de otra en vez de quedar apretadas. **Pendiente de su visto bueno.**
4. La búsqueda va dentro del boceto: encima del índice en Cerebro y encima del subíndice en Proyectos. **Resuelta por los bocetos.**

Duda que queda: en Nube, antes de clonar, ¿qué muestra la columna 2? Propuesta: solo la ficha del repo (descripción, última actualización) y el botón de clonar, porque sin clonar no hay documentos que leer.

## 6. Plan de implementación (tras aprobación)
1. Cambiar el HTML y el CSS base: cabecera, botones de modo, rejilla de tres columnas.
2. Adaptar las funciones de la página (`carpeta`, `inicio`, `ficha`, `proyectos`) para pintar en la columna que toca.
3. Añadir Disco/Nube y el bloque «Añadir directorio».
4. Textos es/en, subir `VERSION`, `CAMBIOS.md`, `manifiesto.json`.

## 7. Plan de verificación
- `python -m unittest discover tests` en verde.
- Manual (lo hace Darwin): abrir `abrir_web.bat`; recorrer Cerebro y Proyectos; Disco y Nube; abrir Lecciones sin cuelgue; comparar con sus bocetos.
- Lo no probado en pantalla se dice como no probado.

## 8. Cierre
- [ ] Spec aprobada por Darwin antes de programar
- [ ] Preguntas abiertas respondidas
- [ ] Línea añadida a `.brain/decisions.log`
