---
name: descubrir-proceso
description: Use when Darwin says "procesa las entrevistas pendientes", asks to transcribe interview recordings or analyse them with "Claude en tu PC", or works on a business discovery project (spec 103).
---

# Descubrir un proceso: Claude en tu PC

La app (`/descubrir` en la web del cerebro) guarda la guía, las notas y las grabaciones de cada entrevista. En casa, esta skill hace el trabajo pesado con el programa `descubrir_casa.py`: transcribe con Whisper en el PC y, si el encargo es «Claude en tu PC», la IA del chat extrae los hallazgos y los sube. El audio no sale del PC; el texto sí llega a Anthropic (spec 103).

## Cómo (pasos)
1. Comprobar que existen `CEREBRO_CASA_URL` y `CEREBRO_CASA_TOKEN`. Si faltan, Darwin crea el token en la web (Descubrimiento → Ajustes); nunca se escribe en un archivo del repo.
2. `python .brain/guardianes/descubrir_casa.py pendientes`: ver cuántos audios y análisis hay.
3. Si hay audios: `python .brain/guardianes/descubrir_casa.py transcribir` (modelo `small`; `--modelo turbo` si hay tarjeta NVIDIA). Lanzarlo en segundo plano: una hora de audio tarda.
4. Por cada análisis con servicio `claude_pc`: `python .brain/guardianes/descubrir_casa.py bajar ENVIO CARPETA_TEMPORAL` (en el scratchpad, nunca en el repo).
5. Leer `instrucciones.md` y `texto.md`, y escribir `hallazgos.json` con el formato exacto que piden las instrucciones:
   - cada hallazgo lleva su `fuente` (el id de la cabecera `[fuente: ID]`) y una `cita` literal;
   - nada inventado: si algo no está claro, es una `duda`.
6. `python .brain/guardianes/descubrir_casa.py subir ENVIO CARPETA/hallazgos.json`. Si la web lo rechaza, el formato está mal: corregir y repetir. La web nunca guarda la mitad.
7. Borrar la carpeta temporal y decirle a Darwin cuántos hallazgos subió, para que los revise en el móvil.
8. Si Darwin lo pide: preparar las dudas y las preguntas para la siguiente visita (como notas, desde la web).

## Error que evita (caso real)
- Mandar el audio de un cliente a un servicio externo de transcripción, o guardar los datos de un cliente dentro del repositorio (spec 103, orden de Darwin del 2026-11-29).

## Dónde está en el repo
- `.brain/guardianes/descubrir.py`, `descubrir_ia.py`, `descubrir_casa.py`, `web_descubrir.py`; spec `.brain/specs/103-descubrir-procesos-de-negocio.md`

## Fuente
- spec 103

## Usada
- Uso real: `python .brain/guardianes/medir.py --skills` (no se anota aquí) (creada el 2026-11-29, spec 103)
