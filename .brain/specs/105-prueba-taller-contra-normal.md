# Spec 105: Prueba comparativa Modo taller contra modo Normal (punto 62)

- **Estado:** descartada el 2026-12-12 (la fábrica se retira del arnés: spec 108, ficha D-001). Antes: aprobada (plan acordado con Darwin el 2026-12-02).
- **Fecha:** 2026-12-02

## 1. Objetivo
Saber si el aparato del Modo taller (especificación, ejecutora, revisiones independientes, pruebas) compensa frente a trabajar en modo Normal, o si lo estamos complicando de más. Se mide **solo efectividad y coste**, con una tarea real: traducir completo `ForxakenCOA`.

## 2. Diseño de la prueba
- **Tarea:** traducir los 1.168 textos de `locale/enUS.lua` (capa de idiomas, spec 027 de ForxakenCOA).
- **Brazo 1, Modo taller:** francés (`frFR`), con el flujo completo actual (1 ejecutora, todas las revisiones, pruebas).
- **Brazo 2, modo Normal:** portugués de Brasil (`ptBR`), una IA trabajando a ritmo normal, con las correcciones que Darwin vaya pidiendo.
- **Reparto de chats (Darwin, 2026-12-02):** este chat de cerebro-vivo lleva **solo el brazo Taller** (francés) y, al final, la comparación; el brazo Normal (portugués) lo lleva Darwin en el chat del proyecto ForxakenCOA, para no mezclar chats. El commit base lo fijará Darwin cuando termine lo que tiene en marcha allí y avisará; hasta entonces no se crea ninguna copia.
- **Por qué esa pareja:** son idiomas latinos de dificultad parecida (dos géneros, frases de longitud parecida, plurales simples). Alemán y ruso se descartaron: no son equivalentes (el ruso tiene plurales de tres formas y otro alfabeto; el alemán, palabras compuestas largas).
- **Sesgo conocido que no se puede quitar:** las IA suelen traducir algo mejor al francés que al portugués. Va en el informe; con diferencias pequeñas no se concluye.
- **Dato extra ya medido:** el caso difícil (ruso) ya está en Guild Control Forever: 12 h y 6 M de tokens, resultado perfecto (`archive/notas-chats/2026-12-02-datos-fabrica-guild-control.md`).

## 3. Fuera de alcance
- **Modo Fábrica rápida:** no se diseña ni se prueba aquí, y no se apunta en pendientes (orden de Darwin). Se mirará cómo probarla cuando exista.
- No renombrar skills a «Modo taller» hasta el resultado (decisión previa del punto 62).
- No tocar la carpeta real de ForxakenCOA (239 archivos sin commitear de Darwin).
- No subir nada a GitHub, no regenerar el ZIP de Mac.

## 4. Plan de implementación
1. **Base limpia:** fijar un commit de ForxakenCOA (`da8f6df1` o el que diga Darwin) y sacar **dos copias aparte** (`git worktree` o clon), una por brazo, fuera de su carpeta real y dentro de `F:\Proyectos Antigravity\` o la carpeta de pruebas que indique Darwin.
2. **Comprobar la capa de idiomas** antes de empezar: `ns.Idioma.registrar` admite cualquier código (`frFR`, `ptBR`) y fundir tablas; el `.toc` necesita una línea por idioma. Confirmar que los locales del cliente `frFR` y `ptBR` se enlazan con su código.
3. **Medidor único antes de traducir** (el mismo para los dos brazos): prueba mecánica (cada clave tiene traducción, las variables `%s`/`%d`/`{x}` y los códigos de color `|c...|r` se conservan igual, el archivo carga sin error de Lua, longitud no desborda más de un margen fijado) más una **revisión ciega** por muestreo, hecha con la misma consigna y el mismo revisor para los dos.
4. **Registro de coste** en cada brazo: horas de reloj, tokens (con `medir.py --fabrica` donde aplique, a mano en el modo Normal), número de rondas de corrección y **tiempo de Darwin**.
5. **Ejecutar los dos brazos** (pueden ir a la vez, en sesiones separadas y sin verse entre sí).
6. **Informe en llano** (`.brain/pruebas/P-NNN`): errores que llegan al resultado final por brazo, horas, tokens, tiempo de Darwin, coste por error evitado, y la decisión por pieza del Taller (quitar, simplificar o dejar para encargos grandes).

## 5. Cómo se lee el resultado
- El Taller no tiene claramente menos errores, o cuesta mucho más por cada error evitado: vamos por mal camino; se simplifica mucho.
- El Taller gana por amplio margen: vamos bien; se estudia qué pasos sobran para el futuro modo Fábrica rápida.
- Diferencias pequeñas: no se concluye por el sesgo del idioma.

## 6. Plan de verificación
- `python -m unittest discover tests` en cerebro-vivo si se toca algo del arnés (esta spec no cambia código).
- La prueba mecánica del paso 3 pasa en los dos brazos antes de medir.

## 7. Cierre
- [ ] Darwin aprueba los detalles de la sección 4 (commit base, carpeta de las copias, quién hace la revisión ciega)
- [ ] Línea en `decisions.log`
- [ ] Informe `P-NNN` y decisión por pieza en el punto 62 de `pendientes.md`
