# Traspaso del chat #62 al #63 (2026-11-28)

- **IA que lo escribe:** Claude
- **IA que sigue:** Claude (chat nuevo)

## Lo último que pidió Darwin
- «aquí solo debería verse el repositorio que escogí, no toda la lista» (pulsó Clonar en Duoplanning y salía todo). Hecho en v1.96.2, 1013 pruebas en verde, **sin desplegar**; le pregunté si despliego y no contestó (pidió traspaso).

## Espera su respuesta
- ¿Despliego la v1.96.2 en cerebro.lobohook.eu? (`python desplegar_servidor.py`; tras desplegar tiene que Salir y entrar otra vez con GitHub). Luego probar: Clonar en Duoplanning (solo debe salir ese, con «Mostrar todos») > simular > clonar.

## Siguiente paso
- El nombre por dispositivo ya va bien (v1.96.1 desplegada: cada navegador guarda el suyo en localStorage; vio «Estás en: Pc Darwin»).
- Con su visto bueno: fase 2 de la spec 100 (marca del dispositivo dentro de `.git` de cada clon y mostrarla), fases 3 a 5 después, cada una con su aprobación.
- Pendientes menores de la web del servidor: esconder botones de añadir carpeta/«Buscar carpeta», botón «Quitar de la lista», avisar «vuelve a entrar» si se pierde el permiso de GitHub, esconder «borrar».

## NO hacer
- No tocar LoboHook. No pedirle ni escribir sus claves. No subir a GitHub ni hacer commit sin su orden (salvo el commit de memoria de este traspaso). No desplegar sin su sí. Editar con Edit/Write, no heredocs. Tras tocar el JavaScript de `web.py`, `tests/test_web_js.py` y escapar `%` como `%%`. Hablarle en llano, español.

## Sin subir
- Todo sin commit: v1.93.0 a v1.96.2, `web_servidor.py`, `desplegar_servidor.py`, specs 099 y 100, pruebas nuevas.

Detalle completo: `/memoria-traspaso`
