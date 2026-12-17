# Método «Cerebro Vivo»

> Método de trabajo para construir un proyecto de software con una IA (Claude, Gemini u otra) **sin que se pierda el contexto entre chats y gastando pocos tokens**. Nació en LoboHook (2026) y está escrito para copiarlo a otros proyectos.
> Fuentes consultadas: Lee, Yoonho et al., *Meta-Harness* (arXiv:2603.28052, Stanford, 2026); Databricks, *Omnigent* (2026); Nygard, Fowler, Microsoft, Red Hat y AWS sobre los registros de decisiones (ADR); GitHub (Microsoft), *Spec Kit* (`github/spec-kit`, agosto de 2025) y *Spec-Driven Development*, origen de la «constitución» (`constitution.md`); Delimarsky, Den, GitHub Blog, 2-9-2025; Cusumano, Michael A., *Japan's Software Factories* (1991) y Greenfield y Short, *Software Factories* (2004), sobre la «fábrica de software». Lista completa con enlaces en el README. La implementación es propia, centrada en el trabajo colaborativo entre agentes de IA y la persistencia del contexto entre chats.
> Para usarlo: copia este archivo al proyecto nuevo y dile a la IA: *«Aplica el método Cerebro Vivo de `CEREBRO_VIVO.md`: crea la estructura y trabaja con sus reglas.»*

---

## 1. La idea en una frase
La IA **no recuerda** lo que pasó en chats anteriores. Así que la memoria del proyecto vive en **archivos**, ordenados para que la IA lea poco al empezar y solo busque el detalle cuando lo necesite. *La verdad está en el código y en estos archivos, no en la conversación.*

## 2. Los cinco principios
1. **Índice primero, detalle después.** Al empezar se lee un índice corto; el detalle solo se abre si hace falta.
2. **Cada cosa en su sitio.** Reglas, tareas pendientes, tareas hechas, decisiones y especificaciones van en archivos distintos.
3. **Cerrar es parte de trabajar.** Una tarea no está terminada hasta que se actualiza la memoria (registro, pendientes, índice).
4. **Lo hecho sale de la vista.** Lo terminado se archiva con un índice; lo pendiente queda siempre corto.
5. **El «porqué» se guarda.** Una decisión sin su razón se vuelve a discutir (y a gastar) cada vez.

## 3. Estructura de archivos

```
CLAUDE.md                  ← índice corto para Claude (≤ 5 KB)
GEMINI.md                  ← mismo índice para otra IA (si se usa más de una)
.brain/
  README.md                ← mapa de esta carpeta
  constitution.md          ← reglas innegociables
  pendientes.md            ← SOLO lo que falta (≤ ~8 KB)
  decisions.log            ← una línea por tarea terminada: qué se hizo
  decisions/
    indice.md              ← tabla de decisiones importantes
    D-001-nombre.md        ← una ficha por decisión, con su porqué (≤ 15 líneas)
  specs/
    _template.md
    001-nombre.md          ← especificación aprobada antes de programar
  architecture/
    area.md                ← ficha por área técnica (leer solo la que toque)
  archive/
    hechos.md              ← detalle de tareas terminadas y probadas
    hechos-indice.md       ← una fila por tarea hecha (se consulta ESTE)
    historial-antiguo.md + indice.md   ← para registros viejos muy largos
  guardianes/              ← comprobaciones automáticas del método (sección 10)
  biblioteca/              ← material reutilizable entre proyectos
```

| Archivo | Responde a | ¿Se lee al empezar? |
| :--- | :--- | :---: |
| `CLAUDE.md` | ¿Cómo se trabaja aquí y dónde está cada cosa? | Sí |
| `constitution.md` | ¿Qué reglas no se pueden romper? | Sí |
| `pendientes.md` | ¿Qué falta? | Sí |
| `architecture/<área>.md` | ¿Cómo funciona esta parte? | Solo el área de la tarea |
| `decisions/indice.md` | ¿Ya se decidió esto antes y por qué? | Si se va a cambiar algo decidido |
| `specs/` | ¿Qué se aprobó construir? | Solo la de la tarea |
| `decisions.log` | ¿Qué se hizo y cuándo? | No (solo se añade al final) |
| `archive/hechos-indice.md` | ¿Se hizo X? ¿Cuándo? | Solo si se consulta |

**Lectura de arranque:** `CLAUDE.md` + `constitution.md` + `pendientes.md` + una ficha de `architecture/`. En LoboHook son unos 35 KB (~10.000 tokens) frente a ~150.000 si hubiera que leer todo.

## 4. Los dos carriles de trabajo
| Carril | Cuándo | Pasos |
| :--- | :--- | :--- |
| **SDD** (especificar primero) | Toca más de 2 archivos, o un área sensible (dinero, permisos, licencias, base de datos, despliegue) | 1) Crear spec desde `_template.md`. 2) **Esperar aprobación del dueño.** 3) Programar. 4) Tests. 5) Cerrar. |
| **Cambio pequeño** | Todo lo demás | 1) Aplicar el cambio. 2) Tests en verde. 3) Cerrar. |

