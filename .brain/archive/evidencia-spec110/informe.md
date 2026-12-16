# Prueba de uso real de la spec 110 (2026-12-15)

Copia temporal con 10 módulos de prueba (completo, sin pruebas, sin carpeta, «por crear», carpeta inexistente, ciclo a↔b, un nombre fuera del mapa «correo» y una celda con `</script><script>alert(1)</script>` y `<b>`). Página servida por un servidor local temporal y abierta en el navegador de la app (modo oscuro).

Comprobado:
- Se dibujan las 11 tarjetas por columnas (lo usado a la izquierda), con colores por estado y la tarjeta punteada «correo» (1-mapa-completo).
- Pasar el ratón por «cobros» resalta sus líneas y atenúa el resto; pulsarla abre la ficha con qué hace, carpeta, entrada, a quién usa y quién la usa, y los nombres de la ficha saltan al módulo (2).
- Rueda del ratón, botones `+` y «Ver todo» cambian la ampliación (0,41 → 0,46 → 0,57); arrastrar desplaza el mapa.
- Buscador: «pdf» resalta solo «informes» y atenúa el resto (3).
- Ficha de un nombre fuera del mapa (4). Leyenda y lista de 13 avisos (ciclo, nombre desconocido, fallos del guardián).
- La celda con `<script>` se ve como texto en la tarjeta «xss»; solo hay 2 etiquetas script en la página y `alert` no se ejecuta.

No comprobado: tecla Enter del buscador y Esc; tamaño de pantalla grande (el panel de la app es estrecho, y con tantas tarjetas el texto sale pequeño hasta ampliar); proyectos con más de 40 módulos en pantalla; Safari/Firefox (solo el navegador de la app).
