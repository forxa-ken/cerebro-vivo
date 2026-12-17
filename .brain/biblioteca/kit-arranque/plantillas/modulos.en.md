# Modules of {{NOMBRE}}

> Map of the project's modules (spec 109 of the harness). One module per **feature**: something the program does for whoever uses it (charge payments, send notices, save backups). A **function** is a piece of code inside a module and is not listed here.
> Rules: each module does one thing only, is used only through its entry, has its own tests and does not touch the inside of another. There are no modules inside modules: if one grows too big, it is split into two at the same level.
> At the start, the AI proposes the split and {{DUENO}} approves it before coding. A new module is written down here before coding it, with the mark "(to be created)". The test `tests/test_cerebro_modulos.py` checks that the folders, files and tests listed exist.

## Map

| Module | What it does | Folder | Entry (how the others use it) | Uses | Tests |
| :--- | :--- | :--- | :--- | :--- | :--- |

## How to fill it in
- **Module:** short name of the feature. Example: `notices`.
- **What it does:** one sentence in plain language. Example: sends the notices by email and by Discord.
- **Folder:** where its code lives, from the project root. Example: `app/notices`. If it has no folder of its own, its files separated by commas (`notices.lua, notices_window.lua`); if it is still mixed with others, `-`.
- **Module not coded yet:** add "(to be created)" in the Folder column (`app/notices (to be created)`). Nothing is required to exist; remove the mark once you code it.
- **Entry:** the only thing the other modules may use. Example: `send_notice(text, target)`.
- **Uses:** the other modules it depends on, or "nothing".
- **Tests:** its test files, separated by commas. Example: `tests/test_notices.py`.
- **Zone (optional, seventh column, spec 111):** to group cards in the drawn map, a short title such as `Memory` or `Web`. If the column does not exist or is empty, the map comes out without boxes. Add it in the header and in the separator row: `| ... | Tests | Zone |`.
- If `modulos_raiz` is set in `guardianes.json` (for example `"app"`), every subfolder of that root must be in the map.

## In a project already under way
- **No code is moved or rewritten to fit the map.** The map draws what there is, even if mixed: `-` in Folder or Tests only raises a warning.
- A module is separated one at a time, when there is a bug or a change in that part and {{DUENO}} orders it. What is not touched can stay as it is forever.
- New things are born as modules.
