#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Genera el paquete del instalador para un Windows vacío (spec 097 §17, fase 4c): `cerebro-vivo-instalador.zip` con
`instalar_cerebro.bat`, `instalar_cerebro.ps1` y un LEEME, más su huella SHA-256 en `cerebro-vivo-instalador.zip.sha256`.

Uso:  python generar_instalador.py [CARPETA_DESTINO]
Por defecto escribe en ../cerebro-vivo-instalador (junto a este repo, fuera de git). El ZIP es reproducible: los mismos
archivos dan siempre la misma huella. No sube nada: al final enseña la orden para crear la versión publicada (Release) en
GitHub, que solo se lanza con orden de Darwin. El nombre del ZIP no lleva versión para que la página pública pueda enlazar
siempre a la última: https://github.com/forxa-ken/cerebro-vivo/releases/latest/download/cerebro-vivo-instalador.zip"""
import hashlib
import os
import sys
import zipfile

RAIZ = os.path.dirname(os.path.abspath(__file__))
NOMBRE = "cerebro-vivo-instalador.zip"
FECHA = (2026, 1, 1, 0, 0, 0)   # fija: así la huella no depende de cuándo se genera
LEEME = """Cerebro Vivo - instalador para Windows 10/11 (version {v})

ES
1. Descomprime este ZIP en cualquier carpeta.
2. Doble clic en instalar_cerebro.bat. Si Windows avisa de "editor desconocido", es porque no lleva firma de pago:
   el script es texto, puedes abrirlo y leerlo antes.
3. El instalador mira lo que ya tienes, te ensena el plan y no empieza hasta que escribes SI.
   Para ver solo el plan, sin instalar nada: instalar_cerebro.bat -Simular
Huella SHA-256 del ZIP: comparala con la publicada en la pagina de la version en GitHub
(PowerShell: Get-FileHash cerebro-vivo-instalador.zip). Es un parche frente a una firma de verdad.
Para dejar el ordenador como estaba: borrar_todo.bat, dentro de la carpeta cerebro-vivo que crea el instalador.

EN
1. Unzip this file into any folder.
2. Double-click instalar_cerebro.bat. If Windows warns about an "unknown publisher", it is because there is no paid
   signature: the script is plain text, you can open it and read it first.
3. The installer checks what you already have, shows you the plan and does not start until you type YES.
   To see only the plan, without installing anything: instalar_cerebro.bat -Simular
SHA-256 of the ZIP: compare it with the one published on the release page on GitHub
(PowerShell: Get-FileHash cerebro-vivo-instalador.zip). It is a patch, not a real signature.
To leave the computer as it was: borrar_todo.bat, inside the cerebro-vivo folder the installer creates.
"""


def leer(rel):
    with open(os.path.join(RAIZ, rel), "rb") as f:
        return f.read()


def contenido(version):
    """Lo que va dentro del ZIP: el .bat con saltos de Windows y el .ps1 con BOM (PowerShell 5 lo necesita para los acentos)."""
    bat = leer("instalar_cerebro.bat").replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    ps1 = leer("instalar_cerebro.ps1")
    if not ps1.startswith(b"\xef\xbb\xbf"):
        raise SystemExit("instalar_cerebro.ps1 ha perdido el BOM: PowerShell 5 leería mal los acentos.")
    leeme = LEEME.format(v=version).replace("\n", "\r\n").encode("ascii")
    return [("instalar_cerebro.bat", bat), ("instalar_cerebro.ps1", ps1), ("LEEME.txt", leeme)]


def generar(destino):
    with open(os.path.join(RAIZ, "VERSION"), encoding="utf-8") as f:
        version = f.read().strip()
    os.makedirs(destino, exist_ok=True)
    zip_ruta = os.path.join(destino, NOMBRE)
    with zipfile.ZipFile(zip_ruta, "w", zipfile.ZIP_DEFLATED) as z:
        for nombre, datos in contenido(version):
            info = zipfile.ZipInfo(nombre, FECHA)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, datos)
    with open(zip_ruta, "rb") as f:
        huella = hashlib.sha256(f.read()).hexdigest()
    with open(zip_ruta + ".sha256", "w", encoding="ascii", newline="\n") as f:
        f.write("%s  %s\n" % (huella, NOMBRE))
    return version, zip_ruta, huella


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = list(sys.argv[1:] if argv is None else argv)
    destino = os.path.abspath(args[0]) if args else os.path.join(os.path.dirname(RAIZ), "cerebro-vivo-instalador")
    version, zip_ruta, huella = generar(destino)
    print("Paquete %s: %s" % (version, zip_ruta))
    print("SHA-256: %s" % huella)
    print("Para publicarlo (solo con orden de Darwin):")
    print('  gh release create v%s "%s" "%s.sha256" --title "Cerebro Vivo %s" --notes "Instalador para Windows 10/11. SHA-256 de %s: %s"'
          % (version, zip_ruta, zip_ruta, version, NOMBRE, huella))
    return 0


if __name__ == "__main__":
    sys.exit(main())
