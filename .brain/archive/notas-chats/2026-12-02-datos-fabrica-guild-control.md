# Datos de entrada para la revisión de la fábrica (punto 62), 2026-12-02

Fuente: proyecto Guild Control Forever (`F:\World of Warcraft\_forever_\Interface\AddOns\GuildControlForever`), misiones del 2026-12-01 y 02. Medido con `medir.py` y los registros de la directora; solo lectura.

## Misión del ruso (10:53 a 23:06, unas 12 h)
- 9 encargos, 37 ejecuciones, 6,0 M de tokens entre Codex y revisoras: 54 % traducir, 26 % revisar, 21 % arreglos tras revisar.
- Directora (chat de 277 mensajes, 11,7 h): coste ponderado 8,4 M frente a ~2,3 M de un chat normal; 38 vigilantes de espera de 10 min, cada uno relee ~100 k de contexto.
- De las 11,7 h del chat, 9,6 h fueron pausas: 160 min esperando permiso para ampliar el tope y 131 min esperando una decisión sobre las letras cirílicas.
- Codex cortado por el tope de 30 min en los encargos 5 y 7 (y el 3 de la misión de jefes); el 9 llegó a 6 rondas; 4 ampliaciones de tope de misión (3 a 4,7, 5,6 y 6,3 M).

## Misión de textos de jefes (23:49 a 02:14, unas 2,5 h)
- 6 ejecuciones, 1,64 M de tokens.

## Valoración de Darwin
- El producto final salió perfecto, sin errores detectados; las muchas pruebas lo hicieron efectivo. El problema es tiempo y coste, no calidad.
- En modo normal le toca corregir muchas cosas porque solo corren las pruebas automáticas: la comparación debe incluir sus rondas de corrección y su tiempo.

## Hipótesis (sin medir)
- La calidad viene de probar a fondo y revisar aparte, no de la cadena de encargos; vía intermedia: llevar eso al modo normal.
- La cadena es en fila (cada encargo espera al anterior): no puede ir más rápido que un solo chat. El paralelo es la spec 089 (borrador).
