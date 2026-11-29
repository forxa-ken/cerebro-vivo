# Spec 101: GitHub guarda, el servidor solo trabaja de paso

- **Estado:** BORRADOR (2026-11-28), sin aprobar. No hay código. Cada fase se aprueba aparte.
- **Fecha:** 2026-11-28
- **Se apoya en:** spec 099 (web en el servidor, entrada con GitHub), spec 097 (clonado, GitHub como sistema de usuarios), spec 093 (`/sincronizar` en el PC).
- **Sustituye a:** spec 100 (dispositivos y papelera), **pausada** el 2026-11-28 por orden de Darwin.
- **Origen:** Darwin (2026-11-28), al ver que dos PC enseñaban los mismos clones del portal: «nos estamos desviando del propósito». Lo que quiere, en sus palabras: todo desde la web, sencillo, abierto a más gente en el futuro; una IA que cada usuario conecta con su clave (API) hace cambios y estos van **directamente a GitHub**; poder trabajar también con los archivos del PC; y «en el servidor no tenemos que guardar nada, para eso tenemos GitHub».

## 1. Modelo
```
   PC (como siempre)  ⇄  GitHub (guarda todo)  ⇄  Portal web (taller de paso + IA)
```
- **GitHub es la única fuente de verdad.** Código, historial y configuración no secreta viven allí.
- **El servidor no guarda proyectos.** Descarga una copia **temporal** del repositorio elegido, se trabaja en ella (la IA o el usuario), «Sincronizar» la sube a GitHub y la copia se borra. Si se pierde, no pasa nada.
- **El PC sigue igual:** se trabaja en local y `/sincronizar` sube y baja. No hay que saber qué PC tiene qué: siempre se mira GitHub.

## 2. Qué guarda cada sitio
| Qué | Dónde | Por qué |
|---|---|---|
| Código e historial | GitHub | Es el almacén. |
| Configuración no secreta (repos elegidos, preferencias) | GitHub (archivo del proyecto o repo privado del usuario) | Viaja con el usuario a cualquier sitio. |
| Clave de la IA del usuario | **Su navegador** (se envía solo mientras trabaja) | Regla 7: no puede ir a GitHub; el servidor no la guarda. Si cambia de navegador, la vuelve a meter. |
| Permiso de GitHub del usuario | Memoria del servicio (ya es así en Linux) | Caduca solo; al reiniciar el servicio, se vuelve a entrar. |
| Sesión abierta | Cookie firmada, unas horas | Lo único del servidor que dura algo, y caduca. |
| Copia de trabajo | Disco del servidor, **temporal** | Se borra tras sincronizar o tras un tiempo sin uso. |

## 3. En alcance (por fases)
0. **Comprobaciones, sin código:** (a) que la GitHub App pueda pedir escritura (`Contents: write`, `Pull requests: write`) solo en los repos que el usuario elija; (b) prueba en Chrome y Edge de abrir una carpeta del PC desde la web (File System Access API): leer, ver cambios y subirlos; (c) la API de la IA (primero DeepSeek) llamada desde el servidor con la clave que manda el navegador, con tiempo máximo (regla 8).
1. **Copia de paso:** clonar a una carpeta temporal por usuario y proyecto; borrado automático tras sincronizar o tras N horas sin uso; **antes de borrar, avisar si hay cambios sin sincronizar**. «Mis proyectos» en el servidor pasa a ser «tus repos de GitHub», no una lista guardada.
2. **Botón «Sincronizar» en la web:** bajar lo último de GitHub y subir los cambios. Propuesta prudente: subir a una **rama aparte** y abrir una petición de cambios que el usuario aprueba en GitHub (ver §5).
3. **IA con la clave del usuario:** el usuario pega su clave en la web (queda en su navegador); la IA lee y **edita archivos** de la copia de paso; el usuario ve los cambios antes de sincronizar. Tope de gasto por encargo. En esta fase la IA **no ejecuta órdenes** en el servidor, solo edita archivos.
4. **Carpeta del PC desde la web** (si la comprobación 0b sale bien): elegir una carpeta del PC, ver qué cambió respecto a GitHub y subirlo, sin instalar nada. Solo Chrome y Edge.
5. **Separación entre usuarios** antes de abrir a más gente: cada usuario en su caja (usuario del sistema o contenedor), límites de memoria y disco, tope de usuarios a la vez (el servidor tiene 3,8 GB de RAM), y que nada alcance a LoboHook.

