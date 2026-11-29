# Traspaso completo del chat #69 al #70 (2026-11-29)

- **IA que lo escribe:** Claude
- **IA que sigue:** (no lo dijo)
- **Hora:** 2026-11-29 22:19

## 1. Lo último que pidió Darwin (palabras literales)
- «Commit y desplegar»
- «esto es nuestro ?» (captura del panel lateral «Charlar» en Chrome)
- `/traspaso-out salgo`

## 2. Decisiones
- Tomadas: commit local de la v1.100.0 (spec 103 fase 1) y despliegue en app.cerebrovivo.eu, con orden de Darwin. Primero `desplegar_servidor.py --simular` (bien) y luego el despliegue real.
- Abiertas: si se sube el commit 18a2eb1 a GitHub (no lo ha pedido).

## 3. Estado de cada punto en curso
- v1.100.0 Descubrimiento: desplegada. Servidor con VERSION 1.100.0, los cuatro `descubrir*.py` en /opt/cerebro, servicio activo, https://app.cerebrovivo.eu → 200, LoboHook → 200, /descubrir y /api/descubrir/* → 401 sin sesión (correcto). Copia de datos previa: /var/lib/cerebro-copias/antes-20261129-205154.tar.gz. Versión anterior en /opt/cerebro.anterior. Sin probar por Darwin.
- Pruebas: 1060 en verde (9 saltadas). En la primera pasada fallaron 3 de `test_arnes_instalador.TestEjecucion` (carpeta_ajena_no_se_toca, rechaza_ia_desconocida_y_raiz_de_disco, simular_no_instala_ni_escribe); solas y en la segunda pasada completa, en verde. Inestables; causa no investigada.
- Panel «Charlar»: es la extensión de Chrome AITOPIA, no nuestra (no aparece en el repo). Se le dijo cómo cerrarlo.
- Manual `CEREBRO_VIVO.md` (es/en) y página pública (gh-pages): aún sin Descubrimiento ni `descubrir_casa.py`.
- Claves de IA de pago (DEEPSEEK_API_KEY, MISTRAL_API_KEY…): solo en el entorno del servidor si Darwin las da; aún no.

## 4. Sin subir a GitHub
- Commit 18a2eb1 (v1.100.0).

## 5. Qué debe probar Darwin
- En el móvil: app.cerebrovivo.eu → iniciar sesión de administrador → botón Descubrimiento → crear proyecto, elegir IA, generar enlace del cliente, ver BPMN e informe.
- En el PC de casa: `descubrir_casa.py` (procesar entrevistas pendientes).

## 6. NO hacer (descartado)
- Subir a GitHub o desplegar sin orden de Darwin.
- Copiar de la carpeta «Automatizar empresa».
- Guardar datos de clientes en el repo.

## 7. Lecciones apuntadas en este chat
- Ninguna (la prueba inestable queda anotada en decisions.log).
