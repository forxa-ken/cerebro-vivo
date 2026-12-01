# Ficha del servidor Hetzner de Darwin

Consúltala antes de decidir si una aplicación puede alojarse aquí. Versión legible por máquinas: [`ficha.json`](ficha.json).

- **Medida el:** 2026-12-01, en solo lectura (nada se cambió). Los datos que cambian (RAM, disco, servicios) hay que **volver a medirlos** antes de un despliegue real; los comandos están al final.
- **Sin secretos:** esta ficha no lleva contraseñas, tokens ni claves. Esos viven en `/etc/<app>/<app>.env` del servidor (fuera de Git) o en variables de entorno.

## 1. Resumen: ¿cabe mi aplicación?
**Cabe** si es una web o servicio en **Python 3** (o algo que se ejecute sin instalar nada grande), con un puerto propio detrás de Caddy, que use poca memoria (referencia: **hasta 500 MB de RAM**, media CPU) y poco disco. Hoy hay hueco para **una o dos aplicaciones pequeñas más**.

**No cabe sin hablar antes con Darwin** si necesita: Docker (no está instalado), Node.js (no está instalado), base de datos propia pesada, más de ~1 GB de RAM, abrir otros puertos al exterior, o ejecutar código de terceros sin aislar.

## 2. La máquina
| Dato | Valor |
|---|---|
| Proveedor / IP | Hetzner, VPS, `2.31.172.219` |
| Sistema | Ubuntu 26.04.1 LTS (kernel 7.0), 26 días encendido sin parar |
| CPU | 2 núcleos |
| RAM | 3,8 GB en total; en uso unos 0,7 GB; **~3,1 GB disponibles** (la carga era 0,00) |
| Swap | ninguno |
| Disco | 38 GB en `/`; usados 14 GB (38 %); **libres 23 GB** (tras podar copias el 2026-12-01) |
| Python / git | Python 3.14.4, git 2.53.0 |
| No instalado | Docker, Node.js |

## 3. Qué corre hoy
| Servicio | Qué es | Usuario | Puerto local | Memoria (2026-12-01) | Límites |
|---|---|---|---|---|---|
| `caddy` | Entrada web con HTTPS automático | `caddy` | 80 y 443 (público), 2019 (solo local) | ~30 MB | — |
| `lobohook` | LoboHook (gunicorn + bot de Discord), `/opt/lobohook` | `lobo` | 5000 | ~132 MB | sin límite |
| `cerebro` | Web del Cerebro, `/opt/cerebro`, datos en `/var/lib/cerebro` | `cerebro` | 5001 | ~27 MB | 512 MB RAM, 50 % de una CPU |
| `fail2ban` | Bloquea intentos repetidos de entrada | — | — | — | — |

- **Puertos ocupados:** 22, 80, 443, 2019, 5000, 5001. **El siguiente libre para una app nueva es el 5002.**
- **Dominios en Caddy:** `lobohook.eu` y `www.lobohook.eu`, `2-31-172-219.sslip.io` (apoyo), `app.cerebrovivo.eu` (web del Cerebro), `cerebro.lobohook.eu` (redirige a la anterior), `cerebrovivo.eu` (+ `www.` e `info.`, página pública estática en `/var/www/cerebrovivo`).

## 4. Seguridad ya puesta
- Cortafuegos `ufw` activo: solo entran **22 (SSH), 80 y 443**. Las apps escuchan en `127.0.0.1` y solo Caddy las expone.
- Cada app corre con **su propio usuario del sistema**, sin acceso a las carpetas de las demás.
- HTTPS con certificados automáticos de Caddy.
- La entrada por SSH es con **clave** (la clave privada está solo en el PC de Darwin, no en ningún repositorio).

## 5. Cómo se aloja una app nueva (patrón ya usado con `cerebro`)
Lo hace `desplegar_servidor.py` de este repo; una app nueva sigue el mismo patrón, **siempre con `--simular` primero**:
1. **DNS:** Darwin crea un registro tipo A del subdominio hacia `2.31.172.219`.
2. **Usuario del sistema** propio (sin shell de inicio de sesión) y carpeta `/opt/<app>`; datos en `/var/lib/<app>`.
3. **Servicio systemd** `<app>.service` con `MemoryMax` y `CPUQuota` (referencia: 512 MB y 50 %), escuchando en `127.0.0.1:<puerto libre>`.
4. **Bloque en el Caddyfile** (`dominio { reverse_proxy 127.0.0.1:PUERTO }`): **copia previa del Caddyfile, validar (`caddy validate`) y solo entonces recargar**. Solo se *añade*, no se tocan los bloques ajenos.
5. **Secretos** en `/etc/<app>/<app>.env` (permisos solo del usuario de la app), nunca en Git.
6. **Comprobar** que responde por HTTPS y que **LoboHook y el Cerebro siguen respondiendo**.
7. **Copia de seguridad** de los datos antes de cada actualización, con tope de 2 copias y sin los proyectos que ya están en GitHub.

## 6. Avisos que importan
- **Copias de seguridad (arreglado el 2026-12-01):** el servidor guarda solo las **2 últimas** copias de `/var/lib/cerebro-copias` y la copia **no incluye los proyectos clonados** (están en GitHub). Antes, 5 copias de 3,3 GB llenaron 16 GB. Quedan 2 copias antiguas de 3,3 GB que se irán solas en los próximos despliegues. Una app nueva con copias propias debe seguir la misma regla: tope de copias y sin lo que ya está en GitHub.
- **LoboHook comparte máquina:** una app nueva no debe poder tumbarlo; por eso los límites del punto 5 son obligatorios.
- **Sin swap y 3,8 GB de RAM:** si alguien se pasa de memoria, el sistema mata procesos. Los límites por servicio lo evitan.
- **Los datos de un usuario no se mezclan:** cada app, su usuario y su carpeta.

## 7. Qué NO se hace sin permiso de Darwin
Instalar paquetes del sistema (Docker, Node, bases de datos), abrir puertos en `ufw`, tocar `lobohook`, su base de datos o su Caddyfile más allá de añadir un bloque, borrar copias, reiniciar la máquina, subir secretos a Git.

## 8. Cómo volver a medir (solo lectura)
Con la clave SSH local de Darwin (`~/.ssh/lobohook_hetzner`, usuario `lobo`):
```
free -m ; df -h / ; systemctl list-units --type=service --state=running
ss -ltnH ; sudo ufw status ; sudo grep -E "^[^#[:space:]].*\{" /etc/caddy/Caddyfile
sudo du -sh /opt/* /var/lib/cerebro /var/lib/cerebro-copias
```
Fuentes de esta ficha: medición en vivo del 2026-12-01 y las specs 099 (web en servidor) y 102 (dominios), más `desplegar_servidor.py`.

## 9. Cuándo se actualiza
Tras cada despliegue que añada o quite una app, dominio o puerto. Cambiar a la vez `LEEME.md` y `ficha.json`.
