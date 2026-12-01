#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pone (o actualiza) la web del cerebro en el servidor de Hetzner (spec 099, fase 3).

Uso (desde la carpeta de cerebro-vivo):
    python desplegar_servidor.py --simular      # solo mira el servidor y dice qué haría; no cambia nada
    python desplegar_servidor.py                # despliega
    python desplegar_servidor.py --configurar   # te pide los datos de GitHub y los guarda en el servidor (el secreto no se muestra)
    python desplegar_servidor.py --pagina [--simular]   # spec 102: sube la página pública a cerebrovivo.eu (desde ../_cv_pagina)
    python desplegar_servidor.py --mover-app [--simular]   # spec 102, fase 1b: la app de cerebro.lobohook.eu a app.cerebrovivo.eu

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
import urllib.error
import urllib.request

RAIZ = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(RAIZ, ".brain", "guardianes"))
from web_servidor import id_de_usuario  # noqa: E402  (consulta pública del ID numérico de GitHub)
HOST = "lobo@2.31.172.219"
IP = "2.31.172.219"
CLAVE = os.path.join(os.path.expanduser("~"), ".ssh", "lobohook_hetzner")
DOMINIO = "app.cerebrovivo.eu"  # spec 102, fase 1b: la app se mudó aquí desde DOMINIO_VIEJO
DOMINIO_VIEJO = "cerebro.lobohook.eu"  # redirige (301) a DOMINIO para no romper enlaces
PUERTO = 5001
CODIGO = "/opt/cerebro"
DATOS = "/var/lib/cerebro"
COPIAS = "/var/lib/cerebro-copias"
ENTORNO = "/etc/cerebro/cerebro.env"
UNIDAD = "/etc/systemd/system/cerebro.service"
CADDYFILE = "/etc/caddy/Caddyfile"
TIMEOUT = 30
TIMEOUT_COPIA = 900  # la copia de seguridad de los datos antes de desplegar puede tardar minutos
# spec 102, fase 1: la página pública (la de gh-pages) servida como sitio estático por Caddy
PAGINA_DOMINIO = "cerebrovivo.eu"
PAGINA_ALIAS = ("www.cerebrovivo.eu", "info.cerebrovivo.eu")
PAGINA_DIR = "/var/www/cerebrovivo"
PAGINA_ORIGEN = os.path.join(os.path.dirname(RAIZ), "_cv_pagina")  # copia local de la rama gh-pages
PAGINA_TIPOS = (".html", ".js", ".css", ".svg", ".png", ".jpg", ".webp", ".ico", ".md", ".txt")


COPIAS_MAX = 2  # copias de seguridad que se conservan en el servidor (orden de Darwin, 2026-12-01)


def comando_podar_copias(carpeta=COPIAS, maximo=COPIAS_MAX):
    """Borra las copias `antes-*.tar.gz` más antiguas y deja solo las `maximo` últimas (los nombres llevan la fecha)."""
    return ("sudo sh -c \"ls -1 %s/antes-*.tar.gz | sort | head -n -%d | xargs -r rm -f\"" % (carpeta, maximo))


def archivos_a_subir(raiz=RAIZ):
    """Solo lo público del arnés: lo que lista el manifiesto, más el manifiesto y VERSION. Nada de la memoria privada."""
    with open(os.path.join(raiz, "manifiesto.json"), encoding="utf-8") as f:
        lista = sorted(json.load(f)["archivos"])
    extra = ["manifiesto.json", "VERSION"]
    for rel in lista + extra:
        if rel.startswith((".brain/pendientes", ".brain/decisions", ".brain/traspaso", ".brain/archive")) or ".env" in rel.split("/")[-1]:
            raise ValueError("archivo privado en el manifiesto: " + rel)
    return lista + extra


def bloque_caddy(dominio=DOMINIO, puerto=PUERTO, viejo=DOMINIO_VIEJO):
    b = "%s {\n\treverse_proxy 127.0.0.1:%d\n}\n" % (dominio, puerto)
    if viejo:
        b += "%s {\n\tredir https://%s{uri} permanent\n}\n" % (viejo, dominio)
    return b


def caddy_con_app_movida(caddyfile):
    """Spec 102, fase 1b: cambia el bloque viejo de la app (DOMINIO_VIEJO → proxy) por el nuevo más la redirección.
    Devuelve None si ya está movida; ValueError si no encuentra el bloque viejo exacto (no se adivina nada)."""
    if ("\n" + caddyfile).count("\n%s {\n" % DOMINIO):
        return None
    viejo = bloque_caddy(DOMINIO_VIEJO, PUERTO, viejo=None)
    if caddyfile.count(viejo) != 1:
        raise ValueError("no encuentro una sola vez el bloque de %s en el Caddyfile" % DOMINIO_VIEJO)
    return caddyfile.replace(viejo, bloque_caddy())


