# Spec 111: mapa de módulos, versión 2 (entrar en cada módulo y ficha más rica)

- **Estado:** **aprobada por Darwin el 2026-12-17**, con las cuatro recomendaciones de §8. **Programada en la v1.108.0 (2026-12-17)**, pendiente de su prueba.
- **Fecha:** 2026-12-17
- **Origen:** Darwin probó el mapa de la spec 110 (v1.107.0) y lo dio por bueno, pero dijo que el del video «se ve más espectacular» y que le gustaría «meterse en cada parte». Esta spec es la **fase 2** que la spec 110 dejó anotada (§3), ampliada con lo que se vio al revisar de nuevo el video (minutos 5:00 a 7:12).

## 1. Qué tiene el mapa del video que el nuestro no tiene
Visto en las capturas (no se vio ninguna entrada a un mapa aparte; lo que hace es acercarse, pasar el ratón y elegir):
- ficha con **foto** del juego y su pie, **insignias** de color (peligro, clase, «en el juego») y notas escritas por su autor;
- tarjetas con un **resumen por dentro** al acercarse (un mini plano);
- varios **tipos de línea** y una leyenda que los explica;
- niveles **agrupados en zonas** (Frontrooms / Backrooms, un círculo grande con sus subniveles) y una **pista** escrita en pantalla sobre cómo moverse.

## 2. Objetivo
Que el mapa de módulos deje de ser solo un dibujo y se pueda **entrar** en cada módulo para ver qué hay dentro y cómo va, con una ficha más rica y un aspecto más cuidado. Sigue siendo un solo archivo, sin red, generado por el arnés.

**Regla que se mantiene (spec 109, orden de Darwin):** no hay módulos dentro de módulos. «Entrar» enseña los **archivos** del módulo, no submódulos.

## 3. En alcance
- [x] **R1. Entrar en un módulo.** Con doble clic en la tarjeta, o con el botón «Entrar» de la ficha, la vista pasa al interior de ese módulo: sus archivos agrupados en **código, pruebas y otros**, cada uno con su ruta, tamaño y fecha de modificación. Pulsar un archivo muestra su ficha. Botón «Volver» y ruta de migas (`proyecto › módulo`). Los archivos se leen al generar el mapa, **sin abrir su contenido** (solo nombre, tamaño y fecha). Se ignoran `__pycache__`, `.git`, `node_modules`, entornos virtuales y los archivos que `secretos.py` ya trata como secretos (`.env`, claves). Topes: 200 archivos por módulo y 5000 en total; pasado el tope se cuenta, no se lista, y se avisa.
- [x] **R2. Resumen dentro de la tarjeta al acercarse** (el «mini plano» del video): al ampliar, la tarjeta enseña cuántos archivos de código y cuántas pruebas tiene y cuándo se tocó por última vez.
- [x] **R3. Ficha más rica.** Además de lo que ya tiene: **specs que lo tocan** (las que lo nombran en su apartado «Módulos que toca») y **puntos de `pendientes.md`** que citan esas specs. Solo coincidencias exactas del nombre del módulo; lo que no coincida no se inventa.
- [x] **R4. Insignias de avance** en la tarjeta y en la ficha, sacadas de `pendientes.md`: «Falta programar», «Esperando tu prueba» o «Al día». Si el proyecto no tiene ese formato de pendientes, no se muestra nada.
- [x] **R5. Zonas (opcional).** Séptima columna **opcional** «Zona» en `modulos.md` (por ejemplo «Memoria», «Web»). Si existe, las tarjetas se agrupan en recuadros con título; si no existe, el mapa sale como hoy. `leer_mapa` devuelve la clave `zona` (vacía si no hay columna) sin cambiar lo demás, y la prueba de la spec 109 sigue en verde sin tocarse.
- [x] **R6. Foto opcional por módulo.** Si existe `.brain/architecture/mapa-imagenes/<nombre-del-módulo>.png|jpg|webp`, se incrusta en la ficha con su pie (nombre y fecha del archivo). Tope: 300 KB por imagen y 3 MB en total (se avisa si se pasa). Solo se aceptan esos tres formatos, comprobados por su cabecera; **SVG no**, porque puede llevar código. La carpeta está fuera de `.brain/mapa/` (que va al `.gitignore`) para que las fotos sí se guarden en Git.
- [x] **R7. Pistas y leyenda.** Frase fija en pantalla («arrastra para moverte · rueda para acercarte · pasa el ratón por un módulo para ver sus hilos · doble clic para entrar») y la leyenda con las insignias nuevas.
- [x] **R8. Idiomas, seguridad y cierre.** Textos nuevos en `textos.py` (es/en) y paridad en verde; plantilla `modulos.md` y `.en.md` con la columna «Zona» explicada como opcional; párrafo en `CEREBRO_VIVO.md` (es/en); todo lo que se incrusta sigue escapado (nombres de archivo, notas, pies de foto), con la política de contenido sin red y solo `img-src data:`; `VERSION`, `CAMBIOS.md`, `python generar_manifiesto.py`, `python -m unittest discover tests` en verde.

