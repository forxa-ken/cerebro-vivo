# Spec 107: el actualizador fusiona `textos.py` modificado a mano (y no deja el proyecto roto)

- **Estado:** aprobada (encargo de Darwin vía el chat «cerebro-vivo», 2026-12-02, a raíz del caso ProMaps)
- **Fecha:** 2026-12-02

## 1. Objetivo
`actualizar_arnes.py` no pisa un archivo modificado a mano (correcto), pero `textos.py` es el diccionario es/en que usan **todos** los guardianes: si queda viejo y el código nuevo pide claves que solo trae el `textos.py` nuevo, el proyecto se rompe sin aviso. Caso real (ProMaps, 1.66.0 → 1.103.1): `textos.py`, `cierre.py` y `tests/test_cerebro_indices.py` quedaron sin pisar; 118 fallos y 44 errores en las pruebas del método. ProMaps tiene claves propias (`arranque_constitucion`, `zona_pendiente`, `web_err_registro`…) que el arnés no trae, y no deben perderse.

## 2. En alcance
- [x] **Fusión por estructura:** si `.brain/guardianes/textos.py` está modificado a mano, el actualizador lee con `ast` el dict `TEXTOS` del proyecto y el del arnés, y **añade al final de `es` y de `en` del proyecto las claves que le faltan** (copiando del arnés la línea o líneas de cada una). No toca ninguna clave existente ni las propias del proyecto ni el resto del archivo. El resultado se comprueba antes de escribir: compila, no perdió ninguna clave que había, y las trae todas.
- [x] **Si no se puede fusionar con seguridad** (el archivo no compila, no tiene `TEXTOS` con `es` y `en`, o el cierre de un idioma no está en una línea propia) y faltan claves: la actualización **se detiene sin escribir nada** (el proyecto queda como estaba, en una versión coherente) y el informe dice «textos.py modificado a mano y no se pudo fusionar: el código nuevo fallaría; faltan N claves» con la lista y las salidas (`--forzar .brain/guardianes/textos.py` lo pisa con copia, perdiendo lo propio; o arreglarlo a mano). Código de salida 1.
- [x] **El registro conserva «modificado a mano»:** tras fusionar, la huella anotada de `textos.py` no cambia, así que la próxima actualización vuelve a fusionar (no pisa por error lo propio).
- [x] **Avisos extra, solo aviso:** (a) claves que existen en los dos lados pero con distinto número de marcadores `%` (el texto nuevo podría fallar al formatearse); (b) el resto de `textos.py` (las funciones `t`, `tp`…) difiere del arnés.
- [x] **Aviso de código a mano:** si otro guardián `.py` o una prueba repartida (`cierre.py`, `tests/test_cerebro_indices.py`…) queda sin pisar, el informe lo dice con un texto aparte («su código puede ser incompatible con el nuevo; copia tus líneas propias y usa `--forzar`»).
- [x] **Simulación = realidad:** `--simular` calcula la misma fusión y anuncia lo mismo (claves que añadiría, o el bloqueo); no escribe nada.
- [x] Textos nuevos en `textos.py` es/en. Pruebas nuevas en `tests/test_arnes_actualizar.py`.

## 3. Fuera de alcance
- No cambia el contenido de claves que ya existen (si el arnés mejora la redacción de una clave que el proyecto ya tiene, se queda la del proyecto).
- No fusiona `cierre.py` ni los tests (código libre, no un diccionario): solo se avisa.
- No separa lo propio en un archivo aparte (ver decisión).

## 4. Decisión: ¿fusionar o separar lo propio en `textos_proyecto.py`?
Se **fusiona**. Separar es más limpio a largo plazo, pero (1) los proyectos ya viajados (ProMaps) tienen lo propio *dentro* de `textos.py`: habría que extraerlo igualmente con la misma lectura por estructura; (2) exige que todos los guardianes, el kit y las pruebas lean de dos sitios, un cambio grande y arriesgado; (3) el síntoma real (claves que faltan) se arregla ya con la fusión, que es pequeña, probada y reversible (copia de seguridad). Queda como idea futura si los proyectos siguen añadiendo claves propias.

## 5. Riesgos
- Una clave del arnés con el mismo nombre que una propia del proyecto: gana la del proyecto (no se toca); el aviso de `%` cubre el caso peligroso.
- Cambios en las funciones de `textos.py` (no en el diccionario): solo se avisan.

## 6. Plan de verificación
- Pruebas: fusión añade claves en es y en; claves propias y modificadas intactas; archivo ya completo no se reescribe; no fusionable → bloqueo sin escribir nada y con la lista; simulación idéntica y sin escribir; la huella del registro no cambia; ejecutar dos veces es estable.
- Prueba con la copia real de ProMaps (a mano, fuera del repo, sin tocar su carpeta).
- Ninguna prueba repartida depende de archivos de la raíz del repo (comprobado instalando el manifiesto en una carpeta limpia y pasando las pruebas del método).
- `python -m unittest discover tests` en verde; versión 1.104.0, `CAMBIOS.md`, manifiesto.

## 7. Cierre
- [x] Aprobada antes de programar
- [x] Línea en `decisions.log`
- [x] Aviso a la sesión de ProMaps (Mappro #200)
