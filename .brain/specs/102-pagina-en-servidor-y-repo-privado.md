# Spec 102: página pública en el servidor, derechos reservados y repositorio privado

- **Estado:** BORRADOR (2026-11-29), sin aprobar. No hay código. Cada fase se aprueba aparte.
- **Fecha:** 2026-11-29
- **Se apoya en:** spec 099 (web del cerebro en el servidor, `desplegar_servidor.py`, Caddy), spec 024 (página es/en), spec 097 fase 4c (instalador en la Release de GitHub).
- **Origen:** Darwin (cerebro-vivo #66): «mi objetivo es usarlo como carta de presentación para trabajos, cambiar la licencia a derechos reservados» y «traer la página pública de git al servidor … y pasar el repositorio a privado».

## 1. Objetivo
Que Cerebro Vivo sirva de **carta de presentación**: una página pública con su dominio, que cualquiera (un reclutador) puede ver, y el código **cerrado**: repositorio privado y «todos los derechos reservados». Si alguien quiere ver el código, Darwin le da acceso de lectura en GitHub a esa persona.

## 2. Situación de partida (revisada el 2026-11-29)
- Repo `forxa-ken/cerebro-vivo` **público**, creado el 2026-10-31. **Sin archivo de licencia** (por ley ya son derechos reservados, pero no está escrito).
- GitHub: 0 forks, 0 estrellas, 0 seguidores, 0 visitas en 14 días. Release v1.90.0 (28-11): instalador descargado 2 veces (al menos 1 fue la comprobación del chat #57). 527 clones de 173 orígenes en 14 días: casi seguro robots y los propios equipos de Darwin (GitHub no dice quién). **Lo ya clonado por robots no se puede recuperar**; desde el cambio no habrá más.
- Página pública en GitHub Pages (rama `gh-pages`: `index.html`, `datos.js`, `idiomas.js`, `i18n_motor.js`, `.nojekyll`). **Con cuenta gratuita, GitHub Pages deja de funcionar si el repo pasa a privado.**
- Dependencias del repo público encontradas:
  - Página: «Cambios» lee `CAMBIOS.md` **en directo desde GitHub** (`index.html:561`, `idiomas.js` `cambios.h3`); capítulo 21 «Instalar»: `git clone https://github.com/...`, descarga del instalador de la Release y enlace «mira el código en GitHub» (`c21.h6`, `c21.h39`, `c21.h46`, `index.html:544-545`).
  - Arnés: `generar_instalador.py` (descarga pública `releases/latest/download/...`), `textos.py` `arranque_plugins` (es/en, «README de github.com/forxa-ken/cerebro-vivo»), skill `sincronizar` (es/en, `git clone` de la primera vez), `borrar_todo.py` (`REPO_ARNES`), `CLAUDE.md` (dirección de la página).
  - Lo que **no** se rompe: los PC de Darwin (git ya tiene su acceso), `actualizar_arnes.py` con ruta local, el despliegue al servidor (sube por SSH, no clona), la web del servidor (clona con la GitHub App, que ve repos privados; **no probado con un repo privado**).

## 3. En alcance (por fases)
1. **Página en el servidor.**
   - Servir los archivos de `gh-pages` como sitio estático desde Caddy, en un dominio propio (ver §6, pregunta 1), sin tocar el bloque de LoboHook ni el de `cerebro.lobohook.eu`; copia previa del Caddyfile, validación y vuelta atrás si no valida (como ya hace `desplegar_servidor.py`).
   - Subida con una opción nueva del despliegue (por ejemplo `desplegar_servidor.py --pagina [--simular]`), desde una copia de la rama `gh-pages`. Caddy sirve archivos; no hace falta ningún servicio nuevo.
   - «Cambios» deja de leer GitHub: se sirve `CAMBIOS.md` junto a la página (copiado en cada despliegue), con plan B si falta.
   - Comprobar en el navegador las dos lenguas y que no queda ningún enlace roto.
   - **Fase 1b, la app a `app.cerebrovivo.eu`** (Darwin, 2026-11-29: «tu propuesta»): la web del cerebro pasa de `cerebro.lobohook.eu` a `app.cerebrovivo.eu`; el dominio viejo redirige (301) al nuevo para no romper enlaces. La app solo acepta el nombre de `CEREBRO_URL_BASE` y GitHub vuelve a `URL_BASE/callback`, así que: (a) **antes**, Darwin añade `https://app.cerebrovivo.eu/callback` en su GitHub App (Callback URL; se deja también la vieja para poder volver atrás); (b) `desplegar_servidor.py --mover-app [--simular]`: copia del archivo de entorno y del Caddyfile, `CEREBRO_URL_BASE=https://app.cerebrovivo.eu`, el bloque de `cerebro.lobohook.eu` se cambia por el de `app.cerebrovivo.eu` más la redirección, validación de Caddy, reinicio del servicio; si algo falla, se devuelven las dos copias. Las sesiones abiertas se pierden (la cookie va con el nombre): hay que volver a entrar. No toca LoboHook ni los datos. Comprobar: `app.cerebrovivo.eu` en 200, el dominio viejo en 301, entrar con GitHub funciona (lo prueba Darwin).
2. **Derechos reservados y página de presentación.**
   - Archivo `LICENSE` en la raíz: «© 2026 [nombre], todos los derechos reservados» en español e inglés; sin permiso de uso, copia ni modificación salvo acuerdo escrito.
   - Pie de la página con el mismo aviso (es/en) y una forma de contacto (ver §6, pregunta 3).
   - Capítulo «Instalar»: quitar `git clone`, la descarga del instalador y «mira el código en GitHub»; en su lugar, «el código está disponible bajo petición» con el contacto.
   - README del repo: mismo aviso de derechos.
3. **Enlaces del arnés.**
   - `textos.py` `arranque_plugins` (es/en): apuntar a la página nueva en vez del README de GitHub.
   - Skill `sincronizar` (es/en): la primera vez, `git clone` sigue valiendo para Darwin (tiene acceso); añadir que el repo es privado.
   - `generar_instalador.py` y la Release: retirar la descarga pública (borrar la Release v1.90.0 solo con su sí) o dejar el instalador sin publicar; las pruebas `test_arnes_instalador.py` se ajustan a lo que se decida.
   - `CLAUDE.md` y la memoria «página pública en gh-pages»: dirección nueva.
   - Subir `VERSION`, `CAMBIOS.md`, `generar_manifiesto.py`; pruebas en verde.
4. **Pasar el repo a privado** (lo hace Darwin en GitHub → Settings → Danger Zone → Change visibility), **solo cuando** las fases 1-3 estén desplegadas y probadas. Después: comprobar que la página del servidor sigue entera, que los PC hacen `pull`/`push` y que la web del servidor sigue clonando sus repos. Retirar GitHub Pages (Settings → Pages) y, si Darwin quiere, borrar la rama `gh-pages` (irreversible: se pregunta).

## 4. Fuera de alcance
- No cambiar el contenido del método ni reescribir la página más allá de lo dicho en la fase 2.
- No tocar LoboHook ni su bloque de Caddy.
- No borrar nada en GitHub (Release, rama `gh-pages`) sin el sí expreso de Darwin.
- No hay forma de retirar copias que ya hicieron otros; no se intenta.

## 5. Plan de verificación
- Pruebas: `python -m unittest discover tests` en verde tras cada fase; prueba nueva de que la página no enlaza a `github.com/forxa-ken` salvo donde se decida.
- Fase 1: `--simular` primero; luego la página en el dominio nuevo responde 200, `cerebro.lobohook.eu` y LoboHook siguen en 200, y Darwin la revisa en el navegador (es/en, «Cambios»).
- Fase 4: con el repo privado, Darwin abre la página nueva en una ventana de incógnito y hace `git pull` en un PC.

## 6. Preguntas abiertas (para Darwin)
1. **Dominio de la página:** RESPONDIDA (2026-11-29): **`cerebrovivo.eu`**, que Darwin ya tiene. DNS en Porkbun hecho por Darwin el mismo día (quitados los de aparcamiento): `cerebrovivo.eu`, `www.cerebrovivo.eu` e `info.cerebrovivo.eu` → `2.31.172.219`, comprobados con 1.1.1.1. Propuesta: la página en `cerebrovivo.eu`; `www` e `info` redirigen a ella.
2. **Nombre en el aviso de derechos:** ¿«Darwin» o tu nombre completo?
3. **Contacto en la página:** ¿correo, LinkedIn, ninguno?
4. **Instalador y Release v1.90.0:** ¿se borran o se dejan sin enlazar?
5. **Rama `gh-pages`:** tras pasar a privado, ¿se borra o se guarda como copia?

## 7. Cierre
- [ ] Spec aprobada por Darwin antes de programar (cada fase aparte)
- [ ] Línea en `.brain/decisions.log` al cerrar cada fase
