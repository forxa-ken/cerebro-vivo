# Traspaso completo del chat #83 al #84 (2026-12-17)

- **IA que lo escribe:** Claude
- **IA que sigue:** (sin decir)
- **Hora:** 2026-12-17 21:24

## 1. Lo último que pidió Darwin (palabras literales)
- «Haz commit de los cambios del árbol de trabajo con un mensaje adecuado.» y después `/traspaso-out salgo`.

## 2. Decisiones
- Tomadas: reparto de cerebro-vivo en 11 módulos (se separó «Descubrimiento», como se recomendó), escrito en `.brain/architecture/modulos.md`; orden `/mapa` instalada (es/en); commit 9b22219 de la v1.107.0.
- Abiertas (esperan respuesta de Darwin): subir a GitHub la 1.107.0; análisis del chat controlador (chat «Chat controlador y tareas en otros chats»: recomienda probarlo sin código en un proyecto y medirlo antes de escribir spec).

## 3. Estado de cada punto en curso
- Punto 76 (spec 109, módulos): programado y revisado, falta su prueba en un proyecto real. El hallazgo 4 de P-001 se cerró (guía `spec-antes-de-programar` es/en).
- Punto 77 (spec 110, mapa): lo probó Darwin; el chat #85 lo pasó a hechos.
- Punto 78 (spec 111, mapa v2): aprobada el 2026-12-17; sin programar.
- Página pública: puesta al día con la 1.106.0 y subida (gh-pages 724699f); no tiene la 1.107.0.
- Video de artefactos: analizado en otro chat; de ahí salió el mapa de la spec 110.

## 4. Sin subir a GitHub
- Commits: 9b22219 (v1.107.0) y 721106f (registro).
- Sin commitear (del chat #85): `.brain/archive/hechos*.md`, `decisions.log`, lecciones (índice y `metodo-herramientas-de-claude`), `pendientes.md`, spec 110 y spec 111 nueva.

## 5. Qué debe probar Darwin
- Punto 76: en un proyecto real, pedir el mapa de lo que hay, aprobarlo y cambiar un módulo.
- Punto 75: la fábrica retirada.

## 6. NO hacer (descartado)
- Mover código para que encaje en el mapa; subir a GitHub sin orden; actualizar otros proyectos sin que lo pida; construir subchats por módulo (spec 109, D-001).

## 7. Lecciones apuntadas en este chat
- arnes-pagina-publica: contar antes las apariciones de la versión (cabecera, VER, pie y su reserva en `index.html`) y cuadrar la cifra de guardianes en es y en al tocar la lista.
- Aviso: una primera pasada de 1009 pruebas dio 1 error que no se repitió; posible prueba inestable, sin identificar.
