# Pendientes

Lista viva de **lo que falta**. Una línea por punto. **Numeración fija** (los huecos son puntos ya terminados: están en `archive/hechos-indice.md`).

**Regla de cierre:** cuando Darwin prueba una tarea y confirma, en esa misma respuesta se pasa su detalle a `archive/hechos.md`, se añade su fila a `archive/hechos-indice.md` y se quita de aquí. Si la prueba falla, vuelve a «Falta programar» con una nota de qué falló.

## Falta programar (IA)



- **51:** (spec 046, fases 2 a 5; aparcado por Darwin, 2026-11-13: «un poco básicos pero sirven») más tipos de diagrama en `/diapositivas`: clases y estados, tarta/barras/líneas, ER, Gantt. Se aprueban de una en una cuando Darwin lo pida. Textos es/en.
- **54:** (**PRUEBAS REALES DE LA FÁBRICA**; absorbe 57 y 59) (spec 050 modo automático fases 1 a 6 hechas, v1.56.0; spec 088 camino corto; revisión de `empresa-virtual-sim`) Falta: **un encargo pequeño real** en `empresa-virtual-sim`, medido con `medir.py --fabrica`, que sirva a la vez para el modo automático, el camino corto y la revisión; con 3 encargos buenos se confirma. Además: Darwin prueba la fase 2 (revisor de spec); definir si el tope de tokens incluye la caché; comprobar la separación del chat nuevo en el próximo traspaso real. Depende de la decisión del 62. Texto original en `archive/notas-chats/2026-11-30-pendientes-fabrica-unificados.md`.
- **55:** (idea de Darwin, 2026-11-14) ¿el método dedica demasiado tiempo a cuidarse a sí mismo? **Medido el 2026-11-14 con `medir.py --ritual`:** en cerebro-vivo el mantenimiento es el 13,5 % del coste, pero aquí el método es el producto; en LoboHook es el 0,9 % (81 chats) y los rituales del arnés en total, 18,9 %. Sin problema real. Queda, si Darwin quiere: medir cuánto **ahorra** la memoria (16 a 20 % de coste), podar con `medir.py --skills` y, opcional, un `mantener.py` para lo mecánico.
- **56:** (idea; **cuelga del 62 y del 54**) Marco de piezas reutilizables para la fábrica: solo tras 2 o 3 usos reales. Texto original en `archive/notas-chats/2026-11-30-pendientes-fabrica-unificados.md`.
- **57:** (unificado en el 54) Revisión del modo automático de `empresa-virtual-sim`: ver 54. Texto original en `archive/notas-chats/2026-11-30-pendientes-fabrica-unificados.md`.
- **59:** (unificado en el 54) Estreno del camino corto (spec 088): ver 54. Texto original en `archive/notas-chats/2026-11-30-pendientes-fabrica-unificados.md`.
- **60:** (spec 089, borrador, sin aprobar; **en pausa hasta el resultado del 62**) Falta: que Darwin la apruebe (3 preguntas en su §11) y, si el 62 la deja viva, fases 1 y 2 y estreno en una fábrica de prueba. Texto original en `archive/notas-chats/2026-11-30-pendientes-fabrica-unificados.md`.
- **61:** (spec 090, v1.61.0) Fase 1 hecha (visor con buscador). **Spec aprobada por Darwin el 2026-11-20** (orden de fases, fábrica y chats solo ver estado, y ventana de informes de la fábrica en la fase 5). **Fase 2 construida (v1.63.0, 2026-11-20):** pestaña Proyectos y simulaciones de actualizar e instalar, con capa de reglas y roles (`web_proyectos.py`). Falta: revisión aparte y prueba de uso real por otra IA (con clics en el navegador), permisos por ruta (13.5), y luego fase 3. **Fase 3 cerrada por Darwin el 2026-11-25 (v1.65.3)**; historial y auditorías en `archive/notas-chats/2026-11-27-historial-punto-61-fase3.md`. Límites conocidos en la spec. Sigue la fase 4 (bandeja de propuestas).
- **62:** (spec 090, sección 15; orden de Darwin 2026-11-18) Revisión exhaustiva de la fábrica: «parece que en vez de agilizar lo hace más tedioso y caro». Medir con `medir.py --fabrica`, comparar con trabajar sin fábrica, informe en llano con decisión por pieza (quitar, simplificar o solo encargos grandes). Spec 089 en pausa hasta el resultado. **Es la cabeza de la fábrica:** decide también 54, 56, 60 y la revisión de `directora-de-fabrica`, `revisor-de-spec` y `fabrica` (parte del 67).
- **63:** (spec 092, v1.61.4, sin probar en Prominimap) El auditor de cierre ya solo avisa al marcar una spec o un encargo como terminado (`auditor.py terminada NNN` / `cerrar-encargo` en verde) y se apaga con `auditor.py auditada`. Falta: actualizar el arnés de Prominimap (`actualizar_arnes.py --simular` y luego sin él) y confirmar que ya no repite el aviso; commit local de la v1.61.4 si Darwin lo ordena.
- **64:** (orden de Darwin, 2026-11-25) Página pública: el capítulo «Lo que se ha medido, y lo que todavía no» (id `c12` en `index.html` de gh-pages) está **oculto** con `hidden` hasta tener las pruebas hechas al 100 %; entonces, actualizar sus datos (son de la medición del 1-11-2026) y quitar el `hidden`. La pestaña Instalar también está oculta (por orden de Darwin, sin fecha de vuelta).
- **65:** (spec 095 APROBADA 2026-11-27, v1.67.0, sin probar por Darwin) `sugeridor.py` ya avisa al cerrar de correcciones, decisiones y órdenes repetidas sin apuntar; solo en cerebro-vivo (`sugeridor_activo: auto`). Falta: usarlo 3 chats y contar útiles frente a ruido; luego fase 2 (skills propuestas, `propuestas.md` y su aviso de tamaño) y pasarlo a los proyectos. Fase 2 (idea): ver `specs/095-anexo-skills-que-nacen-del-trabajo.md`.
- **67:** (spec 096 APROBADA 2026-11-27; v1.68.0 a v1.70.0) Hecho: medidor `--skills --todos`, 4 skills archivadas, buscar y guardar-respuesta en el arranque. Informe en `archive/notas-chats/2026-11-27-informe-skills-clasificacion.md`. Falta: (las skills de la fábrica se revisan dentro del 62); Darwin prueba el arranque nuevo.
- **68:** (orden de Darwin 2026-11-27) Experimento en ProMaps: skill larga rehecha con espina y frenos de código; ver `specs/095-anexo-skills-que-nacen-del-trabajo.md`. Falta: resultado del chat Mappro #156 (enviado); si sirve, spec de plantilla de skills largas.
- **69:** (specs 097, 099-101) web en servidor; 100 pausada; 101 fases 1 y 4 hechas. Falta: 101 fases 2/3/5; 097 fase 5.
- **70:** (spec 102) fases 1 y 1b probadas (cerebrovivo.eu y app.). Falta: fases 2-4, preguntas 2-5 (§6).
- **71:** (spec 103 fase 1, v1.100.0) Falta: desplegar y tu prueba.
- **66:** (idea 2 de Hermes Agent, aparcada por Darwin 2026-11-27) `buscar.py` también sobre `archive/traspasos/` y notas. Hermes busca en sesiones pasadas; Cerebro solo en `.brain/` vivo. Sin spec; tras la 095.
- **72:** (orden de Darwin 2026-12-01; se hace mañana) `desplegar_servidor.py`: excluir de la copia de seguridad previa los proyectos clonados (`--exclude='./usuarios/*/proyectos'`), porque ya están en GitHub (la copia pasa de 3,3 GB a KB). Antes de hacerlo, confirmar que nada en el servidor se edita sin subir. La poda a 2 copias ya está hecha (v1.101.1), sin probar en un despliegue real.

## Esperando tu prueba (Darwin)


## Acciones tuyas
