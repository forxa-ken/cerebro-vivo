# Spec 099: web del cerebro publicada en el servidor de Hetzner

- **Estado:** aprobada por Darwin (2026-11-28). **Cambio de entrada (2026-11-28, orden de Darwin): Discord → GitHub** (v1.93.0; GitHub ya es el sistema de usuarios de la spec 097; misma GitHub App, flujo web, solo identidad, sin permisos sobre repositorios). Donde abajo diga Discord, léase GitHub. **Fase 2 construida en local (v1.91.0, sin subir ni desplegar):** modo servidor con entrada por Discord, usuarios, carpeta por usuario y permisos; sin GitHub, clonado ni «borrar todo» en el servidor (falta el inicio de sesión de GitHub por usuario). Fase 3 (servidor) sin empezar.
- **Fecha:** 2026-11-28
- **Se apoya en:** spec 090 (web local `web.py`), spec 097 (trabajar en otros ordenadores), spec 089 de LoboHook (precedente de web pública en el mismo servidor).
- **Origen:** Darwin pide (2026-11-28) usar su servidor para la aplicación completa, con un subdominio por ahora (dominio propio más adelante), seguridad y sistema listo para otros usuarios (hoy solo él).

## 1. Lo que se comprobó del servidor (solo lectura, 2026-11-28)
- VPS Hetzner `2.31.172.219`, Linux, Python 3.14.4, 3,8 GB de RAM (unos 3 GB libres), 33 GB de disco libres.
- **Caddy** sirve HTTPS solo (certificados automáticos). `/etc/caddy/Caddyfile` tiene dos bloques (`lobohook.eu` y `2-31-172-219.sslip.io`), ambos hacia `127.0.0.1:5000`.
- LoboHook corre como servicio `lobohook.service`, usuario `lobo`, en `/opt/lobohook`, con `gunicorn`.
- Conclusión: caben varios dominios; basta un bloque nuevo en el Caddyfile y un servicio nuevo en otro puerto. No hace falta nginx ni instalar nada grande.

## 2. Problema de diseño que Darwin debe conocer
`web.py` nació local: lee y ejecuta **sobre los archivos del PC donde corre**. En el servidor vería los archivos **del servidor**, no los de su PC. Por eso en el servidor los proyectos tienen que vivir allí (clonados desde GitHub, como plantea la spec 097) y los cambios volver por Git. Hay que decidir si eso es lo que quiere (ver sección 7).

## 3. En alcance
- [ ] Subdominio `cerebro.lobohook.eu` (necesita un registro DNS tipo A hacia `2.31.172.219`, que crea Darwin donde gestiona el DNS). Cambiar al dominio propio después es solo editar una línea del Caddyfile.
- [ ] Servicio propio `cerebro.service`, **usuario del sistema distinto** (`cerebro`), sin permisos sobre `/opt/lobohook`; puerto local propio (5001); Caddy delante con HTTPS.
- [ ] `web.py` con modo servidor: escucha en el puerto local detrás de Caddy, acepta solo los nombres de host configurados y deja de usar la clave en la URL.
- [ ] **Entrada con Discord (OAuth)**, como LoboHook, con lista de IDs permitidos. Hoy solo el de Darwin.
- [ ] **Listo para más usuarios:** tabla de usuarios (ID de Discord, rol `admin` / `usuario`) y una carpeta de trabajo aparte por usuario; nadie ve la de otro. Alta de usuarios solo por Darwin.
- [ ] Seguridad mínima: solo HTTPS; sesiones con caducidad; límite de intentos; registro de quién entra y qué acción ejecuta; las acciones siguen siendo la **lista cerrada** de la spec 090, sin órdenes libres; rutas validadas dentro de la carpeta del usuario.
- [ ] Copia de seguridad de la carpeta de datos antes de cada actualización.

## 4. Fuera de alcance
- No tocar LoboHook, su base de datos ni su `Caddyfile` más allá de **añadir** un bloque (con copia previa y validación antes de recargar).
- Sin pagos, cuotas ni planes para otros usuarios (solo se deja la estructura).
- Sin subir nada a GitHub desde la web (regla de la spec 090).

