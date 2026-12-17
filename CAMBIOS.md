# Cambios del arnés

Una línea por versión. Subir `VERSION`, anotar aquí y lanzar `python generar_manifiesto.py` antes de dar por buena una mejora.

## 1.0.0 (2026-10-31)
- Primer repositorio propio del meta-arnés (spec 087 de LoboHook). Trae todo lo hecho hasta hoy: guardianes (incluido el **modo auto**, `cerrar.py --indices/--hecho`, `indices.py`, `notas_abiertas.py`), manual `CEREBRO_VIVO.md` y carta, plantillas, kit de arranque y de traducción, skills genéricas (con `/prompt-inicial`), pruebas del método y el plugin `plantilla-prompt` 0.2.0 (`/plantilla`).
- Nuevo: `actualizar_arnes.py` (en cada proyecto) y `actualizar.py` (en este repo) para traer las mejoras sin pisar lo modificado a mano.

## 1.1.0 (2026-11-01)
- Nuevo guardián `medir.py` (spec 001): mide por chat tokens nuevos, salida, arranque, mensajes tuyos y correcciones; `--comparar RUTA_CON RUTA_SIN` enseña las medias de dos proyectos y la diferencia en %. Solo lectura. Con su prueba `test_medir.py`.
- (1.1.0, antes de repartir) `medir.py` ignora los avisos automáticos pegados delante del mensaje y admite `--tarea TEXTO` para comparar solo un tipo de tarea.

## 1.2.0 (2026-11-01)
- **Modo ligero** (spec 002): en una tarea pequeña (hasta 2 archivos, ninguno sensible, sin tocar `.brain/`) y con las pruebas en verde, `cierre.py` escribe él mismo la línea del registro («Claude (auto)») y no obliga a la IA a dar otra vuelta. Ajustes `modo_ligero_activo` y `modo_ligero` en `guardianes.json` (las claves nuevas se proponen, no se pisan).
- El aviso de cierre normal recuerda que la línea se escribe solo con las pruebas en verde.
- El resumen de arranque omite las líneas «sin novedad».
- Prueba nueva `test_modo_ligero.py`.
- (1.2.0) El `CLAUDE.md` que instala el kit para Claude dice ahora que en tareas pequeñas NO se escriba la línea del registro (la pone el hook `Stop`); sin esto la IA la escribía antes y el modo ligero no ahorraba (medición de la spec 002).

## 1.3.0 (2026-11-01)
- `medir.py` (spec 003): columna **Coste** ponderado por precio (entrada ×1, escritura de caché ×1,25, lectura ×0,1, salida ×5), `--desglose ID` (coste mensaje a mensaje con las herramientas usadas) y `--comparar` que solo compara chats con la misma caché (fría con fría, caliente con caliente). Los pesos son ajustables (`PESOS`).

## 1.3.1 (2026-11-01)
- Recortes del arranque (spec 003): el `CLAUDE.md` del kit ya no manda leer constitución y pendientes en tareas pequeñas; el aviso del arranque pide una línea si no hay nada que requiera acción. `cierre.py` también cierra solo cuando la IA editó con la terminal (usa lo que git ve cambiado) y no repite la misma línea automática.

## 1.4.0 (2026-11-01)
- Se quitan, por decisión de Darwin, herramientas poco útiles (spec 005): el medidor `uso_tokens.py` (lo hace `medir.py`, que ahora lleva dentro lo que necesitaba), el **modo auto** (`modo_auto.py`, su aviso automático `PreToolUse`, sus ajustes y su prueba) y el **plugin `/plantilla`** (`plantilla-prompt/` y el catálogo `.claude-plugin/`; queda `/prompt-inicial`). El instalador deja de crearlos. Los proyectos que ya los tengan no los pierden: el actualizador no borra nada.

## 1.4.1 (2026-11-01)
- `CEREBRO_VIVO.md`: encargo con autoevaluación (§4) y dos preguntas de revisión en el cierre (§6, paso 7), tomados de la guía maestra. Sin cambios de código.

## 1.4.2 (2026-11-01)
- Spec 006: `/prompt-inicial` vuelve a ser solo la plantilla para escribir un encargo; nuevas skills `/resumen` (cuenta el estado, solo lectura) y `/pendiente` (menú de listas: programar, prueba, acciones, specs). Solo Claude Code hasta el pendiente 7 (`.agents/skills/`).

## 1.5.0 (2026-11-01)
- Spec 007: el instalador crea `.brain/architecture/objetivo.md` (los índices lo enlazan primero y la constitución manda escribir ahí todo objetivo) y, si el proyecto usa Codex (`AGENTS.md`), instalador y actualizador copian las skills también a `.agents/skills/`.

## 1.5.1 (2026-11-01)
- `/pendiente`: en «Esperando tu prueba» y «Acciones tuyas» describe cada punto completo (qué es, qué tienes que hacer paso a paso y qué debe pasar si va bien).

## 1.6.0 (2026-11-01)
- Spec 008: `actualizar_arnes.py --migrar-objetivo` (con `--simular`) crea `objetivo.md`, lo enlaza en los índices de entrada y añade la regla a la constitución en proyectos ya instalados. Solo añade, guarda copia y es idempotente.

## 1.7.0 (2026-11-01)
- Se recupera el panel `/plantilla` (spec 009): `plantilla-prompt/` 0.3.0 y el catálogo `.claude-plugin/`, tal como estaban antes de la 1.4.0. Sus botones «Retomar: N» pasan a un solo «Ver los pendientes (N)» que pone `/pendiente` en el chat, y «Resumen del estado» pone `/resumen`. Es un plugin de Claude Code: se instala una vez por equipo (ver su README y la guía de instalación) y `actualizar_arnes.py` no lo reparte. Prueba nueva `test_plugin_plantilla.py`.

## 1.8.0 (2026-11-03)
- Spec 010: nueva skill `cambio-de-ia` (en Codex, `$cambio-de-ia`) para pasar el trabajo entre Claude, Gemini y Codex: al salir escribe `.brain/traspaso.md` mirando git y las pruebas; al entrar lo lee, lo cuenta y lo archiva. La plantilla de traspaso lleva ahora IA que lo escribe, IA que sigue y hora. Los archivos de entrada (`CLAUDE.md`, `GEMINI.md`, `AGENTS.md`) de nivel medio y completo llevan la regla de leer el traspaso y usar la skill.

## 1.8.1 (2026-11-03)
- La prueba `test_cambio_de_ia.py` ya no falla en los proyectos: comprueba el manifiesto solo si existe (solo está en el repo del arnés).

## 1.9.0 (2026-11-03)
- Spec 011: comandos fijos y descriptivos. **`traspaso-in`** (de un chat al chat nuevo con la misma IA) sustituye a `traspaso-entre-chats`; **`traspaso-out`** (de una IA a otra) sustituye a `cambio-de-ia`. Los dos llevan los modos `salgo` y `entro` (`/traspaso-in salgo`; en Codex, `$traspaso-in salgo`). La regla de los archivos de entrada, la plantilla de traspaso y el manual usan los nombres nuevos.
- Los proyectos que ya tenían `cambio-de-ia` o `traspaso-entre-chats` las conservan al actualizar (el actualizador no borra): se pueden borrar a mano de `.claude/skills/` y `.agents/skills/`.

## 1.9.1 (2026-11-03)
- Arreglo: `test_arranque_imprime_json_visible_y_de_contexto` (en `test_cerebro_indices.py`) ejecutaba el `arranque.py` real y archivaba el `.brain/traspaso.md` del proyecto cada vez que se corrían las pruebas. Ahora lleva `CEREBRO_NO_ARCHIVAR_TRASPASO=1`.

## 1.9.2 (2026-11-03)
- Arreglo: `test_manual_no_espera_stdin` se colgaba (60 s y error) cuando había un `.brain/traspaso.md` largo, porque no leía la salida y la tubería se llenaba. Ahora la salida va a un archivo.

## 1.10.0 (2026-11-03)
- Spec 012: el aviso de chat largo (`longitud.py`, que ya existía) ahora también le pide a la IA abrir ella el chat nuevo con `start_session` y separarlo enseguida con `detach_session`, para que quede al mismo nivel y no colgado del anterior; le dice a Darwin el nombre del chat nuevo. Sin la herramienta (Codex, Gemini) queda la frase de traspaso a mano. Sin guardián nuevo ni ajustes nuevos.

## 1.11.0 (2026-11-03)
- Soporte para Mac (spec 013), **sin probar en un Mac real**: nuevo `instalar_kit.command` (doble clic; avisa si falta Python o tkinter); el instalador escribe `python3` en los ganchos cuando la máquina no tiene `python` (en Windows no cambia nada); `instalar_gui.py` avisa con claridad si falta tkinter; la pista de `librerias.py` y la conversión de fin de línea del actualizador tienen en cuenta Mac. Manual y guía de instalación con la sección de Mac. Prueba nueva `test_soporte_mac.py` (simula Mac; no sustituye a probarlo allí).

## 1.12.0 (2026-11-04)
- `/traspaso-in salgo` ahora abre el chat nuevo él mismo en Claude Code de escritorio: escribe el traspaso, lo abre con `start_session` (encargo: leer el traspaso y `traspaso-in entro`) y lo separa enseguida con `detach_session` para que quede al mismo nivel; dice a Darwin el nombre. Sin esa herramienta (Codex, Gemini) sigue a mano. Prueba nueva en `test_traspaso_in_out.py`.

## 1.13.0 (2026-11-04)
- El instalador (spec 015) ya no deja el kit a medias en un proyecto que tiene su propio `CLAUDE.md`/`GEMINI.md`/`AGENTS.md` o `.claude/settings.json`: **añade lo suyo sin quitar nada**. Al índice le agrega al final un bloque marcado (`cerebro-vivo:inicio/fin`) y guarda copia íntegra del original en `.brain/archive/adoptado/`; a los ajustes les fusiona los hooks que falten y une `permissions.deny`; si el JSON está roto no lo toca y avisa. Copia `.antes-de-cerebro-vivo` de lo modificado, idempotente, `--simular` no escribe. Avisa si ya había un hook propio en el mismo evento.
- Skill nueva `adoptar-indice-existente`: la IA reparte lo que el proyecto ya tenía en `objetivo`, `constitution`, `decisions`, `referencias` y `pendientes` con el visto bueno del dueño y sin descartar nada. Probado solo en Windows.
- Herramienta nueva `generar_zip_mac.py`: genera el ZIP de prueba para Mac con la versión actual (el anterior pasa a `anteriores/`). Se lanza tras cada cambio del arnés. ZIP 1.13.0 hecho; en Mac sigue sin probarse.

## 1.14.0 (2026-11-04)
- Revisión de los índices de IA (spec 016): guardián `revisar_indices.py` (solo lectura) que informa de referencias rotas, deriva entre CLAUDE/GEMINI/AGENTS, secciones pesadas, fechas viejas y párrafos ya presentes en `.brain/`; ignora el bloque que añade el instalador y lo que el método crea al usarse. Lo descartado se anota en `revision_indices.json` y no se repite. El arranque avisa en una línea si un índice pasa el 80 % del tope, tiene referencias rotas o lleva más de 60 días sin revisarse (`revision_indices_activa` lo apaga).
- Skill nueva `revisar-indices-de-ia`: **doble pasada** contra falsos positivos (buscar y refutar, la segunda sin el razonamiento de la primera), tabla a Darwin antes de escribir y, con su visto bueno, lo retirado se mueve a `.brain/archive/indices/`, no se borra. Probado solo en Windows.

## 1.14.1 (2026-11-04)
- Skill nueva `adopta`: atajo `/adopta` de `adoptar-indice-existente`, para no tener que escribir la frase entera.

## 1.15.0 (2026-11-04)
- Skill nueva `acorta` (spec 017): atajo `/acorta` que baja CLAUDE/GEMINI/AGENTS al tope sustituyendo secciones pesadas por enlaces, con tabla y visto bueno de Darwin antes de escribir. Sin código nuevo; usa `revisar_indices.py`. Sin probar en un proyecto real.

## 1.16.0 (2026-11-04)
- Guardián nuevo `archivos_gordos.py` (spec 018): tope de 8 KB (`tope_archivo_memoria_bytes`) para los archivos de lectura de `.brain/`; el arranque avisa al 80 %. Skill nueva `trocea` (`/trocea`): divide por temas con nombre, copia íntegra en `archive/troceado/`, índice en `architecture/`. Las claves nuevas de `guardianes.json` se proponen a los proyectos existentes; sin ellas el guardián usa 8 KB. Sin probar en un proyecto real.

- (1.16.0) Manual: sección 3 ter de `MANUAL_DE_USO.md` y 9 quinquies de `CEREBRO_VIVO.md` con `/adopta`, `/acorta`, `/trocea`, `archivos_gordos.py` y el orden de uso.

## 1.16.1 (2026-11-04)
- Prueba `test_arranque.py`: los índices que comprueba son los de `indices_entrada` de `guardianes.json` (antes siempre CLAUDE/GEMINI/AGENTS). Así un `AGENTS.md` ajeno al método (p. ej. el de Antigravity en Guild Control Forever, solo para traducciones y que no se edita) ya no da 2 pruebas rojas.
- Manual: `/adopta`, `/acorta` y `/trocea` probados con éxito en un proyecto real (Guild Control Forever: CLAUDE.md 52 KB a 3,3 KB, referencias.md 47 KB a 13 archivos por tema, 0 líneas perdidas).

## 1.17.0 (2026-11-04)
- Actualizar con un aviso (spec 019): el arranque avisa cuando el repo del arnés (`arnes_repo`) tiene una versión mayor que la instalada (`aviso_arnes_activo` lo apaga); nueva skill `/actualizar` (simula, cuenta en llano, pide el sí, aplica). El actualizador ahora AÑADE a `guardianes.json` las claves que faltan (sin cambiar las existentes), anota `arnes_repo` si falta y completa las fichas de skills de `.brain/experiencia/indice.md`. Dos pruebas de `test_kit_arranque.py` solo corren en el repo del arnés.

## 1.18.0 (2026-11-04)
- `/adopta` encadena adoptar, acortar y trocear (spec 020), pidiendo el sí de Darwin en cada tabla; el instalador anota en `pendientes.md` y en su aviso final «escribe /adopta». Sin probar el encadenado completo en un proyecto real.

## 1.18.1 (2026-11-04)
- El aviso de arranque de índices de IA pasados de tope dice «escribe /adopta» (antes solo «revisa los índices»); lo notó Darwin al instalar el kit en Guild Control.

