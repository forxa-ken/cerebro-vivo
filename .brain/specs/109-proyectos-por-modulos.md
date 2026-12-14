# Spec 109: los proyectos se construyen por módulos (un solo nivel)

- **Estado:** **aprobada por Darwin el 2026-12-13**; implementada en v1.106.0 (2026-12-14), salvo la skill (R6); sin probar por Darwin.
- **Fecha:** 2026-12-13
- **Origen:** pregunta de Darwin: «quiero enfocar el método para que los proyectos que realice con él se hagan de forma modular». Motivo que dio: aislar los errores en un módulo para que sea más fácil corregirlos. Decidió el 2026-12-13: **módulos completos, sin módulos dentro de módulos**, y **sin subchats ni otra IA por módulo**, para no volver a la fábrica (D-001).

## 1. Objetivo
Que cada proyecto se divida en módulos, uno por cada **funcionalidad** (por ejemplo cobrar, avisar o guardar). Cada módulo hace una sola cosa, se usa solo por su entrada y tiene sus propias pruebas.

**Funcionalidad no es función** (aclaración de Darwin, 2026-12-13):
- **Funcionalidad:** algo que el programa hace para quien lo usa (cobrar, mandar avisos, guardar copias). **Cada módulo es una funcionalidad.**
- **Función:** un trozo de código con nombre que hace un paso concreto (calcular el IVA, leer un archivo). Un módulo tiene dentro las funciones que necesita; una función **no** es un módulo, ni se le hace mapa ni carpeta propia.

Así:
- un error queda dentro de su módulo, y la prueba que falla dice en qué módulo buscar;
- la IA abre solo el módulo que toca, así que gasta menos y rompe menos;
- Darwin ve cómo está hecho el proyecto sin leer código, en un mapa de módulos.

## 2. En alcance
- [x] **R1. Regla en la constitución de los proyectos nuevos** (plantilla `kit-arranque/plantillas/constitution.md` y `.en.md`). Texto:
  «**Por módulos:** el proyecto se divide en módulos, uno por cada funcionalidad (lo que el programa hace para quien lo usa), no por cada función del código. Cada módulo hace una sola cosa, se usa solo por su entrada, tiene sus propias pruebas y ningún módulo toca el interior de otro. No hay módulos dentro de módulos: si uno crece demasiado, se parte en dos del mismo nivel. El reparto vive en `.brain/architecture/modulos.md` y un módulo nuevo se apunta ahí antes de programarlo.»
- [x] **R2. Mapa de módulos.** Plantilla nueva `kit-arranque/plantillas/modulos.md` (y `.en.md`): una tabla con *Módulo · Qué hace · Carpeta · Entrada (cómo lo usan los demás) · Usa · Pruebas*. El instalador la crea en `.brain/architecture/modulos.md` en proyectos de nivel completo. Al empezar un proyecto, la IA propone el reparto y Darwin lo aprueba antes de programar.
- [x] **R3. Plantilla de spec** (`specs/_template.md` y `.en.md`): apartado nuevo «Módulos que toca»: cuáles, si crea uno (fila nueva en el mapa) y si cambia la entrada de alguno (eso se dice aparte, porque afecta a los que lo usan). De paso se quitan los restos de LoboHook de la plantilla (`venv\Scripts\python.exe`, `scratch\sync_internal.py`, «es/en/pt»).
- [x] **R4. Prueba que vigila el mapa**, que se reparte a los proyectos (`tests/test_cerebro_modulos.py`):
  - sin `modulos.md`, o con la tabla vacía, no comprueba nada (no molesta a quien no lo use);
  - cada carpeta y cada archivo de pruebas que cita el mapa existe;
  - si el proyecto pone en `guardianes.json` la clave `modulos_raiz` (por ejemplo `"src"`), cada subcarpeta de esa raíz tiene que estar en el mapa. Vacía, por defecto, no lo mira;
  - un módulo no puede tener otro módulo dentro: dos filas no pueden tener una carpeta contenida en la de la otra.
