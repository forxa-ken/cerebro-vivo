---
name: prueba-de-uso-real
description: Use when something is built and must be tested in real use, with saved evidence, before it can be called delivered; or when you must test a product that another AI built.
---

# Prueba de uso real

Programado no es terminado. Esta skill dice **cómo probar de verdad** lo que otra IA construyó y qué evidencia dejar. La haces **tú, que no lo construiste** (otro modelo, o al menos otro chat o subagente con estas instrucciones). Si lo construiste tú, para: díselo a Darwin para que lo pruebe otra IA.

## Qué recibes
- El **criterio de «esperado»**: lo que dice la spec o el encargo sobre cómo se sabe que salió bien y qué casos malos hay. Es tu vara de medir: pruebas lo pedido, no algo más fácil.
- El producto (la rama de trabajo). No la conversación de quien lo construyó.

## Cómo (pasos)
Primero, según el producto:
- **Herramientas de línea de comandos y guardianes:** ejecútalas de verdad con casos **buenos** y casos **malos**; compara la salida con el criterio y comprueba que lo malo se **rechaza** (código de salida y mensaje).
- **Documentos, skills y páginas generadas:** genéralos y ábrelos (la página, en el navegador integrado); comprueba que cargan, que no hay peticiones externas ni errores de consola y que el recorrido pedido funciona.
- **Aplicaciones con pantalla:** abre la aplicación y haz el recorrido de un usuario con el control del navegador o del ordenador, si existe.
- **Lo que una IA no puede juzgar** («se ve bien», «se entiende»): márcalo **no probado**. Pasa a «Esperando tu prueba (Darwin)». Nunca lo declares hecho.

## Dónde queda la evidencia
1. Guarda comandos, salidas y capturas en `.brain/evidencia/` (por ejemplo `REQ-1/salida-buenos.txt`).
2. Escribe `.brain/evidencia/REQ-1.md` con esta plantilla:

```
# Prueba de uso real de REQ-1
- Construyó:
- Probó:
- Criterio probado: «…» (citado tal como está en la spec o el encargo)
- Casos buenos ejecutados:
- Casos malos ejecutados:
- Evidencia guardada: (rutas de los archivos)
- Resultado: verde | rojo | no probado
- No probado:
```

## Contra la prueba trampa
- Una prueba **sin evidencia guardada cuenta como no hecha.**
- Si no puedes citar el criterio, estás probando otra cosa: para y pregunta.
- La lista «No probado» nunca se deja vacía sin explicar por qué no queda nada.

## Error que evita
- La IA se aprueba a sí misma, o da por bueno algo porque pasó las pruebas del código aunque nadie lo usó de verdad.

## Dónde está en el repo
- `.claude/skills/prueba-de-uso-real/`, `.brain/evidencia/`.

## Fuente
- Spec 050 (petición de Darwin, 2026-11-14); suelta desde la spec 108.

## Usada
- Uso real: `python .brain/guardianes/medir.py --skills` (no se anota aquí) (creada el 2026-11-14)