## 1.18.2 (2026-11-04)
- `/traspaso-in` sin palabra equivale a `salgo` y abre el chat nuevo (en LoboHook #79 Darwin lo escribió solo, la IA dio el resumen y no abrió el chat).

## 1.19.0 (2026-11-07)
- **Actualizador fiable (spec 021).** Lo retirado del arnés (lista `retirados` del manifiesto, que `generar_manifiesto.py` mantiene solo) sale de los proyectos a la copia de seguridad, con su fila del índice de skills; lo modificado a mano se lista y no se toca.
- Cada archivo se escribe de forma atómica: un corte deja el viejo o el nuevo entero, y al relanzar se completa.
- El registro anota `sin_aplicar` con lo que se quedó viejo, y el informe dice «aplicada salvo N archivos».
- Antes de escribir se comprueba la huella de cada archivo contra el manifiesto, también en el kit.
- El kit anota `nivel` en `.brain/arnes_instalado.json`; un proyecto de nivel ligero o medio no recibe nada y se le dice cómo subir a completo (punto 14).
- `--simular` anuncia todo lo que hará: retirados, filas y fichas del índice, y lo que queda sin aplicar.
- `README.md` y el manual ya no dicen que las claves nuevas «solo se proponen».

## 1.19.1 (2026-11-07)
- `traspaso-in entro` empieza separándose del chat anterior si sigue colgado de él (`get_session` y `detach_session` con `self`). Cubre el chat abierto desde una tarjeta, que el chat viejo no separaba (punto 20). El aviso de `longitud.py` manda ya ejecutar `traspaso-in entro` en el encargo del chat nuevo.

## 1.20.0 (2026-11-07)
- **Nada suelto ni viejo (spec 022).** La línea «Sin commitear» del arranque mira también `.brain/` y `.claude/`, salvo lo que se genera solo (clave nueva `no_avisar_commit`), y da el total de archivos.
- **`traspaso-out salgo` guarda y sube la memoria** con el guardián nuevo `guardar_traspaso.py`: commit de traspaso, traspasos archivados, registro, pendientes y specs, y subida a GitHub. El código suelto no entra. Se para con un secreto o con otros commits sin subir que no son de memoria (`--subir-todo` con el sí del dueño). Nunca fuerza ni mezcla. La regla 9 de la constitución y su plantilla recogen esta excepción.
- Skill nueva `subir-a-github`: lo que se repasa cuando el dueño ordena subir.
- `poda.py` archiva también las specs «hecha», salvo si falta algo o siguen citadas en pendientes.
- `secretos_estado.json` sale de Git. Los traspasos archivados siguen dentro.
- Fuera los datos a mano que envejecen: «Estado al…» en la plantilla y la carta. La skill de pendientes pide no escribir si un punto está subido.

## 1.20.1 (2026-11-07)

## 1.20.2 (2026-11-07)

## 1.21.0 (2026-11-07)
- Skill nueva `/version` (spec 023): dice qué versión del arnés tiene el proyecto, si hay una más nueva y cómo actualizar. Si el proyecto es anterior a la 1.17.0 y `/actualizar` no existe, da los comandos para actualizar a mano la primera vez. Solo lee.

## 1.22.0 (2026-11-07)
- Avisos en inglés (spec 024, fase 2): ajuste nuevo `"idioma": "es" | "en"` en `guardianes.json` (si falta, español: los proyectos que ya existen no cambian). Guardián nuevo `textos.py` con unos 250 mensajes en los dos idiomas; lo usan los 17 guardianes (arranque, cierre, traspaso, actualizador, secretos, librerías, base de datos, poda, medir…). Quedan en español la ayuda de `--help` y lo que se escribe dentro de los archivos de memoria (fase 3). El kit de arranque guarda el idioma elegido («English» → `en`). Prueba nueva `test_textos.py` (ninguna clave falta ni se repite en ningún idioma, y todos los guardianes usan `textos.py`). Los nombres de archivos y comandos siguen en español.

## 1.23.0 (2026-11-07)
- Chat nuevo solo, como regla común (spec 025): al pasar el aviso de chat largo, la IA escribe el traspaso y abre ella misma el chat nuevo (`start_session` + `detach_session`); el aviso le prohíbe decir que la app lo rechaza sin haberlo intentado y solo deja la frase para pegar si la llamada falla. Ajuste nuevo `chat_nuevo_auto` en `guardianes.json` (por defecto sí; el actualizador lo añade). Comando nuevo `/chat-nuevo si|no|estado` (`longitud.py --chat-nuevo`). La skill `traspaso-in` y la plantilla del índice dicen lo mismo.

## 1.23.1 (2026-11-07)
- El índice de cada IA (`CLAUDE.md`, `GEMINI.md`, `AGENTS.md`, que salen de la misma plantilla) lleva ahora la frase de permiso fijo: el dueño autoriza abrir el chat nuevo de forma automática, para que el filtro del modo auto no deniegue `start_session` (spec 025). Solo llega a proyectos que se instalen desde ahora; en uno ya instalado hay que añadir la frase a mano, porque el actualizador no toca los índices.

## 1.23.2 (2026-11-07)
- `traspaso-in entro`: el chat nuevo debe llamar siempre a `detach_session` con `self` aunque crea que la app lo rechazará (en Guild Control Forever #18, nacido de una tarjeta, se saltó el paso y quedó colgado del #17).

## 1.24.0 (2026-11-07)
- Lecciones apuntadas en el momento y traspaso corto (spec 026). Nuevo guardián `hitos.py` (lo llama `cierre.py`): si hay un error resuelto, cambios en archivos delicados (`lecciones_vigiladas`) o una modificación grande (`hitos_max_archivos`), no deja cerrar hasta apuntar la lección con `lecciones.py` (`/leccion`) o `lecciones.py ninguna "motivo"`. Las lecciones viven en `.brain/lecciones/TEMA.md` con índice; el arranque las lista. El traspaso que carga el chat nuevo es corto (`traspaso.md`, ~1500 caracteres); el historial entero va a `traspaso-completo.md`, se archiva con el mismo sello y se consulta con `/memoria-traspaso`. Plantillas, `traspaso-in`/`traspaso-out`, `guardar_traspaso.py` y textos es/en actualizados. Pruebas `test_lecciones.py` y `test_hitos.py`. Al actualizar, mover a mano `lecciones_video.md` a `.brain/lecciones/video.md` (no hay migración automática).

## 1.25.0 (2026-11-08)
- Edición inglesa de lo que lee la IA y la persona (spec 024, fase 3). Cada `X.md` puede tener su `X.en.md`: las 28 skills (`SKILL.en.md`), `CEREBRO_VIVO.en.md`, `PLANTILLA_TRASPASO.en.md`, `PLANTILLA_NOTA_CHAT.en.md` y las 9 plantillas del kit (`plantillas/*.en.md`, constitución, índice de IA, pendientes…). `actualizar_arnes.py` copia la edición inglesa en el sitio de `X.md` solo si el proyecto tiene `"idioma": "en"` en `guardianes.json` (en español no copia las `.en`; cambiar de idioma y actualizar basta); el manifiesto guarda la huella de las dos. El instalador, con `--idioma English`, monta constitución, índices de IA, pendientes y manual en inglés. Nombres de archivos, carpetas y comandos siguen en español. En este repo: `README.en.md` y `MANUAL_DE_USO.en.md`, enlazados desde los originales. Pruebas nuevas `test_ediciones_en.py` (se reparte) y `test_arnes_paridad_en.py` (esqueleto, marcadores y comandos iguales).

## 1.25.1 (2026-11-08)
- La prueba `test_todos_los_guardianes_usan_textos` solo revisa los guardianes que reparte el arnés (los de `manifiesto.json` o `arnes_instalado.json`); un guardián propio de un proyecto, como el modo auto de LoboHook, ya no la pone en rojo.

## 1.25.2 (2026-11-08)
- Edición inglesa de los dos README que reparte el arnés: `kit-arranque/README.en.md` y `kit-traduccion/README.en.md` (spec 024, fase 3). El instalador con `--idioma English --traduccion` copia el README inglés del kit de traducción. Prueba de paridad ampliada.

## 1.25.3 (2026-11-08)
- Plantilla de spec en inglés (`.brain/specs/_template.en.md`): un proyecto con `"idioma": "en"` la recibe en el sitio de `_template.md` (actualizador e instalador), así las specs nuevas salen en inglés. `test_cada_spec_declara_su_estado` acepta «Status». Prueba de paridad ampliada.

## 1.26.0 (2026-11-08)
- La ayuda de `--help` de `cerrar.py`, `medir.py` y `actualizar_arnes.py` sale en el idioma del proyecto (claves `ayuda_*` de `textos.py`, es/en).

## 1.26.1 (2026-11-08)
- Plantilla de pruebas en inglés (`.brain/pruebas/_plantilla.en.md`): un proyecto con `"idioma": "en"` la recibe en el sitio de `_plantilla.md`. Prueba de paridad ampliada. Con esto la edición inglesa del arnés queda completa (salvo `CAMBIOS.md`, las specs de este repo y la carta maestra, por decisión).

## 1.26.2 (2026-11-08)
- `traspaso-in salgo` (es/en): el traspaso se escribe una sola vez; si ya existe de este chat y nada cambió, no se reescribe (punto 20, b2). El resto del punto 20 ya estaba hecho: probar `start_session` y no decir «rechazada» sin llamarla (1.23.0 y 1.23.1), aviso de chat largo una vez por tramo de 100k (spec 056) y `detach_session` al entrar (1.23.2).

## 1.27.0 (2026-11-08)
- Guardián nuevo `eventos_chat.py` (spec 027, punto 28): hook `PreToolUse` con memoria del chat. Recuerda las instalaciones de librerías del chat y, antes de `git push`, revisa él solo las nuevas con `librerias.py` (que gana `consultar()`); limpio no molesta, vulnerabilidad conocida detiene el push (`permitir "motivo"` para seguir, queda en el registro), sin red no bloquea y lo recuerda en el siguiente push. Solo Python; de npm/cargo/go avisa una vez. Ajustes nuevos en `guardianes.json` (`eventos_chat_*`), textos es/en, instalador y prueba `test_eventos_chat.py`. Los proyectos ya instalados reciben el guardián con `/actualizar`, pero el hook en `.claude/settings.json` se añade volviendo a lanzar el instalador del kit.

## 1.27.1 (2026-11-08)
- Dos arreglos del informe de poda (spec 028, puntos 3.1 y 3.3). El actualizador (`actualizar_arnes.py`) ahora añade a `.claude/settings.json` del proyecto los hooks de guardianes que le faltan (`completar_hooks`; no quita ni cambia los que hay, respeta el `python`/`python3` del proyecto, guarda copia y avisa en el informe), así que un guardián nuevo como `eventos_chat.py` queda activo con `/actualizar` sin volver a lanzar el instalador (reiniciar Claude Code). Y el hook de `eventos_chat.py` solo vigila `Bash` y `PowerShell` (se quitan `Edit`, `Write` y `MultiEdit`: ahorra una ejecución por edición). Pruebas nuevas en `test_arnes_actualizar.py`.

## 1.28.0 (2026-11-08)
- `medir.py --skills` (informe 028, 3.2): uso real de cada skill, leído de los registros de los chats (llamadas a la herramienta Skill y comandos `/skill`; las no usadas salen con 0, con chats y última fecha). Sustituye al campo «Veces», que nadie actualizaba y marcaba 0 en todas: las 29 skills (es/en) ahora apuntan al comando en su sección «Usada». Solo mira los chats de la carpeta pedida (`--proyecto RUTA` para otro). Textos es/en y pruebas nuevas en `test_medir.py`.

## 1.28.1 (2026-11-08)
- Plantilla de constitución (es/en) con una regla nueva (informe 028, 3.5): los bloques de código se escriben con Edit/Write y no con scripts Python en heredoc, y tras editar con script se comprueba la sintaxis. Falló tres veces en cerebro-vivo. Solo la reciben los proyectos nuevos; los ya instalados tienen su propia constitución. Sin cambios de código.

## 1.28.2 (2026-11-08)
- Informe 028, 3.4: `tests/test_esperando_prueba.py` comprueba de punta a punta, con el arnés real instalado en una carpeta temporal, los puntos 14 (actualizador: repone lo borrado, respeta lo tocado, retira a `copias_arnes`), 21 (`traspaso-out salgo` sube la memoria y lista el código suelto) y 26 (`/version`: datos que lee y aviso de versión nueva). Solo pruebas; el código no cambia.

## 1.28.3 (2026-11-08)
- Arreglo de un fallo de 1.28.2: la prueba nueva dependia de `VERSION` y `CAMBIOS.md`, que solo existen en este repo, y se repartio a los proyectos donde fallaba. Se renombra a `tests/test_arnes_esperando_prueba.py` (las `test_arnes_*` no se reparten) y la vieja pasa a retirados: el actualizador la saca de los proyectos que ya la recibieron, con copia.

## 1.28.4 (2026-11-08)
- Spec 029, punto 28 reabierto: el guardián con memoria del chat (`eventos_chat.py`) no veía las librerías instaladas en el `.venv` del proyecto y dejaba pasar `git push` con una vulnerable (fallo hallado por Modelo #59). Ahora pregunta la versión, por este orden, al Python del `.venv`/`venv` del proyecto, a la versión fijada en el comando (`nombre==versión`) y al Python del hook; y si no la encuentra en ninguno **avisa una vez** en vez de callar (texto nuevo `eventos_chat_sin_version`, es/en). Pruebas con un `.venv` real.

## 1.28.5 (2026-11-08)
- Spec 030, hallazgos de Modelo #59 sobre el guardián con memoria del chat (`eventos_chat.py`): ya no recuerda para siempre una librería que no está instalada (desinstalada, o cuya orden se detuvo antes de ejecutarse): la olvida sola si hay `.venv` y no está ni en él ni en el Python del hook; y `2>&1`, `>fichero` y similares ya no se toman por una librería (de ahí el «(2)» del aviso). Prueba con `.venv` real.

## 1.28.6 (2026-11-08)
- Spec 031, punto 33: el aviso de cierre (`cierre.py`) ya no atribuye al chat los cambios sin commitear que trajo `/actualizar` u otro chat. Si el chat editó archivos con Edit/Write, solo cuentan esos; si trabajó solo con la terminal, todo sigue como antes. Límite: lo escrito con la terminal en un chat que también usó Edit puede no avisarse.

## 1.28.7 (2026-11-08)
- Arreglo de `hitos.py` (hallado por Modelo #61): reconocía que se había apuntado la lección (`lecciones.py`) solo si se lanzaba con Bash; con PowerShell, habitual en Windows, el aviso «hito sin lección» se repetía aunque ya estuviera apuntada. Ahora vale también PowerShell. Prueba nueva.

## 1.28.8 (2026-11-08)
- Arreglo de `actualizar_arnes.py` (hallado en LoboHook): al completar el hook de un guardián nuevo, si el proyecto usa el Python del venv entre comillas (`"$CLAUDE_PROJECT_DIR/venv/Scripts/python.exe"`), no lo reconocía y escribía `python` a secas, y el vigilante podía no arrancar. Ahora respeta ese intérprete; con `python`/`python3` todo igual. Prueba nueva.

## 1.29.0 (2026-11-08)
- **Cierre por bloque** (spec 033, propuesta 1 del informe 032): `cierre.py` ya no pide la línea de `decisions.log` en cada respuesta; la pide cuando el chat lleva 15 archivos del proyecto editados sin cerrar (`cierre_bloque_max_ediciones`) o al cerrar con traspaso. Ajustes nuevos `cierre_por_bloque` y `cierre_bloque_max_ediciones` en `guardianes.json` (`cierre_por_bloque: false` vuelve al aviso de cada respuesta). La skill `cerrar-una-tarea` (es/en) lo explica. Pruebas nuevas.
- `medir.py --ritual` (informe 032): coste de los rituales del arnés (memoria, chat nuevo, avisos) frente al trabajo, y avisos del guardián por tipo. Textos es/en y pruebas.
- Spec 034: análisis de fusión de skills (sin ejecutar; espera la aprobación de Darwin).

## 1.29.1 (2026-11-09)
- `arranque.py` guarda un registro de tiempos (`.brain/guardianes/arranque_estado.json`, ignorado por Git): cuánto tarda cada arranque (últimos 20) y, si pasa de 8 s, la pila de dónde está parado (`ultimo_lento`). Para averiguar por qué en Modelo 2 el hook se corta a los 20 s (28 cortes frente a 8 arranques correctos). No cambia lo que muestra el arranque. Prueba nueva en `test_arranque.py`.

## 1.29.2 (2026-11-09)
- `poda.py` y `revisar_indices.py` ya no recorren `vendor`, `outputs`, `dist`, `build`, `site-packages`, `.venv` ni `env` al revisar enlaces de los .md. En Modelo 2 había ~27.000 .md (código de terceros y resultados de pruebas) y el arranque tardaba hasta 36 s (el hook corta a los 20 s). Es la causa hallada con el registro de tiempos de 1.29.1. Prueba nueva en `test_poda.py`.

## 1.30.0 (2026-11-09)
- Nueva skill `seguridad-en-sistemas-reales` (es/en): seis reglas para proyectos que actúan sobre sistemas reales (todo cambio por el motor, fallar hacia lo seguro, no depender de detalles internos del laboratorio, prueba con servidor falso mínimo, entradas raras, lista de comprobación al cerrar). Sale del experimento VMware (rondas 3 y 4; informes en `.brain/archive/`): con estas reglas Cerebro Vivo y ODD quedaron igual de seguros; sin ellas, ambos ataron el motor al laboratorio. Muestra de 1 por casilla: tendencia.

## 1.30.1 (2026-11-09)
- Skill `spec-antes-de-programar` (es/en): ya no exige spec por «más de 2 archivos». Spec obligatoria si toca cuotas, pagos, licencias, despliegue, base de datos, servidores reales o reglas de seguridad; en lo demás, «prueba de retomar» (basta el encargo y el `git diff`) y va por Fast-Track. Cada regla de una spec se escribe una sola vez. Sale del experimento VMware (rondas 1-5): el sobrecoste de Cerebro Vivo venía de spec + aprobador + rechazos en tareas pequeñas; con reglas de seguridad ambos métodos quedaron empatados en coste (≈ 369k frente a ≈ 423k de media; 377k frente a 383k en la ronda 5). Muestra de 1 por casilla: tendencia.

## 1.31.0 (2026-11-10)
- Fábrica de IA, fase 1 (spec 035): plantillas `PLANTILLAS_FABRICA.md` (carta de la fábrica con los topes aprobados, roles, tres puertas de Darwin, encargo, evidencia, huecos y propuestas) y `CARTA_EJECUTORA.md` (reglas reducidas para la IA que ejecuta un encargo), ambas es/en. Solo plantillas: los guardianes (alcance, spec congelada, topes) son la fase 2 y aún no se reparten.

## 1.32.0 (2026-11-10)
- Fábrica de IA, fase 2 (spec 035): nuevo guardián `fabrica.py` (sin IA, es/en en `textos.py`): `congelar` (huella de la spec aprobada), `sellar-carta` (la carta solo la cambia Darwin), `verificar`, `foto` y `alcance` (el encargo debe cumplir un requisito de la spec congelada y la ejecutora solo puede tocar sus archivos permitidos; rechaza sin gastar revisión), `gasto` y `topes` (tope por encargo, por misión, freno semanal de Codex y parada tras dos fallos seguidos). La carta lleva ahora líneas `clave: número` que el guardián lee. Sustituye al prototipo `alcance.py` (archivado). Prueba nueva `test_fabrica.py`. Es una herramienta que se lanza a mano, no un hook; las skills de la fase 3 y la prueba R13 con ella siguen sin hacer.

## 1.33.0 (2026-11-10)
- Fábrica de IA, fase 3 (spec 035): skills nuevas `directora-de-fabrica` y `revisor-independiente` (es/en) y regla 7 en `seguridad-en-sistemas-reales` (R9: ninguna IA cambia un requisito «por seguridad»; lo registra como hueco o propuesta y pregunta). Falta la prueba mínima R13 con todo junto.

## 1.33.1 (2026-11-10)
- Fábrica de IA: se quita el «paso previo: ¿ya existe el producto?» de la skill `directora-de-fabrica` y de `PLANTILLAS_FABRICA` (es/en) y de la spec 035. Fue algo puntual del addon de WoW, no un paso general (aclaración de Darwin).

## 1.34.0 (2026-11-10)
- `medir.py --fabrica --proyecto RUTA` (spec 035, medidor de gasto): suma el gasto de las sesiones de Codex por carpeta de encargo leyendo `~/.codex/sessions` (tokens totales menos lo leído de caché, que es la cifra del tope de la fábrica; ignora las revisiones internas de Codex). Textos en es/en y prueba nueva en `test_medir.py`. Falta el coste de la directora por tarea (punto 31).


## 1.34.1 (2026-11-10)


## 1.34.2 (2026-11-10)
- Fuentes: se añaden el artículo de Stanford «Meta-Harness» (arXiv:2603.28052, marzo de 2026) y Omnigent de Databricks (junio de 2026) en los README (es/en) y en `CEREBRO_VIVO.md` (es/en). Solo texto.


## 1.35.0 (2026-11-10)
- El carril corto «Fast-Track» pasa a llamarse **«Cambio pequeño»** (en inglés **«Small change»**), para no coincidir con el «FTD, Fast-Track Development» de otro proyecto. Cambia en `CEREBRO_VIVO.md`, la carta, las plantillas de índice y la skill `spec-antes-de-programar` (es/en), y en los guardianes `cerrar.py`, `cierre.py` y `eventos_chat.py` (clave nueva `carril_corto` en `textos.py`). `cerrar.py --carril` sigue aceptando «Fast-Track» como alias. Las líneas viejas de `decisions.log` no se reescriben; nadie lee esa columna, así que conviven sin problema.


## 1.35.1 (2026-11-10)
- Arreglo de fondo del hook `pre-commit` del guardián de secretos (pendiente 38): buscaba `.brain/guardianes/secretos.py` con ruta relativa y fallaba en los worktrees (la página en `gh-pages`), donde ese script no existe. Ahora, si no lo halla en la carpeta actual, lo busca en el repo principal vía `git rev-parse --git-common-dir`; si no está en ningún sitio, bloquea con un mensaje claro. Prueba nueva con un worktree real. Un proyecto lo recibe al actualizar y ejecutar `python .brain/guardianes/secretos.py --instalar-hook`.


## 1.35.2 (2026-11-10)
- Fuentes: se añaden los registros de decisiones (Nygard 2011, Fowler, Microsoft, Red Hat y la guía de AWS) y el Spec Kit de GitHub (`constitution.md`) en los README (es/en) y en `CEREBRO_VIVO.md` (es/en). Solo texto.


## 1.35.3 (2026-11-10)
- Fuentes: la «constitución» se atribuye a GitHub (Microsoft), `github/spec-kit` (agosto de 2025, MIT); se añaden `spec-driven.md` y el anuncio de Delimarsky en el GitHub Blog (2-9-2025, no nombra la constitución). README (es/en) y `CEREBRO_VIVO.md` (es/en). Solo texto.


## 1.35.4 (2026-11-11)
- Punto 30: los avisos más comunes de los guardianes (análisis de código, base de datos, pruebas y secretos) dicen ahora cómo arreglar el problema, no solo qué falló. Textos es/en en `textos.py`.


## 1.35.5 (2026-11-11)


## 1.35.6 (2026-11-11)
- Fuentes: «fábrica» se cubre con bibliografía: Cusumano, *Japan's Software Factories* (Oxford University Press, 1991) y Greenfield y Short, *Software Factories* (Wiley, 2004). README (es/en), `CEREBRO_VIVO.md` (es/en) y pie de la página. Solo texto; sin renombrar nada.

## 1.36.0 (2026-11-11)
- Spec 036 (punto 32): `librerias.py` y `eventos_chat.py` vigilan también npm (`package-lock.json`), cargo (`Cargo.lock`) y go (`go.mod`) con OSV.dev; ya no avisan de que no pueden revisarlos. La versión mayor nueva sigue siendo solo de Python.
- Spec 038 (punto 31): `cierre.py` apaga en ese chat un aviso informativo (chat largo, hito sin lección) que sale 3 veces seguidas (`guardian_fallos_max`); el cierre nunca se apaga. `medir.py` da los tokens por tarea terminada (por chat y en `--comparar`).
- Spec 037 (punto 29): `revisar_indices.py` detecta memoria desactualizada en `.brain/pendientes.md` y `constitution.md` (rutas, specs y fichas que ya no existen); solo avisa, con descartes y línea en el arranque.

## Sin versión (2026-11-11)
- Spec 039: `.github/workflows/pruebas.yml` lanza las pruebas en GitHub Actions (Ubuntu y Windows) en cada subida a `main` y en cada pull request. Solo de este repo; no llega a los proyectos, no cambia `VERSION` ni el manifiesto.

## 1.36.1 (2026-11-11)
- Arreglo: el hook `pre-commit` de secretos se instalaba sin permiso de ejecución, así que en Linux y Mac git lo ignoraba y no bloqueaba los secretos. Lo encontró la primera ejecución en GitHub Actions (spec 039).

## 1.37.0 (2026-11-11)
- Nuevo `/fabrica si|no|estado` (spec 040): interruptor del modo fábrica, **recordado entre chats** (`modo_fabrica` en `guardianes.json`). Con `si`, el arranque de cada chat dice «MODO FÁBRICA ACTIVADO» y la IA actúa como directora; con `no`, modo normal. Apagado por defecto; los proyectos con `.brain/fabrica/` de antes no cambian. Nueva skill `fabrica` (es/en), `fabrica.py modo`, textos es/en y pruebas.

## 1.37.1 (2026-11-11)
- `/fabrica si` abre solo el chat de la directora: escribe el traspaso, abre un chat limpio con `start_session` (Opus, sin pedir permiso) y lo separa con `detach_session`. Antes solo escribía el traspaso y Darwin tenía que abrir el chat a mano. Solo cambia la skill (es/en); sin cambios de código.

## 1.37.2 (2026-11-11)
- Arreglo: `fabrica.py` ya no se rompe en consolas de Windows (cp1252) por el emoji de sus mensajes (lo halló la directora de TraductorVoz con `topes`). Con prueba.

## 1.37.3 (2026-11-11)
- La skill `directora-de-fabrica` (es/en) añade el paso de lanzar a la ejecutora Codex por comando (`codex exec -s workspace-write -C carpeta`, entrada cerrada, tope 900 s, foto con `--repo` de esa carpeta, pruebas corridas por la directora, permiso de Darwin en cada lanzamiento, y si falla, texto para pegar a mano). Solo cambia la skill; sin cambios de código.

## 1.37.4 (2026-11-11)
- La skill `directora-de-fabrica` (es/en) ya no pide permiso a Darwin en cada lanzamiento de Codex: la directora lanza sola y solo para si salta un tope, van dos fallos seguidos o pasa algo imprevisto. Un solo fallo tampoco se pregunta (se anota con `--fallo` y se relanza); solo el segundo seguido. Las puertas (a) y (c) siguen siendo de Darwin. Solo cambia la skill.

## 1.38.0 (2026-11-11)
- La fábrica deja elegir la IA obrera: la carta (plantilla es/en) trae la línea «Ejecutora por defecto» (Codex, Claude o «la que decida la directora»), y la skill `directora-de-fabrica` (es/en) explica cómo lanzar Claude como obrera (subagente Sonnet en su worktree) además de Codex. Sin cambios de código; `fabrica.py` ya contaba gasto y fallos por papel.

## 1.38.1 (2026-11-11)
- El revisor de la fábrica es, por defecto, un subagente de solo lectura (Sonnet) que recibe solo el encargo, el requisito y el diff; su informe se guarda en `.brain/fabrica/evidencia/`. Un chat propio visible solo si Darwin lo pide. Cambian las skills `directora-de-fabrica` y `revisor-independiente` (es/en); sin cambios de código.

## 1.39.0 (2026-11-11)
- Skill nueva `revisor-de-consumo` (es/en): subagente de solo lectura que, al terminar un módulo o la misión de una fábrica, busca gasto de recursos de más (CPU, memoria, disco, red, batería) y mide cuando puede. La directora decide: lo que incumple el presupuesto de la spec vuelve a la ejecutora como encargo de arreglo; lo demás va a propuestas y se pregunta a Darwin.
- La plantilla de la spec y la skill `directora-de-fabrica` piden ahora un **presupuesto de recursos** en la spec («sin presupuesto» si no importa). Sin cambios de código.

## 1.39.1 (2026-11-11)
- `/fabrica si` abre el chat de la directora con Opus y esfuerzo medio, y lo llama «directora #N» (la cuenta N se lleva en `.brain/fabrica/directora_n.txt`). Comprueba después con `get_session` que quedó así y lo corrige si el chat que lo abrió no era Opus. Solo cambia la skill `fabrica` (es/en).

## 1.40.0 (2026-11-12)
- `medir.py --fabrica` enseña ahora también el gasto de la directora (Claude): sus chats del proyecto con tokens nuevos + salida (sin caché), además del gasto de Codex por encargo. Probado con TraductorVoz (1 chat de directora, 241k; Codex 18 sesiones, 994k). No cuenta los subagentes de Claude (obrera o revisor), que no tienen registro propio. Con prueba y textos es/en.

## 1.40.1 (2026-11-12)
- Punto 30: 18 avisos de los guardianes (fábrica, base de datos, traspaso e índices) dicen ahora **cómo arreglarlo**, no solo qué falló (por ejemplo, «vuelve a congelarla con `fabrica.py congelar SPEC`» o «para y pregunta a Darwin antes de relanzar»). Solo se añaden frases al final; el texto anterior no cambia. En español e inglés.

## 1.40.2 (2026-11-12)
- Punto 37 (b): `test_soporte_mac` ya no falla en los proyectos. Comprobaba que `instalar_kit.command` tuviera fin de línea Unix, pero en un proyecto Git de Windows lo baja con CRLF. Ahora solo se comprueba en el repo del arnés (donde existe `manifiesto.json` y `.gitattributes` lo fija en LF) y fuera se salta. Probado simulando un proyecto con el archivo en CRLF.

## 1.41.0 (2026-11-12)
- Punto 36 (spec 041): la **prueba de retomar** pasa a ser segundo criterio del cierre por bloque. Antes del tope de 15 ediciones, si otra IA no podria seguir solo con la peticion y el `git diff` (hay una decision, una causa o un paso pendiente solo en la conversacion), se cierra ya. Regla en la skill `cerrar-una-tarea` (es/en) y una frase en el aviso del guardian de cierre (es/en). El guardian no juzga: el contador de 15 sigue de red de seguridad. Se mide con `medir.py --ritual`.

## 1.42.0 (2026-11-12)
- Spec 042 (punto 19): **modo colaborativo** y Gemini como obrera. Comando `/colabora si|no|estado` (`colabora.py` + skill es/en): enciende `modo_colaborativo`, crea `.brain/colaboracion.md` desde la plantilla `biblioteca/IAS_COLABORATIVAS.md` (es/en) y pone UNA linea que remite a el en `CLAUDE.md`, `AGENTS.md` y `GEMINI.md`; el arranque lo recuerda entre chats. Ajuste nuevo `indices_ajenos` en `guardianes.json` (R12 de la spec 035): el instalador y el actualizador no tocan esos indices. La skill `directora-de-fabrica` y la carta de la ejecutora admiten a **Gemini** (`gemini -p ... --approval-mode auto_edit`, solo texto, traducciones y documentacion); **no probado con Gemini**: falta que Darwin inicie sesion y corra un encargo minimo. 13 pruebas nuevas.

## 1.43.0 (2026-11-12)
- Spec 043 (punto 19): **proyectos hermanos**. Guardian `hermanos.py` (solo lectura, no hace `fetch`): con `proyectos_hermanos` en `guardianes.json` (`{nombre, ruta, rama, archivo_portar}`; vacio por defecto) compara los commits del hermano con el archivo de portar de este proyecto (secciones `Ultimo portado`, `Pendiente`, `Hecho`, es/en) y el arranque avisa «N commits de X sin portar»; si el hermano no es accesible, calla. Plantillas `PLANTILLA_PORTAR` y `PLANTILLA_HALLAZGOS` (es/en), skill `hermanos` (es/en) e instalador con el guardian nuevo. **Arreglo de la 1.42.0:** la plantilla `IAS_COLABORATIVAS` (es/en) no estaba en la lista que se reparte, asi que `/colabora si` no la encontraba en los proyectos; ahora se reparte. 11 pruebas nuevas con dos repositorios de juguete; **sin probar contra proyectos reales** (falta la prueba a mano de la spec, solo lectura).

## 1.44.0 (2026-11-12)
- Spec 044 (punto 23): **auditor**. Skill `/auditor` (es/en) y guardian `auditor.py`: dice quien audita en cada modo (`general`, `cierre`, `spec`) y da el comando de Codex en solo lectura (en Windows con `windows.sandbox="unelevated"`, sin lo cual Codex no puede ejecutar `python`). Reparto decidido tras dos rondas de fallos plantados: el interno (Sonnet 5.5 medio) siempre; la IA externa (Codex) en revision general y cierre de spec, y en cierres rutinarios solo con `auditor_externo` en `siempre`; en `no` no se llama a ninguna IA externa. `cierre.py` **solo avisa** tras cambios de codigo o configuracion si `auditor_cierre` esta encendido (no avisa si solo se tocaron documentos). Ajustes nuevos en `guardianes.json`: `auditor_cierre`, `auditor_externo`, `auditor_modelo`, `auditor_modelo_externo`, `auditor_esfuerzo`, `auditor_ignorar_extensiones`, `revision_sensibles`. Plantilla `PLANTILLA_INFORME_REVISION` (es/en), linea informativa en el arranque si el externo no esta en el valor por defecto, prueba `test_auditor.py`.

## 1.44.1 (2026-11-12)
- Correcciones del auditor (spec 044) halladas por el propio auditor (Sonnet + Codex, informe en `.brain/archive/informe-auditor-sobre-044-2026-11-12.md`): `/auditor cierre|externo` ya no borra el resto de `guardianes.json` si está roto o tiene BOM (no escribe y avisa; BOM se lee); el aviso de cierre no se apaga con el cierre por bloques ni salta si la respuesta no editó nada; un ajuste con tipo raro ya no tumba el cierre; `auditor_cierre` es verdadero por defecto en todos los sitios y acepta «false»/«no»/«0»; los valores que entran en el comando de Codex se validan; `revision_sensibles` ahora se lee (`quien cierre ARCHIVO…` sugiere el externo); README/LICENSE no cuentan como código; el arranque normaliza `auditor_externo`. Pruebas nuevas (40 en `test_auditor`). Documentado en la spec 044 que `.brain/*` y `.claude/*` quedan fuera del aviso.

## 1.44.2 (2026-11-12)
- Segunda auditoría (Sonnet + Codex) sobre la 1.44.1: confirman corregidos los hallazgos anteriores y hallan fallos menores, ya arreglados: una lista de extensiones vacía (`[""]`) o sin punto (`"md"`) apagaba el aviso de cierre; un modelo o esfuerzo que parece una opción (`-s`) entraba en el comando de Codex; un JSON anidado enorme daba traceback; `/auditor estado` con el archivo roto no avisaba de que mostraba valores por defecto; `auditor_modelo` sin sanear. **Sin cambiar (decidido):** el aviso puede repetirse en cada respuesta con ediciones (no pasa por el apagado de la spec 038) y, con ediciones hechas por terminal, cuenta todos los cambios de git; `sensible` casa por subcadena.

## 1.44.3 (2026-11-12)
- El aviso del auditor de cierre ahora pasa por el apagado de avisos repetidos (spec 038): si sale 3 veces seguidas en el mismo chat sin cambiar nada, se avisa de que se apaga y no se repite en ese chat (`evaluar(..., auditor_aparte=lista)`; `main` lo trata como informativo). Probado con el hook `Stop` real en un repo temporal: avisa 3 veces y calla.

## 1.44.4 (2026-11-12)
- Corrección de raíz: 4 pruebas del método (3 de `test_auditor.py`, 1 de `test_colabora.py`) comprobaban las ediciones en inglés y `generar_manifiesto.py`, que solo existen en el repo del arnés, y fallaban en los proyectos que las recibían (visto al actualizar LoboHook a la 1.44.3). Se mudan a `tests/test_arnes_reparto.py`, que no se reparte, con una prueba que vigila que siga sin repartirse. El actualizador quita de los proyectos lo que ya no llega. No cambia nada de lo que hace el arnés.
- Nuevo en la plantilla de constitución de los proyectos (es y en): regla 12, «un parche se llama parche» (pedido por Darwin).

## 1.44.5 (2026-11-12)
- La directora de fábrica lanza a Codex con `-m gpt-6-luna -c model_reasoning_effort=max` y tope de 1800 s (antes: el modelo y esfuerzo del `config.toml` de Codex, 900 s). Pedido por Darwin; en la skill `directora-de-fabrica`, es y en. Sin probar en un encargo real con esfuerzo máximo.

## 1.44.6 (2026-11-12)
- El chat nuevo de la directora de fábrica se separa solo del chat que lo abrió: paso 0 en la skill `directora-de-fabrica` y frase añadida al encargo con que `/fabrica si` abre ese chat (es y en). Antes solo lo separaba el chat de fuera, y si la app lo rechazaba quedaba colgado. Sin probar con una directora real.

## 1.44.7 (2026-11-12)
- Limpieza de fuentes por orden de Darwin: quitada una fuente externa de las Fuentes (README es/en, cabecera de CEREBRO_VIVO es/en y pie de la página pública) y de los registros, notas y cambios; el historial de git se reescribió sin esas menciones. Solo texto.

## 1.45.0 (2026-11-12)
- Nuevo `/diapositivas` (spec 045, punto 49): convierte un tema (`resumen`, `version`, `traspaso`, `auditoria`) o un documento entero (`doc NOMBRE`) en una presentación `.html` autocontenida que se abre en el navegador, sin instalar nada y sin conexión; flechas, `o` para ver todas, Ctrl+P para PDF. Script `diapositivas.py` (también `--buscar NOMBRE` y `--comprobar ORIGINAL DIAPOSITIVAS`), skill es/en, plantilla es/en y textos es/en. En modo documento: índice, una diapositiva por sección y partes enlazadas pasadas 20. El HTML del `.md` se escapa, solo hay enlaces http(s) o relativos y una política impide cargar nada de internet. Los `.html` no se suben a Git. Sin probar con Darwin en un trabajo real.

## 1.46.0 (2026-11-12)
- Diagramas en `/diapositivas` (spec 046, fase 1): un bloque ```` ```mermaid ```` con `flowchart` (LR, RL, TB, TD, BT; cajas, rombos, flechas con etiqueta, punteadas y gruesas) o `sequenceDiagram` (participantes, mensajes, notas, autonumber) se dibuja como SVG dentro del `.html`, sin internet ni librerías (`diagramas.py`, nuevo). Si no se puede dibujar (tipo no soportado, línea rota o demasiado grande) queda como texto y el script avisa en es/en. Skill, plantilla y manual al día; `test_diagramas.py`. Sin probar por Darwin; clases, estados, tarta, ER y Gantt quedan para fases posteriores.

## 1.46.1 (2026-11-13)
- `diagramas.py`: los dibujos anchos (secuencia) ya no se agrandan hasta un texto mucho mayor que el de las cajas; el SVG lleva un `max-width` de 1,2 veces su ancho.

## 1.46.2 (2026-11-13)
- `/diapositivas`: subviñetas. Una línea de lista con más sangría (2 espacios) cuelga de la anterior, hasta 3 niveles; antes se aplanaban. Con 3 pruebas nuevas, plantilla es/en y skill es/en al día.


## 1.46.3 (2026-11-13)
- `fabrica.py alcance` con un archivo de encargo que no existe: avisa en llano (es/en) y apunta a la plantilla, en vez de soltar un error técnico. Sin probar por Darwin.


## 1.46.4 (2026-11-13)
- `hitos.py`: un error solo cuenta como «resuelto» si vuelve a funcionar el mismo comando o script que falló (antes bastaba cualquier comando de consola). Recorta el aviso de hito sin lección, que era el 62 % de los avisos del guardián. Con 2 pruebas nuevas. Sin probar por Darwin.


## 1.46.5 (2026-11-13)
- `hitos.py`: el aviso de hito sin lección ya no cuenta como fallo la palabra «error» suelta, que salía al leer o buscar código. Solo mira marcas precisas (`Traceback`, `Exit code`, `FAILED`, `...Error:`) y solo en consola; en `Read`, `Grep` o `Edit` cuenta únicamente si la herramienta falla de verdad. Con 3 pruebas nuevas. Sin probar por Darwin.


## 1.46.6 (2026-11-13)
- Gemini deja de ser ejecutora de la fábrica (spec 042, parte B), por orden de Darwin: Google cerró el comando `gemini` para cuentas personales y no se quiere pagar. La skill `directora-de-fabrica` (es/en) lo dice y la carta de la ejecutora queda en «Claude o Codex». `/colabora` y `indices_ajenos` se mantienen (probados por Darwin); el índice `GEMINI.md` sigue siendo opcional.

## 1.47.0 (2026-11-13)
- Pendiente 48: cada línea nueva de `decisions.log` lleva un **tipo fijo** en el segundo campo (`AAAA-MM-DD | tipo | quién (chat) | qué | carril`), para filtrarla con `grep "| arnes |" .brain/decisions.log`. `cerrar.py` acepta `--tipo` (arnes, leccion, decision, spec, pendiente, memoria, otro; por defecto «otro»); la línea automática de `cierre.py` usa `auto` y la de `eventos_chat.py` usa `guardian`. Las líneas antiguas no se tocan y los guardianes que leen el registro (arranque, cierre) no cambian. Documentado en `CEREBRO_VIVO` y en la skill `cerrar-una-tarea` (es/en). Pruebas nuevas del formato.

## 1.48.0 (2026-11-13)
- Pendiente 47: **efecto en cadena al cerrar** (`cierre.py`). Cuando el chat cierra una tarea, avisa de documentos que el cambio puede haber dejado viejos: por ejemplo, tocó una spec y no `pendientes.md`, tocó una decisión y no su índice, tocó la constitución y no `CLAUDE.md`, o tocó un guardián y no el manual. Solo avisa (no bloquea) y, si se repite sin atenderse, se apaga en ese chat (spec 038). Las reglas van en `cadenas` de `guardianes.json` (`si`, `salvo`, `avisar` es/en; cada proyecto añade las suyas) y se apaga todo con `cadenas_activas: false`. Textos es/en y 6 pruebas nuevas.

## 1.49.0 (2026-11-13)
- Pendiente 45: **respuestas guardadas**. Nuevo guardián `respuestas.py` y skill `/guardar-respuesta` (es/en): archiva en `.brain/respuestas/AAAA-MM-DD-titulo.md` una respuesta o comparación útil de un chat con su fuente, aunque no venga de un fallo (las lecciones solo nacen de un problema resuelto). Genera `indice.md` (la más nueva primero), no pisa una respuesta con el mismo título y fecha, exige título y fuente, tope de 8 KB y admite el texto por la entrada estándar (`-`) para no usar heredocs. Entra en el kit (`instalar.py`), en el índice de experiencia y en el manual. Textos es/en y 6 pruebas nuevas.

## 1.50.0 (2026-11-13)
- Pendiente 44 (spec 048): **revisión del contenido de `.brain/`**. Nuevo guardián `revisar_contenido.py` y skill `/revisar-contenido` (es/en). Solo lectura y sin bloquear: avisa de páginas de `.brain/` que nadie enlaza, de frases que ya no son ciertas en `architecture/` y `biblioteca/` (ruta que no existe, «versión actual» distinta de `VERSION`, «hay N skills» falso) y de topes contradictorios de un mismo archivo entre documentos. El arranque da **una línea** (solo si hay hallazgos y han pasado `revision_contenido_dias`, 30 por defecto; se apaga con `revision_contenido_activa`). La skill hace *buscar y refutar* con **otra IA** (un subagente nuevo sin el contexto de la primera; segundo juez opcional de otra IA para lo dudoso). Lo descartado queda en `revision_contenido.json`. Textos es/en, 18 pruebas nuevas. **Sin probar por Darwin.**

## 1.50.1 (2026-11-13)
- `revisar_contenido.py` (spec 048): tras la primera pasada real, la otra IA que refutó los hallazgos vio que el guardián no leía `decisions.log` ni `CAMBIOS.md` ni reconocía «informe NNN», y marcaba como huérfanas páginas que sí estaban citadas. Ahora cuenta ambos archivos y «informe NNN» como menciones. Una prueba nueva (19 en total).

## 1.51.0 (2026-11-14)
- Pendiente 46 (spec 049): **búsqueda local en la memoria**. Nuevo guardián `buscar.py` y skill `/buscar-en-la-memoria` (es/en). Pregunta a `.brain/` (lecciones, decisiones, specs, respuestas, registro) con unas palabras y devuelve los mejores archivos con título y las líneas donde salen. Sin índice (recorre la memoria en cada consulta, unos 470 KB tardan milisegundos), sin tildes ni mayúsculas, sin palabras vacías, más peso al título y a los encabezados y tope para que un archivo largo no gane solo por repetir. `--solo`, `--max`, `--archivo` (incluye `archive/`), `--json`. Solo lectura. Umbral para pasar a un índice: 5 MB o más de 1 segundo. Textos es/en, pruebas nuevas. **Sin probar por Darwin.**

## 1.52.0 (2026-11-14)
- Spec 050, **fase 1** (modo automático de la fábrica): ajuste `fabrica_automatica` (apagado por defecto, solo vale con `modo_fabrica`), orden `fabrica.py automatico si|no|estado` (`estado` dice si falta la carta sellada, el criterio de «esperado» en `.brain/fabrica/esperado.md` o una rama de trabajo distinta de `main`), `modo no` y `modo normal` lo apagan también, aviso «Modo fábrica AUTOMÁTICO» en el arranque, skill `/fabrica` ampliada (es/en) y textos es/en. Solo el interruptor: todavía no hay revisor de spec, ni prueba de uso real, ni bloqueos (fases 2 a 5). 6 pruebas nuevas. **Sin probar por Darwin.**

## 1.53.0 (2026-11-14)
- Spec 050, **fase 2** (revisor de spec): skill `revisor-de-spec` (es/en) y, en `fabrica.py`, `sellar-negocio` (huella de `.brain/fabrica/negocio.md`, que `verificar` vigila), `veredicto` (valida el veredicto de la otra IA: línea APROBADA/RECHAZADA, secciones (a) negocio no cubierto, (b) requisito inventado, (c) hueco, (d) contradicción; **todo hallazgo cita una frase real** del negocio, la spec o specs anteriores, y un rechazo sin cita no cuenta; marca los huecos `[GRANDE]` que suben a Darwin) y `vueltas` (tope de 3 rechazos, luego parar y preguntar). Manual y textos es/en. Tras la auditoría de cierre se endureció: las cuatro secciones son obligatorias, no se valida sin negocio sellado e íntegro, las citas mínimo 12 caracteres, todas deben existir y al menos una salir de la fuente de su sección, listas numeradas y encabezados `####` o en negrita no se cuelan, un archivo que no es UTF-8 no rompe el guardián, el contador de vueltas aguanta un JSON roto y un `[GRANDE]` sube aunque su cita no valga. 17 pruebas nuevas. Prueba con revisores reales (Sonnet, otro chat; **no** se probó con Codex): la spec 049 buena y tres copias dañadas a propósito (requisito inventado, parte del negocio omitida, contradicción), 2 vueltas cada una = 8 veredictos. Las 2 buenas salieron APROBADA y las 6 dañadas RECHAZADA con cita válida en la sección esperada; el guardián dio por válidos los 8. Un revisor añadió un hallazgo (b) discutible en la copia «omitida». Muestra pequeña: no demuestra fiabilidad. **Sin probar por Darwin.**
- (1.53.0) Receta corta para instalar con Gemini: `.brain/biblioteca/GUIA_GEMINI.md` y `GUIA_GEMINI.en.md`, enlazada desde `GUIA_INSTALACION.md`. Avisa de que con `--ias gemini` solo no se copian las skills (`.agents/skills/` pide `AGENTS.md`). Probado el instalador en carpeta de prueba; **sin probar dentro de Antigravity real.**
- (1.53.0) Receta corta para instalar con Codex: `.brain/biblioteca/GUIA_CODEX.md` y `GUIA_CODEX.en.md`, enlazada desde `GUIA_INSTALACION.md`. Probado el instalador con `--ias codex` en carpeta de prueba (crea `AGENTS.md` y `.agents/skills/`); **sin probar dentro de Codex real.**

## 1.54.0 (2026-11-14)
- Spec 050, **fase 3** (criterio de «esperado» y rama de trabajo): en `fabrica.py`, orden `arrancar` que, con el modo automático activo, **bloquea** (código 1) si falta `.brain/fabrica/esperado.md`, si sus campos obligatorios («Cómo se sabe que salió bien» y «Casos malos», o sus equivalentes en inglés) están vacíos, siguen en plantilla (`<…>`) o son demasiado cortos, o si se está en `main`/`master`/cabeza suelta; `foto` (el arranque de cada encargo) la llama sola. Fuera del modo automático no cambia nada. Sección 9 nueva en `PLANTILLAS_FABRICA` (es/en) con la plantilla del criterio; `automatico estado` ahora avisa de un criterio a medias. 11 pruebas nuevas, suite en verde. **Sin probar por Darwin ni en un proyecto real.**

## 1.55.0 (2026-11-14)
- Spec 050, **fase 4** (prueba de uso real): skill `prueba-de-uso-real` (es/en) con cómo probar cada tipo de producto, dónde queda la evidencia y qué se marca «no probado»; y, en `fabrica.py`, orden `entregar REQ` que, con el modo automático activo, **bloquea** (código 1) dar un requisito por entregado si falta `.brain/fabrica/evidencia/REQ.md`, si falta algún campo o sigue en plantilla, si «Probó» es igual que «Construyó», si «Criterio probado» no cita entre «…» una frase literal de `esperado.md`, si un archivo de evidencia no existe, está vacío o queda fuera de `.brain/fabrica/evidencia/`, o si el resultado no es «verde» (rojo vuelve a la ejecutora; no probado pasa a Darwin). Sección 10 nueva en `PLANTILLAS_FABRICA` (es/en). Fuera del modo automático no cambia nada. 13 pruebas nuevas, suite en verde. **Límite conocido:** el guardián no puede saber si de verdad se ejecutó lo que la evidencia dice, ni si «Probó» es de verdad otra IA (compara los nombres escritos); eso lo cubre el revisor y la prueba de Darwin. **Sin probar por Darwin ni en un proyecto real.**

## 1.56.0 (2026-11-14)
- Spec 050, **fase 5** (informe de entrega y frenos), en `fabrica.py`: `frenos --encargo N` (con el modo automático activo) para el encargo a los **3 fallos** (cuenta los `gasto --fallo` de ese encargo) o a los **30 minutos sin avance**, y deja `.brain/fabrica/estado/parada-N.md` con dónde quedó; solo Darwin reanuda (`frenos --reanudar`, que pone fallos y reloj a cero). `avance --encargo N` anota avance a mano; `gasto` sin fallo, `foto` y `entregar` lo anotan solos, y `foto` aplica los frenos al arrancar cada intento. La carta puede cambiar los topes (`auto_reintentos_max`, `auto_atasco_minutos`). `informe [ARCHIVO]` valida `.brain/fabrica/informe.md`: las seis secciones (pedido, hecho, extra, probado, no probado, decisiones por su cuenta), ninguna vacía sin explicación. Sección 11 nueva en `PLANTILLAS_FABRICA` (es/en). Fuera del modo automático los frenos no hacen nada. 17 pruebas nuevas, suite en verde. **Límite conocido:** el reloj de atasco solo se mueve cuando alguien lo marca (el guardián no vigila en segundo plano); lo comprueba al arrancar cada intento y cuando la directora lo ejecuta. **Sin probar por Darwin ni en un proyecto real.**

## 1.60.0 (2026-11-15)
- Arreglos de la fábrica en modo automático tras revisar la primera misión real (empresa-virtual-sim): **(1) topes** (`fabrica.py`): ahora cuentan el gasto de todos los papeles (antes la carta decía «de Codex» y el guardián sumaba todo), el aviso de parada lo desglosa por papel, `tope_encargo_tokens` pasa a 800.000 y `tope_mision_tokens: 0` se calcula solo (encargos × 350.000; la misión real gastó ~320.000 por encargo); la línea nueva `topes_papeles` de la carta elige qué papeles cuentan. **(5) comando nuevo `ampliar-topes`**: con el OK de Darwin (p. ej. una spec nueva con más encargos) reabre los topes de una vez, solo suben y quedan anotados en `estado/topes-ampliados.json` sin tocar la carta sellada. **(2) skill `directora-de-fabrica`** (es/en): lanzar Codex y subagentes siempre en segundo plano, adelantar lo independiente y seguir sin preguntar al volver, para que Darwin no tenga que empujar con «sigue con…». **(3) skill `revisor-de-spec`** (es/en): en la búsqueda (a), cada objetivo declarado del negocio debe tener al menos un requisito que lo cumpla. **(4) `fabrica.py informe`** exige nombrar todos los requisitos (R1, R-2…) de la spec congelada vigente: con una spec nueva el informe viejo ya no pasa. Plantillas de la fábrica y textos del guardián al día en es y en; pruebas nuevas.

## 1.59.3 (2026-11-15)
- El chat nuevo de un traspaso se separa del anterior siempre: la skill `traspaso-in` (es/en) y el encargo que deja el aviso de chat largo (`textos.py`) lo dicen expreso y avisan de que no se salte por miedo a cortar los avisos de resultados (caso real: empresa-virtual-sim #4 lo saltó y quedó colgado del #3; que separarse corte los avisos no consta). Prueba nueva `SeparaseAunqueCreaQueCortaAvisosTest`.

## 1.59.2 (2026-11-15)
- El `CLAUDE.md` que instala el kit (es/en) cita con ruta completa `hechos-indice.md`, `hitos.py` y `_template.md`: con el nombre corto el revisor de índices los daba por referencias rotas en cada proyecto nuevo (hallado en DemonFramework 2.0). Prueba nueva `RutasCompletasEnElIndiceTest`.

## 1.59.1 (2026-11-15)
- Arreglos de los 4 hallazgos del auditor sobre la 1.59.0: la skill `directora-de-fabrica` (es/en) remite a la sección 3 de la spec 050 con las paradas completas y los «nunca»; en automático mandan los 3 reintentos y el atasco de la sección 5 (no «dos fallos»); aclara que el hueco pequeño conservador solo matiza el paso 3 en automático y dónde se anota, que el hallazgo de consumo sin presupuesto se sigue preguntando, y nombra `gasto`/`topes`, la prueba de uso real y `entregar`. La prueba `DirectoraAutomaticoTest` vigila ahora esas marcas.

## 1.59.0 (2026-11-15)
- Modo automático: la skill `directora-de-fabrica` (es/en) dice ahora que, con el modo automático activo, la directora **no pregunta entre encargos**: lanza el siguiente en cuanto el anterior pasa el alcance, las pruebas y la revisión aparte, y solo para por lo que la spec 050 reserva a Darwin (tope, dos fallos o freno, hueco grande, requisito nuevo, subir, borrar, secretos, proyectos ajenos). Hallazgo de la primera prueba real (`empresa-virtual-sim`): la regla solo estaba en la spec y en `/fabrica`, no en la skill que sigue la directora. Con prueba nueva en `test_fabrica.py`.

## 1.58.2 (2026-11-14)
- La skill `revisor-de-spec` (es/en) anota la prueba con una segunda spec de otro tipo (spec 001 de VMware, cimientos de seguridad), Claude Opus a ciegas, 1 repetición por caso: acertó los 4 casos y el guardián validó los 4 veredictos. Límites anotados: negocio redactado desde la propia spec, una repetición, un revisor. Solo documentación.

## 1.58.1 (2026-11-14)
- La skill `revisor-de-spec` (es/en) anota la repetición con un segundo revisor (Claude Opus, 3 repeticiones por caso): spec buena aprobada 3/3, requisito inventado 3/3, negocio omitido 3/3 y contradicción 3/3. Probado solo con una spec; falta otra de distinto tipo.

## 1.58.0 (2026-11-14)
- Revisor de spec probado con specs dañadas a propósito (spec 050, fase 2), 3 repeticiones por caso con Codex: detecta el requisito inventado 3/3, la contradicción 3/3 y el negocio omitido 2/3 (las 3 veces rechazó). Sin reglas de justicia rechazaba una spec buena 3/3; con ellas la aprueba 2/3. La skill `revisor-de-spec` (es/en) recoge las reglas: procedencia y convenciones heredadas no son hallazgos, un caso límite decidido de forma conservadora no es requisito inventado, y hay que pasarle la spec anterior para las contradicciones.

## 1.57.0 (2026-11-14)
- Arreglos de los hallazgos del experimento de la fase 6 (spec 050): el guardián `alcance` entiende `R-1` igual que `R1` (la plantilla decía `R-n`) y no cuenta como cambio de la ejecutora la spec congelada que la directora corrige y vuelve a congelar; las pruebas que leen las ediciones `.en.md` solo las exigen en el repo del arnés (un proyecto en español no las recibe, y fallaban 5 tras `actualizar`); la skill `revisor-de-spec` (es y en) explica cómo lanzar a Codex pegando el texto en la orden.

## 1.60.1 (2026-11-15)
- Arreglo: la prueba `test_skill_y_encargo_lo_dicen` exigía `traspaso-in/SKILL.en.md`, que un proyecto en español no recibe (falló en empresa-virtual-sim al pasar a 1.60.0). Ahora la salta si falta la edición inglesa.

## 1.60.2 (2026-11-15)
- Arreglo: en modo fábrica, el aviso de chat largo ahora manda abrir el chat nuevo como la directora (Opus, esfuerzo medio, «directora #N», `directora_n.txt`) y comprobarlo con `get_session`. Antes el chat nuevo salía en Sonnet y con el nombre del proyecto (caso real: empresa-virtual-sim #4 y #5). Texto es/en y prueba nueva.

## 1.60.3 (2026-11-15)
- Arreglo: en modo fábrica automático, abrir el chat nuevo ya no puede dejar la línea parada esperando que Darwin pulse la tarjeta de la app. El aviso de chat largo manda intentar `start_session` una vez y, si la app lo rechaza o solo deja tarjeta, usar el plan B: una tarea programada de una sola vez (a 1 minuto) que abre el chat de la directora; el chat viejo le pone título «directora #N», Opus y esfuerzo medio, le manda «Empieza» y borra la tarea. Probado el 2026-11-15: la tarea abre el chat y se puede renombrar y cambiar de modelo. Texto es/en y prueba nueva.

## 1.60.4 (2026-11-15)
- Mejora de la skill `directora-de-fabrica` (es/en), a raíz de empresa-virtual-sim #6: la directora dejó a Codex trabajando con un vigilante de 10 minutos y solo dijo «espero su resultado», y Darwin tuvo que escribir «sigue». Ahora, al esperar, dice qué espera, desde cuándo, cuánto suele tardar y cuándo vuelve a mirar; si caduca el vigilante antes que Codex, comprueba el estado y lo relanza sin esperar a Darwin; y si Darwin escribe «sigue» mientras espera, contesta con el estado real.

## 1.60.5 (2026-11-15)
- Arreglo: en modo fábrica automático, el aviso firme de chat largo (con el plan B de la tarea programada) se repite cada 20.000 tokens y no cada 100.000. Caso real: empresa-virtual-sim #6 recibió el aviso una sola vez a los 200.000, no pudo abrir el chat y siguió hasta 283.000 sin otro aviso del arnés.

## 1.60.6 (2026-11-16)
- Nuevo aviso en el arranque: si el `CLAUDE.md` del proyecto no existe o no trae la frase que autoriza abrir el chat nuevo sin preguntar, lo dice (es/en). Caso real: Prominimap pasó de Gemini y Codex a Claude sin `CLAUDE.md`; el modo automático de Claude Code denegó `start_session` a los 205.000 tokens y quedó solo una tarjeta. El actualizador no toca `CLAUDE.md`, así que la frase no llegaba sola.

## 1.60.7 (2026-11-16)
- Cambio de método (orden de Darwin): el auditor es **externo (Codex) por defecto** en todas las auditorías (general, cierre y spec) y el interno es **opcional** (`auditor_interno: opcional|siempre`; `/auditor interno ...`; `auditor.py quien MODO --interno` para una vez). Si el externo no corre (`auditor_externo: no`, o `general-y-spec` en un cierre rutinario) audita el interno. Los proyectos que ya tengan `auditor_externo` escrito en su `guardianes.json` conservan su valor; el arranque anuncia si es distinto de `siempre`.

## 1.60.8 (2026-11-16)
- Arreglo de prueba: `test_ajustes_por_defecto_del_repo` exigía que el `guardianes.json` de cada proyecto valiera `siempre`; en los proyectos que ya tenían `auditor_externo: general-y-spec` escrito la prueba salía roja tras la 1.60.7 (visto en Prominimap). Ahora solo comprueba que el valor sea reconocible.

## 1.60.9 (2026-11-16)
- Cambio de método (orden de Darwin): como el auditor externo (Codex) es ahora el de siempre, el actualizador pasa `auditor_externo` de «general-y-spec» a «siempre» **una sola vez** al subir de una versión anterior a la 1.60.9, y lo dice en el informe (es/en). No distingue si ese valor era el de fábrica o una elección: quien quiera lo antiguo escribe `/auditor externo general-y-spec` y ya no se vuelve a tocar. Otros valores (`no`, `siempre`) no se tocan.


## 1.60.10 (2026-11-16)
- Cambio de método (orden de Darwin): la fábrica ya no hace la revisión aparte en un **encargo pequeño** (como máximo 3 archivos de interfaz, texto o estilo, sin tocar datos, seguridad, red o servidor, dinero ni accesos; ante la duda, no es pequeño). Ese encargo se cierra con el alcance, las pruebas de la directora, la lectura del diff y, en automático, la prueba de uso real, y el informe anota que no tuvo revisión aparte. Skill `directora-de-fabrica`, es y en.


## 1.60.11 (2026-11-16)
- Cambio de método (orden de Darwin, idea de la directora de empresa-virtual-sim): **camino corto** en la fábrica para cambios pequeños (un solo encargo de como máximo 3 archivos de interfaz, texto o estilo, sin nada delicado). Antes de empezar se dice a Darwin cuánto tardará (si pasa de 30 minutos, se espera su decisión), la spec se revisa una sola vez, un solo encargo a Codex con esfuerzo alto en lugar de máximo, sin revisión aparte y con prueba de uso real breve. Lo delicado y todo lo demás sigue por el camino completo, con esfuerzo máximo. Skill `directora-de-fabrica`, es y en. Sin probar en un encargo real.
- `medir.py --fabrica` ya encuentra los chats de la directora: antes miraba solo los primeros 45 caracteres del primer mensaje y la palabra «directora» salía más tarde, así que decía «no encontré chats de la directora» aunque los había. Ahora mira los primeros 700. Prueba nueva en `test_medir.py`.
- Limpieza de la skill `directora-de-fabrica` (es y en): un solo flujo numerado de 0 a 13 con dos caminos marcados **[corto]** (antes, el camino corto era una sección aparte pegada al final). Añade el paso que faltaba de la revisión de spec (`revisor-de-spec`) y el de la prueba de uso real; quita la contradicción entre «dos fallos» y «3 reintentos» (fuera de automático se pregunta al segundo seguido, en automático mandan los frenos de la spec 050); define «pequeño» y «delicado» una sola vez; y dice que si el camino corto falla en la spec se pasa al completo desde el paso 4. Mismas reglas, mejor ordenadas.

## 1.60.12 (2026-11-17)
- Cambio de método (orden de Darwin): el **modo automático de la fábrica nace encendido** con `/fabrica si` (solo cuando la fábrica estaba apagada: repetir `/fabrica si` no reenciende un automático que Darwin apagó con `automatico no`). `/fabrica no` lo sigue apagando. La salida de `fabrica.py modo` ahora dice también si el automático está encendido. Skills `fabrica` y `directora-de-fabrica` (es y en) al día y dos pruebas nuevas.
- Limpieza de la fábrica (orden de Darwin): el detalle de «esperar sin quedarte parada» sale de la skill `directora-de-fabrica` a `PLANTILLAS_FABRICA` (es y en); en la skill queda la regla corta para que la directora no se quede parada. La skill `fabrica` ya no nombra a Gemini. El tope de 350.000 tokens se queda como está (es una media de todos los papeles, no de Codex ni de Claude).

## 1.60.13 (2026-11-17)
- Cambio de método (orden de Darwin, por gasto): la **directora de la fábrica pasa de Opus a Sonnet 5.5** (esfuerzo medio). Opus solo si la carta lo pide. Cambia en la skill `fabrica`, en el aviso de chat nuevo de `longitud` (es/en, `textos.py`), en `PLANTILLAS_FABRICA` (es/en) y en la prueba. La directora anota el modelo en `.brain/fabrica/directora_n.txt` para cruzar el gasto con `medir.py --fabrica`. Se mide con el estreno del camino corto (spec 088); si algo defectuoso se cuela, vuelve Opus.

## 1.60.14 (2026-11-17)
- Cambio de método (orden de Darwin): al ejecutar `/fabrica si` (si el modo estaba apagado) la skill `fabrica` pregunta antes a Darwin, en una sola llamada y en lenguaje llano, **el modelo de la directora** (Sonnet 5.5 recomendado, Opus 5.5 u otro), **la ejecutora por defecto** y **si el modo automático va encendido**, y aplica lo que responda. El modelo se anota en `directora_n.txt` y el aviso de chat nuevo (`textos.py`, es/en) lo respeta. La carta la sigue sellando Darwin. Sin probar en un `/fabrica si` real.

## 1.60.15 (2026-11-18)
- Cambio de método (orden de Darwin, tras medir tiempos y calidad): la ejecutora **Codex pasa siempre a esfuerzo alto** (`model_reasoning_effort=high`), también en camino completo (antes máximo); y **DeepSeek V4.1 Flash Free** (OpenCode, `opencode-cli.exe run -m opencode/deepseek-v4.1-flash-free --auto`) entra como tercera ejecutora: la skill `directora-de-fabrica` (es/en) explica cómo lanzarla y sus avisos (sin caja de seguridad, servicio gratuito, revisión aparte obligatoria incluso en camino corto), y la skill `fabrica` y la carta la ofrecen como opción. Solo documentación del método; sin cambios en guardianes.

## 1.60.16 (2026-11-18)
- Poda (orden de Darwin): el guardián de hitos (`hitos.py`) deja de dar por «error resuelto» los fallos de herramientas que solo leen o editan (Read, Grep, Glob, Edit, Write) ni los de órdenes de lectura de consola (`sed`, `cat`, `grep`, `ls`…), y no mira el texto de su salida: un `sed` que mostraba código con «RuntimeError:» disparaba el aviso «hito sin lección» sin que hubiera nada que aprender. Medido sobre 77 chats de cerebro-vivo: los casos que cuentan bajan de 143 a 80. Tres pruebas nuevas en `test_hitos.py`.
- `bench/` y `experimento-vmware/` (y las dos pruebas del banco) pasan a `.brain/archive/bench-y-experimento/`: no iban en el manifiesto ni llegaban a ningún proyecto.

## 1.61.3 (2026-11-18)
- Spec 091 (aprobada por Darwin): `fabrica.py cerrar-encargo ENCARGO.md --encargo N` corre alcance, pruebas (`- comando_pruebas:` de la carta), anota el gasto de la directora y devuelve un resumen corto con el detalle en `evidencia/`; no acepta el encargo. El gasto de la directora se mide por encargo (`medir.gasto_directora_entre`, estimación por tiempo; `foto` guarda la hora) y se muestra en `topes`, pero no cuenta en los topes salvo que la carta lo nombre en `topes_papeles`. Textos es/en y skill `directora-de-fabrica` es/en.

## 1.61.2 (2026-11-18)
- Orden de Darwin tras la revisión de la fábrica: **la directora decide, no hace trabajo manual**. En `directora-de-fabrica` (es/en) un subagente barato (Haiku) corre las pruebas y lee el diff y devuelve un resumen de ~10 líneas, la prueba de uso real la hace un subagente Sonnet y el informe lo redacta uno Haiku; la **revisión de consumo solo se lanza si Darwin la pide** o la spec trae presupuesto (también en `revisor-de-consumo`). Haiku sin probar en esta fábrica: si da un «verde» falso, esa tarea vuelve a Sonnet.

## 1.61.1 (2026-11-18)
- Revisión de la fábrica (spec 090 §15, informe en `notas-chats/2026-11-18-revision-de-la-fabrica.md`): por orden de Darwin, un cambio de hasta 150 líneas y 3 archivos, sin nada delicado y con causa conocida **no pasa por la fábrica**: lo hace un subagente, sin spec formal, sin directora aparte, sin revisión aparte ni informe. Skills `directora-de-fabrica` y `fabrica` (es/en). Sin probar en un encargo real.

## 1.61.0 (2026-11-18)
- Nuevo guardián `web.py` (spec 090, fase 1): **web local del cerebro, solo lectura**. `python .brain/guardianes/web.py` abre en el navegador Inicio (pendientes y último registro), Decisiones, Lecciones, Specs, Biblioteca, Respuestas, buscador (sobre `buscar.py`) y Medir uso (sobre `medir.py`, lista cerrada de opciones). Solo escucha en 127.0.0.1, exige una clave al azar por arranque, comprueba el nombre del servidor (contra «DNS rebinding»), solo sirve `.md` y `decisions.log` de `.brain/` y rechaza cualquier método que escriba. Solo librería estándar; textos es/en (`web_*`). Prueba nueva `test_web.py`. Quedan para las fases 2 y 3: grafo, proyectos y editar y aprobar.

## 1.61.4 (2026-11-19)
- Spec 092: el auditor de cierre ya no avisa en cada respuesta con cambios sin commitear (en Prominimap volvía a pedirse justo después de auditar). Ahora avisa **solo cuando una spec o un encargo de la fábrica se da por terminado**: `auditor.py terminada NNN` marca el cierre (solo si hay código o configuración; los documentos no se auditan), `fabrica.py cerrar-encargo` en verde lo marca solo en modo fábrica, y `auditor.py auditada` lo quita. La marca vive en `.brain/guardianes/auditor_pendiente.json` (estado local, en `.gitignore`). Textos es/en nuevos, skill `auditor` al día, pruebas nuevas en `test_auditor.py` y `test_fabrica.py`.

## 1.62.0 (2026-11-20)
- Spec 093: comando **`/sincronizar`** (skill + guardián `sincronizar.py`). Pensado para llegar a otro ordenador: hace `git fetch` + `git pull --ff-only` (solo avanza; nunca mezcla, pisa ni sube) y luego muestra el resumen de arranque. Si la rama se separó o choca con cambios locales, lo dice y no toca nada. Con `--simular` solo cuenta lo que haría. Textos es/en (`sync_*`), skill con edición inglesa y `tests/test_sincronizar.py`.
- Spec 094 (misma versión): lo que es de **cada ordenador** ya no viaja con git. `arnes_repo` pasa de `guardianes.json` a `guardianes.local.json` (ignorado por git; el actualizador lo mueve solo en proyectos antiguos) y los estados locales (`arranque_estado.json`, `cierre_estado.json`, `auditor_pendiente.json`…) se añaden a `.gitignore` y se sacan del índice de git sin borrar el archivo (`git rm --cached`, sin commit). Así un mismo proyecto puede estar en `C:` en un ordenador y en `F:` en otro sin choques al sincronizar.

## 1.63.0 (2026-11-20)
- Spec 090, **fase 2 de la web local**: pestaña **Proyectos** (registrar carpetas, ver versión del arnés, atraso y pendientes de cada una) y **simulaciones** de actualización y de instalación (no cambian nada). Nueva capa de reglas `web_proyectos.py`: lista cerrada de acciones, roles (lectura, colaborador, dueño; hoy un solo usuario, dueño), permiso comprobado antes de cada acción y actividad anotada en `.brain/web_actividad.log`. Los POST exigen clave en la cabecera, origen propio, JSON y un token de un solo uso. Lo único que la web escribe es `.brain/web_proyectos.json` y la actividad (ignorados por git). Prueba nueva `test_web_proyectos.py`; textos es/en. Sin estas partes todavía: permisos por ruta (13.5), actualizar o instalar de verdad, fases 3 en adelante. Revisión aparte (apto con reparos, `.brain/fabrica/evidencia/090-fase2-revision.md`): corregidos el prefijo `\?\` que saltaba las guardas, el registro simultáneo, el log que dejaba de anotar al pasar de 2 MB (ahora se archiva), los enlaces que salían de `.brain/` y el JSON anidado.

## 1.64.0 (2026-11-20)
- Spec 090, **fase 3 (primer tramo) de la web local**: en la pestaña de cada proyecto, los botones **«Actualizar de verdad»** e **«Instalar de verdad»**. Solo el dueño; solo sobre proyectos registrados; **exigen una simulación hecha en los últimos 10 minutos** (y del mismo nivel, al instalar), que vale una sola vez; piden confirmación en pantalla; una sola acción real por carpeta a la vez; todo queda en `web_actividad.log`. Actualizar no pisa lo modificado a mano. No corre las pruebas del proyecto (lo dice). Nuevas pruebas en `test_web_proyectos.py`. **Aún sin hacer de la fase 3:** tareas del método (pruebas, manifiesto, cerrar, auditor, traspaso), acciones en segundo plano con botón de parar, revisión aparte y prueba de uso real sobre una copia.

## 1.65.0 (2026-11-20)
- Spec 090, **fase 3 (segundo tramo)**: pestaña **Tareas** en cada proyecto: correr sus pruebas, ver el estado del auditor y cerrar tarea (escribe una línea en su registro, con confirmación). Comando fijo por tarea (el texto de «cerrar» va como un argumento, nunca a un shell), solo el dueño, solo proyectos registrados, una acción por carpeta a la vez (también frente a actualizar/instalar), en segundo plano con salida en vivo, **botón Parar** y límite de 10 minutos. Revisión aparte del primer tramo: corregida la carrera que dejaba ejecutar dos veces con una simulación, la simulación se gasta aunque la acción falle, y una simulación hecha durante la acción real no vale. Pendiente: prueba de uso real sobre una copia, auditor externo.

## 1.65.1 (2026-11-20)
- Spec 090, **arreglos de la auditoría externa de la fase 3** (Codex, tras la revisión aparte). **Grave:** un `.brain/guardianes` (o `.brain`) que fuera un enlace o junction hacia fuera del proyecto ya no se ejecuta (el límite es el proyecto, no lo que resuelva el enlace; se comprueba otra vez justo antes de lanzar). **Grave:** los procesos hijos de una tarea mueren con ella, también cuando el padre acaba antes, al pulsar Parar y al pasar los 10 minutos (Job Object en Windows, grupo de procesos en el resto). **Media:** las simulaciones ocupan la carpeta como cualquier acción, así que ya no se solapan con una real. **Media:** la confirmación de las tareas avisa de que corren código del proyecto con tus permisos (riesgo aceptado, escrito también en la spec 090). **Baja:** el `Origin` de un POST debe ser exactamente esta web (esquema, host y puerto). Pruebas nuevas para cada punto.

## 1.65.2 (2026-11-24)
- Spec 090, **arreglos de la segunda auditoría externa** (Codex sobre la 1.65.1). **Grave:** en Windows la tarea nace suspendida, entra en su grupo de procesos y solo entonces corre; si no puede entrar, no arranca (antes quedaba la vía de `taskkill`, que no garantiza parar a un hijo huérfano). **Media:** la salida de una tarea se lee en trozos de 4096, así que una línea enorme sin salto ya no crece en memoria antes del tope. **Media:** el registro de actividad tiene cerrojo, nombres de archivo únicos al rotar y avisa por la salida de error si no puede escribir. **Baja:** el `Origin` se compara literalmente (`http://127.0.0.1:PUERTO` o `http://localhost:PUERTO`), sin ruta, usuario ni consulta. Pruebas nuevas para cada punto. **Anotado como pendiente** (solo importan con varias web a la vez en un mismo proceso): ligar tareas y simulaciones a la instancia o raíz del arnés.

## 1.65.3 (2026-11-24)
- Spec 090, **arreglos de la tercera auditoría externa** (Codex sobre la 1.65.2: apto con reparos). **Media:** lanzar una tarea en una carpeta invalida sus simulaciones, así que una simulación vieja ya no autoriza actualizar o instalar tras una tarea que pudo cambiar el proyecto. **Media:** si no se puede anotar el inicio en el registro de actividad, la tarea no se ejecuta (texto nuevo es/en). **Baja:** el guardián se revalida una vez más con el proceso ya creado y todavía parado (Windows) o recién arrancado (resto), antes de dejarlo correr; queda solo el instante entre esa comprobación y la reanudación, escrito como límite en la spec. Pruebas nuevas para cada punto.

## 1.66.0 (2026-11-25)
- **La IA no se salta las reglas ni el idioma** (orden de Darwin, tras ver en ProMaps una IA que no leyó la constitución y se pasó al inglés en tareas largas). `arranque.py` copia la constitución en el contexto de la IA (no en la pantalla), con tope para no pasarse del límite de un hook; se apaga con `"constitucion_en_arranque": false`. `notas_abiertas.py` (hook de cada mensaje) añade una línea que recuerda el idioma del proyecto, también para los mensajes de avance; se apaga con `"recordar_idioma": false`. Textos es/en y pruebas nuevas. Ninguna de las dos lo garantiza al 100 %: lo hacen menos probable.

## 1.67.0 (2026-11-27)
- **Sugeridor de lecciones al cerrar** (spec 095, idea tomada de Hermes Agent). Nuevo guardián `sugeridor.py`, enganchado en `cierre.py`: desde la última lección apuntada busca correcciones de Darwin, decisiones y órdenes de consola repetidas 3 veces, descarta lo que la memoria ya recoge y avisa a la IA con las frases concretas. Solo sugiere: nada entra en la memoria sin aprobación. Sin llamadas a IA externa; se apaga solo si se repite (spec 038). Ajustes `sugeridor_activo` (`auto` = solo en el repo del arnés, donde existe `manifiesto.json`), `sugeridor_max`, `sugeridor_repeticiones` y `sugeridor_dedup_puntos`. Textos es/en, fila en el manual y línea en la skill `cerrar-una-tarea`. 14 pruebas nuevas. Sin probar aún en chats reales.

## 1.68.0 (2026-11-27)
- **`medir.py --skills` mide varios proyectos** (spec 096, fase 1). Nuevas opciones `--todos` (todos los proyectos de `~/.claude/projects`, salvo experimentos `bench`, `scratch`, `ronda`, `rama-`, `encargo`) y `--proyectos RUTA…` (ruta o nombre de carpeta). La tabla suma usos (herramienta Skill y comandos `/skill`), **lecturas directas de `SKILL.md`** (columna nueva: antes una skill aplicada leyendo el archivo salía con 0), chats, proyectos donde se usa y tamaño en KB. Sin las opciones nuevas, todo funciona como antes. Textos es/en y 5 pruebas nuevas. Medido hoy: 33 de 44 skills se usan (solo este repo daba 15).

## 1.69.0 (2026-11-27)
- **Se archivan 3 skills sin uso** (spec 096, fase 3; orden de Darwin): `implementada-no-es-hecha` (la dice la regla 5 de la constitución), `explicar-a-darwin-en-llano` (lo piden `CLAUDE.md` y la memoria) y `probar-guardian-en-windows` (la lección ya está en `lecciones/`). Pasan a `.brain/archive/skills/`, no se borran. Al actualizar, el actualizador las retira de los proyectos donde estén sin modificar (queda copia de seguridad).

## 1.70.0 (2026-11-27)
- **`buscar-en-la-memoria` y `guardar-respuesta` dejan de estar en desuso** (spec 096, fase 3; orden de Darwin). El resumen de arranque lleva una línea: antes de investigar, `buscar.py`; una explicación o comparación útil, `/guardar-respuesta` (ajuste `buscar_en_arranque`, activo por defecto). El aviso del sugeridor ofrece también guardar la respuesta.
- **`mover-no-borrar` se archiva** (a `.brain/archive/skills/`): `trocea` ya mueve el original a `archive/` con índice y ahora lleva además la regla de fondo (mover, no borrar; decisión cambiada = «reemplazada por D-NNN»; poda por `poda.py`). `revisar-contenido` apunta a `trocea`.

## 1.70.1 (2026-11-27)
- **`adopta`: descripción corregida** (spec 096, fase 3). Decía «atajo de adoptar-indice-existente»; en realidad es el comando completo que encadena `adoptar-indice-existente`, `acorta` y `trocea`. Revisada la fusión con `adoptar-indice-existente`: **se quedan las dos** (el instalador y los textos citan `/adopta`; fusionar tocaría todo eso por un ahorro mínimo, como ya se descartó en la spec 034).

## 1.71.0 (2026-11-27)
- **Login local con GitHub y listado de repositorios, solo lectura** (spec 097, fase 2). Módulo nuevo `github_login.py` (solo librería estándar): flujo de dispositivo de la GitHub App «Cerebro Vivo», token de usuario guardado únicamente en el Administrador de credenciales de Windows (en memoria donde no existe; nunca en un archivo, dirección, argumento ni registro), renovación automática, listado paginado de lo que la persona puede ver Y la app tiene instalado, con forks y archivados desmarcados. Toda llamada externa lleva tiempo máximo de 15 s, solo habla con github.com y api.github.com y no sigue redirecciones. La web local gana la pestaña «GitHub» (código en grande, dirección de aprobación, estado, lista con tamaños y aviso si la app no está instalada en todos los repositorios); las acciones de entrar, sondear y salir exigen la señal anti-falsificación de un solo uso y origen propio. No clona nada (fase 3). Textos es/en (`web_gh_*`). Prueba nueva `test_github_login.py` con GitHub simulado.

## 1.72.0 (2026-11-27)
- **Clonado de repositorios con simulación y confirmación** (spec 097, fase 3). Módulo nuevo `clonar_repos.py` (solo librería estándar) y acciones `github_simular_clonado`, `github_clonar` y `github_parar_clonado` (rol dueño, señal anti-falsificación de un solo uso). Los nombres no se fían del navegador: solo se clona lo que esté en el listado que el servidor pide a GitHub en ese momento y la dirección la construye el servidor. La simulación no toca el disco (nuevo / ya clonado, se salta / conflicto, espacio libre con margen del 50 %) y vale 10 minutos para autorizar un único clonado idéntico. El clonado va en segundo plano, uno tras otro, con Parar, 10 min por repositorio y un reintento; lo ya clonado se salta, nunca se pisa; un clon a medias se renombra a `nombre.parcial-FECHA`; los de más de ~200 MB van con `--depth 1`. El token viaja a git solo por variables de entorno del proceso hijo (nunca en argumentos ni en `.git/config`; se comprueba tras cada clon), sin hooks, submódulos, LFS ni fsmonitor. El informe marca cada repositorio «con arnés / sin arnés», avisa de lo que no viaja y de los `.env.example`. La pestaña GitHub gana carpeta de destino, simulación, clonado y progreso. Textos es/en (`web_gh_clon_*`). Prueba nueva `test_clonar_repos.py` (git simulado y un repositorio local de verdad, sin red).

## 1.73.0 (2026-11-28)
- **Borrar clones desde la web** (spec 097, fase 3; pedido por Darwin tras la prueba real del clonado). Acciones `github_simular_borrado` y `github_borrar` (rol dueño, señal anti-falsificación). La simulación no borra nada: dice qué carpetas se borrarían, cuánto ocupan y qué trabajo se perdería (cambios sin guardar, commits que no están en GitHub, alijos de stash; si git no puede decirlo, cuenta como riesgo). El borrado real exige una simulación idéntica de menos de 10 minutos y escribir la palabra (BORRAR / DELETE); lo que tenga trabajo sin guardar solo se borra si se marca expresamente (`forzar` exactamente `true`) y se vuelve a mirar justo antes de borrar. Solo se borra una carpeta que sea hija directa de la carpeta elegida, no sea un enlace ni una unión, tenga `.git` y cuyo `origin` sea exactamente el de ese repositorio; nunca la carpeta elegida ni nada ajeno. Va en segundo plano con Parar y deja la acción en el registro. El tamaño se muestra en GB cuando toca. Textos es/en (`web_gh_borrar_*`). Prueba nueva `test_borrar_clones.py` (repositorio local de verdad, sin red). No hay papelera: borrar es definitivo, de ahí tanta confirmación.

## 1.74.0 (2026-11-28)
- **Web local, spec 097 §16 fase C** (`web.py`): selector «Proyecto» en la cabecera; Inicio, Decisiones, Lecciones, Specs, Biblioteca, Respuestas y la búsqueda leen la memoria `.brain/` del proyecto registrado elegido (solo lectura; un proyecto no registrado o sin `.brain/` da 404 o lista vacía con aviso). Legibilidad: los documentos `.md` se dibujan (títulos, listas, tablas, código, citas, negritas) construyendo elementos del DOM, sin `innerHTML`; solo los enlaces `https://` son enlaces. La lista lateral muestra el título de cada documento, agrupado por subcarpeta (`/api/lista?t=1`). «Medir uso» sigue siendo de Cerebro y la pantalla lo avisa. Textos es/en (`web_proy_*`, `web_sin_brain`, `web_medir_solo_cerebro`); 4 pruebas nuevas en `test_web.py`.

## 1.75.0 (2026-11-28)
- **Web local, spec 097 §16 fase A** (pestaña GitHub): cada repositorio dice si ya está en este ordenador («ya está en este ordenador: ruta», o «no está en este ordenador»). Se detecta con `clonar_repos.estados_locales`: un clon dentro de la carpeta de destino o un proyecto registrado con el mismo `origin`, leyendo texto de `.git/config` (sin ejecutar git ni usar la red). Casilla **Marcar / desmarcar todo** y filtro (todos / solo los que ya están / solo los que faltan); marcar todo, el total y lo que viaja a clonar o a borrar cuentan **solo lo que se ve** (lo oculto por el filtro o por «forks y archivados» nunca se toca). Textos es/en (`web_gh_local_*`, `web_gh_marcar_todo`, `web_gh_filtro_*`); `test_estado_local.py` nuevo y una prueba en `test_web.py`. Busca en la carpeta de destino, en la carpeta que contiene este repositorio y en las de los proyectos registrados, y reconoce el clon por su `origin` (https o SSH), no por el nombre de la carpeta. Límite: mira solo carpetas hijas directas (300 como mucho por sitio); un clon más hondo o en otra unidad no registrada sale como «no está».

## 1.75.1 (2026-11-28)
- **Web local, pestaña GitHub: estado local más honesto** (spec 097 §16, corrección de la fase A tras la prueba de Darwin). El texto «no está en este ordenador» pasa a «no encuentro un clon en este ordenador», porque una copia sin `.git` o sin `origin` no se puede emparejar. Si hay una carpeta de nombre casi igual (mismas palabras en otro orden, «Traductor de Voz» ≈ «TraductorVoz») que aún no es el clon de otro repositorio, se añade la pista «hay una carpeta parecida sin vínculo con este repositorio: ruta». La pista nunca cuenta como «ya está». Nueva `clonar_repos.carpetas_parecidas`; solo mira, sin git ni red. es/en; con pruebas en `test_estado_local.py`.

## 1.75.2 (2026-11-28)
- **Web local, pestaña GitHub: se distingue el clon sin Cerebro Vivo** (spec 097 §16, a pedido de Darwin). Si el repositorio ya está en este ordenador pero su carpeta no tiene `.brain`, la fila añade «en disco, sin Cerebro Vivo instalado» (campo `sin_arnes` de la lista). Solo mira; es/en; con prueba en `test_estado_local.py`.

## 1.76.0 (2026-11-28)
- **Web local reorganizada en dos pestañas** (spec 097 §16, a pedido de Darwin; solo orden y navegación, sin cambiar funciones). Al abrir se ven **Cerebro** (la memoria de este repositorio: Inicio, Decisiones, Lecciones, Specs, Biblioteca, Respuestas, Medir uso y su buscador) y **Proyectos** (la lista de proyectos con el acceso a GitHub y «Añadir proyecto»). Al entrar en un proyecto aparece su propia barra («← Proyectos», «Resumen y gestión», su memoria y **su propio buscador**), que busca solo en ese proyecto. Desaparece el selector de proyecto de la cabecera. es/en.

## 1.77.0 (2026-11-28)
- **Web local, pestaña Proyectos: sección «De GitHub, en este ordenador»** (spec 097 §16, a pedido de Darwin). La lista de Proyectos se divide en «Mis proyectos» (los registrados, que son los únicos sobre los que la web lee y actúa), «De GitHub, en este ordenador» (los repositorios de tu cuenta que ya están en disco y no están registrados; al pulsar uno, confirmas «Añadir» y entras en él) y el acceso a «Clonar o borrar repositorios…». Sin sesión de GitHub, la sección pide entrar. Nuevo campo `anadible` en la lista de repositorios; es/en; con prueba en `test_estado_local.py`.

## 1.77.1 (2026-11-28)
- **Web local, pestaña Proyectos: también salen los repositorios que solo están en GitHub** (a pedido de Darwin). Bajo «De GitHub, en este ordenador» aparece «Solo en GitHub (sin clon aquí)» con el resto de repositorios de la cuenta (sin forks ni archivados), en gris y con la pista de carpeta parecida si la hay; al pulsarlos se abre la pestaña de GitHub para clonar. es/en.

## 1.78.0 (2026-11-28)
- **Web local, pestaña Proyectos: «Carpetas donde busco tus clones»** (a pedido de Darwin: `TraductorVoz`, `GuildControlForever` y `ProMaps` sí estaban en disco, pero en `F:\Proyectos` y en la carpeta AddOns de WoW, donde el programa no miraba). Nueva lista editable de carpetas extra (el dueño las añade con confirmación o las quita); se guarda en `.brain/web_buscar_en.json` (ignorado por Git, son rutas de cada ordenador) y se usa al decidir «ya está en este ordenador». Solo se lee el `.git/config` de sus hijas. Acciones nuevas `buscar_en_anadir` y `buscar_en_quitar` (rol dueño, anotadas en la actividad). es/en; con pruebas en `test_estado_local.py`.


## 1.79.0 (2026-11-28)
- **Web local: botón «Buscar carpeta…»** junto a los dos campos de ruta de la pestaña Proyectos (carpetas de búsqueda de clones y añadir proyecto). Abre la ventana de Windows para elegir carpeta (acción nueva `elegir_carpeta`, rol dueño, solo devuelve la ruta y no cambia nada; corre en un proceso aparte con tope de 5 minutos y, si falla, dice que se escriba a mano). es/en; con prueba (ventana simulada) en `test_estado_local.py`. La ventana real no se ha probado a mano.

## 1.79.1 (2026-11-28)
- Arreglo del botón «Buscar carpeta…» (1.79.0): la ventana de elegir carpeta se abría oculta detrás de todo (la ventana madre estaba con `withdraw()`). Ahora la madre es invisible pero no oculta, va al frente y la ventana sale visible (comprobado con una captura de pantalla). Hay que cerrar y reabrir la web (`abrir_web.bat`) para que cargue el cambio.

## 1.80.0 (2026-11-28)
- **Web local: selector de carpetas dentro de la propia página** (a pedido de Darwin: la ventana de Windows se abría en la pantalla 1 del ordenador y, trabajando en remoto con una sola pantalla, no se veía). Sustituye a la ventana de 1.79.x (se quita): el botón «Buscar carpeta…» abre un panel en la web con instrucciones («1) pulsa una carpeta para entrar; 2) pulsa Elegir esta carpeta»), la ruta actual, «Subir un nivel», «Cambiar de disco» y la lista de carpetas. Acción nueva `listar_carpetas` (rol dueño; solo lista nombres de carpetas, sin ocultas ni archivos, tope 500; no crea ni cambia nada). Los botones ahora tienen relieve, se hunden al pulsar y cambian de color; y al añadir o quitar una carpeta o un proyecto sale un aviso «Listo: …». es/en; con prueba en `test_estado_local.py`.

## 1.81.0 (2026-11-28)
- **Web local: vista previa de los repositorios de GitHub** (a pedido de Darwin). En la pestaña Proyectos y en el panel de GitHub, cada repositorio lleva un «ver» que abre un panel con sus carpetas y archivos (solo nombres y tamaños; carpetas primero; se entra pulsando una carpeta, con «Subir un nivel»). Acción nueva `github_contenido` (rol dueño, solo lectura, sin anotar) y función `contenido()` en `github_login.py`: usa la sesión de GitHub ya iniciada, valida repositorio y ruta (sin `..`), no lee el contenido de los archivos y no sigue redirecciones. Si la app de GitHub no tiene el permiso «Contenido» (Contents: read), la web lo dice en llano; eso no se ha podido probar contra GitHub real. es/en; con pruebas simuladas en `test_github_login.py` (una de ellas halló y cerró un hueco con `../` en el nombre del repositorio).

## 1.81.1 (2026-11-28)
- **Arreglo: la web se colgaba al abrir ciertos documentos** (Lecciones: `arnes-fabrica` y la mayoría de las demás). Causa: el dibujador de documentos de la página partía el texto por `
` y, si el `.md` traía saltos de línea de Windows (CRLF), el `
` final impedía reconocer los títulos; el bucle no consumía la línea y giraba para siempre. Ahora parte por `
?
` y, además, cada vuelta consume siempre al menos una línea (red de seguridad), así que ya no puede quedarse en bucle con ninguna línea rara. Comprobado: los 243 `.md` del repositorio se dibujan. Con dos pruebas nuevas en `test_web.py` (se saltan si no hay `node`).

## 1.82.0 (2026-11-28)
- **Web local en tres columnas, según los bocetos de Darwin (spec 098).** Cerebro: búsqueda arriba del índice, que es un árbol estilo Obsidian (cada sección se despliega dentro de la misma columna, con sus grupos como carpetas) y el documento a la derecha. Proyectos: franja «Mis proyectos», primera columna con **Disco** y **Nube** (Disco: «Añadir directorio / Cargar», proyectos locales, clones por añadir; Nube: repositorios de GitHub sin clonar, con ficha, «Ver» y «Clonar»), segunda columna con búsqueda y el contenido del proyecto elegido en árbol, tercera con el documento. En ventana estrecha las columnas se apilan. Sin cambios en la API ni en la seguridad. Textos es/en nuevos (`web_disco`, `web_nube`, `web_anadir_dir`, `web_cargar`…). **No probado en pantalla por Darwin.**

## 1.83.0 (2026-11-28)
- **Árbol de archivos de cada proyecto en la web (spec 097 §16, fase B).** Al entrar en un proyecto registrado, la columna del proyecto añade «Archivos del proyecto»: todo su directorio en árbol, cada carpeta se carga al pulsarla y cada archivo se ve a la derecha (los `.md` dibujados). Solo lectura: rutas nuevas `GET /api/arbol` y `GET /api/archivo`, solo para proyectos registrados; no salen del proyecto (`..`, rutas absolutas, enlaces y uniones que apuntan fuera), omiten `.git`, `node_modules` y `__pycache__`, y **nunca listan ni abren** archivos de claves (`.env*`, `*.pem`, `*.key`, `id_rsa*`, `credentials*`, `*.token`, `*.p12`…; regla 7). Binarios se listan sin abrir; archivos de más de 200 KB se cortan; carpetas con más de 500 entradas, también. Textos es/en `web_arbol*`. Pruebas nuevas en `test_web.py`. Los clones sin registrar se añaden antes con un clic. **No probado en pantalla por Darwin.**

## 1.84.0 (2026-11-28)
- **Ver imágenes en el árbol de archivos de un proyecto (pedido por Darwin).** Al pulsar un `png`, `jpg`, `gif`, `webp`, `bmp`, `ico` o `svg` (hasta 10 MB), la imagen se ve a la derecha. Ruta nueva `GET /api/imagen`, con las mismas reglas que `/api/archivo` (solo proyectos registrados, sin salir del proyecto, nunca secretos); se sirve como descarga (`application/octet-stream`, `Content-Disposition: attachment`) y la página la pinta desde un blob en un `<img>`, donde un SVG no ejecuta scripts; la política de seguridad de la página solo añade `img-src blob:`. Textos es/en `web_imagen_*`. Prueba nueva en `test_web.py`. **No probado en pantalla por Darwin.**

## 1.85.0 (2026-11-28)
- **Ver texturas `.tga` (las de World of Warcraft) en el árbol de archivos (pedido por Darwin).** El servidor las convierte a PNG con la librería estándar (`tga_a_png` en `web.py`): color de 24 y 32 bits o gris de 8, sin comprimir o con RLE, origen arriba o abajo, hasta 4096×4096 píxeles; un TGA roto o de otra variante no se abre (aviso en pantalla). Mismas reglas que el resto de imágenes. Comprobado con los 245 TGA de ProMaps (ninguno falla, el más lento 0,19 s). Los `.blp` siguen sin abrirse. **No probado en pantalla por Darwin.**

## 1.86.0 (2026-11-28)
- **Ver texturas `.blp` (World of Warcraft) en el árbol de archivos (pedido por Darwin).** El servidor convierte la imagen principal de un BLP2 a PNG con la librería estándar (`blp_a_png` en `web.py`): DXT1 (con o sin transparencia), DXT3, DXT5, paleta de 256 colores con alfa de 0, 1, 4 u 8 bits y BGRA sin comprimir; hasta 4096×4096 píxeles. Un BLP1 o un archivo roto no se abre (aviso en pantalla). Comprobado con una muestra de 300 de los 6020 BLP de los proyectos de Darwin (todos DXT5; ninguno falla; el de 1024×1024 tarda 0,6 s). Pruebas nuevas en `test_web.py`. **No probado en pantalla por Darwin.**

## 1.87.0 (2026-11-28)
- **«Desplegar todo» y «Replegar todo» arriba de cada columna de árbol de la web local (pedido por Darwin).** En Cerebro abren o cierran todas las carpetas del índice; dentro de un proyecto, también las de «Archivos del proyecto». Como ese árbol se carga carpeta a carpeta, desplegar abre por tandas y para en 200 carpetas (aviso «pulsa otra vez para seguir»). Textos es/en y prueba nueva en `test_web.py`.

## 1.88.0 (2026-11-28)
- **«Borrar todo» (spec 097 §17, fase 4a; plan aprobado por Darwin).** Nuevo `borrar_todo.py` y `borrar_todo.bat`: deja un ordenador de paso como estaba. Solo borra lo apuntado en el registro de instalación (`%LOCALAPPDATA%\CerebroVivo\instalacion.json`, fuera de git; lo escribirá el instalador de la fase 4b y el clonado de la web apunta en él cada clon), y solo si ese registro existe. Cada carpeta se comprueba otra vez (clon real del repositorio apuntado, sin enlaces; el arnés con manifiesto y VERSION), nunca carpetas del sistema ni la del usuario. Simula primero, avisa de lo que se perdería (cambios sin guardar, commits sin subir, stash) y exige BORRAR; borra también el permiso de GitHub del Administrador de credenciales. Git, Python y las IA solo si los puso el instalador, con casilla aparte y solo Ids de una lista cerrada (se desinstalan con winget al cerrarse Python). Lo que no se pudo borrar queda apuntado para otro intento. En la web, sección «Borrar todo de este ordenador» en Proyectos (solo si hay registro): simula aquí y el borrado real corre en una consola aparte mientras la web se cierra. Textos es/en y `tests/test_borrar_todo.py`.

## 1.89.0 (2026-11-28)
- **Instalador para un Windows vacío (spec 097 §17, fase 4b).** Nuevos `instalar_cerebro.ps1` e `instalar_cerebro.bat` (en la raíz del repo; no se reparten a los proyectos). Comprueba Windows 10/11 y winget, mira qué hay ya y no lo reinstala, instala lo que falta con winget por Id exacto y versión fijada (Git, Python 3.12 y, si se eligen, Claude Code, Codex o Antigravity; ninguna marcada por defecto), descarga el arnés sin ejecutar nada de lo descargado, apunta todo en el registro de instalación que usa «borrar todo» y abre la web local. Enseña el plan y pide SI; `-Simular` no escribe nada. Si algo falla, se detiene con lo hecho apuntado y sin carpetas a medias. Textos es/en dentro del script y `tests/test_arnes_instalador.py` (winget y git falsos).

## 1.90.0 (2026-11-28)
- **Paquete del instalador para la Release (spec 097 §17, fase 4c).** Nuevo `generar_instalador.py`: crea `cerebro-vivo-instalador.zip` (`instalar_cerebro.bat` con saltos de Windows, `instalar_cerebro.ps1` con BOM y un `LEEME.txt` es/en) y su huella `.sha256`, siempre igual para los mismos archivos, en `../cerebro-vivo-instalador` (fuera de git). No sube nada: enseña la orden `gh release create` para lanzarla solo con orden de Darwin. Prueba nueva en `tests/test_arnes_instalador.py`. La página pública (rama gh-pages) tiene preparado, sin subir, el bloque «En un Windows sin nada» en la vista Instalar.

## 1.91.0 (2026-11-28)
- Spec 099, fase 2: **modo servidor de la web** (`web.py --servidor`, nuevo `web_servidor.py`). Entrada con Discord (lista de IDs dados de alta), sesión firmada en cookie (HttpOnly, Secure, SameSite), clave de sesión contra peticiones de otras webs, nombre de host y origen exactos, límite de intentos, enlace de entrada de emergencia de un solo uso (plan B si Discord no responde), usuarios con rol `admin` / `usuario` y una carpeta de datos y de proyectos por usuario, de la que no pueden salir. Lista cerrada de acciones por rol; sin GitHub, clonado ni «borrar todo» en el servidor todavía. La web local de siempre no cambia.
- `web_proyectos.py`: `espacio()` (carpeta de datos y límite por usuario); sin él, todo igual que antes. Textos nuevos es/en. Prueba nueva `test_web_servidor.py`.

## 1.92.0 (2026-11-28)
- Spec 099, fase 3: `desplegar_servidor.py` (solo en este repo, no llega a los proyectos): pone o actualiza la web del cerebro en el servidor de Hetzner con `--simular` (solo mira), el despliegue real y `--configurar` (guarda los datos de Discord sin mostrar el secreto). Usuario `cerebro` aislado, servicio con límites de memoria y CPU, copia previa de los datos, sube solo los archivos públicos del manifiesto, bloque propio en el Caddyfile con copia y validación antes de recargar. Prueba nueva `test_desplegar_servidor.py`. Todavía sin desplegar.

## 1.93.0 (2026-11-28)
- Spec 099: la entrada de la web del servidor pasa de **Discord a GitHub** (orden de Darwin: GitHub ya es el sistema de usuarios de la spec 097). Misma GitHub App «Cerebro Vivo», flujo web: solo sirve para saber quién es (ID numérico, que no cambia aunque cambie el nombre); el token se usa una vez y se descarta, sin pedir permisos sobre repositorios. Variables de entorno nuevas `CEREBRO_GITHUB_ID` y `CEREBRO_GITHUB_SECRETO` (sustituyen a las de Discord); `desplegar_servidor.py --configurar` pide el Client ID, el secreto y tu usuario de GitHub y averigua solo el ID. Textos es/en y pruebas actualizadas.

## 1.94.0 (2026-11-28)
- Spec 099, fase 4: **listar y clonar repositorios de GitHub desde la web del servidor**, solo para el administrador. El token que GitHub entrega al entrar se guarda **solo en memoria**, uno por usuario (nunca en disco, cookie ni dirección), sin token de renovación (a las 8 h se vuelve a entrar) y se olvida al salir. Acciones abiertas: listar, simular clonado, clonar y parar; «borrar», el código de dispositivo y la vista previa siguen cerrados. Todo se clona **dentro de la carpeta del propio usuario**, pida lo que pida el navegador; el hilo del clonado hereda el contexto del que lo pidió y usa su token. `github_login.py`: `AlmacenPorClave` y `guardar_sesion`; `clonar_repos.py`: hilo con contexto; `web.py`, `web_proyectos.py` y `web_servidor.py` ajustados. Pruebas nuevas en `test_web_servidor.py`.
- Corregido en `desplegar_servidor.py`: miraba si existía el archivo de entorno sin `sudo`, no lo veía (es de root) y un redespliegue **vaciaba** los datos de GitHub ya configurados; ahora lo comprueba con `sudo` (prueba nueva que vigila la orden).


## 1.95.0 (2026-11-28)
- Web del servidor (spec 099): botón **Salir** arriba a la derecha (solo en el servidor; va a `/salir`, que cierra la sesión y olvida el token de GitHub). Texto `web_salir` en español e inglés.


## 1.95.1 (2026-11-28)
- Web (pestana Proyectos > Nube): la ficha de un repositorio de GitHub (nombre, tamaño, privado y explicación) se muestra en la columna del medio, con sus botones Ver y Clonar.


## 1.95.2 (2026-11-28)
- Web (Nube): el botón Clonar de la ficha de un repositorio abre la lista con **solo ese** repositorio marcado (antes marcaba todos).


## 1.96.0 (2026-11-28)
- Spec 100, fase 1: **nombre del dispositivo**. La primera vez que un dispositivo entra a la web (local o servidor) se pide un nombre (propone el del equipo); se ve siempre arriba como «Estás en: NOMBRE» con un botón Cambiar. Se guarda en ese dispositivo, fuera del repositorio (servidor: carpeta de datos del servicio; local: `~/.cerebro-vivo/dispositivo.json`). Acción nueva `poner_dispositivo` (solo administrador en el servidor) y `GET /api/dispositivo`. Textos es/en. Pruebas nuevas `test_dispositivo.py` y en `test_web_servidor.py`.
- **Arreglo importante:** la v1.95.2 dejaba la web en blanco (un parámetro `sel` chocaba con otra variable y el navegador no leía el JavaScript). Nueva prueba `test_web_js.py` que comprueba la sintaxis del JavaScript de la página con Node.js (se salta si no hay Node).


## 1.96.1 (2026-11-28)
- Arreglo de la fase 1 de la spec 100: en el servidor el nombre del dispositivo era el mismo para todos los navegadores (se guardaba en el servidor). Ahora, en el servidor, cada navegador guarda el suyo (`localStorage`) y `GET /api/dispositivo` avisa con `servidor: true` y no propone el nombre del servidor. En local no cambia (`~/.cerebro-vivo/dispositivo.json`).

## 1.96.2 (2026-11-28)
- Web: al pulsar «Clonar» en un proyecto de la nube, la lista solo enseña ese repositorio (marcado); el botón «Mostrar todos» vuelve a la lista completa.

## 1.96.3 (2026-11-28)
- Web del servidor: la carpeta del usuario que guarda los clones («proyectos») ya no se puede añadir como si fuera un proyecto (aviso `web_err_es_contenedor`, es/en), y si una versión anterior la apuntó, no se muestra en «Mis proyectos».

## 1.97.0 (2026-11-29)
- Spec 101, fase 1 (web del servidor): «Mis proyectos» son las copias de GitHub de la carpeta del usuario, sin lista guardada; fuera del servidor «Añadir directorio», «De GitHub, en este ordenador» y «Añadir proyecto suelto» (y sus acciones). Cada copia apunta su último uso y una revisión cada hora borra las que llevan 48 h sin usarse, nunca si guardan cambios, commits sin subir o alijos; la ficha dice cuántas horas le quedan o que guarda algo. Fuera del servidor el nombre del dispositivo (decisión 4); en local sigue. Textos nuevos es/en.

## 1.98.0 (2026-11-29)
- Spec 101, fase 4 (web del servidor, Chrome y Edge): carpeta del PC. «Clonar y guardar en mi PC…» pide primero la carpeta (como un «Guardar como»), clona en el servidor y copia el repo con `.git` a esa carpeta; sigue «Clonar solo en el servidor». Pestaña «Mi PC» en la ficha: «Guardar en mi PC…» (no borra nada del PC fuera de `.git`) y «Traer cambios de mi PC…» (deja la copia del servidor igual que la carpeta, con resumen y confirmación); «Traer una carpeta de mi PC…» crea la copia desde el PC. Solo viaja lo que cambió (huella SHA-256); nunca viajan los hooks de git ni se pisa un `.git/config` existente; topes de 20 000 archivos, 12 MB por archivo y 500 MB. Nuevas rutas `/api/copia/lista` y `/api/copia/archivo` y acción `copia_subir`, solo para el administrador del servidor. Textos: «Disco» pasa a «En el servidor» y la ficha dice «Copia en el servidor». Textos nuevos es/en.

## 1.98.1 (2026-11-29)
- Web del servidor (spec 101, fase 4): si todo lo marcado en «Nube» ya tiene copia en el servidor, «Simular» ya no se queda en blanco y ofrece «Ya está en el servidor: guardar en mi PC…» (elige la carpeta y la copia con `.git`). Texto nuevo es/en.

## 1.99.0 (2026-11-29)
- Spec 102, fase 1: `desplegar_servidor.py --pagina [--simular]` sube la página pública (copia local de `gh-pages`, solo los archivos que sigue git, sin scripts ni ocultos, más `CAMBIOS.md`) a `/var/www/cerebrovivo` y añade a Caddy el sitio estático `cerebrovivo.eu`, con `www` e `info` redirigiendo a él (copia previa del Caddyfile, validación y vuelta atrás). No toca el servicio del cerebro ni LoboHook. En la página, «Cambios» lee primero el `CAMBIOS.md` del propio sitio y, si no está, el de GitHub.

## 1.99.1 (2026-11-29)
- Spec 102, fase 1b: la app (web del cerebro) pasa a **app.cerebrovivo.eu**; `cerebro.lobohook.eu` redirige (301). Nuevo `desplegar_servidor.py --mover-app [--simular]`: copia previa del entorno y del Caddyfile, cambia `CEREBRO_URL_BASE` y el bloque de Caddy, valida y, si falla, devuelve las copias. El despliegue normal ya no añade un bloque duplicado si la app sigue en el dominio viejo. Prueba nueva en `test_desplegar_servidor.py`.

## 1.100.0 (2026-11-29)
- Spec 103, fase 1: **Descubrimiento** en la web del cerebro (`/descubrir`, pensada para móvil y tablet; solo el administrador). Proyectos por cliente y proceso, guía de preguntas es/en editable, notas, consentimiento antes de grabar, grabación en el navegador, hallazgos con cita y estado (la IA solo propone «inferido»), versiones, enlace personal del cliente para validar (caduca a 30 días y se revoca), BPMN 2.0 de hoy y propuesto (descarga y vista en SVG) e informe imprimible con etiquetas es/en. IA a elegir (DeepSeek, Mistral, OpenAI, Claude por API, IA local, «Claude en tu PC»): solo aparecen las que tienen clave, se ve el texto exacto que sale y se aprueba, tope de gasto al mes. Nuevos `descubrir.py`, `descubrir_ia.py`, `web_descubrir.py`, `descubrir_casa.py` (PC de casa: Whisper, Ollama y el ciclo de Claude) y la skill `descubrir-proceso` es/en. Los datos de clientes viven fuera del repo (`CEREBRO_DATOS/descubrir` o `CEREBRO_DESCUBRIR`). Prueba nueva `test_descubrir.py`.

## 1.100.1 (2026-11-29)
- Descubrimiento: al cambiar de pestaña la web recarga el proyecto del servidor, así las respuestas del cliente y los enlaces activos aparecen sin volver a abrir el proyecto. Prueba nueva en `test_descubrir.py`.

## 1.100.2 (2026-11-30)
- Clonado desde GitHub: **barra de progreso** (en el servidor, aproximada: lo descargado frente al tamaño del repositorio; en la copia al PC, archivo a archivo). Al elegir carpeta se muestra «Cargando…» al instante y, si el navegador rechaza la carpeta con un error distinto de cancelar, ahora lo dice en un aviso (antes el botón parecía no hacer nada). Pruebas nuevas en `test_clonar_repos.py`.

## 1.100.3 (2026-11-30)
- Clonado desde GitHub (modo servidor): botón **«Descargar script para clonar en este PC»**. El servidor escribe un `.bat` (sin claves, con el nombre del repositorio validado) que clona en la carpeta donde se guarde, avisa si falta git, no pisa una carpeta que ya existe y espera una tecla al final. Sirve para repositorios demasiado grandes para copiarlos por la web (más de 20 000 archivos o 500 MB). Ruta nueva `/api/github/script` (solo administrador), textos es/en y pruebas en `test_clonar_repos.py` y `test_web_servidor.py`. Probado el `.bat` en Windows real (clonado y repetición); la rama «sin git» no se probó.
- `desplegar_servidor.py`: la copia de seguridad previa tiene su propio tiempo máximo (15 min); con 30 s fallaba al crecer los datos del servidor.

## 1.100.4 (2026-11-30)
- El botón «Descargar script para clonar en este PC» también sale en la pestaña «Mi PC» de cada proyecto del servidor (busca solo el dueño del repositorio en GitHub). Prueba nueva en `test_clonar_repos.py`.

## 1.100.5 (2026-11-30)
- El script `.bat` se guarda donde elijas: Chrome y Edge abren «Guardar como» (`showSaveFilePicker`); si el navegador lo rechaza o no lo tiene, descarga normal. Sin probar en un Chrome real: algunos navegadores bloquean guardar `.bat` con ese diálogo y entonces cae a la descarga normal.

## 1.100.6 (2026-11-30)
- Script `.bat` de clonado: si el proyecto es un **addon de WoW** (su copia en el servidor trae un `.toc` en la raíz), tras clonar pregunta si enlazar la carpeta con `Interface\AddOns` del juego (`mklink /J`, sin administrador: lo que cambies en una aparece en la otra). Propone `_retail_`; Enter la acepta, otra ruta la usa, `N` no enlaza. El nombre de la carpeta es el del `.toc` (WoW lo exige). Los demás proyectos no llevan nada de esto. Probado en Windows real con una carpeta AddOns falsa. Se quita `chcp 65001` del `.bat` (impedía leer la respuesta; los textos no llevan tildes).

## 1.101.0 (2026-11-30)
- `/sincronizar up` (spec 094): pareja de `down`. Antes de irte a otro ordenador, sube lo hecho aquí; si hay archivos sin commitear, los lista y solo los commitea con `--mensaje`; nunca `--force`, y si GitHub tiene novedades, no sube y manda a bajar primero. `/sincronizar` sin palabra sigue siendo `down`.

## 1.101.1 (2026-12-01)
- `desplegar_servidor.py`: el servidor **solo guarda las 2 últimas copias de seguridad** previas al despliegue (`COPIAS_MAX`). Antes cada despliegue copiaba 3,3 GB y 5 copias llenaron 16 GB del disco. Excluir de la copia los proyectos clonados queda pendiente (punto 72). Orden de Darwin.

## 1.102.0 (2026-12-02)
- **Chat cerrado tras el traspaso automático** (spec 104, orden de Darwin): al abrir el chat nuevo, el chat viejo se marca como cerrado con `notas_abiertas.py --cerrar-chat "NOMBRE"`; desde entonces cualquier mensaje que se escriba en él se rechaza con un aviso que manda al chat nuevo. Salida de emergencia: `--reabrir`. El aviso de chat largo (`longitud_aviso`, es/en) ya manda a la IA hacerlo. La marca vive en `chats_cerrados_estado.json` (ignorado por Git). Solo Claude Code (Antigravity no permite rechazar el mensaje). Pendiente: anotar el paso también en la skill `traspaso-in` (esta sesión no podía editar `.claude/`).

## 1.102.1 (2026-12-02)
- **Arreglo en la web (local y del servidor):** al pulsar «Proyectos» o un repositorio de «Nube» (por ejemplo TraductorVoz) no salían las opciones. Había dos funciones llamadas `barra` en la página: la de la barra de progreso del clonado (v1.100.2) anulaba a la que organiza las columnas, y el panel con «ver» y «Clonar» quedaba oculto. La de progreso pasa a llamarse `barraProgreso`. Nueva prueba que vigila que no haya funciones repetidas. Para verlo en el servidor hay que desplegarlo con `desplegar_servidor.py`.

## 1.103.0 (2026-12-02)
- **Cerebro Vivo fijo en la web del servidor** (spec 106, orden de Darwin): el botón «Cerebro» de `app.cerebrovivo.eu` salía vacío porque el servidor solo tiene los archivos públicos del arnés. Ahora mantiene una copia de `cerebro-vivo` bajada de GitHub (`/var/lib/cerebro/cerebro-vivo`: clon superficial y luego fetch + reset, con tiempo máximo) que se refresca al arrancar y cada hora; si falla se queda la anterior. El botón la lee (árbol, buscador, pendientes, registro), solo lectura y solo el administrador, como antes. Solo el servidor: en local nada cambia. Muestra lo subido a GitHub, no lo pendiente de subir.

## 1.103.1 (2026-12-02)
- **Arreglo del actualizador al pasar un proyecto en español de una versión antigua** (aviso de LoboHook, 1.44.4 → 1.103.0: 4 pruebas en rojo tras actualizar). Tres causas: (1) `test_desplegar_servidor.py` y `test_borrar_todo.py` se repartían a los proyectos pero prueban archivos de la raíz del repo del arnés (`desplegar_servidor.py`, `borrar_todo.bat`), que no llegan: dejan de repartirse (salen del manifiesto y el actualizador las retira de los proyectos, con copia) y `tests.test_desplegar_servidor` sale de la lista de pruebas del método. (2) Un proyecto en español conservaba las `SKILL.en.md` (y sus copias de `.agents/skills/`) de antes de la spec 024 fase 3; ahora el actualizador las retira a la copia de seguridad si no se tocaron a mano (las modificadas a mano se listan y no se tocan; con idioma `en` no se retira nada). (3) Las plantillas `.en` del kit de arranque (`kit-arranque/`) se copian siempre, también a un proyecto «es», porque el kit las usa para instalar en inglés. Prueba nueva: `TestEdicionesEn` en `test_arnes_actualizar.py`.

## 1.104.0 (2026-12-02)
- **El actualizador fusiona `textos.py` modificado a mano** (spec 107, caso ProMaps 1.66 → 1.103.1: `textos.py` quedó sin pisar, faltaban ~450 claves y las pruebas del método daban 118 fallos). Ahora lee con `ast` el diccionario `TEXTOS` del proyecto y del arnés y **añade al final de `es` y `en` las claves nuevas**, sin tocar las existentes ni las propias del proyecto; comprueba antes de escribir que compila y no pierde nada; deja copia de seguridad y el registro lo sigue marcando «a mano» (la próxima vez vuelve a fusionar). Si no se puede fusionar con seguridad (no compila, sin coma final, cierre raro) **no aplica nada**, lista las claves que faltan y sale con código 1 (`--forzar .brain/guardianes/textos.py` es la salida). Avisa también de marcadores `%` distintos, de funciones de `textos.py` distintas y de otro código (`cierre.py`, pruebas) sin pisar. La simulación anuncia lo mismo y no escribe. Comprobado: ninguna prueba repartida depende de archivos de la raíz del repo. 12 pruebas nuevas.

## 1.105.0 (2026-12-12)
- **Se retira la fábrica** (spec 108): encarecía y alargaba el trabajo sin ventaja demostrada. Salen las skills `fabrica`, `directora-de-fabrica` y `revisor-de-spec`, el guardián `fabrica.py` con su prueba, y `PLANTILLAS_FABRICA` y `CARTA_EJECUTORA` (es/en); el actualizador los quita de cada proyecto (lo modificado a mano no se toca, y los datos de `.brain/fabrica/` se quedan). Se limpian las menciones en `arranque.py`, `longitud.py`, `medir.py` (sin `--fabrica`), `web.py`, `textos.py`, `guardianes.json`, `instalar.py`, el manual y las skills `auditor`, `colabora` y `seguridad-en-sistemas-reales`. `revisor-independiente`, `prueba-de-uso-real` (con su plantilla dentro) y `revisor-de-consumo` quedan sueltas, sin directora y con la evidencia en `.brain/evidencia/`. Lo que se pierde: las comprobaciones automáticas de alcance y de evidencia; un proyecto con la fábrica encendida pasa a trabajar en modo normal.

## 1.105.1 (2026-12-13)
- **El revisor de secretos da por inventado un valor de prueba**: en los avisos de confianza baja (asignación sospechosa), un valor que lleva «prueba» o «test» se trata como de ejemplo, igual que ya pasaba con «ejemplo», «fake» o «dummy». Caso real: `secretos.py --historial` avisaba en cada revisión de `ghu_SECRETO_DE_PRUEBA_123`, inventado para `test_github_login.py`. En la confianza alta no cambia nada: una clave con formato real que lleva «test» (claves de prueba de Stripe, `sk_test_…`) se sigue detectando. 2 pruebas nuevas.

## 1.106.0 (2026-12-14)
- **Proyectos por módulos de un solo nivel** (spec 109): regla nueva en la constitución de los proyectos nuevos, mapa `.brain/architecture/modulos.md`, apartado «Módulos que toca» en la plantilla de spec (de paso sin los restos de LoboHook), guardián `modulos.py` y prueba `test_cerebro_modulos.py` (no comprueban nada si el mapa está vacío; en un proyecto ya empezado el mapa admite archivos sueltos, la falta de carpeta o de pruebas solo avisa y lo no programado se marca «por crear») y `actualizar_arnes.py --migrar-modulos` para los ya instalados. Textos es/en. La skill `spec-antes-de-programar` (es/en) pide decir qué módulos toca.

## 1.107.0 (2026-12-15)
- **Mapa interactivo de los módulos** (spec 110, fase 1): `mapa.py` (comando `/mapa`) lee la tabla de `modulos.md` y escribe `.brain/mapa/mapa.html`, un solo archivo sin red (política `default-src 'none'`, texto siempre escapado) con tarjetas, líneas de «quién usa a quién», buscador, zoom, arrastre y ficha lateral; el color de cada tarjeta sale de `modulos.revisar`. `leer_mapa` añade `que_hace`, `entrada` y `usa` sin cambiar lo que devolvía. `.brain/mapa/` va al `.gitignore` (instalador y actualizador). Textos es/en, skill `mapa` (es/en), prueba `test_cerebro_mapa.py` y ficha D-003. Sin tabla de módulos no genera nada.

## 1.108.0 (2026-12-17)
- **Mapa de módulos, versión 2** (spec 111): en el mapa se puede **entrar** en cada módulo (doble clic o botón «Entrar», con «Volver» y migas): sus archivos en código, pruebas y otros, con tamaño y fecha, sin abrir su contenido (se saltan `.git`, `node_modules`, entornos virtuales y archivos de secretos; topes de 200 por módulo y 5000 en total). Al acercarse, la tarjeta enseña su cuenta de archivos y cuándo se tocó. La ficha añade las specs que nombran al módulo en «Módulos que toca» y los puntos de `pendientes.md` que citan esas specs, con insignia (Falta programar, Esperando tu prueba, Al día; nada si el proyecto no tiene ese formato de pendientes). Opcionales: séptima columna «Zona» en `modulos.md` (recuadros con título; `leer_mapa` devuelve la clave `zona`, vacía si no hay columna) y foto por módulo en `.brain/architecture/mapa-imagenes/` (PNG, JPG o WEBP comprobados por su cabecera, 300 KB cada una y 3 MB en total; SVG no). Pista y leyenda en pantalla, aviso de rutas reales, textos es/en, plantillas `modulos.md` y `.en.md`, manual y skill `mapa` en los dos idiomas, y prueba nueva `test_cerebro_mapa_v2.py`. Solo cambia `mapa.py`, `modulos.py`, `textos.py` y documentos; no se sube a GitHub ni se toca la página pública.
