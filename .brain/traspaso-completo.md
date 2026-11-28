# Traspaso completo del chat #54 al #55 (2026-11-28)

- **IA que lo escribe:** Claude
- **IA que sigue:** Claude
- **Hora:** 2026-11-28 (tarde)

## 1. Lo último que pidió Darwin (palabras literales)
- «Está bien» (la web nueva). Antes: dos pares de bocetos de la web; «si» a escribir la spec; «si» a aprobarla con las propuestas por defecto; luego `/traspaso-out salgo`.

## 2. Decisiones
- Tomadas por Darwin: web en tres columnas (índice, subíndice, contenido). Índice en árbol estilo Obsidian que se despliega dentro de la misma columna (ahorra el subíndice en Cerebro). Nube = repos de GitHub sin clonar en el dispositivo. Búsqueda encima del índice (Cerebro) y encima del subíndice (Proyectos). En Proyectos, el índice es solo la lista de proyectos y el subíndice es el contenido del proyecto elegido, en árbol.
- Por defecto, aceptadas: columnas apiladas en ventana estrecha; en Nube, ficha del repo + «ver» + «Clonar».
- Abiertas: ninguna.

## 3. Estado de cada punto
- Spec 098 y v1.82.0: hecha y PROBADA por Darwin («Está bien»). Pasó a `archive/hechos.md` junto con v1.74.0 a v1.81.1 (entrada «69 (interfaz web)»).
- Pendiente 69 (spec 097): sigue abierto; falta fase 4 (instalador), fase 5 (auditoría) y mejora B de la interfaz (árbol de archivos de proyectos locales).
- Página pública `gh-pages`: sin actualizar con la web nueva (solo con orden de Darwin).

## 4. Sin subir a GitHub
- 4 commits locales (hasta `5e9c16b`, v1.73.0) y sin commitear: `web.py`, `textos.py`, `web_proyectos.py`, `github_login.py`, `clonar_repos.py`, `tests/test_web.py`, `tests/test_github_login.py`, `tests/test_estado_local.py`, `abrir_web.bat`, `CAMBIOS.md`, `VERSION` (1.82.0), `manifiesto.json`, manual es/en, specs 097 y 098, lecciones, `hechos`, `pendientes`, `decisions.log`, `.gitignore`.
- 914 pruebas OK (8 saltadas).

## 5. Qué debe probar Darwin
- La web en una ventana estrecha (columnas una debajo de otra), que no se probó. Clonar un repo desde Nube con «Clonar o borrar repositorios…».

## 6. NO hacer (descartado)
- No subir a GitHub sin su orden. No tocar la legibilidad por cuenta propia: ya la resolvió el diseño de Darwin. No usar `web.py --help`. No borrar apps ni repos.

## 7. Lecciones apuntadas en este chat
- Ninguna nueva: los 30 fallos tras tocar archivos del arnés eran el manifiesto desactualizado (ya en `lecciones/arnes-pruebas-y-manifiesto.md`).
- Aviso propio: un script corto en heredoc para renombrar textos fue contra la regla 10; se comprobó la sintaxis y salió bien.

## 8. Detalles técnicos útiles
- La interfaz está en `web.py` (cadena `PAGINA`, con `%%` para literales y `\\` para barras). Funciones nuevas: `carp`, `hijosDe`, `arbol`, `buscador`, `nodo`, `marcaProy`, `nube`, `fichaNube`; `proyectos()` pinta la columna 1.
- Textos nuevos es/en: `web_disco`, `web_nube`, `web_nube_sin_clon`, `web_nube_vacia`, `web_nube_ayuda`, `web_anadir_dir`, `web_cargar`, `web_anadir_suelto`.
- Cualquier cambio en un archivo del arnés (incluidos los tests) exige `python generar_manifiesto.py`, o fallan ~30 pruebas.
- Para ver la web sin `abrir_web.bat`: crear el servidor con `web.crear(RAIZ, puerto)` y abrir la dirección con `?k=CLAVE`.