def archivos_pagina(origen=PAGINA_ORIGEN, raiz=RAIZ):
    """[(ruta publicada, ruta en disco)]: los archivos que git sigue en la copia de gh-pages (sin scripts ni ocultos),
    más el CAMBIOS.md del arnés, que la pestaña «Cambios» lee del propio sitio."""
    r = subprocess.run(["git", "-C", origen, "ls-files"], capture_output=True, text=True, timeout=TIMEOUT)
    if r.returncode != 0:
        raise FileNotFoundError("no encuentro la copia de la página (rama gh-pages) en " + origen)
    pares = [(rel, os.path.join(origen, *rel.split("/"))) for rel in r.stdout.splitlines()
             if rel.lower().endswith(PAGINA_TIPOS) and not any(p.startswith(".") for p in rel.split("/"))]
    if "index.html" not in [p[0] for p in pares]:
        raise FileNotFoundError("la copia de la página no tiene index.html: " + origen)
    return sorted(pares + [("CAMBIOS.md", os.path.join(raiz, "CAMBIOS.md"))])


def bloque_caddy_pagina(dominio=PAGINA_DOMINIO, alias=PAGINA_ALIAS, carpeta=PAGINA_DIR):
    """Sitio estático en el dominio y los alias que redirigen a él (Caddy saca solo los certificados)."""
    b = dominio + " {\n\troot * " + carpeta + "\n\tencode gzip\n\theader X-Content-Type-Options nosniff\n\tfile_server\n}\n"
    if alias:
        b += ", ".join(alias) + " {\n\tredir https://" + dominio + "{uri} permanent\n}\n"
    return b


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


def empaquetar(raiz=RAIZ, pares=None):
    """tar.gz en un archivo temporal con los archivos públicos (rutas con `/`, sin dueños de este PC).
    `pares` [(ruta publicada, ruta en disco)] cambia la lista (la página de la spec 102)."""
    import tarfile
    if pares is None:
        pares = [(rel, os.path.join(raiz, *rel.split("/"))) for rel in archivos_a_subir(raiz)]
    destino = tempfile.NamedTemporaryFile(suffix=".tar.gz", delete=False)
    destino.close()
    with tarfile.open(destino.name, "w:gz") as t:
        for rel, ruta in pares:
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


class _SinSeguir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):
        return None


def abrir(url, seguir=True):
    """Código HTTP de la URL; con seguir=False, una redirección se ve como 301 (no se sigue)."""
    try:
        abridor = urllib.request.build_opener() if seguir else urllib.request.build_opener(_SinSeguir)
        with abridor.open(url, timeout=TIMEOUT) as resp:
            return str(resp.status)
    except urllib.error.HTTPError as e:
        return str(e.code)
    except Exception as e:  # noqa: BLE001  (el certificado puede tardar un minuto en salir)
        return "aún no responde (%s)" % type(e).__name__


