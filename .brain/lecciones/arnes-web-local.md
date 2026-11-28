# Lecciones: arnes-web-local

Formato: problema → causa → regla. Las escribe `lecciones.py` en el momento del hito (spec 026).

- **La web se colgaba al abrir documentos (Lecciones)** → el dibujador de .md partía por \n y los archivos con CRLF dejaban el título sin reconocer: el bucle no consumía la línea y giraba para siempre; no lo vio ninguna prueba porque los datos de prueba eran LF → **todo bucle que lee línea a línea debe consumir siempre al menos una línea, partir por \r?\n, y probarse con los .md reales del repo (se puede con node, sin navegador); otra: una expresión regular de nombre de repo aceptaba «..», validar también que no sea solo puntos** (2026-11-28)
- **Probar que la web no sigue enlaces que salen del proyecto: en Windows os.symlink falla sin privilegio (WinError 1314) y la prueba se saltaba en silencio** → Windows pide permiso de administrador o modo desarrollador para enlaces simbólicos → **En las pruebas, si os.symlink falla en Windows, crear una unión de carpeta con 'cmd /c mklink /J' (no pide permiso) y realpath la resuelve igual; solo el enlace a un archivo queda sin probar y se dice** (2026-11-28)
