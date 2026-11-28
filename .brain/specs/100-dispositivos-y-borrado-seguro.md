# Spec 100: dispositivos con nombre y borrado que no puede hacer daño

- **Estado:** **PAUSADA por Darwin el 2026-11-28**: sustituida por la spec 101 (GitHub guarda, el servidor solo trabaja de paso; sin dispositivos ni papelera). Fase 1 hecha y desplegada (v1.96.1); fases 2 a 5 no se hacen. Antes: APROBADA (2026-11-28), incluidos los 30 días de papelera.
- **Fecha:** 2026-11-28
- **Se apoya en:** spec 097 (clonar y borrar repositorios desde la web), spec 099 (web en el servidor), spec 090 (acciones de lista cerrada).
- **Origen:** Darwin (2026-11-28), probando la web del servidor: «hay que identificar los dispositivos donde está clonado cada repositorio, para evitar borrar por error uno que no se debe». Propuso el modelo de Netflix (poner nombre al dispositivo la primera vez). Se acordó, además, que borrar no pueda hacer daño aunque haya error.

## 1. Problema
GitHub no sabe en qué ordenadores está clonado cada repo. Cada web solo ve **su** disco. Hoy «borrar» de la spec 097 borra de verdad la carpeta y, desde la pantalla, no queda claro **de qué dispositivo** se borra. Riesgo: borrar la copia equivocada o una con trabajo sin subir.

## 2. En alcance
- [ ] **Nombre de dispositivo.** La primera vez que un dispositivo entra (web local o web del servidor) se pide un nombre, con el del equipo como propuesta. Sin nombre no se sigue. Se guarda en ese dispositivo (fuera del repositorio, en su carpeta de datos) y se puede cambiar.
- [ ] **Siempre visible.** La cabecera de la web muestra «Estás en: NOMBRE», junto al botón Salir en el servidor.
- [ ] **Marca en cada clon.** Al clonar, se escribe dentro de `.git` del clon un archivo pequeño con el nombre del dispositivo y la fecha. Lo que se muestra se **lee del disco**, no de una lista aparte que pueda quedar vieja.
- [ ] **Papelera.** «Borrar» mueve la carpeta a una papelera del propio dispositivo, no la elimina. Se elimina de verdad a los 30 días, o cuando Darwin la vacíe. Cada elemento se puede **restaurar** con un clic. La papelera nunca está dentro del repositorio ni dentro de otro clon.
- [ ] **Confirmación escribiendo.** Para borrar hay que teclear «NOMBRE-DEL-REPO de NOMBRE-DEL-DISPOSITIVO». La pantalla dice en grande de qué dispositivo se borra, y mantiene el aviso actual de lo que se perdería (cambios sin guardar, commits sin subir, stash).
- [ ] **Nunca a distancia.** Cada dispositivo solo borra carpetas de su propio disco. Ninguna web ordena borrar en otro dispositivo.
- [ ] Textos nuevos en español e inglés (`textos.py`), como todo lo que llega a los proyectos.

## 3. Fuera de alcance (idea para otra spec)
- **Lista compartida de dispositivos** («este repo está también en…»), con alta y baja de dispositivos como en Netflix. Exige decidir cómo se identifica y se autoriza cada dispositivo ante el servidor; es lo más grande y lo que menos protege. No se hace aquí.
- No toca LoboHook. No sube nada a GitHub.

## 4. Decisiones que se cierran
- El nombre es una **etiqueta para no confundirse**, no una prueba de identidad. La seguridad sigue siendo la entrada con GitHub y la lista cerrada de acciones.
- Dos dispositivos con el mismo nombre: se avisa al ponerlo, pero solo en el propio dispositivo (no hay lista común aún).
- En el servidor, «borrar» sigue **cerrado** para los usuarios corrientes y para el administrador hasta que esta spec esté probada (hoy solo se puede simular).

## 5. Plan por fases (cada una se aprueba aparte)
1. **Nombre de dispositivo y cabecera** (web local y servidor), con pruebas.
2. **Marca en cada clon** y su lectura en la ficha («clonado en: NOMBRE, fecha»).
3. **Papelera y restaurar**, con pruebas de que nada se elimina antes de tiempo ni sale de la carpeta del usuario.
4. **Confirmación escribiendo** y abrir «borrar» en el servidor solo para el administrador.
5. **Prueba de seguridad:** borrar sin escribir bien el nombre (debe rechazar), restaurar, intentar salir de la carpeta, comprobar que la papelera no se cuela dentro de un repo.

## 6. Riesgos
- Una papelera que crece: tope de espacio y aviso, además de los 30 días.
- Mover una carpeta enorme (por ejemplo 1,7 GB) cuesta poco en el mismo disco; si la papelera estuviera en otro disco habría que copiar. Por eso va **en el mismo disco**.
- Un clon antiguo sin marca: se muestra «sin dispositivo anotado» y se trata con el mismo cuidado.

## 7. Pendiente de Darwin
- Aprobada. Falta que diga cuándo empieza la fase 1.
