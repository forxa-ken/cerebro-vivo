#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pone (o actualiza) la web del cerebro en el servidor de Hetzner (spec 099, fase 3).

Uso (desde la carpeta de cerebro-vivo):
    python desplegar_servidor.py --simular      # solo mira el servidor y dice qué haría; no cambia nada
    python desplegar_servidor.py                # despliega
    python desplegar_servidor.py --configurar   # te pide los datos de GitHub y los guarda en el servidor (el secreto no se muestra)

Qué hace, en orden: comprueba el servidor y el DNS; crea el usuario `cerebro` (sin acceso a LoboHook); copia una carpeta de
datos de seguridad; sube solo los archivos públicos del arnés (los del manifiesto: nunca la memoria `.brain/` de Darwin);
crea el servicio con límites de memoria y de CPU; añade el bloque del dominio al Caddyfile (con copia previa y validación
antes de recargar) y comprueba que responde. No toca LoboHook ni sus datos. No sube nada a GitHub. No imprime secretos.
Solo librería estándar."""

import argparse
import datetime
import getpass
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(RAIZ, ".brain", "guardianes"))
from web_servidor import id_de_usuario  # noqa: E402  (consulta pública del ID numérico de GitHub)
HOST = "lobo@2.31.172.219"
IP = "2.31.172.219"
CLAVE = os.path.join(os.path.expanduser("~"), ".ssh", "lobohook_hetzner")
DOMINIO = "cerebro.lobohook.eu"
PUERTO = 5001
CODIGO = "/opt/cerebro"
DATOS = "/var/lib/cerebro"
COPIAS = "/var/lib/cerebro-copias"
ENTORNO = "/etc/cerebro/cerebro.env"
UNIDAD = "/etc/systemd/system/cerebro.service"
CADDYFILE = "/etc/caddy/Caddyfile"
TIMEOUT = 30


def archivos_a_subir(raiz=RAIZ):
    """Solo lo público del arnés: lo que lista el manifiesto, más el manifiesto y VERSION. Nada de la memoria privada."""
    with open(os.path.join(raiz, "manifiesto.json"), encoding="utf-8") as f:
        lista = sorted(json.load(f)["archivos"])
    extra = ["manifiesto.json", "VERSION"]
    for rel in lista + extra:
        if rel.startswith((".brain/pendientes", ".brain/decisions", ".brain/traspaso", ".brain/archive")) or ".env" in rel.split("/")[-1]:
            raise ValueError("archivo privado en el manifiesto: " + rel)
    return lista + extra


def bloque_caddy(dominio=DOMINIO, puerto=PUERTO):
    return "%s {\n\treverse_proxy 127.0.0.1:%d\n}\n" % (dominio, puerto)


def texto_unidad():
    return """[Unit]
Description=Cerebro Vivo (web del cerebro, modo servidor)
After=network-online.target
Wants=network-online.target

[Service]
User=cerebro
Group=cerebro
WorkingDirectory={codigo}
EnvironmentFile={entorno}
ExecStart=/usr/bin/python3 {codigo}/.brain/guardianes/web.py --servidor --puerto {puerto}
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
PrivateTmp=true
ReadWritePaths={datos}
MemoryMax=512M
CPUQuota=50%