Una spec es corta: objetivo, qué entra y qué no, archivos que se tocan, cómo se prueba, riesgos. Su valor es que **el dueño aprueba antes de gastar tokens programando algo equivocado**.

**Encargo con autoevaluación (v1.4.1):** en un encargo grande, la spec o el mensaje cierra con criterios de éxito comprobables («1) … 2) … 3) …») y esta orden: *«Antes de entregarme el resultado, revísalo tú contra esos criterios, corrige lo que falle y dime cuáles cumples y cuáles no. Si no puedes comprobar uno, dilo en vez de darlo por bueno.»*

**Por módulos (spec 109):** el proyecto se divide en módulos, uno por cada **funcionalidad** (lo que hace para quien lo usa), no por cada función del código. Cada módulo se usa solo por su entrada y tiene sus pruebas; no hay módulos dentro de módulos. El mapa vive en `.brain/architecture/modulos.md`: la IA propone el reparto, el dueño lo aprueba y la spec dice qué módulos toca. En un proyecto ya empezado no se mueve código: el mapa dibuja lo que hay (una carpeta o varios archivos por módulo) y un módulo se separa solo al tocarlo, con orden del dueño; lo aún no programado se marca «(por crear)». `tests/test_cerebro_modulos.py` comprueba que lo citado existe (la falta de carpeta o de pruebas, o dos módulos con las mismas pruebas, solo avisa) y, si `modulos_raiz` de `guardianes.json` tiene una carpeta, que todas sus subcarpetas están en el mapa (`python .brain/guardianes/modulos.py` lo lista). Que la entrada se respete no lo comprueba nada: lo mira quien revisa. En un proyecto ya instalado: `python .brain/guardianes/actualizar_arnes.py --migrar-modulos --simular` (y sin `--simular`); no mueve código.

**Mapa interactivo (spec 110):** `/mapa` (o `python .brain/guardianes/mapa.py --abrir`) dibuja los módulos de `.brain/architecture/modulos.md` en una página web local, `.brain/mapa/mapa.html`: una tarjeta por módulo, líneas de «quién usa a quién» (columna «Usa»), buscador, zoom, arrastre y una ficha lateral con lo que hace, su carpeta, su entrada y sus pruebas. El color de cada tarjeta sale de lo que ya comprueba el guardián de módulos (completo, sin pruebas, sin carpeta propia, por crear, cita algo que no existe). Es un solo archivo, sin red y de solo lectura; se rehace con el mismo comando y no se sube a Git. Sin tabla de módulos no genera nada y pide que la IA proponga el reparto.

**Mapa versión 2 (spec 111):** en el mapa se puede **entrar** en cada módulo (doble clic o botón «Entrar»): enseña sus archivos en código, pruebas y otros, con tamaño y fecha (solo nombre, tamaño y fecha: nunca lee el contenido; se saltan `.git`, `node_modules`, entornos virtuales y archivos de secretos; tope de 200 por módulo y 5000 en total). Al acercarse, cada tarjeta enseña su cuenta de archivos y cuándo se tocó por última vez. La ficha añade las **specs** que nombran al módulo en su apartado «Módulos que toca» y los puntos de `pendientes.md` que citan esas specs (solo coincidencia exacta del nombre; lo que no coincide no se inventa), con insignia «Falta programar», «Esperando tu prueba» o «Al día». Dos cosas opcionales: una séptima columna **Zona** en `modulos.md` agrupa las tarjetas en recuadros, y una imagen en `.brain/architecture/mapa-imagenes/<módulo>.png|jpg|webp` (hasta 300 KB, 3 MB en total; SVG no) se enseña en la ficha. El archivo sigue siendo uno solo, sin red y de solo lectura, pero enseña rutas reales del proyecto: mirarlo antes de enviarlo a nadie.

## 5. Ciclo de vida de una tarea (y de un punto de `pendientes.md`)

```
Idea ──► [spec aprobada] ──► Falta programar ──► Implementada
                                                     │  tests en verde
                                                     ▼
                                       Esperando prueba del dueño
                                          │                 │
                                  prueba OK          prueba falla
                                          ▼                 ▼
                                   archive/hechos   vuelve a «Falta programar»
                                   + índice            con nota de qué falló
```

- **Implementada ≠ terminada.** Hasta que el dueño la prueba, la tarea sigue en `pendientes.md`, en la sección «Esperando tu prueba», con **una sola línea**.
- **Probada = terminada.** En la misma respuesta en que el dueño confirma, la IA transfiere: detalle a `hechos.md`, fila a `hechos-indice.md`, y borra el punto de `pendientes.md`. No se espera a que el archivo «se llene».
- **La numeración es fija.** El punto 16 sigue siendo el 16 en el archivo; los huecos son tareas hechas. Así los índices nunca se rompen.