## 4. Fuera de alcance
- **Módulos dentro de módulos** y **funciones** en el mapa (spec 109).
- **Dependencias reales entre archivos** (qué archivo importa a cuál): daría un mapa mucho más espectacular, pero hay que leer código y cambia con cada lenguaje. Si Darwin lo quiere, spec aparte.
- **Abrir o editar archivos desde el mapa**, y cualquier cosa que escriba en el proyecto: sigue siendo solo lectura.
- **Fase 3** (meter el mapa en la web local del cerebro con botón por proyecto) y publicarlo como artefacto de Claude.
- No se actualiza ningún proyecto, no se sube a GitHub, no se toca la página pública ni el ZIP de Mac.

## 5. Módulos que toca
Mapa en `.brain/architecture/modulos.md` (cerebro-vivo ya lo tiene):
- **Cambian:** **Dibujar** (`mapa.py`, `modulos.py`), **Idiomas** (`textos.py`) y **Repartir el arnés** (solo las plantillas de `modulos.md` y la lista de archivos del manifiesto).
- **Módulo nuevo:** ninguno.
- **¿Cambia la entrada de algún módulo?** `leer_mapa` gana la clave `zona`; conserva todo lo que devolvía y nadie más la usa.

## 6. Riesgos
- **Peso de la página:** muchos módulos con muchos archivos hacen un HTML grande. Por eso los topes de R1 y R6; el interior se dibuja solo al entrar, no al abrir el mapa.
- **El archivo enseña rutas reales del proyecto.** Queda fuera de Git (`.brain/mapa/`), pero conviene no enviarlo a nadie sin mirarlo. Se avisa en la pista final del mapa.
- **Specs y pendientes por nombre:** si un módulo se llama con otra palabra en la spec, no sale. Es una limitación honesta; el aviso lo dice y no se adivina.
- **El mapa puede mentir si la tabla miente** (igual que en la spec 110).
- **Menos espectacular que el del video:** el suyo está hecho a medida con un diseñador (Claude) para un solo juego; este es genérico y se parecerá en lo que permite hacer, no en cada detalle del dibujo.

## 7. Verificación
- `python -m unittest discover tests` en verde, con pruebas nuevas: interior con archivos, pruebas y «otros»; se ignoran `__pycache__` y archivos de secretos; topes por módulo y total; nada se lee del contenido; specs y pendientes por coincidencia exacta; insignias con y sin formato de pendientes; columna «Zona» presente y ausente (la prueba de la spec 109 intacta); foto aceptada, SVG rechazado, imagen demasiado grande rechazada; nombre de archivo con `<script>` escapado; la página sigue sin ninguna dirección `http`; paridad es/en.
- **Prueba de uso real** (skill `prueba-de-uso-real`, capturas guardadas): abrir el mapa de cerebro-vivo en el navegador de la app y comprobar entrar, volver, migas, resumen al acercarse, ficha con specs, insignias y zonas; con una foto de prueba. Lo no comprobado se dice.
- **Prueba de Darwin:** abrir el mapa de cerebro-vivo, entrar en un módulo y decir si ahora se parece a lo que vio en el video.

## 8. Preguntas resueltas (Darwin aprobó las recomendaciones, 2026-12-17)
1. «Entrar» enseña archivos y pruebas, sin submódulos: **sí**.
2. Foto opcional por módulo: **sí**.
3. Columna «Zona» opcional en la tabla de módulos: **sí**.
4. Dependencias reales entre archivos: **en otra spec después**, solo si tras probar esta se echan en falta.

## 9. Cierre
- [x] Spec aprobada por Darwin antes de programar (2026-12-17)
- [ ] Línea en `decisions.log`
- [x] Punto en `pendientes.md` («Esperando tu prueba») al quedar implementada (punto 78)
