# Spec 106: Cerebro Vivo fijo en la web del servidor (visor tipo Obsidian)

- **Estado:** aprobada (Darwin, 2026-12-02: «Cerebro Vivo quede fijo en la web… como una especie de obsidian»; copia de GitHub, todo `.brain`, solo lectura)
- **Fecha:** 2026-12-02

## 1. Objetivo
En `app.cerebrovivo.eu` el botón **Cerebro** sale vacío porque el servidor solo tiene los archivos públicos del arnés, no la memoria `.brain/`. El servidor mantendrá siempre una copia de `cerebro-vivo` bajada de GitHub y el botón Cerebro la leerá: árbol (decisiones, lecciones, specs, biblioteca, respuestas), buscador, pendientes y última línea del registro. Solo lectura.

## 2. En alcance
- [x] Copia fija en `<datos>/cerebro-vivo` (`/var/lib/cerebro/cerebro-vivo`): `git clone --depth 1` la primera vez; después `fetch` + `reset --hard` de `origin/main`. Con tiempo máximo (regla 8).
- [x] Se refresca al arrancar el servicio y cada hora (hilo ya existente de las copias de paso). Plan B: si falla (sin red, GitHub caído) se queda la copia anterior y se anota el aviso en el registro del servicio; nunca tumba el servidor.
- [x] Solo el modo servidor: las rutas de memoria (`/api/estado`, `/api/lista`, `/api/doc`, `/api/buscar`) leen esa copia. En local nada cambia.
- [x] Los proyectos de cada usuario (pestaña Proyectos, Nube) siguen igual; este es el único proyecto fijo.

## 3. Fuera de alcance
- No editar nada desde la web (sigue «lee y simula»). No grafo de enlaces tipo Obsidian en esta fase: se usa el árbol y el buscador que ya existen (se puede pedir luego).
- No tocar Caddy, LoboHook ni los datos de los usuarios.
- Muestra solo lo que está subido a GitHub: lo no subido no aparece hasta que Darwin suba.

## 4. Riesgos
- El repositorio `forxa-ken/cerebro-vivo` es **público**: todo `.brain` ya es visible en GitHub; la web no añade exposición, solo se ve tras la clave.
- La copia es solo texto que se lee; no se ejecuta nada de ella.

## 5. Plan de verificación
- Pruebas nuevas: la actualización clona/actualiza con un comando simulado, aguanta el fallo y mantiene la copia; las rutas de memoria usan la copia solo en modo servidor.
- `python -m unittest discover tests` en verde; manifiesto y versión al día (1.103.0).
- Tras desplegar: en `app.cerebrovivo.eu`, Cerebro muestra el árbol, pendientes y registro.

## 6. Cierre
- [x] Aprobada por Darwin antes de programar
- [x] Línea en `decisions.log`
