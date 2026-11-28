# Traspaso completo del chat #58 a la siguiente IA (2026-11-28)

- **IA que lo escribe:** Claude
- **IA que sigue:** (Darwin no lo dijo)
- **Hora:** 2026-11-28 15:30

## 1. Lo último que pidió Darwin (palabras literales)
- «/traspaso-out salgo». Antes, el #58 solo hizo `traspaso-in entro` (ya estaba separado del #57) y resumió el estado; no empezó ninguna tarea.

## 2. Decisiones
- Tomadas (en el #57, mientras el #58 estaba abierto): subir main hasta 2c7f48b (v1.90.0), crear la Release v1.90.0 con `cerebro-vivo-instalador.zip` y su `.sha256` (huella comprobada descargando) y subir la página gh-pages (90cc6ff) con el bloque «En un Windows sin nada». Registrado en d78a4ae.
- Abiertas: enseñar o no la pestaña Instalar (sigue oculta).

## 3. Estado de cada punto en curso
- Spec 097 fases 4a (borrar todo, v1.88.0), 4b (instalador, v1.89.0) y 4c (paquete y página, v1.90.0): hechas y subidas, sin probar por Darwin. Punto 69 de pendientes. Falta la fase 5.
- 955 pruebas OK (última pasada del #57; el #58 no tocó código).

## 4. Sin subir a GitHub
- Nada salvo la memoria de este traspaso y los traspasos archivados (2026-11-28-145828 y 151855), que sube `guardar_traspaso.py`.

## 5. Qué debe probar Darwin
- En el Windows 10: descargar el ZIP de la Release, `instalar_cerebro.bat -Simular`, luego sin `-Simular`; login en GitHub y clonar desde la web; `borrar_todo.bat` y comprobar que el equipo queda como estaba.

## 6. NO hacer (descartado)
- .exe o firma de pago (por ahora). Subir sin orden. `borrar_todo.py` real en este PC.

## 7. Lecciones apuntadas en este chat
- Ninguna (el #58 no hizo trabajo). Avisos pendientes del arranque: decisions.log pesa 72 KB (tope 60) y hay archivos gordos para `trocea`.