- [x] **R5. Proyectos ya instalados:** `actualizar_arnes.py --migrar-modulos` (con `--simular`), al estilo de `--migrar-objetivo` (spec 008). Añade la regla al final de la constitución del proyecto y crea el `modulos.md` vacío. Solo añade, guarda copia, se puede repetir sin efecto y **se lanza proyecto a proyecto, cuando Darwin lo pida**. No mueve código.
- [ ] **R6. Textos y documentación:** mensajes nuevos en `textos.py` (es/en); un párrafo en `CEREBRO_VIVO.md` (es/en) y, en la skill `spec-antes-de-programar` (es/en), el paso «di qué módulos toca».
- [x] **R7. Cierre del arnés:** `VERSION` 1.106.0, `CAMBIOS.md`, `python generar_manifiesto.py`, `python -m unittest discover tests` en verde, ficha `D-002` (módulos de un solo nivel, sin trabajo en paralelo, y por qué).

**Ajustes tras la revisión (P-001), ordenados por Darwin el 2026-12-14; mandan sobre R4:**
- La columna «Carpeta» admite una carpeta o varios archivos; dos módulos no pueden citar lo mismo ni uno dentro de lo del otro.
- Un módulo sin carpeta ni archivos (`-`) o sin pruebas es un aviso, no un fallo. Lo citado que no existe sigue fallando.
- Una fila marcada «(por crear)» no exige que exista nada todavía.
- El mapa de plantilla dice que en un proyecto ya empezado no se mueve código (§3).
- La regla de R1 (es/en) termina con: «En un proyecto ya empezado no se reorganiza código sin orden de {{DUENO}}: el mapa dibuja lo que hay.»

## 3. Fuera de alcance
- **Módulos dentro de módulos** (orden de Darwin).
- **Subchats u otra IA trabajando a la vez sobre un módulo:** se parece a la fábrica retirada (D-001). Si algún día se quiere, va en otra spec y se mide antes contra el modo normal.
- **Guardián que avise mientras se programa** (archivos que engordan o un módulo que se mete en otro). Se puede estudiar después sobre el mapa; no se toca `analisis.py`.
- **Reorganizar el código de los proyectos que ya existen.** En ellos solo se dibuja el mapa de lo que hay; un módulo se separa solo cuando haya un error o un cambio en esa parte, y con orden de Darwin.
- **Proyectos de nivel ligero o medio:** no reciben el mapa ni la prueba.
- No se actualiza ningún proyecto, no se sube a GitHub, no se toca la página pública ni el ZIP de Mac (la página, después y con orden de Darwin).

## 4. Riesgos
- **Trocear de más:** diez módulos mínimos cuestan más que tres bien hechos. La regla dice «uno por cada funcionalidad», no uno por función ni por archivo.
- **Mapa desfasado:** la prueba R4 lo detecta en lo que puede comprobar (carpetas y pruebas que existen). Que la descripción siga siendo cierta depende de la IA.
- **«Se usa solo por su entrada» no lo comprueba nada:** es disciplina de la IA y lo mira el revisor. Por eso la entrada va escrita en el mapa.
- **Lenguajes distintos** (Python, Lua de WoW, web): la prueba solo mira carpetas y archivos, no el código, así que vale para todos.

## 5. Verificación
- `python -m unittest discover tests` en verde, con pruebas nuevas para R4 (mapa vacío, carpeta que falta, subcarpeta fuera del mapa, módulo dentro de otro) y R5 (simular, aplicar y repetir sin efecto).
- Instalar un proyecto de prueba en una carpeta temporal y comprobar que tiene la regla y el `modulos.md`.
- `--migrar-modulos --simular` sobre una copia temporal de un proyecto real, sin escribir en el original.
- **Prueba de Darwin:** en un proyecto real que elija, pedir a la IA el mapa de módulos, aprobarlo y hacer un cambio en un módulo para ver si la IA lee solo ese.

## 6. Cierre
- [x] Spec aprobada por Darwin antes de programar
- [x] Línea en `decisions.log` y ficha `D-002`
- [x] Punto en `pendientes.md` («Esperando tu prueba») al quedar implementada