### 3.1 Resultados de la fase 0 (Claude, cerebro-vivo #64, 2026-11-28; aprobada por Darwin: «Sí, fase 0»)
- **(a) GitHub, escritura solo en los repos elegidos: SÍ se puede** (documentación oficial de GitHub, leída hoy).
  - Al instalar la app, el usuario elige «Todos los repositorios» o «Solo los seleccionados».
  - El permiso del usuario solo alcanza lo que tienen a la vez la app y el usuario («only has permissions that both the user and the app have»): repos donde está instalada **y** donde el usuario puede escribir.
  - `Contents: write` crea ramas, sube archivos y une la rama (el botón «Aceptar cambios»); `Pull requests: write` abre la petición de cambios. Tocar `.github/workflows` pide además el permiso «Workflows»: **no pedirlo**.
  - **Cambiar la app de lectura a escritura no es automático:** cada dueño de una instalación recibe un correo y debe aprobar los permisos nuevos; mientras tanto sigue en solo lectura. El cambio en la app lo hace Darwin en GitHub (ajustes de la app «Cerebro Vivo»), en la fase 2.
  - El permiso caduca a las 8 horas y se renueva hasta 6 meses (ya es así en `github_login.py`). Las reglas de protección de ramas no se comprobaron.
- **(b) Carpeta del PC desde la web: SÍ en Edge 158 y Chrome 158 (probado por Darwin, 2026-11-28).** En los dos: leyó 5 archivos en ~0,1 s, detectó los cambios (un renombrado sale como NUEVO + BORRADO: la fase 4 tendrá que emparejarlos por huella) y escribió, releyó y borró el archivo de prueba tras pedir permiso. Cerrar la ventana sin elegir da un error inofensivo (`AbortError`) que la web real debe tratar como «cancelado». Página de prueba desechable fuera del repo (`side-session-notes/.../prueba-carpeta-pc.html`): elegir carpeta y leerla con la misma huella que usa Git, ver qué cambió y escribir y borrar un archivo de prueba. El navegador integrado de la app de Claude **no** trae la función (`showDirectoryPicker` no existe), así que no sirve como prueba: hace falta Chrome y Edge de verdad, con el clic de Darwin en la ventana de elegir carpeta.
- **(c) DeepSeek (páginas oficiales leídas hoy; no se llamó a la API: no hay clave y no se manejan claves):**
  - **Precio por millón de palabras-pieza (tokens), hora punta / hora valle:** `deepseek-flash` entrada 0,30 $ / 0,15 $ (repetida en caché 0,006 $ / 0,003 $), salida 1,20 $ / 0,60 $; `deepseek-v4-pro` entrada 1,32 $ / 0,66 $, salida 3,96 $ / 1,98 $. Hora valle = la mitad; punta: 01-04 y 06-10 UTC de lunes a viernes.
  - **Pago:** saldo prepagado; sin saldo, corta el servicio; sin devoluciones parciales. **No hay tope de gasto por clave:** el «tope por encargo» de la fase 3 lo tiene que poner nuestro servidor.
  - **Dónde van los datos:** se procesan y guardan en **China**, bajo ley china. Hay derecho a pedir que no entrenen con tus datos; no dicen claramente si usan lo de la API ni cuánto lo guardan. Confirma el aviso de privacidad del §6.
  - **Uso por terceros:** permitido dar servicio a usuarios externos; obligación de avisarles de la privacidad y de que el texto lo genera una IA; no usar la marca «DeepSeek» sin permiso.
  - **Aviso:** DeepSeek pide no exponer la clave en el navegador. Nuestro diseño la guarda en el navegador del propio usuario (es su clave, no una nuestra), pero es un riesgo a explicarle al usuario.
  - **Tiempo máximo (regla 8):** si no empieza a responder en 10 minutos, DeepSeek corta; mientras espera manda líneas vacías. Hay que poner nuestro propio tiempo máximo. Base `https://api.deepseek.com`, compatible con el formato de OpenAI (y con uno de Anthropic).