def mover_app(sim):
    """Spec 102, fase 1b: la app pasa de DOMINIO_VIEJO a DOMINIO. Copia previa del entorno y del Caddyfile; si algo falla, se devuelven."""
    paso(1, "Servidor (solo mirar)")
    r = ssh("sudo -n true && echo ok", timeout=TIMEOUT)
    if r.returncode == 255 or "ok" not in texto(r):
        print("No se pudo entrar al servidor o falta sudo sin contraseña. No se cambia nada.")
        return 1
    caddy, entorno = ssh("sudo cat %s" % CADDYFILE, timeout=TIMEOUT), ssh("sudo cat %s" % ENTORNO, timeout=TIMEOUT)
    if caddy.returncode != 0 or entorno.returncode != 0:
        print("No se pudo leer el Caddyfile o el archivo de entorno. No se cambia nada.")
        return 1
    try:
        nuevo_caddy = caddy_con_app_movida(texto(caddy) + "\n")
    except ValueError as e:
        print("  " + str(e) + ". No se cambia nada.")
        return 1
    if nuevo_caddy is None:
        print("  el bloque de %s ya está en Caddy: la app ya se movió; no se toca." % DOMINIO)
        return 0
    nuevo_entorno = poner_en_entorno(texto(entorno), {"CEREBRO_URL_BASE": "https://" + DOMINIO})  # no se imprime: lleva secretos

    paso(2, "DNS")
    if not dns_apunta(DOMINIO):
        print("  %s NO apunta a %s: crea el registro A y vuelve a lanzar. No se cambia nada." % (DOMINIO, IP))
        return 1
    print("  %s → apunta a %s: bien." % (DOMINIO, IP))

    paso(3, "Cambios")
    print("  entorno: CEREBRO_URL_BASE=https://%s (lo demás igual)" % DOMINIO)
    print("  Caddy: el bloque de %s pasa a ser:\n    %s" % (DOMINIO_VIEJO, bloque_caddy().replace("\n", "\n    ").rstrip()))
    print("  recuerda: en tu GitHub App debe estar la Callback URL https://%s/callback" % DOMINIO)
    if sim:
        print("  (simulación) no se cambia nada en el servidor.")
        return 0
    volver = ("sudo cp %s.antes-app %s; sudo cp %s.antes-app %s; sudo systemctl reload caddy; sudo systemctl restart cerebro"
              % (CADDYFILE, CADDYFILE, ENTORNO, ENTORNO))
    r = ssh("sudo cp -p %s %s.antes-app && sudo cp -p %s %s.antes-app" % (CADDYFILE, CADDYFILE, ENTORNO, ENTORNO), timeout=TIMEOUT)
    if r.returncode != 0:
        print("  ERROR al hacer las copias previas. No se cambia nada.")
        return 1
    r = ssh("sudo tee %s >/dev/null && sudo caddy validate --config %s >/dev/null 2>&1" % (CADDYFILE, CADDYFILE),
            entrada=nuevo_caddy.encode("utf-8"), timeout=TIMEOUT)
    if r.returncode == 0:
        r = ssh("sudo tee %s >/dev/null && sudo systemctl restart cerebro && sudo systemctl reload caddy" % ENTORNO,
                entrada=nuevo_entorno.encode("utf-8"), timeout=TIMEOUT)
    if r.returncode != 0:  # plan B: todo como estaba
        ssh(volver, timeout=TIMEOUT)
        print("  ERROR: no valida o no arranca; se han devuelto las copias. La app sigue en %s." % DOMINIO_VIEJO)
        return 1
    print("  hecho: servicio reiniciado y Caddy recargado (copias en *.antes-app)")

    paso(4, "Comprobación")
    time.sleep(5)
    print("  https://%s/ → %s" % (DOMINIO, abrir("https://%s/" % DOMINIO)))
    print("  https://%s/ → %s (debe ser 301)" % (DOMINIO_VIEJO, abrir("https://%s/" % DOMINIO_VIEJO, seguir=False)))
    print("  https://%s/ → %s" % (PAGINA_DOMINIO, abrir("https://%s/" % PAGINA_DOMINIO)))
    lobo = ssh("curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:5000/", timeout=TIMEOUT)
    print("  LoboHook sigue respondiendo: %s" % (texto(lobo) or "no"))
    print("  Para volver atrás: " + volver)
    return 0