[Install]
WantedBy=multi-user.target
""".format(codigo=CODIGO, entorno=ENTORNO, puerto=PUERTO, datos=DATOS)


def texto_entorno(dominio=DOMINIO):
    return ("CEREBRO_DATOS=%s\nCEREBRO_URL_BASE=https://%s\nCEREBRO_ADMIN_IDS=\nCEREBRO_GITHUB_ID=\nCEREBRO_GITHUB_SECRETO=\n"
            % (DATOS, dominio))


def entorno_completo(texto):
    """¿Están rellenos el ID y el secreto de la aplicación de GitHub y al menos un administrador?"""
    v = dict(l.split("=", 1) for l in texto.splitlines() if "=" in l)
    return all(v.get(k, "").strip() for k in ("CEREBRO_GITHUB_ID", "CEREBRO_GITHUB_SECRETO", "CEREBRO_ADMIN_IDS"))


def poner_en_entorno(texto, cambios):
    """Cambia o añade variables en el texto del archivo de entorno, sin tocar las demás."""
    lineas, hechas = [], set()
    for l in texto.splitlines():
        k = l.split("=", 1)[0]
        if k in cambios:
            lineas.append("%s=%s" % (k, cambios[k]))
            hechas.add(k)
        else:
            lineas.append(l)
    lineas += ["%s=%s" % (k, v) for k, v in cambios.items() if k not in hechas]
    return "\n".join(lineas) + "\n"


def ssh(comando, entrada=None, **kw):
    return subprocess.run(["ssh", "-i", CLAVE, "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", HOST, comando],
                          input=entrada, capture_output=True, **kw)


def texto(r):
    return (r.stdout or b"").decode("utf-8", "replace").strip()


def paso(n, titulo):
    print("\n[%s] %s" % (n, titulo), flush=True)


def dns_apunta(dominio=DOMINIO):
    try:
        return socket.gethostbyname(dominio) == IP
    except OSError:
        return False


def empaquetar(raiz=RAIZ):
    """tar.gz en un archivo temporal con los archivos públicos (rutas con `/`, sin dueños de este PC)."""
    import tarfile
    destino = tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False)
    destino.close()
    with tarfile.open(destino.name, "w:gz") as t:
        for rel in archivos_a_subir(raiz):
            ruta = os.path.join(raiz, *rel.split("/"))
            if not os.path.isfile(ruta):
                raise FileNotFoundError(rel)
            info = t.gettarinfo(ruta, arcname=rel)
            info.uid = info.gid = 0
            info.uname = info.gname = "root"
            info.mode = 0o644
            with open(ruta, "rb") as f:
                t.addfile(info, f)
    return destino.name


def configurar():
    """Pide ID y secreto de la GitHub App y tu usuario de GitHub (el administrador); los escribe en el archivo de entorno del servidor."""
    print("Datos de tu GitHub App «Cerebro Vivo» (GitHub > Settings > Developer settings > GitHub Apps). El secreto no se muestra al escribirlo.")
    ident = input("Client ID de la aplicación (empieza por Iv): ").strip()
    secreto = getpass.getpass("Client secret (el que acabas de generar): ").strip()
    usuario = input("Tu nombre de usuario de GitHub (el administrador): ").strip()
    if not (ident.isalnum() and secreto and usuario):
        print("Datos no válidos: el Client ID son letras y cifras, y el secreto y el usuario no pueden estar vacíos.")
        return 1
    admin = id_de_usuario(usuario)
    if not admin:
        print("No encuentro el usuario «%s» en GitHub (o GitHub no responde). Revisa el nombre." % usuario)
        return 1
    print("Administrador: %s (ID %s)." % (usuario, admin))
    actual = ssh("sudo cat %s" % ENTORNO)
    if actual.returncode != 0:
        print("No existe todavía el archivo de entorno: despliega primero (sin --configurar).")
        return 1
    nuevo = poner_en_entorno(texto(actual), {"CEREBRO_GITHUB_ID": ident, "CEREBRO_GITHUB_SECRETO": secreto, "CEREBRO_ADMIN_IDS": admin})
    r = ssh("sudo tee %s >/dev/null && sudo chown root:cerebro %s && sudo chmod 640 %s && sudo systemctl restart cerebro" % (ENTORNO, ENTORNO, ENTORNO),
            entrada=nuevo.encode("utf-8"))
    print("Guardado y servicio reiniciado." if r.returncode == 0 else "No se pudo guardar (código %d)." % r.returncode)
    return r.returncode


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--configurar", action="store_true")
    args = ap.parse_args(argv)
    sim = args.simular
    if args.configurar:
        return configurar()

    paso(1, "Servidor y permisos (solo mirar)")
    r = ssh("sudo -n true && echo ok; python3 --version; test -d %s && echo con_codigo; sudo test -f %s && echo con_entorno; id cerebro >/dev/null 2>&1 && echo con_usuario; "
            "grep -c '%s' %s" % (CODIGO, ENTORNO, DOMINIO, CADDYFILE), timeout=TIMEOUT)
    salida = texto(r)
    if r.returncode == 255 or "ok" not in salida:
        print("No se pudo entrar al servidor o falta sudo sin contraseña. No se cambia nada.")
        return 1
    con_codigo, con_entorno, con_usuario = "con_codigo" in salida, "con_entorno" in salida, "con_usuario" in salida
    en_caddy = salida.splitlines()[-1].strip() not in ("0", "")
    print("  " + " · ".join(l for l in salida.splitlines() if l.startswith("Python")) + " · usuario: %s · código: %s · bloque en Caddy: %s"
          % ("sí" if con_usuario else "no", "sí" if con_codigo else "no", "sí" if en_caddy else "no"))

    dns = dns_apunta()
    paso(2, "DNS de %s" % DOMINIO)
    print("  " + ("apunta a %s: bien." % IP if dns else "todavía NO apunta a %s: se despliega el servicio, pero el bloque de Caddy se pone cuando exista el registro A." % IP))

    paso(3, "Usuario, carpetas y copia de datos")
    ordenes = []
    if not con_usuario:
        ordenes.append("sudo useradd --system --home-dir %s --shell /usr/sbin/nologin cerebro" % DATOS)
    ordenes += ["sudo install -d -o cerebro -g cerebro -m 750 %s %s" % (DATOS, COPIAS), "sudo install -d -o root -g cerebro -m 750 /etc/cerebro"]
    sello = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    ordenes.append("sudo tar -czf %s/antes-%s.tar.gz -C %s . && sudo chown cerebro:cerebro %s/antes-%s.tar.gz" % (COPIAS, sello, DATOS, COPIAS, sello))
    for o in ordenes:
        print("  " + o)
        if not sim and ssh(o, timeout=TIMEOUT).returncode != 0:
            print("  ERROR: se para aquí; no se ha cambiado nada más.")
            return 1

    paso(4, "Subir el código (solo lo público: %d archivos)" % len(archivos_a_subir()))
    if not sim:
        paquete = empaquetar()
        try:
            with open(paquete, "rb") as f:
                datos = f.read()
        finally:
            os.unlink(paquete)
        nuevo, anterior = CODIGO + ".nuevo", CODIGO + ".anterior"
        r = ssh("sudo rm -rf %s && sudo install -d -m 755 %s && sudo tar -xzf - -C %s && sudo chown -R root:root %s && "
                "sudo rm -rf %s && (test -d %s && sudo mv %s %s || true) && sudo mv %s %s"
                % (nuevo, nuevo, nuevo, nuevo, anterior, CODIGO, CODIGO, anterior, nuevo, CODIGO), entrada=datos, timeout=120)
        if r.returncode != 0:
            print("  ERROR al subir (código %d). El servicio sigue con lo anterior." % r.returncode)
            return 1
        print("  subido en %s (la versión anterior queda en %s)" % (CODIGO, anterior))
    else:
        print("  (simulación) se subiría a %s y la versión anterior pasaría a %s.anterior" % (CODIGO, CODIGO))

    paso(5, "Archivo de entorno y servicio")
    if not con_entorno:
        print("  se crea %s con los datos de GitHub vacíos (se rellenan con --configurar)" % ENTORNO)
        if not sim:
            r = ssh("sudo tee %s >/dev/null && sudo chown root:cerebro %s && sudo chmod 640 %s" % (ENTORNO, ENTORNO, ENTORNO), entrada=texto_entorno().encode("utf-8"))
            if r.returncode != 0:
                return 1
    print("  servicio cerebro.service (usuario sin privilegios, límites 512 MB y 50 %% de CPU, solo escribe en %s)" % DATOS)
    if not sim:
        r = ssh("sudo tee %s >/dev/null && sudo systemctl daemon-reload && sudo systemctl enable cerebro >/dev/null 2>&1" % UNIDAD, entrada=texto_unidad().encode("utf-8"))
        if r.returncode != 0:
            return 1
        actual = ssh("sudo cat %s" % ENTORNO)
        if entorno_completo(texto(actual)):
            ssh("sudo systemctl restart cerebro")
            print("  servicio (re)iniciado")
        else:
            print("  NO arrancado: faltan los datos de GitHub. Lanza: python desplegar_servidor.py --configurar")

    paso(6, "Caddy")
    if en_caddy:
        print("  el bloque de %s ya está; no se toca." % DOMINIO)
    elif not dns:
        print("  pendiente: crea el registro A de %s → %s y vuelve a lanzar este script." % (DOMINIO, IP))
    else:
        print("  se añade el bloque (copia previa y validación antes de recargar):\n    " + bloque_caddy().replace("\n", "\n    ").rstrip())
        if not sim:
            r = ssh("sudo cp %s %s.antes-cerebro && sudo tee -a %s >/dev/null && sudo caddy validate --config %s >/dev/null 2>&1 && sudo systemctl reload caddy"
                    % (CADDYFILE, CADDYFILE, CADDYFILE, CADDYFILE), entrada=("\n" + bloque_caddy()).encode("utf-8"))
            if r.returncode != 0:  # plan B: se devuelve el Caddyfile de antes y LoboHook sigue como estaba
                ssh("sudo cp %s.antes-cerebro %s && sudo systemctl reload caddy" % (CADDYFILE, CADDYFILE))
                print("  ERROR: el Caddyfile no valida; se ha vuelto a la copia anterior. LoboHook no se ha tocado.")
                return 1
            print("  bloque añadido y Caddy recargado")

    paso(7, "Comprobación")
    if sim:
        print("  (simulación) no se comprueba nada; no se ha cambiado nada en el servidor.")
        return 0
    time.sleep(3)
    r = ssh("curl -s -o /dev/null -w '%%{http_code}' -H 'Host: %s' http://127.0.0.1:%d/" % (DOMINIO, PUERTO), timeout=TIMEOUT)
    print("  el servicio responde en local: %s" % (texto(r) or "no"))
    lobo = ssh("curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:5000/", timeout=TIMEOUT)
    print("  LoboHook sigue respondiendo: %s" % (texto(lobo) or "no"))
    if dns:
        try:
            with urllib.request.urlopen("https://%s/" % DOMINIO, timeout=TIMEOUT) as resp:
                print("  https://%s → %d" % (DOMINIO, resp.status))
        except Exception as e:  # noqa: BLE001  (el certificado puede tardar un minuto en salir)
            print("  https://%s aún no responde (%s); el certificado puede tardar un minuto." % (DOMINIO, type(e).__name__))
    return 0


if __name__ == "__main__":
    sys.exit(main())