### 3.2 Fase 1 en detalle (aprobada por Darwin el 2026-11-29: «luego la fase 1»)
- **«Mis proyectos» en el servidor = las copias que hay en su carpeta** (cada subcarpeta con `.git`), sin lista guardada. Se quitan del servidor «Añadir directorio», «De GitHub, en este ordenador» y «Añadir proyecto suelto» (y sus acciones: `registrar_proyecto`, `buscar_en_*`, `listar_carpetas`). Para traer un repo: pestaña «Nube» → «Clonar». En local, todo sigue igual.
- **Último uso** de cada copia en `datos/copias_uso.json` (fuera del repo): se apunta al abrirla o usarla (como mucho una escritura cada 10 min) y, si no consta, cuenta desde la primera revisión.
- **Caducidad: 48 h sin uso.** Una revisión cada hora (y al arrancar el servicio) borra las copias caducadas **solo si no hay nada que perder** (sin cambios, sin commits sin subir, sin alijos: la misma comprobación `_riesgo` del borrado de clones). Si hay algo, no se borra y la ficha lo avisa. Si git no responde, no se borra.
- La ficha del proyecto dice cuántas horas le quedan o que tiene cambios sin subir.
- **Decisión 4:** fuera del servidor el nombre del dispositivo (diálogo, `localStorage` y la acción `poner_dispositivo` del administrador). En local se queda (spec 100 en pausa, no se borra).
- «Borrar tras sincronizar» llega con el botón «Sincronizar» (fase 2).

### 3.3 Fase 4 en detalle: carpeta del PC (aprobada por Darwin el 2026-11-29: «implementa la opción B de forma orgánica»)
- **Origen:** al probar la v1.97.0, Darwin vio Duoplanning bajo «Disco» y creyó que estaba en su PC; pidió (1) textos que digan que es el **servidor**, (2) que al clonar se elija la carpeta del PC «como un Guardar como», y (3) poder llevar un proyecto del PC al servidor «para ir a otro sitio a trabajarlo». Descartado por Darwin: dejar proyectos fijos en el servidor (siguen las 48 h) y la descarga en ZIP.
- **Cómo:** el navegador (Chrome y Edge; File System Access API, ya probada en la fase 0b) abre la carpeta del PC con permiso del usuario; el servidor nunca toca el PC. El servidor sigue teniendo la copia de paso, porque es la que tiene el permiso de GitHub.
- **«Clonar y guardar en mi PC…»** (Nube → Clonar, en el servidor): primero se elige la carpeta (el gesto del clic lo exige el navegador), luego se clona en el servidor y al acabar se copia al PC en una subcarpeta con el nombre del repo (o en la elegida si ya se llama así). Se copia **con `.git`**: en el PC queda un repositorio de verdad, enlazado a GitHub, que sirve para Claude Code y `/sincronizar`. Sigue existiendo «Clonar solo en el servidor».
- **Ficha del proyecto, pestaña «Mi PC»:** «Guardar en mi PC…» (servidor → PC) y «Traer cambios de mi PC…» (PC → servidor). En «Mis proyectos», «Traer una carpeta de mi PC…» crea la copia en el servidor desde una carpeta del PC (tiene que tener `.git`).
- **Qué se compara:** huella SHA-256 de cada archivo en los dos lados; solo viaja lo distinto. Se saltan carpetas que se regeneran (`node_modules`, `__pycache__`, `.venv`, `venv`, `.pytest_cache`, `.mypy_cache`, `.tox`) y los enlaces simbólicos. Topes: 20 000 archivos, 12 MB por archivo, 500 MB en total.
- **Qué se borra:** PC → servidor deja el servidor **igual que el PC** (también borra lo que en el PC ya no está), tras enseñar el resumen y pedir confirmación; si la copia del servidor guarda algo que no está en GitHub, se avisa en rojo. Servidor → PC **no borra nada del PC** fuera de `.git` (dentro de `.git` sí, para que las ramas no queden viejas); si va a sustituir archivos que ya existen en el PC, lo pregunta antes.
- **Seguridad:** solo el administrador y solo en el servidor; rutas relativas validadas (sin `..`, sin rutas absolutas, sin seguir enlaces), siempre dentro de la carpeta del usuario; la subida usa el token de un solo uso de cada acción; cuerpo de subida con tope (17 MB). `.git/config` del servidor no lleva el token de GitHub (ya se comprueba al clonar).
- **Textos:** «Disco» pasa a «En el servidor» en la web del servidor; «este ordenador» pasa a «el servidor»; la ficha dice «Copia en el servidor: ruta».
- **Fuera de esta fase:** subir a GitHub desde la web (fase 2, botón «Sincronizar»).

