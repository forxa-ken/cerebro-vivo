---
name: prueba-de-uso-real
description: Use when something is built and must be tested in real use, with saved evidence, before it can be called delivered; or when you must test a product that another AI built.
---

# Real-use test

Programmed is not finished. This skill says **how to really test** what another AI built and what evidence to leave. **You** do it, and you did not build it (another model, or at least another chat or subagent with these instructions). If you built it, stop: tell Darwin so a different AI tests it.

## What you receive
- The **"expected" criterion**: what the spec or assignment says about how we know it went well and which bad cases exist. It is your yardstick: you test what was asked, not something easier.
- The product (the working branch). Not the conversation of whoever built it.

## How (steps)
First, by product:
- **Command-line tools and guardians:** really run them with **good** and **bad** cases; compare the output with the criterion and check that the bad is **rejected** (exit code and message).
- **Documents, skills and generated pages:** generate and open them (the page, in the built-in browser); check that they load, that there are no external requests or console errors, and that the requested path works.
- **Applications with a screen:** open the application and walk through a user's path with browser or computer control, if available.
- **What an AI cannot judge** ("looks good", "is understandable"): mark it **not tested**. It goes to "Waiting for your test (Darwin)". Never declare it done.

## Where the evidence goes
1. Save commands, outputs and screenshots in `.brain/evidencia/` (for example `REQ-1/output-good.txt`).
2. Write `.brain/evidencia/REQ-1.md` with this template:

```
# Real-use test of REQ-1
- Built by:
- Tested by:
- Criterion tested: «…» (quoted exactly as in the spec or assignment)
- Good cases run:
- Bad cases run:
- Saved evidence: (file paths)
- Result: green | red | not tested
- Not tested:
```

## Against the trick test
- A test **without saved evidence counts as not done.**
- If you cannot quote the criterion, you are testing something else: stop and ask.
- The "Not tested" list is never left empty without explaining why nothing is left.

## Error it prevents
- The AI approves itself, or accepts something because the code tests passed although nobody used it for real.

## Where it lives in the repo
- `.claude/skills/prueba-de-uso-real/`, `.brain/evidencia/`.

## Source
- Spec 050 (Darwin's request, 2026-11-14); standalone since spec 108.

## Used
- Real use: `python .brain/guardianes/medir.py --skills` (not noted here) (created 2026-11-14)
