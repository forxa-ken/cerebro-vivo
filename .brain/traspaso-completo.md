# Traspaso completo del chat #76 al #77 (2026-12-02)

- **IA que lo escribe:** Claude
- **IA que sigue:** Claude
- **Hora:** 2026-12-02 22:15

## 1. Lo último que pidió Darwin (palabras literales)
- «Esos agentes en los que nos hemos apoyado, lo de ODD... Actualízalo. También lo de Hermes Agent».
- «acualiza la pagina», «sube a git», «sube todo», «si» (subir la v1.104.0), `/traspaso-out salgo`.

## 2. Decisiones
- Tomadas: pie de cerebrovivo.eu cita ODD (Gentle Shell) y Hermes Agent (es/en); página puesta al día a 1.103.0 (guardián sugeridor, skills archivadas fuera, web/servidor, /sincronizar up, cierre de chat, 11 reglas) y desplegada con `desplegar_servidor.py --pagina`.
- v1.103.1 (aviso de LoboHook): dos tests de la raíz del arnés ya no se reparten; un proyecto «es» retira las `.en` sobrantes; el kit-arranque conserva sus plantillas `.en`. Prueba `TestEdicionesEn`.
- v1.104.0 (aviso de ProMaps, sesión fusion-textos, spec 107): el actualizador fusiona `textos.py` modificado a mano (añade claves nuevas sin tocar las propias) o avisa. Suite 1111 OK.
- Abiertas: ninguna que espere a Darwin.

## 3. Estado de cada punto en curso
- Página, 1.103.1 y 1.104.0: hechas y subidas (main eb09c0e, gh-pages a3bbacb); la página ya está desplegada en el servidor.
- ProMaps (Mappro #200) avisada; LoboHook avisada de la 1.103.1. Falta que se actualicen con /actualizar (lo hacen sus chats).
- Spec 105 (prueba Modo taller en francés): espera el commit base de ForxakenCOA.
- Spec 104 por redactar; paso `--cerrar-chat` en skill `traspaso-in` pendiente; manual CEREBRO_VIVO.md y su parte de la página sin actualizar.

## 4. Sin subir a GitHub
- Nada.

## 5. Qué debe probar Darwin
- Que ProMaps, al volver a correr el actualizador con la 1.104.0, quede sin los fallos de textos.py (118 fallos y 44 errores antes).

## 6. NO hacer (descartado)
- No subir sin orden; no tocar la carpeta real de ForxakenCOA; no ZIP de Mac. Un malentendido: «Nueva sesión» era una respuesta a mi botón; Darwin quería una nueva versión, no otro chat; la sesión abierta resultó útil y se dejó terminar.

## 7. Lecciones apuntadas en este chat
- La sesión fusion-textos apuntó una en `arnes-pruebas-y-manifiesto.md`. Aviso: abrir un chat nuevo solo con orden clara.
- Avisos de arranque: decisions.log 88 KB (tope 60) y lecciones de 8 KB por trocear.