## 6. Cierre de tarea (checklist obligatorio)
1. Tests en verde (comando fijo del proyecto).
2. Una línea en `decisions.log` (fecha, tipo, quién, qué, carril). El tipo es una palabra fija (`arnes`, `leccion`, `decision`, `spec`, `pendiente`, `memoria`, `otro`) que se pone con `cerrar.py --tipo` y sirve para filtrar: `grep "| arnes |" .brain/decisions.log`. Las líneas antiguas no lo llevan (spec 048).
   Al cerrar, `cierre.py` también avisa del **efecto en cadena** (spec 047): si el chat tocó, por ejemplo, una spec y no `pendientes.md`, dice qué documento revisar. Solo avisa; las reglas están en `cadenas` de `guardianes.json` (`si`, `salvo`, `avisar` es/en) y se apagan con `cadenas_activas: false`.
3. Si hubo una decisión importante: ficha `D-NNN` + fila en `decisions/indice.md`. Una decisión que cambia **no se borra**: se marca «reemplazada por D-NNN».
4. Actualizar `pendientes.md` (y transferir a `hechos` si el dueño ya probó).
5. Si cambió una funcionalidad, actualizar el mapa de funcionalidades.
6. Resumen al dueño en lenguaje llano: qué quedó, qué falta probar, qué no se verificó.
7. Antes de dar algo por hecho, dos preguntas (v1.4.1): ¿hay algo aquí que no sea verdad o que no haya probado? ¿hay algo que el dueño no diría o no entendería así?

**Modo ligero (v1.2.0):** si la tarea fue pequeña (hasta 2 archivos, ninguno sensible, sin tocar `.brain/`) y las pruebas salieron en verde, el guardián `cierre.py` escribe solo la línea del registro (`Claude (auto)`) y los pasos 3-5 no hacen falta. Se apaga con `modo_ligero_activo` en `guardianes.json`. Motivo: en la medición de la spec 001 el cierre completo costaba entre un 17 % y un 43 % más de tokens en tareas pequeñas.

## 7. Reglas de conducta de la IA
- **Alcance estricto:** tocar solo lo que pide la tarea; nada de refactors no pedidos.
- **Tests siempre en verde;** si no hay fallo comprobado, no se reescribe código que funciona.
- **Consultar antes de cambiar lo ya decidido** (`decisions/indice.md`).
- **Lo irreversible se pregunta:** subir a internet, borrar, gastar dinero, tocar datos reales.
- **Hablar al nivel del dueño** (aquí: lenguaje llano, sin jerga, porque no es programador).
- **Avisar cuando el chat se alarga** y recomendar abrir uno nuevo (`Proyecto #N`). Un chat largo cuesta más que cualquier archivo, porque cada mensaje arrastra todo el historial. En Claude Code de escritorio, el aviso (`longitud.py`) también pide a la IA abrir el chat nuevo y separarlo del anterior (`detach_session`) para que quede al mismo nivel; en Codex y Gemini no hay esa herramienta y se usa `traspaso-in salgo` a mano.
- **No inventar:** si algo no se pudo probar, decirlo; no marcarlo como hecho.

## 8. Cómo arrancar en un proyecto nuevo
Pega esto en el primer chat:

> Aplica el método Cerebro Vivo (`CEREBRO_VIVO.md`). Crea `CLAUDE.md`, `.brain/` con `constitution.md`, `pendientes.md`, `decisions.log`, `decisions/`, `specs/`, `architecture/` y `archive/`. Mis reglas innegociables son: [escríbelas]. Comando de pruebas: [comando]. Responde en [idioma] y explica sin jerga. Trabaja con dos carriles (SDD/Cambio pequeño) y cierra cada tarea con el checklist.

**Plantillas mínimas**
- `pendientes.md`: encabezado con la regla de cierre + secciones *Falta programar*, *Esperando tu prueba*, *Acciones tuyas*, *Más adelante*.
- `hechos-indice.md`: tabla `Nº | Qué | Fecha | Ref.`.
- Ficha `D-NNN`: *Fecha · Estado · Decisión · Por qué · Consecuencias · Relacionado* (≤ 15 líneas).
- Spec: *Objetivo · Alcance (entra / no entra) · Archivos · Cómo se prueba · Riesgos · Aprobación del dueño*.

**Con el repo del arnés (`cerebro-vivo`, spec 087):** el método vive en su propio repositorio y cada proyecto se instala y se actualiza desde él.