def desplegar_pagina(sim, origen=PAGINA_ORIGEN):
    """Spec 102, fase 1: sube la página pública a PAGINA_DIR y añade su bloque estático a Caddy. No toca el servicio del cerebro ni LoboHook."""
    paso(1, "Servidor y Caddy (solo mirar)")
    r = ssh("sudo -n true && echo ok; grep -c '^%s {' %s" % (PAGINA_DOMINIO.replace(".", "\\."), CADDYFILE), timeout=TIMEOUT)
    salida = texto(r)
    if r.returncode == 255 or "ok" not in salida:
        print("No se pudo entrar al servidor o falta sudo sin contraseña. No se cambia nada.")
        return 1
    en_caddy = salida.splitlines()[-1].strip() not in ("0", "", "ok")
    print("  bloque de %s en Caddy: %s" % (PAGINA_DOMINIO, "sí" if en_caddy else "no"))

    paso(2, "DNS")
    dns = {d: dns_apunta(d) for d in (PAGINA_DOMINIO,) + PAGINA_ALIAS}
    for d, ok in dns.items():
        print("  %s → %s" % (d, "apunta a %s: bien." % IP if ok else "NO apunta a %s" % IP))

    pares = archivos_pagina(origen)
    paso(3, "Subir la página (%d archivos, desde %s)" % (len(pares), origen))
    print("  " + ", ".join(p[0] for p in pares))
    if sim:
        print("  (simulación) se subiría a %s y la versión anterior pasaría a %s.anterior" % (PAGINA_DIR, PAGINA_DIR))
    else:
        paquete = empaquetar(pares=pares)
        try:
            with open(paquete, "rb") as f:
                datos = f.read()
        finally:
            os.unlink(paquete)
        nuevo, anterior = PAGINA_DIR + ".nuevo", PAGINA_DIR + ".anterior"
        r = ssh("sudo rm -rf %s && sudo install -d -m 755 %s && sudo tar -xzf - -C %s --no-same-owner && sudo chown -R root:root %s && "
                "sudo find %s -type d -exec chmod 755 {} + && sudo rm -rf %s && (test -d %s && sudo mv %s %s || true) && sudo mv %s %s"
                % (nuevo, nuevo, nuevo, nuevo, nuevo, anterior, PAGINA_DIR, PAGINA_DIR, anterior, nuevo, PAGINA_DIR), entrada=datos, timeout=120)
        if r.returncode != 0:
            print("  ERROR al subir (código %d). La página sigue como estaba." % r.returncode)
            return 1
        print("  subida en %s (la anterior queda en %s)" % (PAGINA_DIR, anterior))

    paso(4, "Caddy")
    if en_caddy:
        print("  el bloque de %s ya está; no se toca." % PAGINA_DOMINIO)
    elif not all(dns.values()):
        print("  pendiente: faltan registros A hacia %s; vuelve a lanzar cuando estén." % IP)
    else:
        print("  se añade el bloque (copia previa y validación antes de recargar):\n    " + bloque_caddy_pagina().replace("\n", "\n    ").rstrip())
        if not sim:
            r = ssh("sudo cp %s %s.antes-pagina && sudo tee -a %s >/dev/null && sudo caddy validate --config %s >/dev/null 2>&1 && sudo systemctl reload caddy"
                    % (CADDYFILE, CADDYFILE, CADDYFILE, CADDYFILE), entrada=("\n" + bloque_caddy_pagina()).encode("utf-8"), timeout=TIMEOUT)
            if r.returncode != 0:  # plan B: se devuelve el Caddyfile de antes; LoboHook y el cerebro siguen como estaban
                ssh("sudo cp %s.antes-pagina %s && sudo systemctl reload caddy" % (CADDYFILE, CADDYFILE), timeout=TIMEOUT)
                print("  ERROR: el Caddyfile no valida; se ha vuelto a la copia anterior. Nada más se ha tocado.")
                return 1
            print("  bloque añadido y Caddy recargado")

    paso(5, "Comprobación")
    if sim:
        print("  (simulación) no se comprueba nada; no se ha cambiado nada en el servidor.")
        return 0
    time.sleep(5)
    for url in ("https://%s/" % PAGINA_DOMINIO, "https://%s/CAMBIOS.md" % PAGINA_DOMINIO) + tuple("https://%s/" % a for a in PAGINA_ALIAS) + ("https://%s/" % DOMINIO,):
        print("  %s → %s" % (url, abrir(url)))
    lobo = ssh("curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:5000/", timeout=TIMEOUT)
    print("  LoboHook sigue respondiendo: %s" % (texto(lobo) or "no"))
    return 0


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--simular", action="store_true")
    ap.add_argument("--configurar", action="store_true")
    ap.add_argument("--pagina", action="store_true", help="sube solo la página pública a %s (spec 102)" % PAGINA_DOMINIO)
    ap.add_argument("--mover-app", action="store_true", help="mueve la app de %s a %s (spec 102, fase 1b)" % (DOMINIO_VIEJO, DOMINIO))
    args = ap.parse_args(argv)
    sim = args.simular
    if args.configurar:
        return configurar()
    if args.pagina:
        return desplegar_pagina(sim)
    if args.mover_app:
        return mover_app(sim)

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
    # v1.101.1 (orden de Darwin 2026-12-01): solo se guardan las últimas COPIAS_MAX copias (antes 5 copias de 3,3 GB
    # llenaron 16 GB). Excluir de la copia los proyectos clonados (ya están en GitHub) queda pendiente (punto 72).
    ordenes.append("sudo tar -czf %s/antes-%s.tar.gz -C %s . && sudo chown cerebro:cerebro %s/antes-%s.tar.gz"
                   % (COPIAS, sello, DATOS, COPIAS, sello))
    ordenes.append(comando_podar_copias())
    for o in ordenes:
        print("  " + o)
        if not sim and ssh(o, timeout=TIMEOUT_COPIA if "tar -czf" in o else TIMEOUT).returncode != 0:  # la copia crece con los datos (v1.100.3)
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
    viejo_en_caddy = not en_caddy and texto(ssh("grep -c '^%s {' %s" % (DOMINIO_VIEJO.replace(".", "\\."), CADDYFILE), timeout=TIMEOUT)) not in ("0", "")
    if en_caddy:
        print("  el bloque de %s ya está; no se toca." % DOMINIO)
    elif viejo_en_caddy:
        print("  la app sigue en %s: muévela con --mover-app; aquí no se toca Caddy." % DOMINIO_VIEJO)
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