## 5. Plan por fases (cada una se aprueba aparte)
1. **Diseño cerrado** (esta spec) y respuesta de Darwin a la sección 7.
2. **Código:** modo servidor de `web.py`, login Discord, usuarios y carpetas por usuario, con pruebas en local.
3. **Servidor:** crear usuario, servicio y bloque de Caddy; script `actualizar_cerebro_servidor.py` (copia, subida, reinicio, comprobación), con `--simular`.
4. **Prueba de seguridad:** entrar sin sesión (debe rechazar), con un ID no permitido (debe rechazar), intentar salir de la carpeta del usuario, comprobar que el servicio no puede leer `/opt/lobohook`.

## 6. Riesgos
- Una web que ejecuta acciones, abierta a internet: por eso entrada obligatoria, lista cerrada y usuario aislado.
- El servidor ya aloja el bot de Discord de LoboHook: el servicio nuevo lleva límites de memoria y CPU para no tumbarlo.
- Python 3.14 en el servidor: probar allí antes de dar nada por bueno.

## 7. Decisiones de Darwin (2026-11-28)
1. **Proyectos en el servidor, vía GitHub** (copias de trabajo que se sincronizan por Git; los originales siguen en su PC y en GitHub). Se empieza con un solo proyecto de prueba.
2. **Subdominio `cerebro.lobohook.eu`.** Darwin crea el registro DNS tipo A hacia `2.31.172.219` donde gestiona el DNS de lobohook.eu. Más adelante se cambia al dominio propio editando una línea del Caddyfile.
3. **Usuario nuevo:** ve solo su carpeta vacía y clona sus proyectos. Sin demostración por ahora.

## 7 bis. Fase 4: listar y clonar un repositorio pequeño en el servidor (2026-11-28, plan pendiente de aprobación de Darwin)
**Objetivo:** que Darwin, ya dentro de la web del servidor, vea sus repositorios de GitHub, clone **uno pequeño** (propuesta: `Duoplanning`, privado, clonado en 2,3 s en las pruebas de la spec 097) y lo vea en «Proyectos» en **solo lectura**. Sin subir nada a GitHub.

**Diseño (reutiliza lo ya hecho en local: `github_login.py`, `clonar_repos.py`, v1.71 a 1.73)**
1. **El mismo inicio de sesión sirve.** El token que GitHub entrega al entrar ya está limitado por la app a `Contents: read` y `Metadata: read`. Hoy se descarta; pasa a guardarse **solo en la memoria del servidor**, por usuario, nunca en disco, nunca en la cookie ni en la dirección. Caduca a las 8 h (igual que la sesión) y se pierde al reiniciar el servicio: se vuelve a entrar. Sin almacén seguro del sistema operativo en el servidor, es la opción más segura.
2. **Un token por usuario.** El módulo local asume una sola persona; en el servidor cada petición usa el token de **su** sesión (mismo mecanismo `contextvars` que ya aísla su carpeta). Nadie ve repositorios con el token de otro.
3. **Se abren las acciones de GitHub solo para rol `admin`** y solo las de lectura y clonado: listar, simular clonado, clonar, parar. **«Borrar» no se abre** en esta fase. Todo con la señal anti-falsificación y la lista cerrada de acciones de siempre.
4. **Destino:** `/var/lib/cerebro/usuarios/ID/proyectos/NOMBRE` (la carpeta del usuario; no puede salir de ella). El clonado mantiene las protecciones del §13 de la spec 097 (token solo por entorno de `git`, sin hooks ni submódulos, nada ejecutado del repositorio clonado).
5. **Requisito del servidor:** `git` instalado (se comprueba en `--simular` del despliegue; si falta, se dice y no se instala sin permiso).
6. **Versión 1.94.0**, textos es/en, pruebas con GitHub y `git` simulados (token de otro usuario, ruta fuera de la carpeta, simulación caducada, sesión caducada) y manifiesto.

**Prueba real con Darwin:** entrar, ver la lista, clonar `Duoplanning`, verlo en Proyectos; comprobar en el servidor que no hay token en `.git/config`, en procesos ni en archivos.

**Fuera de esta fase:** borrar repositorios, más de un usuario con GitHub propio (la estructura ya lo soporta, no se prueba), ver archivos de código (árbol), pruebas de seguridad de la fase 4 original (se hacen después).

## 8. Cierre
- [ ] Spec aprobada por Darwin
- [ ] Línea en `decisions.log`