| Comando | Para qué |
| :--- | :--- |
| `python .brain/biblioteca/kit-arranque/instalar.py RUTA --nombre N --dueno D --nivel completo` | Instala el método en un proyecto nuevo (guardianes, skills, kits, manual, pruebas) y anota de dónde se actualiza (`arnes_repo` en `guardianes.json`) |
| `python .brain/guardianes/actualizar_arnes.py --simular` | En un proyecto: enseña qué archivos del arnés cambiarían, sin escribir nada |
| `python .brain/guardianes/actualizar_arnes.py` | Actualiza: guarda copia en `.brain/copias_arnes/`, copia lo nuevo, mueve a esa copia lo que el arnés retiró, **no pisa lo que modificaste a mano** (lo lista y la versión queda anotada con esos archivos en `sin_aplicar`), nunca toca pendientes, specs, decisiones ni registro, en `guardianes.json` solo añade las claves que falten, no copia nada en un proyecto de nivel ligero o medio y corre las pruebas del método |
| `… actualizar_arnes.py --forzar RUTA` | Pisa un archivo que sí quieres reemplazar aunque lo hayas modificado (con copia de seguridad) |
| `… actualizar_arnes.py --forzar-todo` | Primera vez en un proyecto antiguo (sin registro previo): pisa **todo** lo que difiere, siempre con copia en `.brain/copias_arnes/`. Úsalo solo tras ver la lista con `--simular` |
| `… actualizar_arnes.py --repo CARPETA_O_URL_GIT` | Indica el repo del arnés si el proyecto no lo tiene anotado |
| `python actualizar.py RUTA_PROYECTO [--simular]` | Lo mismo, lanzado desde el repo del arnés apuntando a un proyecto |
| `python generar_manifiesto.py [--ver]` | Solo en el repo del arnés: regenera `manifiesto.json` (lista de archivos con su huella) tras una mejora, con `VERSION` subida y `CAMBIOS.md` anotado; `--ver` dice si está al día |

---

## 9. Guardianes: que el método se cumpla solo
El punto débil del método es que depende de la disciplina de la IA. Los guardianes (carpeta `.brain/guardianes/`, solo librería estándar de Python, ajustes en `guardianes.json`) lo convierten en comprobaciones automáticas:

| Guardián | Archivo | Qué hace | Cuándo actúa |
| :--- | :--- | :--- | :--- |
| **1. Aviso de cierre** | `cierre.py` | Si se tocaron archivos del proyecto y falta la línea en `decisions.log`, o `pendientes.md` pasó su tope, la IA recibe el aviso y lo corrige. Avisa **una sola vez** por respuesta. | Al terminar cada respuesta (hook `Stop` de Claude Code, en `.claude/settings.json`) |
| **2. Test de índices** | `tests/test_cerebro_indices.py` | Cada ficha `D-NNN` tiene fila y viceversa; enlaces que existen; índice de hechos = hechos; ningún punto a la vez pendiente y hecho; topes de tamaño. | En la suite normal de tests (sirve para cualquier IA) |
| **4. Arranque** | `arranque.py` | Al abrir un chat inyecta el estado real: puntos de pendientes y su tamaño, commits sin subir, cambios sin commitear, última línea del registro y fichas de decisión a revisar. A la IA (no a la pantalla) le copia además las reglas de la constitución, para que no dependan de que la abra (`constitucion_en_arranque`). | Hook `SessionStart` de Claude Code |
| **5. Fichas frescas** | `arranque.py` + `decisions/_template.md` | Una ficha puede declarar `Archivos:` y `Revisada:`; si un archivo citado cambió en Git después, sale «a revisar». | En el resumen de arranque |
| **Cierre rápido** | `cerrar.py` | Añade la línea del registro con su formato: `python .brain/guardianes/cerrar.py "qué se hizo" --chat "Proyecto #N"`. En un cambio de una línea basta con esta línea. | A mano o por la IA |
| **Aviso de lo suelto** | `arranque.py` | La línea «Sin commitear» mira todo el proyecto, también `.brain/` y `.claude/`, salvo lo que se genera solo (clave `no_avisar_commit`). No hace commits: solo avisa (spec 022). |
| **Git del traspaso** | `guardar_traspaso.py` | Lo lanza `traspaso-out salgo`: commit solo de la memoria (traspaso, traspasos archivados, registro, pendientes y specs) y subida a GitHub. Se para con un secreto o si hay otros commits sin subir que no son de memoria (`--subir-todo` con el sí del dueño). Nunca fuerza ni mezcla (spec 022). |
| **Versión** | `/version` (skill) | Dice qué versión del arnés tiene el proyecto, si hay una más nueva y cómo actualizar, también si `/actualizar` aún no existe (spec 023). Solo lee. |
| **Chat nuevo solo** | `/chat-nuevo si`, `no` o `estado` (skill) | Al pasar el aviso de chat largo, la IA escribe el traspaso y abre ella misma el chat nuevo (por defecto, sí). `no` lo deja en solo aviso con la frase para pegar (spec 025). |
| **Prueba de uso real** | skill `prueba-de-uso-real` | Una IA que no lo construyó prueba lo hecho contra lo pedido y deja evidencia guardada en `.brain/evidencia/`. Junto a `revisor-independiente` (revisa el diff) y `revisor-de-consumo` (gasto de recursos). |
| **Lecciones en el momento** | `/leccion` (skill), `lecciones.py`, `hitos.py` | `hitos.py` (hook Stop) detecta un error resuelto, un cambio en archivos delicados (`lecciones_vigiladas`) o una modificación grande (`hitos_max_archivos`) y no deja cerrar la tarea hasta apuntar la lección en `.brain/lecciones/TEMA.md` o `lecciones.py ninguna "motivo"` (spec 026). |
| **Sugeridor de lecciones** | `sugeridor.py`, `.brain/propuestas.md` | Al cerrar, `sugeridor.py` (hook Stop) avisa de correcciones de Darwin, decisiones y órdenes repetidas que aún no están apuntadas. Solo sugiere: la IA apunta con `lecciones.py`, propone en `propuestas.md` o responde `lecciones.py ninguna "motivo"`; nada entra sin la aprobación de Darwin. Activo solo en el repo del arnés (`sugeridor_activo`: `auto`; spec 095). |
| **Respuestas guardadas** | `/guardar-respuesta` (skill), `respuestas.py` | Archiva en `.brain/respuestas/` una respuesta o comparación útil de un chat, con su fuente, aunque no venga de un fallo (spec 045). Hay un índice; se mira antes de volver a preguntar lo mismo. Tope de 8 KB por respuesta. |
| **Contenido de `.brain/`** | `/revisar-contenido` (skill), `revisar_contenido.py` | Avisa, sin bloquear ni cambiar nada, de páginas de `.brain/` que nadie enlaza, frases que ya no son ciertas (ruta que no existe, versión o cifra desfasada) y topes contradictorios entre documentos (spec 048). El arranque lo dice en una línea; la skill hace buscar y **refutar con otra IA** (subagente sin tu contexto) antes de enseñártelo. Lo descartado no vuelve. Se apaga con `revision_contenido_activa`. |
| **Buscar en la memoria** | `/buscar-en-la-memoria` (skill), `buscar.py` | Pregunta a `.brain/` (lecciones, decisiones, specs, respuestas, registro) con unas palabras y devuelve los mejores archivos con las líneas donde salen, sin leer carpetas enteras (spec 049). Sin índice: recorre la memoria en cada consulta. `--solo`, `--max`, `--archivo` (incluye la historia). Solo lectura. El arranque la recuerda en una línea, junto con `/guardar-respuesta` (`buscar_en_arranque`, spec 096), y el aviso del sugeridor ofrece guardar respuestas. |
| **Web local del cerebro** | `python .brain/guardianes/web.py` | Abre en el navegador, solo para ti y **solo lectura** salvo la pestaña **Proyectos** (registrar carpetas, simular y, tras una simulación reciente y con confirmación, **actualizar o instalar de verdad**) y la pestaña **Tareas** de cada proyecto (pruebas, auditor y cerrar tarea, en segundo plano con Parar; ejecutan código del proyecto con tus permisos, así que solo proyectos de confianza) y la pestaña **GitHub** (inicias sesión con un código que apruebas en github.com y lista tus repositorios; el permiso queda en el almacén de Windows, nunca en un archivo; spec 097, fase 2) que dice de cada repositorio si ya está en este ordenador y tiene «marcar todo» y un filtro, con el **clonado** (fase 3: marcas repositorios y una carpeta, **simulas** sin tocar el disco y, con confirmación, se clonan uno tras otro en segundo plano con Parar; solo se clona lo que GitHub lista en ese momento, lo ya clonado se salta, los grandes van superficiales, el token no queda en ningún archivo y no se ejecuta nada de lo clonado) y el **borrado de clones** (simula primero, avisa de cambios sin guardar, commits sin subir y stash, pide escribir BORRAR, y solo borra carpetas que sean de verdad el clon de un repositorio de la lista); la web tiene dos pestañas (v1.76.0; desde la v1.82.0 en columnas: índice en árbol que se despliega por dentro, búsqueda arriba y, en Proyectos, botones Disco y Nube, spec 098): **Cerebro** (estado, decisiones, lecciones, specs, biblioteca, respuestas, uso medido y buscador de su memoria) y **Proyectos** («Mis proyectos» registrados, «De GitHub, en este ordenador» para añadir con confirmación los repositorios que ya están en disco y, aparte, los que solo están en GitHub, con una lista editable de «carpetas donde busco tus clones» (p. ej. la de AddOns), el acceso a clonar o borrar y «Añadir proyecto»; al entrar en un proyecto, su propia barra con su memoria, su propio buscador y, desde la v1.83.0, **«Archivos del proyecto»**: todo su directorio en árbol, cada carpeta se abre al pulsarla, solo para mirar, sin `.git` ni `node_modules` y sin mostrar nunca archivos de claves como `.env`, spec 097 §16 fase B; desde la v1.84.0 también abre las imágenes, hasta 10 MB, y desde la v1.85.0 y la v1.86.0 las texturas `.tga` y `.blp` de WoW; desde la v1.87.0, «Desplegar todo» y «Replegar todo» arriba de cada árbol), con los documentos dibujados (títulos, listas, tablas); el uso medido es solo de Cerebro. Solo escucha en 127.0.0.1 y lleva una clave nueva en cada arranque (spec 090, fases 1 a 3). |
| **Instalar en un ordenador vacío** | `instalar_cerebro.bat` (lanza `instalar_cerebro.ps1`) | Para preparar un Windows 10/11 sin nada (spec 097 §17, desde la v1.89.0): mira qué hay ya y no lo reinstala; instala lo que falta con winget, por Id exacto y versión fijada (Git, Python 3.12 y, si las eliges, Claude Code, Codex o Antigravity; ninguna marcada por defecto); descarga el arnés en `CARPETA\cerebro-vivo` sin ejecutar nada de lo descargado; apunta lo que instala en el registro que usa «borrar todo» y abre la web local. Enseña el plan y pide escribir SI; `-Simular` solo dice qué haría. Git pide administrador. Sin firma de pago: el hash publicado es un parche. |
| **Borrar todo de este ordenador** | `borrar_todo.bat` (en la carpeta del arnés) o, en la web, Proyectos → «Borrar todo de este ordenador» | Para ordenadores de paso (spec 097 §17, desde la v1.88.0): deja el equipo como estaba. Solo borra lo apuntado en el registro de instalación (`%LOCALAPPDATA%\CerebroVivo\instalacion.json`, fuera de git), que escriben el instalador y el clonado de la web; sin registro no hay nada que borrar. Simula primero, avisa del trabajo sin guardar o sin subir, pide escribir BORRAR, borra los clones apuntados, la carpeta del arnés y el permiso de GitHub guardado; Git, Python y las IA solo si los puso el instalador y marcas la casilla. La autorización de la app en GitHub se quita a mano en github.com. |
| **Traspaso corto + completo** | `/memoria-traspaso` (skill) | `.brain/traspaso.md` es corto (lo último, lo que espera, siguiente paso, NO hacer, sin subir); el historial entero va a `.brain/traspaso-completo.md` y se archiva con el mismo sello (`*-completo.md`). `/memoria-traspaso` lo trae cuando hace falta (spec 026). |
| **Subir a GitHub** | `/subir-a-github` (skill) | Lista de lo que se repasa cuando el dueño ordena subir: secretos, traspasos y registro en un commit, lo demás sin commitear y pruebas. |
| **Sincronizar** | `/sincronizar` (skill), `sincronizar.py` | Deja este ordenador al día con GitHub y listo para trabajar: `git fetch` + `git pull --ff-only` (solo baja; nunca mezcla, pisa ni sube) y luego el resumen de arranque. Si la rama se separó o choca con cambios locales, lo dice y no toca nada. `--simular` solo cuenta. **`/sincronizar up`** (spec 094) sube lo hecho aquí: lista lo sin commitear y solo lo commitea con `--mensaje`; nunca `--force`; si GitHub tiene novedades, no sube. |
| **Diapositivas** | `/diapositivas` (skill), `diapositivas.py` | Convierte un tema (`resumen`, `version`, `traspaso`, `auditoria`) o un documento entero (`doc NOMBRE`) en una presentación `.html` que se abre en el navegador, sin instalar nada; Ctrl+P la guarda en PDF. En modo documento hay índice y una diapositiva por sección, y `--comprobar` avisa si falta alguna (spec 045). Un bloque ```` ```mermaid ```` (`flowchart` o `sequenceDiagram`) se dibuja como SVG sin internet (spec 046, fase 1). |
| **Prompt inicial** | `/prompt-inicial` (skill en `.claude/skills/prompt-inicial`) | Ayuda a empezar un chat con un encargo completo: objetivo, cómo sabré que está bien, qué NO quiero, material, cómo trabajar, plazos, costes, idioma y qué debe probar el dueño; avisa de lo que falta y espera el visto bueno antes de actuar. Solo escribe encargos: el estado lo da `/resumen` y las listas `/pendiente` (skills nuevas, solo Claude Code hasta que el instalador cubra `.agents/skills/`). | A mano (Darwin) |
| **3. Medidor de tokens** | `medir.py` | Lee los registros de chat de Claude Code y muestra por chat el coste ponderado, los tokens nuevos, la salida, el arranque y las correcciones; `--comparar` enfrenta dos proyectos; `--skills --todos` mide el uso real de cada skill sumando todos los proyectos (usos, lecturas de `SKILL.md`, tamaño; spec 096). Solo lectura. | A mano: `python .brain/guardianes/medir.py` |

**Cómo se llevan a otro proyecto:** copiar `.brain/guardianes/` y `tests/test_cerebro_indices.py`, editar `guardianes.json` (topes y patrones a ignorar), añadir los hooks `Stop` (cierre) y `SessionStart` (arranque) en `.claude/settings.json`. Los scripts no contienen nada del proyecto de origen. Las IA que no usan hooks de Claude Code (p. ej. Gemini) quedan cubiertas por el guardián 2.

**Qué no hacen:** no leen los mensajes, no envían datos a ningún sitio, no bloquean commits y no sustituyen el juicio de la IA; solo detectan olvidos.

## 9 ter. Instalar en un proyecto que ya tiene Claude (spec 015)
- El instalador **no pisa**: a un `CLAUDE.md`/`GEMINI.md`/`AGENTS.md` existente le añade al final un bloque entre `<!-- cerebro-vivo:inicio -->` y `<!-- cerebro-vivo:fin -->`, y guarda el original entero en `.brain/archive/adoptado/`. A `.claude/settings.json` le fusiona los hooks que falten y los permisos, y deja `NOMBRE.antes-de-cerebro-vivo` al lado.
- Después, en el primer chat: «adopta el índice existente» (skill `adoptar-indice-existente`): la IA reparte lo viejo en la memoria y te lo enseña antes de acortar nada. Reinicia Claude Code para que cuenten los hooks.

## 9 quater. Revisar los índices de IA (spec 016)
- `python .brain/guardianes/revisar_indices.py` saca un informe (solo lectura) de `CLAUDE.md`/`GEMINI.md`/`AGENTS.md`: referencias rotas, deriva entre ellos, secciones pesadas, fechas viejas y párrafos ya presentes en `.brain/`. El arranque avisa en una línea cuando conviene.
- Di «revisa los índices» (skill `revisar-indices-de-ia`): la IA verifica cada hallazgo con una **doble pasada** (buscar y refutar), te enseña lo que sobrevive y, con tu visto bueno, mueve lo retirado a `.brain/archive/indices/`. Nada se borra.

## 9 quinquies. Acortar y trocear (specs 017 y 018, arnés 1.15.0 y 1.16.0)
- Atajos de la adopción: `/adopta` (= «adopta el índice existente», 1.14.1), `/acorta` (baja CLAUDE/GEMINI/AGENTS al tope `tope_claude_md_bytes` de 5 KB cambiando secciones pesadas por enlaces; antes comprueba que su texto ya está en `.brain/`) y `/trocea`. Todos enseñan una tabla y esperan el sí de Darwin antes de escribir.
- Guardián `archivos_gordos.py` (solo lectura): tope `tope_archivo_memoria_bytes` (8 KB) para los archivos de lectura de `.brain/` (referencias, constitución, architecture/, decisions/…). No mira archive, biblioteca, specs, pruebas, experiencia, pendientes ni el traspaso. El arranque avisa al 80 %. Ajustes: `archivos_gordos_activo`, `archivos_gordos_aviso_porcentaje`, `archivos_gordos_ignorar`.
- Guardián `eventos_chat.py` (hook `PreToolUse`, con memoria del chat): recuerda las librerías instaladas en el chat (`pip install`, `npm install`…) y, al ver `git push`, revisa él solo las nuevas con `librerias.py` (OSV.dev). Limpio: no dice nada. Vulnerabilidad conocida: detiene el `git push` y lo explica; para seguir, Darwin lo dice en el chat y la IA anota `python .brain/guardianes/eventos_chat.py permitir "motivo"`. Sin red: no bloquea y lo recuerda en el siguiente `git push`. Solo revisa Python; de npm, cargo o go avisa una vez. Ajustes: `eventos_chat_activo`, `eventos_chat_bloquear`, `eventos_chat_sin_red_bloquear`, `eventos_chat_comandos`.
- `/trocea` divide por temas con nombre (nunca `parte-2`), guarda la copia íntegra en `.brain/archive/troceado/`, crea `architecture/indice.md` y comprueba que los trozos suman lo mismo que el original. Motivo: tras adoptar un proyecto antiguo, `referencias.md` llegó a 47 KB y la IA lo abría entero para tocar un módulo.
- Orden recomendado en un proyecto antiguo: instalar, `/adopta`, `/acorta`, `/trocea`, «revisa los índices».

## 9 bis. Usar el arnés en Mac (spec 013, sin probar en un Mac real)
- Los guardianes son Python con la librería estándar y valen igual. Hace falta Python 3 (`python3`).
- **Instalar el kit:** doble clic en `instalar_kit.command` (si no abre, en Terminal una vez: `chmod +x instalar_kit.command`). Si falta tkinter (`brew install python-tk`) o Python, lo dice; la alternativa es `python3 .brain/biblioteca/kit-arranque/instalar.py DESTINO --nombre N --dueno D --idioma I`.
- **Ganchos de Claude Code:** el instalador escribe `python3` si en esa máquina no existe `python`; en Windows sigue `python`. Un proyecto ya instalado en Windows y abierto en Mac: cambia `python` por `python3` en `.claude/settings.json`.
- **Pruebas:** `python3 -m unittest discover tests`.

## 10. Opinión objetiva (con lo vivido en LoboHook)

### Lo que funciona bien
- **Ahorra mucho al empezar cada chat.** Estimación por tamaño de archivos (no es un conteo real de tokens): ~10.000 tokens de arranque frente a ~150.000 sin índices, un ~90 % menos. Es la mayor ventaja.
- **Elimina la «amnesia» de la IA.** Se retoma una tarea tras días o con otra IA (Claude y Gemini compartieron el mismo `.brain/`) sin repetir explicaciones.
- **Las specs evitan trabajo tirado.** Pedir aprobación antes de tocar dinero, permisos o base de datos cuesta poco y evita rehacer.
- **Las fichas de decisión frenan discusiones repetidas** y permiten revertir con criterio.
- **Hace visible el estado real:** qué está programado, qué probado y qué falta. El dueño no necesita leer código.
- **Funciona con un dueño no técnico**, porque la comunicación obligatoria es en lenguaje llano.

### Lo que cuesta o falla
- **Coste de mantenimiento fijo.** Cada tarea pequeña exige 3-4 escrituras de archivos al cerrar. Para un cambio de una línea es desproporcionado (por eso existe el carril de cambio pequeño, pero igual hay que registrar).
- **Depende de que la IA cumpla la disciplina.** No hay nada que obligue técnicamente; si se olvida de cerrar, la memoria se desactualiza en silencio. Prueba real: `pendientes.md` creció a 20 KB (~6.000 tokens) porque faltaba la regla de transferir lo hecho. El método falló justo donde no tenía regla.
- **Los índices pueden quedar desfasados** (filas olvidadas, números de línea que ya no coinciden). Por eso se prefieren números de punto fijos a números de línea.
- **La memoria crece sin límite** (en LoboHook ~400 KB tras unas 45 specs). El índice protege el arranque, pero si el índice mismo engorda, se pierde el ahorro.
- **La aprobación de specs ralentiza** si el dueño no está disponible; el trabajo queda parado.
- **Un fallo en un hecho guardado se propaga:** si una ficha dice algo falso, la IA lo creerá. Las fichas deben verificarse contra el código cuando se usan para decidir.
- **Es exagerado para proyectos pequeños** (un script, una web de una página, algo que dura un fin de semana).

### Cuándo usarlo y cuándo no
| Usarlo | No usarlo (o usar solo la mitad) |
| :--- | :--- |
| Proyecto de semanas o meses | Prototipo de un día |
| Varios chats o varias IA | Un solo chat que termina hoy |
| Dinero, permisos o datos de usuarios | Experimentos sin consecuencias |
| Dueño no técnico que necesita ver el estado | Programador que ya lleva todo en la cabeza |

**Versión ligera** para proyectos pequeños: solo `CLAUDE.md` + `pendientes.md` + `decisions.log`.

### Mejoras
1. ✅ **Cierre automatizado** con un hook (guardián 1, spec 046).
2. ✅ **Tokens medidos de verdad** (guardián 3). Primera lectura en LoboHook (24 chats, 25-28 oct 2026): el arranque cuesta ~69.000 tokens en **todos** los chats; el contexto máximo ronda 150-470k; la mediana de los chats largos pasa de 250k. Conclusión honesta: esos ~69k son sobre todo el sistema de la herramienta (instrucciones y herramientas), que ningún método puede reducir; lo que el método controla es lo que se lee **encima** de eso (~10k en vez de ~150k) y, sobre todo, **la longitud del chat**. Lo que no se puede medir es el chat que habría existido sin el método: el ahorro frente a ese caso sigue siendo una estimación.
3. ✅ **Test que valida los índices** (guardián 2).
4. **Pendiente:** fechar cada ficha y revisarla cuando el código cambie.

### Veredicto
Muy buen método para **proyectos medianos y largos con IA**: la continuidad y el control de lo que se lee compensan el mantenimiento. Su punto débil era sostenerse por disciplina; los guardianes lo cubren en parte (olvidos y desfases), pero el mayor gasto real son los chats largos, y ahí solo ayuda cerrar y abrir uno nuevo a tiempo. Para algo pequeño, usa la versión ligera.
