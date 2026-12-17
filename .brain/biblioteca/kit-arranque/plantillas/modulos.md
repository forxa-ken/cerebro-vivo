# Módulos de {{NOMBRE}}

> Mapa de los módulos del proyecto (spec 109 del arnés). Un módulo por cada **funcionalidad**: algo que el programa hace para quien lo usa (cobrar, mandar avisos, guardar copias). Una **función** es un trozo de código dentro de un módulo y no sale aquí.
> Reglas: cada módulo hace una sola cosa, se usa solo por su entrada, tiene sus propias pruebas y no toca el interior de otro. No hay módulos dentro de módulos: si uno crece demasiado, se parte en dos del mismo nivel.
> Al empezar, la IA propone el reparto y {{DUENO}} lo aprueba antes de programar. Un módulo nuevo se apunta aquí antes de programarlo, con la marca «(por crear)». La prueba `tests/test_cerebro_modulos.py` comprueba que las carpetas, archivos y pruebas citados existen.

## Mapa

| Módulo | Qué hace | Carpeta | Entrada (cómo lo usan los demás) | Usa | Pruebas |
| :--- | :--- | :--- | :--- | :--- | :--- |

## Cómo se rellena
- **Módulo:** nombre corto de la funcionalidad. Ejemplo: `avisos`.
- **Qué hace:** una frase en lenguaje llano. Ejemplo: manda los avisos por correo y por Discord.
- **Carpeta:** donde vive su código, desde la raíz del proyecto. Ejemplo: `app/avisos`. Si no tiene carpeta propia, sus archivos separados por comas (`avisos.lua, avisos_ventana.lua`); si aún está mezclado con otros, `-`.
- **Módulo aún sin programar:** añade «(por crear)» en la columna Carpeta (`app/avisos (por crear)`). No se le exige que exista nada; quita la marca cuando lo programes.
- **Entrada:** lo único que pueden usar los demás módulos. Ejemplo: `enviar_aviso(texto, destino)`.
- **Usa:** los otros módulos de los que depende, o «nada».
- **Pruebas:** sus archivos de pruebas, separados por comas. Ejemplo: `tests/test_avisos.py`.
- **Zona (opcional, séptima columna, spec 111):** para agrupar tarjetas en el mapa dibujado, un título corto como `Memoria` o `Web`. Si la columna no existe o está vacía, el mapa sale sin recuadros. Se añade en la cabecera y en el separador: `| ... | Pruebas | Zona |`.
- Si se activa `modulos_raiz` en `guardianes.json` (por ejemplo `"app"`), cada subcarpeta de esa raíz tiene que estar en el mapa.

## En un proyecto ya empezado
- **No se mueve ni se reescribe código para que encaje en el mapa.** El mapa dibuja lo que hay, aunque esté mezclado: `-` en Carpeta o en Pruebas solo genera un aviso.
- Un módulo se separa de uno en uno, cuando haya un error o un cambio en esa parte y {{DUENO}} lo ordene. Lo que no se toca puede quedarse como está para siempre.
- Lo nuevo sí nace como módulo.
