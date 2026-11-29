# Spec 103: descubrir procesos de negocio (entrevistas → requisitos y BPMN)

- **Estado:** **fase 1 APROBADA por Darwin (v5, 2026-11-29: «Sí, apruebo»)**, con las propuestas de la §8, e **IMPLEMENTADA en la v1.100.0** (2026-11-29; sin desplegar y sin la prueba de Darwin). Las fases 2 y 3 se aprueban aparte.
- **Límites conocidos de la fase 1:**
  - El informe traduce las etiquetas (es/en), pero el contenido sale tal como se escribió.
  - El BPMN dibuja solo los pasos confirmados, en fila y por carriles; las reglas y las excepciones van al informe, no al diagrama.
  - Sin «añadir a la pantalla de inicio» (PWA): queda para la fase 2.
  - Probada en el navegador a 375 px y en tablet con un ejemplo inventado (guía, consentimiento, nota, «Claude en tu PC» con `descubrir_casa.py` real, revisión, enlace del cliente, BPMN e informe). Sin probar: grabar con micrófono de verdad, Whisper y las IA por API (solo con un servicio simulado).
- **Fecha:** 2026-11-29
- **Se apoya en:** spec 099/101 (app en `app.cerebrovivo.eu`, servidor Hetzner de 3,8 GB de RAM, acceso con GitHub), spec 090 (capa de reglas), spec 046 (diagramas), skill `licencia-antes-de-usar`.
- **Origen:** Darwin (cerebro-vivo #67), para montar su negocio. La idea viene de su informe «Aplicación para elicitar requisitos de negocio» (proyecto «Automatizar empresa», 26-11-2026). **Se rehace aquí como diseño propio de cerebro-vivo: no se copia nada de esa carpeta** (lo vigila `tests/test_arnes_repo.py`).
- **Cambios de Darwin (2026-11-29):**
  - **v2:** «se debe poder usar en móvil o tablet sin necesidad de estar en mi ordenador»; la fase 1 es la app web, pensada primero para móvil y tablet.
  - **v3:** Whisper se usa **después, en casa** (en el PC de Darwin), no en el servidor. La app **guarda toda la información** y **da el formato de las preguntas** necesarias para levantar el negocio (guía de entrevista y formularios), ya en la fase 1.
  - **v4:** el audio **nunca** sale a servicios externos de transcripción («el problema es enviar esos datos a servidores externos»). **El servicio de IA que analiza el texto se puede elegir** (ver §6); Darwin no pone pegas a los servicios chinos.
  - **v5:** opción **«Claude en tu PC»**: la IA del chat baja los audios, los transcribe con Whisper, extrae los hallazgos y los sube a la app, sin API (ver §6).

## 1. Lo que dice el informe (releído dos veces, 2026-11-29)
- **Propósito (§1):** una app propia que **guía las entrevistas de descubrimiento**, procesa notas o grabaciones y convierte los hallazgos validados en requisitos, diagramas e informe.
- **Dos piezas distintas:**
  - **La transcripción** (pasar el audio a texto) la hace **Whisper en local o un servicio de transcripción** (§1, diagrama «Transcripción: Whisper local o servicio», flujo paso 3).
  - **La IA solo analiza el texto ya transcrito** o las notas, y devuelve los hallazgos en JSON (diagrama «API de IA: extrae hallazgos estructurados», flujo paso 4). La IA **no transcribe**.
- **Captura (diagrama y paso 2):** entrevistas, **formularios**, notas, archivos y grabaciones.
- **Almacenamiento propio (§2):** proyectos, transcripciones, hallazgos confirmados, requisitos, diagramas y versiones.
- **Primera versión (§5):**
  - Proyectos y procesos.
  - Entrevistas, notas y transcripciones.
  - Texto a la API de IA desde el servidor.
  - Extracción de hallazgos con evidencia y revisión humana.
  - BPMN de hoy y propuesto.
  - Versiones e informe.
  - Se prueba con 1 o 2 procesos reales: la extracción es útil, el cliente valida y el BPMN es editable.
- **Lo que el informe no detalla:** **qué preguntas exactas** forman la guía. Esta spec propone una plantilla base (§4) que Darwin completa (§6, pregunta 1).

## 2. Objetivo
Darwin hace de consultor: entrevista a un cliente sobre un proceso de su empresa y le entrega el proceso de hoy, el proceso propuesto con la automatización y los requisitos, todo validado por el cliente.

- **En la visita, desde el móvil o la tablet:** Darwin sigue la guía de preguntas, rellena los formularios, escribe notas y graba. Todo queda guardado en la app.
- **Después, en casa:** el PC de Darwin transcribe las grabaciones con Whisper y las sube a la app.
- **Desde cualquier sitio:** Darwin manda el texto a la IA para extraer los hallazgos, los revisa, se los envía al cliente para que los valide y genera el BPMN y el informe.

**Para quién (Darwin, 2026-11-29):** primero para Darwin; si funciona, producto. Las fases 1 y 2 son de un solo usuario (Darwin). El producto para terceros (cuentas, pagos, separación entre consultores) irá en una spec aparte cuando haya uso real.

## 3. Conceptos (valen para todas las fases)
- **Proyecto de descubrimiento:** un cliente y un proceso a estudiar.
- **Guía de entrevista:** plantilla de preguntas agrupadas por bloque (§4). Cada proyecto toma una copia y Darwin puede añadir o quitar preguntas. Cada pregunta queda como respondida, a medias o sin responder.
- **Fuente:** respuesta de formulario, nota, grabación, transcripción o archivo, con su fecha y, si viene de audio, marcas de tiempo. **Todo se guarda**, también el audio original, hasta que Darwin lo borre.
- **Hallazgo:** de un tipo (participante, paso, regla, dato, sistema, excepción o duda), con descripción, responsable o sistema, **fuente y cita** (o minuto) y **estado**: `confirmado`, `inferido` o `pendiente`. La IA solo propone `inferido`; pasa a `confirmado` cuando lo confirma Darwin o el cliente.
- **Esquema único:** los hallazgos se guardan con un esquema JSON fijo, validado antes de guardarse. Si la IA devuelve algo que no cumple el esquema, no se guarda.

## 4. Guía de preguntas (plantilla base, es/en, editable)
Propuesta inicial, sacada de los tipos de hallazgo del informe:
1. **Contexto del negocio:** a qué se dedica, tamaño, qué proceso duele más y por qué, qué se espera ganar (tiempo, errores, coste).
2. **Participantes:** quién interviene, qué papel tiene, quién decide y quién aprueba.
3. **Pasos de hoy:** cómo empieza el proceso, qué pasa después, cómo termina, cuánto tarda y cuántas veces se repite.
4. **Reglas y decisiones:** cuándo se hace una cosa u otra, qué límites, importes o plazos hay.
5. **Datos y documentos:** qué información entra y sale, en qué formato y dónde se guarda.
6. **Sistemas:** qué programas, hojas de cálculo o correos se usan y qué se copia a mano entre ellos.
7. **Excepciones y problemas:** qué sale mal, qué se hace entonces, errores frecuentes.
8. **Proceso deseado:** qué automatizaría, qué no debe cambiar, quién lo usaría.
9. **Dudas pendientes:** lo que queda por aclarar en la siguiente visita.

## 5. Requisitos generales
- **Móvil primero:** cada pantalla funciona en un móvil de 375 px de ancho y en tablet, con botones grandes. Se comprueba en las dos medidas antes de dar una fase por buena. Sin app que instalar.
- **Entrada:** la de la app (GitHub), solo Darwin.
- **Datos de clientes en el servidor**, en una carpeta propia del servicio, fuera de cualquier repo y fuera de `.brain/`; copia de seguridad antes de cada actualización. Nunca entran en el manifiesto ni en GitHub.
- **El servidor no transcribe:** no se instala Whisper en él (así no compite por la RAM con LoboHook).
- **Llamadas a la IA** con tiempo máximo, reintento acotado, **tope de gasto mensual** y plan B: si fallan, el texto queda guardado y se puede reintentar.
- **Textos de la app en español e inglés**; el informe para el cliente sale en los dos idiomas.

## 6. En alcance (por fases)

### Fase 1: el flujo principal
- **Pestaña «Descubrimiento»** en `app.cerebrovivo.eu`: crear un proyecto y su proceso; ver sus fuentes, preguntas y hallazgos.
- **Guía y formularios en la visita:** la guía de §4 en pantalla, bloque a bloque; cada respuesta se escribe en su casilla, se puede dictar con el teclado del móvil y se guarda sola. Se ve cuántas preguntas faltan.
- **Grabar en el navegador** (micrófono del móvil o la tablet, con permiso del navegador) o subir un archivo de audio o de texto. El audio se guarda en el servidor con el estado «por transcribir». Tamaño y duración máximos configurables.
- **Transcribir en casa** (`descubrir_transcribir.py`, en el PC de Darwin):
  - se conecta a la app con un **token personal** creado en la app, guardado en una variable de entorno del PC y nunca en el repo; se puede revocar desde la app;
  - baja los audios «por transcribir», los transcribe con **Whisper local** y sube el texto con sus marcas de tiempo;
  - si Whisper no está instalado o la conexión falla, avisa sin tocar nada (tiempo máximo en cada llamada).
- **Extracción con IA, con el servicio a elegir** (Darwin, 2026-11-29: «que se pueda escoger el servicio de IA»):
  - **Servicios:** DeepSeek, Mistral, Claude, OpenAI e **IA local** (Ollama en el PC de Darwin, con el mismo programa de casa que transcribe). Todos van detrás de una capa adaptadora, así que añadir otro no obliga a rehacer nada.
  - **Dónde se elige:** un servicio y un modelo por defecto en los ajustes, que se pueden cambiar en cada proyecto. Junto a cada opción se ve **a qué país van los datos** y el precio aproximado por entrevista, para decidirlo con el cliente.
  - **Solo aparecen los servicios con clave configurada.** Cada clave vive solo en el archivo de entorno del servidor, nunca en el navegador ni en el repo.
  - **Con IA local**, la petición queda «por analizar» hasta que el PC de casa la recoge, igual que los audios.
- **Opción «Claude en tu PC»** (Darwin, 2026-11-29): el análisis lo hace la IA del chat de Claude Code en el PC de Darwin, con su suscripción, **sin API ni coste por entrevista**.
  - **Skill `descubrir-proceso`** (es/en, con `.en.md`). Cuando Darwin dice «procesa las entrevistas pendientes», la IA:
    1. baja de la app los audios y textos pendientes;
    2. transcribe los audios con Whisper en el PC;
    3. lee las transcripciones, las notas y las respuestas, y extrae los hallazgos con su cita y el estado `inferido`;
    4. los valida contra el esquema y los sube a la app.
    Además, si Darwin lo pide, prepara las dudas y las preguntas de la siguiente visita.
  - **El mismo programa de casa** (`descubrir_transcribir.py`, mismo token) tiene órdenes para bajar lo pendiente y subir los hallazgos. La IA no escribe directamente en la app; lo hace siempre a través de ese programa, que valida antes de subir.
  - **Datos:** el audio no sale del PC; **el texto va a Anthropic** (EE. UU.), y la app lo indica igual que con la opción «Claude» por API.
  - **Requiere** el PC encendido y un chat abierto: no se lanza desde el móvil. Lo que llega a la app se revisa desde el móvil como cualquier otro hallazgo.
  - **Qué se analiza:** el texto de las respuestas del formulario, las notas y las transcripciones.
  - **Antes de enviar, la pantalla muestra el texto exacto que sale y a qué servicio**, y Darwin lo aprueba con un botón.
- **Revisión:** cada hallazgo con su cita (y el minuto, que reproduce el audio desde ahí) y botones confirmar, corregir, pendiente y borrar. Versiones guardadas.
- **El cliente valida en la web:**
  - con un enlace personal por proyecto, que se manda por WhatsApp o correo desde el móvil;
  - desde ahí solo confirma, corrige o comenta cada hallazgo;
  - el enlace caduca, se puede revocar y no da acceso a nada más;
  - el diseño de seguridad se hace dentro de esta fase, con la capa de reglas de la spec 090.
- **Consentimiento es/en para grabar**, que el cliente acepta antes de la primera grabación (RGPD).
- **BPMN de hoy (AS-IS) y propuesto (TO-BE)** generados desde los hallazgos confirmados:
  - **BPMN 2.0 XML** descargable, que se abre en cualquier editor BPMN (lo «editable» del informe se cumple ahí);
  - vista del diagrama en la web (solo ver; en el móvil, con zoom).
- **Informe para el cliente** en español e inglés, que se imprime a PDF o se comparte por enlace. Los hallazgos `inferido` solo aparecen en la sección de dudas.
- Subir `VERSION`, `CAMBIOS.md` y `generar_manifiesto.py`; pruebas en verde; despliegue con `--simular` primero.

**Prueba de la fase 1:** Darwin hace la visita **solo con el móvil o la tablet** y transcribe en casa, con **1 o 2 procesos reales**. Responde tres preguntas: ¿la extracción es útil?, ¿el cliente pudo validar?, ¿el BPMN se edita? Solo con un sí se diseña la fase 2.

### Fase 2: edición dentro de la app
- **Editor BPMN en el navegador**, pensado para la tablet: bpmn-js u otro, tras pasar por `licencia-antes-de-usar` (bpmn-js exige mantener visible su marca; hay que revisarlo para uso comercial).
- Editor de plantillas de guía (varias guías según el tipo de negocio).
- Lo que la prueba de la fase 1 pida cambiar.

### Fase 3 (posterior, cada una con su sí)
UML de casos de uso, DMN o tablas de decisión, diagrama de contexto, UML de secuencia y DAFO como opcional. El producto para terceros va en una spec nueva.

## 7. Fuera de alcance
- No copiar código, textos ni archivos de «Automatizar empresa».
- No transcribir en el servidor ni enviar audio a servicios externos de transcripción.
- No hacer apps nativas (Android o iOS) ni que funcione sin conexión.
- No guardar datos de clientes en el repo, el manifiesto ni la memoria `.brain/`.
- No gastar en APIs sin tope ni sin el sí de Darwin; no subir a GitHub ni desplegar sin su orden.
- No tocar LoboHook ni las otras pestañas de la app más allá de añadir la nueva.

## 8. Preguntas (respondidas al aprobar, 2026-11-29)
1. **La guía de preguntas (§4):** se usa la plantilla propuesta como base, editable por proyecto. Si Darwin trae su propia lista, se carga tal cual como plantilla.
2. **Sin conexión en la visita:** no en la fase 1 (fuera de alcance). Si hace falta en la prueba real, se añade en la fase 2.

## 9. Plan de verificación
- `python -m unittest discover tests` en verde tras cada fase. Pruebas nuevas:
  - el esquema rechaza hallazgos sin cita o con un estado inválido;
  - la IA no se llama sin aprobación;
  - se usa el servicio elegido en el proyecto, y uno sin clave no aparece;
  - el token del PC y el enlace del cliente no sirven tras revocarlos, y el enlace no ve otros proyectos;
  - el BPMN es XML válido;
  - el informe no muestra los `inferido` fuera de dudas;
  - los textos tienen paridad es/en;
  - los datos de cliente no entran en el manifiesto.
- Con un ejemplo inventado (no un cliente real), se recorre el camino entero:
  - guía, grabación y texto en el navegador a 375 px y en tablet, probado por otra IA con clics;
  - transcripción con `descubrir_transcribir.py` en el PC;
  - ciclo completo de «Claude en tu PC»: bajar, transcribir, extraer y subir; la subida rechaza hallazgos que no cumplen el esquema;
  - extracción, revisión, enlace del cliente, BPMN e informe.
- Prueba real de Darwin (fase 1).

## 10. Cierre
- [x] Fase 1 aprobada por Darwin (2026-11-29); fases 2 y 3, pendientes de su sí
- [ ] Línea en `.brain/decisions.log` al cerrar cada fase