## 4. Fuera de alcance
- Dispositivos con nombre, marca en cada clon y papelera (spec 100, pausada): con GitHub como almacén, borrar la copia de paso no puede hacer daño.
- Que la IA ejecute programas en el servidor (necesita la fase 5 hecha y otra spec).
- Cobro a usuarios, Mac, LoboHook.

## 5. Decisiones que tiene que tomar Darwin
1. **Cómo se sube a GitHub desde la web:** (a) rama aparte + petición de cambios que se aprueba en GitHub (recomendado: nada llega a la rama principal sin un clic tuyo); o (b) directo a la rama principal.
   - **DECIDIDO (Darwin, 2026-11-28): rama aparte + botón «Aceptar cambios» dentro de la web** (la web enseña qué cambió y une la rama a la principal sin ir a GitHub). Opción por proyecto de «directo a la principal», para más adelante.
2. **DECIDIDO (Darwin, 2026-11-28):** la IA **se puede escoger**. **En la web, primero DeepSeek** (clave de API del usuario, pago por uso); **en el PC, Claude** (Claude Code con su suscripción, como hoy). La suscripción Pro de claude.ai no sirve para la web. Claude por API queda como segunda opción en la web. Por comprobar en la fase 0: precio actual de DeepSeek, sus condiciones de uso y dónde trata los datos (el código de repos privados sale hacia sus servidores; avisarlo en pantalla, sobre todo a otros usuarios).
3. **DECIDIDO (Darwin, 2026-11-28):** la copia de paso en el servidor vive **48 horas** sin uso.
4. **DECIDIDO (Darwin, 2026-11-28):** se quita de la web del servidor lo hecho de la spec 100 (nombre del dispositivo) en la fase 1, con la skill `quitar-codigo-antiguo-con-test`.

## 6. Riesgos
- **Privacidad del código:** con DeepSeek, el código que la IA lee viaja a sus servidores. Se avisa antes del primer uso y cada usuario decide.
- **Clave de la IA robada:** gasta a costa del usuario. Mitigación: no se guarda en el servidor ni en registros; solo viaja por HTTPS; tope de gasto por encargo.
- **Permiso de escritura en GitHub:** es más poder que hoy (solo lectura). Mitigación: solo los repos elegidos, rama aparte, y la web nunca borra ramas ni fuerza subidas.
- **Cambios perdidos** si la copia se borra antes de sincronizar. Mitigación: aviso y borrado solo de lo ya sincronizado o caducado.
- **Abrir carpetas del PC desde la web:** solo con permiso explícito del navegador; no comprobado aún (fase 0b).

## 7. Pendiente de Darwin
- Las 4 decisiones tomadas (2026-11-28). Fase 0 hecha y probada (§3.1). Fase 1 programada en la v1.97.0 (2026-11-29, §3.2), con pruebas en verde; falta desplegarla y que Darwin la pruebe.
