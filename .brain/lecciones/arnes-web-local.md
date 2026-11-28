# Lecciones: arnes-web-local

Formato: problema → causa → regla. Las escribe `lecciones.py` en el momento del hito (spec 026).

- **La web se colgaba al abrir documentos (Lecciones)** → el dibujador de .md partía por \n y los archivos con CRLF dejaban el título sin reconocer: el bucle no consumía la línea y giraba para siempre; no lo vio ninguna prueba porque los datos de prueba eran LF → **todo bucle que lee línea a línea debe consumir siempre al menos una línea, partir por \r?\n, y probarse con los .md reales del repo (se puede con node, sin navegador); otra: una expresión regular de nombre de repo aceptaba «..», validar también que no sea solo puntos** (2026-11-28)
