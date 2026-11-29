#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Modo servidor de la web del cerebro (spec 099): entrada con GitHub, usuarios, carpeta por usuario y permisos.

No sabe nada de HTTP más allá de lo mínimo: `web.py --servidor` es su cliente. Aquí viven las piezas de seguridad, para poder
probarlas sin red: sesiones firmadas (cookie sin estado), protección contra peticiones de otras webs (CSRF), lista de usuarios
con rol (la identidad es el ID numérico de GitHub, que no cambia aunque cambie el nombre de usuario), límite de intentos,
enlace de entrada de un solo uso (plan B si GitHub no responde) y la lista cerrada de acciones
que puede hacer cada rol. Los secretos vienen de variables de entorno; nunca se guardan en el repositorio.

Uso (administración, por SSH en el servidor):
  python web_servidor.py lista | alta ID [admin|usuario] [NOMBRE] | baja ID | enlace ID
Solo librería estándar."""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
from textos import tp  # noqa: E402

COOKIE = "cerebro_sesion"
COOKIE_ESTADO = "cerebro_estado"
VIDA_SESION = 8 * 3600       # segundos que dura una sesión; pasado ese tiempo hay que entrar otra vez
VIDA_ESTADO = 600            # tiempo para completar el paso por GitHub
VIDA_ENLACE = 300            # el enlace de entrada de emergencia caduca a los 5 minutos y vale una sola vez
TIMEOUT = 10                 # regla 8: toda llamada externa lleva tiempo máximo
ROLES = ("usuario", "admin")
RE_ID = re.compile(r"^\d{1,20}$")   # un ID de GitHub: solo cifras (así nunca puede ser una ruta)
URL_GITHUB = "https://github.com"
URL_API_GITHUB = "https://api.github.com"

# Lista cerrada de acciones por rol (se suma a la de web_proyectos.ACCIONES). Lo que no está aquí, denegado.
# GitHub en el servidor (fase 4): solo el administrador, y solo leer y clonar. «Borrar», iniciar sesión por código de dispositivo y la
# vista previa de carpetas NO se abren: el token sale del paso de entrada, y los clones solo caen en la carpeta del propio usuario.
# Spec 101, fase 1: sin lista que registrar ni carpetas que elegir (los proyectos son las copias de GitHub de su carpeta) ni nombre de
# dispositivo (decisión 4).
_BASE = {"ver_proyectos"}
_GITHUB = {"github_estado", "github_repos", "github_simular_clonado", "github_clonar", "github_parar_clonado"}
ACCIONES_POR_ROL = {
    "usuario": frozenset(_BASE),
    "admin": frozenset(_BASE | _GITHUB | {"simular_actualizar", "simular_instalar", "actualizar_real", "instalar_real",
                                          "tarea_pruebas", "tarea_auditor", "tarea_cerrar", "parar_tarea",
                                          "copia_subir"}),  # spec 101, fase 4: carpeta del PC ⇄ copia de paso
}


def accion_permitida(rol, accion):
    return accion in ACCIONES_POR_ROL.get(rol, ())


def id_valido(ident):
    return isinstance(ident, str) and bool(RE_ID.match(ident))


# ---------- configuración ----------

class Config:
    def __init__(self, datos, url_base, github_id, github_secreto, secreto, admins=()):
        self.datos = os.path.abspath(datos)
        self.url_base = url_base.rstrip("/")
        self.github_id = github_id
        self.github_secreto = github_secreto
        self.secreto = secreto if isinstance(secreto, bytes) else secreto.encode("utf-8")
        self.admins = frozenset(a for a in admins if id_valido(a))

    @property
    def host(self):
        return urllib.parse.urlsplit(self.url_base).netloc.lower()

    @property
    def seguro(self):
        return self.url_base.lower().startswith("https://")


def desde_entorno(env=None):
    """Config a partir de variables de entorno. Falta algo → ValueError con la clave de texto del motivo (nunca el valor)."""
    env = os.environ if env is None else env
    datos = env.get("CEREBRO_DATOS", "").strip()
    url = env.get("CEREBRO_URL_BASE", "").strip()
    if not datos or not url.lower().startswith(("https://", "http://localhost", "http://127.0.0.1")):
        raise ValueError("serv_err_config")
    cid, csec = env.get("CEREBRO_GITHUB_ID", "").strip(), env.get("CEREBRO_GITHUB_SECRETO", "").strip()
    if not cid or not csec:
        raise ValueError("serv_err_config")
    os.makedirs(datos, exist_ok=True)
    secreto = env.get("CEREBRO_SECRETO", "").strip() or _secreto_en_disco(datos)
    admins = [a.strip() for a in env.get("CEREBRO_ADMIN_IDS", "").split(",") if a.strip()]
    return Config(datos, url, cid, csec, secreto, admins)


def _secreto_en_disco(datos):
    """Clave para firmar sesiones: si no viene por entorno, se crea una vez y queda en la carpeta de datos (permisos solo del dueño)."""
    ruta = os.path.join(datos, ".secreto")
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            valor = f.read().strip()
        if len(valor) >= 32:
            return valor
    except OSError:
        pass
    valor = secrets.token_urlsafe(48)
    fd = os.open(ruta, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(valor)
    return valor


# ---------- usuarios ----------

_CERROJO = threading.Lock()


def _archivo_usuarios(datos):
    return os.path.join(datos, "usuarios.json")


def cargar_usuarios(datos):
    """{id: {"rol", "nombre"}}; vacío si no hay archivo o está roto."""
    try:
        with open(_archivo_usuarios(datos), encoding="utf-8") as f:
            crudo = json.load(f).get("usuarios", {})
        return {k: {"rol": v.get("rol"), "nombre": str(v.get("nombre", ""))[:60]} for k, v in crudo.items()
                if id_valido(k) and isinstance(v, dict) and v.get("rol") in ROLES}
    except (OSError, ValueError, AttributeError, TypeError):
        return {}


def _guardar_usuarios(datos, usuarios):
    os.makedirs(datos, exist_ok=True)
    ruta = _archivo_usuarios(datos)
    tmp = "%s.%d.tmp" % (ruta, os.getpid())
    with open(tmp, "w", encoding="utf-8", newline="\n") as f:
        json.dump({"usuarios": usuarios}, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, ruta)


def alta(datos, ident, rol="usuario", nombre=""):
    if not id_valido(ident):
        raise ValueError("serv_err_id")
    if rol not in ROLES:
        raise ValueError("serv_err_rol")
    with _CERROJO:
        usuarios = cargar_usuarios(datos)
        usuarios[ident] = {"rol": rol, "nombre": (nombre or "")[:60]}
        _guardar_usuarios(datos, usuarios)


def baja(datos, ident):
    """Quita al usuario (su carpeta no se borra: mover, no borrar). Sus sesiones dejan de valer al instante."""
    with _CERROJO:
        usuarios = cargar_usuarios(datos)
        existia = usuarios.pop(ident, None) is not None
        _guardar_usuarios(datos, usuarios)
    return existia


def rol_de(config, ident):
    """Rol de un ID de GitHub, o None si no tiene acceso. Los administradores del entorno siempre entran."""
    if not id_valido(ident):
        return None
    if ident in config.admins:
        return "admin"
    u = cargar_usuarios(config.datos).get(ident)
    return u["rol"] if u else None


def espacio_de(config, ident):
    """(carpeta de datos, carpeta de proyectos) de ese usuario; se crean si faltan. El ID ya está validado: solo cifras."""
    if not id_valido(ident):
        raise ValueError("serv_err_id")
    base = os.path.join(config.datos, "usuarios", ident)
    datos, proyectos = os.path.join(base, "datos"), os.path.join(base, "proyectos")
    os.makedirs(datos, exist_ok=True)
    os.makedirs(proyectos, exist_ok=True)
    return datos, proyectos


# ---------- sesiones firmadas ----------

def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _unb64(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def firmar(secreto, carga):
    cuerpo = _b64(json.dumps(carga, separators=(",", ":")).encode("utf-8"))
    return cuerpo + "." + _b64(hmac.new(secreto, cuerpo.encode("ascii"), hashlib.sha256).digest())


def verificar(secreto, token, ahora=None):
    """La carga de un token firmado y no caducado, o None. Cualquier cosa rara (formato, firma, fecha) → None."""
    try:
        cuerpo, firma = token.split(".", 1)
        esperada = hmac.new(secreto, cuerpo.encode("ascii"), hashlib.sha256).digest()
        if not hmac.compare_digest(esperada, _unb64(firma)):
            return None
        carga = json.loads(_unb64(cuerpo).decode("utf-8"))
        if not isinstance(carga, dict) or carga.get("exp", 0) < (time.time() if ahora is None else ahora):
            return None
        return carga
    except (ValueError, AttributeError, TypeError, UnicodeError):
        return None


def nueva_sesion(config, ident, ahora=None):
    ahora = time.time() if ahora is None else ahora
    return firmar(config.secreto, {"t": "sesion", "u": ident, "exp": ahora + VIDA_SESION, "n": secrets.token_urlsafe(6)})


def sesion_valida(config, token, ahora=None):
    """(id, rol) si la sesión es buena y el usuario SIGUE teniendo acceso (dar de baja corta las sesiones abiertas); si no, None."""
    carga = verificar(config.secreto, token or "", ahora)
    if not carga or carga.get("t") != "sesion":
        return None
    rol = rol_de(config, carga.get("u"))
    return (carga["u"], rol) if rol else None


def csrf(config, token):
    """Clave de la sesión para el navegador (va en la dirección y en la cabecera): sin ella, una web ajena no puede mandar órdenes."""
    return _b64(hmac.new(config.secreto, b"csrf|" + token.encode("utf-8"), hashlib.sha256).digest())[:24]


def csrf_valido(config, token, valor):
    return isinstance(valor, str) and hmac.compare_digest(csrf(config, token).encode("utf-8"), valor.encode("utf-8"))


def cookie(nombre, valor, config, vida):
    banderas = "Path=/; HttpOnly; SameSite=Lax; Max-Age=%d" % vida
    return "%s=%s; %s%s" % (nombre, valor, banderas, "; Secure" if config.seguro else "")


def leer_cookie(cabecera, nombre):
    for trozo in (cabecera or "").split(";"):
        k, _, v = trozo.strip().partition("=")
        if k == nombre:
            return v
    return ""


# ---------- paso por GitHub ----------
# GitHub App de Darwin, flujo web: solo sirve para saber QUIÉN es (ID numérico). No se pide ni se guarda ningún permiso sobre
# repositorios: el token se usa una vez para preguntar «quién eres» y se descarta.

def url_github(config, estado):
    return "%s/login/oauth/authorize?%s" % (URL_GITHUB, urllib.parse.urlencode({
        "client_id": config.github_id, "redirect_uri": config.url_base + "/callback", "state": estado,
        "allow_signup": "false"}))


def nuevo_estado(config):
    """(valor para la dirección, cookie firmada). Al volver de GitHub los dos tienen que coincidir (contra el robo de sesión)."""
    valor = secrets.token_urlsafe(16)
    return valor, firmar(config.secreto, {"t": "estado", "s": valor, "exp": time.time() + VIDA_ESTADO})


def estado_valido(config, cookie_estado, valor):
    carga = verificar(config.secreto, cookie_estado or "")
    return bool(carga and carga.get("t") == "estado" and isinstance(valor, str) and hmac.compare_digest(str(carga.get("s")), valor))


def _pedir(req):
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
        return json.loads(r.read(100_000).decode("utf-8"))


def intercambiar_github(config, codigo):
    """Cambia el código de GitHub por el ID del usuario. {'id', 'nombre', 'respuesta'} o None si GitHub no responde o lo rechaza (nunca el motivo)."""
    if not isinstance(codigo, str) or not codigo or len(codigo) > 200:
        return None
    cab = {"User-Agent": "CerebroVivoWeb/1.0", "Accept": "application/json"}
    try:
        cuerpo = urllib.parse.urlencode({"client_id": config.github_id, "client_secret": config.github_secreto,
                                         "code": codigo, "redirect_uri": config.url_base + "/callback"}).encode("utf-8")
        tok = _pedir(urllib.request.Request(URL_GITHUB + "/login/oauth/access_token", data=cuerpo, method="POST",
                                            headers=dict(cab, **{"Content-Type": "application/x-www-form-urlencoded"})))
        acceso = tok.get("access_token")  # GitHub responde 200 aunque falle: el error viene dentro del JSON
        if not isinstance(acceso, str) or not acceso:
            return None
        yo = _pedir(urllib.request.Request(URL_API_GITHUB + "/user", headers=dict(cab, Authorization="Bearer " + acceso)))
        if not isinstance(yo.get("id"), int):
            return None
        # «respuesta»: el token (solo acceso y caducidad) para que, si es administrador, la web lo guarde EN MEMORIA y pueda listar y clonar
        return {"id": str(yo["id"]), "nombre": str(yo.get("login", ""))[:60],
                "respuesta": {"access_token": acceso, "expires_in": tok.get("expires_in")}}
    except (OSError, ValueError, urllib.error.URLError, AttributeError, TypeError):
        return None


def id_de_usuario(nombre, abrir=None):
    """ID numérico de GitHub de un nombre de usuario (consulta pública, sin sesión); None si no existe o no responde."""
    if not isinstance(nombre, str) or not re.match(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$", nombre):
        return None
    try:
        req = urllib.request.Request("%s/users/%s" % (URL_API_GITHUB, nombre), headers={"User-Agent": "CerebroVivoWeb/1.0",
                                                                                         "Accept": "application/json"})
        with (abrir or urllib.request.urlopen)(req, timeout=TIMEOUT) as r:
            datos = json.loads(r.read(100_000).decode("utf-8"))
        return str(datos["id"]) if isinstance(datos.get("id"), int) else None
    except (OSError, ValueError, urllib.error.URLError, AttributeError, TypeError, KeyError):
        return None


# ---------- enlace de emergencia (plan B si GitHub no responde) ----------

def enlace_emergencia(config, ident):
    """Dirección de entrada de un solo uso y 5 minutos para ese usuario. Solo se puede pedir con acceso al servidor (SSH)."""
    if rol_de(config, ident) is None:
        raise ValueError("serv_err_id")
    t = firmar(config.secreto, {"t": "enlace", "u": ident, "exp": time.time() + VIDA_ENLACE, "n": secrets.token_urlsafe(8)})
    return "%s/entrar?t=%s" % (config.url_base, t)


class Gastados:
    """Enlaces ya usados (solo en memoria: caducan en 5 minutos, y al reiniciar el servicio también quedan inservibles de hecho)."""

    def __init__(self):
        self._v, self._c = {}, threading.Lock()

    def usar(self, nonce):
        ahora = time.time()
        with self._c:
            for k in [k for k, e in self._v.items() if e < ahora]:
                del self._v[k]
            if nonce in self._v:
                return False
            self._v[nonce] = ahora + VIDA_ENLACE + 60
            return True


def validar_enlace(config, token, gastados):
    """ID del usuario si el enlace es bueno y no se había usado; None si no."""
    carga = verificar(config.secreto, token or "")
    if not carga or carga.get("t") != "enlace" or not gastados.usar(carga.get("n")):
        return None
    return carga.get("u") if rol_de(config, carga.get("u")) else None


# ---------- límite de intentos ----------

class Limitador:
    """Cuenta fallos por dirección: pasado el máximo en la ventana, se bloquea hasta que pase el tiempo."""

    def __init__(self, maximo=8, ventana=600):
        self.maximo, self.ventana, self._f, self._c = maximo, ventana, {}, threading.Lock()

    def _limpio(self, ip, ahora):
        self._f[ip] = [t for t in self._f.get(ip, []) if t > ahora - self.ventana]
        return self._f[ip]

    def bloqueado(self, ip):
        with self._c:
            return len(self._limpio(ip, time.time())) >= self.maximo

    def fallo(self, ip):
        with self._c:
            self._limpio(ip, time.time()).append(time.time())
            if len(self._f) > 5000:  # tope de memoria: una avalancha de direcciones distintas no la llena
                self._f.pop(next(iter(self._f)))


# ---------- páginas ----------

def pagina_entrada():
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>%s</title>"
            "<body style='font-family:system-ui;max-width:28rem;margin:4rem auto;padding:0 1rem'><h1>%s</h1><p>%s</p>"
            "<p><a href='/login' style='display:inline-block;padding:.7rem 1.2rem;background:#24292f;color:#fff;border-radius:6px;text-decoration:none'>%s</a></p></body>"
            % (tp("serv_titulo"), tp("serv_titulo"), tp("serv_entrar_texto"), tp("serv_entrar_boton")))


def pagina_mensaje(clave):
    return ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><title>%s</title>"
            "<body style='font-family:system-ui;max-width:28rem;margin:4rem auto;padding:0 1rem'><h1>%s</h1><p>%s</p>"
            "<p><a href='/'>%s</a></p></body>" % (tp("serv_titulo"), tp("serv_titulo"), tp(clave), tp("serv_volver")))


def _main(args):
    cfg = desde_entorno()
    if not args or args[0] == "lista":
        for k, v in sorted(cargar_usuarios(cfg.datos).items()):
            print("%s  %s  %s" % (k, v["rol"], v["nombre"]))
        for a in sorted(cfg.admins):
            print("%s  admin  (del entorno)" % a)
        return 0
    try:
        if args[0] == "alta" and len(args) >= 2:
            alta(cfg.datos, args[1], args[2] if len(args) > 2 else "usuario", " ".join(args[3:]))
            espacio_de(cfg, args[1])
            print(tp("serv_alta_ok") % args[1])
        elif args[0] == "baja" and len(args) == 2:
            print(tp("serv_baja_ok") % args[1] if baja(cfg.datos, args[1]) else tp("serv_baja_no") % args[1])
        elif args[0] == "enlace" and len(args) == 2:
            print(enlace_emergencia(cfg, args[1]))
        else:
            print(tp("serv_uso"))
            return 1
    except ValueError as e:
        print(tp(str(e)))
        return 1
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        sys.exit(_main(sys.argv[1:]))
    except ValueError as e:
        print(tp(str(e)))
        sys.exit(1)
