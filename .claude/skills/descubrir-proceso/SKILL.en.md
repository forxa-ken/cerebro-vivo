---
name: descubrir-proceso
description: Use when Darwin says "procesa las entrevistas pendientes", asks to transcribe interview recordings or analyse them with "Claude en tu PC", or works on a business discovery project (spec 103).
---

# Discover a process: Claude on your PC

The app (`/descubrir` on the brain's web) stores the guide, the notes and the recordings of each interview. At home, this skill does the heavy work with the `descubrir_casa.py` program: it transcribes with Whisper on the PC and, if the request is "Claude on your PC", the chat AI extracts the findings and uploads them. The audio never leaves the PC; the text does reach Anthropic (spec 103).

## How (steps)
1. Check that `CEREBRO_CASA_URL` and `CEREBRO_CASA_TOKEN` exist. If not, Darwin creates the token on the web (Discovery → Settings); it is never written into a repo file.
2. `python .brain/guardianes/descubrir_casa.py pendientes`: see how many audios and analyses there are.
3. If there are audios: `python .brain/guardianes/descubrir_casa.py transcribir` (model `small`; `--modelo turbo` with an NVIDIA card). Run it in the background: an hour of audio takes a while.
4. For each analysis with service `claude_pc`: `python .brain/guardianes/descubrir_casa.py bajar REQUEST TEMP_FOLDER` (in the scratchpad, never in the repo).
5. Read `instrucciones.md` and `texto.md`, and write `hallazgos.json` with the exact format the instructions ask for:
   - each finding carries its `fuente` (the id in the `[fuente: ID]` header) and a literal `cita`;
   - nothing invented: if something is unclear, it is a `duda`.
6. `python .brain/guardianes/descubrir_casa.py subir REQUEST FOLDER/hallazgos.json`. If the web rejects it, the format is wrong: fix it and repeat. The web never saves half.
7. Delete the temporary folder and tell Darwin how many findings were uploaded, so Darwin can review them on the phone.
8. If Darwin asks: prepare the open questions and the questions for the next visit (as notes, from the web).

## Mistake it avoids (real case)
- Sending a client's audio to an external transcription service, or storing a client's data inside the repository (spec 103, Darwin's order of 2026-11-29).

## Where it is in the repo
- `.brain/guardianes/descubrir.py`, `descubrir_ia.py`, `descubrir_casa.py`, `web_descubrir.py`; spec `.brain/specs/103-descubrir-procesos-de-negocio.md`

## Source
- spec 103

## Used
- Real use: `python .brain/guardianes/medir.py --skills` (not noted here) (created 2026-11-29, spec 103)
