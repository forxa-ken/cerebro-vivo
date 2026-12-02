#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Web local del cerebro (spec 090): fase 1 (ver, buscar, medir) y fase 2 (proyectos y simulaciones).

Uso:
  python .brain/guardianes/web.py                abre la web en el navegador (solo escucha en 127.0.0.1)
  python .brain/guardianes/web.py --puerto 8765  puerto fijo (por defecto, uno libre)
  python .brain/guardianes/web.py --no-abrir     no abre el navegador; muestra la dirección
Cada arranque crea una clave al azar que va en la dirección: sin ella, ninguna petición se atiende, y una página abierta en
otra pestaña no puede leer ni mandar órdenes. Los documentos se leen solo de `.brain/` (`.md` y `decisions.log`); el árbol de
archivos de un proyecto registrado (spec 097 §16, fase B) es de solo lectura, no sale del proyecto y nunca muestra secretos. Lo único que escribe es la
lista de proyectos, la actividad de la web y, con confirmación y tras simular, instalar o actualizar un proyecto registrado
(`web_proyectos.py`). Las simulaciones no cambian ningún proyecto. No sube nada.
Solo librería estándar."""

import fnmatch
import hmac
import http.server
import json
import os
import secrets
import struct
import subprocess
import sys
import threading
import time
import urllib.parse
import webbrowser
import zlib

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
import buscar as _buscar  # noqa: E402
import web_proyectos as _capa  # noqa: E402
import web_servidor as _serv  # noqa: E402
import web_descubrir as _desc  # noqa: E402  (spec 103)
from textos import TEXTOS, idioma, tp  # noqa: E402

TOPE_DOC = 1_000_000          # un documento más grande no se sirve
TOPE_TEXTO_ESTADO = 20_000
CARPETAS = {"pendientes": ".brain/pendientes.md", "registro": ".brain/decisions.log", "decisiones": ".brain/decisions",
            "lecciones": ".brain/lecciones", "specs": ".brain/specs", "biblioteca": ".brain/biblioteca",
            "respuestas": ".brain/respuestas"}
MEDIR = {"skills": "--skills", "fabrica": "--fabrica", "ritual": "--ritual"}  # lista cerrada: nada del usuario llega al comando
HOSTS = ("127.0.0.1", "localhost")
TOPE_CUERPO = 4096         # una petición POST más grande se rechaza
TOPE_SUBIDA = 17 * 1024 * 1024  # spec 101, fase 4: solo el administrador del servidor, para subir archivos de su PC a la copia de paso
VIDA_TOKEN = 300           # segundos que vale un token de acción (de un solo uso)


def ruta_segura(raiz, rel):
    """Ruta absoluta de `rel` si es un `.md` o `decisions.log` dentro de `.brain/` (sin salir por `..` ni enlaces); si no, None."""
    if not rel or "\x00" in rel:
        return None
    rel = rel.replace("\\", "/").lstrip("/")
    if not rel.startswith(".brain/"):
        return None
    base = os.path.realpath(os.path.join(raiz, ".brain"))
    ruta = os.path.realpath(os.path.join(raiz, *rel.split("/")))
    try:
        if os.path.commonpath([base, ruta]) != base or ruta == base:
            return None
    except ValueError:
        return None
    if not (ruta.endswith(".md") or os.path.basename(ruta) == "decisions.log"):
        return None
    return ruta if os.path.isfile(ruta) else None


def leer(ruta, tope=TOPE_DOC, cortar=False):
    """Texto del archivo; si pasa de `tope`, None (o, con `cortar`, solo el final: lo último es lo que importa)."""
    grande = os.path.getsize(ruta) > tope
    if grande and not cortar:
        return None
    with open(ruta, "rb") as f:
        if grande:
            f.seek(-tope, os.SEEK_END)
        return f.read().decode("utf-8", errors="replace")


def _git(raiz, *args):
    try:
        r = subprocess.run(["git", *args], cwd=raiz, capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def estado(raiz):
    pend = ruta_segura(raiz, ".brain/pendientes.md")
    reg = ruta_segura(raiz, ".brain/decisions.log")
    texto = (leer(pend, TOPE_TEXTO_ESTADO, cortar=True) if pend else "") or ""
    ultima = ""
    if reg:
        lineas = [l for l in (leer(reg, TOPE_DOC, cortar=True) or "").splitlines() if l.strip()]
        ultima = lineas[-1] if lineas else ""
    cambios = _git(raiz, "status", "--short")
    sin_subir = _git(raiz, "rev-list", "--count", "@{u}..HEAD")
    return {"pendientes": texto, "registro": ultima,
            "sin_commitear": len(cambios.splitlines()) if cambios is not None else None,
            "sin_subir": int(sin_subir) if sin_subir and sin_subir.isdigit() else None}


def lista(raiz, carpeta):
    """Archivos `.md` de una carpeta permitida (nombre de CARPETAS), ruta relativa con /; [] si no existe."""
    rel = CARPETAS.get(carpeta)
    if not rel:
        return None
    ruta = os.path.join(raiz, *rel.split("/"))
    if os.path.isfile(ruta):
        return [rel]
    salida = []
    for base, carpetas, nombres in os.walk(ruta):
        carpetas[:] = [c for c in carpetas if c not in ("archive", "copias_arnes", "__pycache__")]
        for n in nombres:
            if n.endswith(".md"):
                salida.append(os.path.relpath(os.path.join(base, n), raiz).replace(os.sep, "/"))
    return sorted(salida)


def raiz_proyecto(raiz, p):
    """Carpeta del proyecto registrado `p` (spec 097 §16, fase C); `raiz` si `p` va vacío; None si no está registrado o no existe."""
    if not p:
        return raiz
    r = _capa._registrado(raiz, p)
    if not (r and os.path.isdir(r["ruta"])):
        return None
    _capa.marcar_uso(r["ruta"])  # servidor (spec 101, fase 1): mirar una copia también es usarla
    return os.path.realpath(r["ruta"])


def titulo_doc(ruta, defecto):
    """Primer título `# …` de un documento (solo mira el principio); si no hay, `defecto`."""
    try:
        with open(ruta, "rb") as f:
            for linea in f.read(2048).decode("utf-8", errors="replace").splitlines():
                if linea.startswith("# "):
                    return linea[2:].strip()[:120] or defecto
    except OSError:
        pass
    return defecto


def lista_titulos(raiz, carpeta):
    """Como `lista`, pero cada documento con su título y su subcarpeta: [{r, t, g}]; None si la carpeta no es de la lista."""
    rutas = lista(raiz, carpeta)
    if rutas is None:
        return None
    base = CARPETAS[carpeta]
    salida = []
    for r in rutas:
        nombre = r.rsplit("/", 1)[-1]
        sub = r[len(base) + 1:].rsplit("/", 1)[0] if r.startswith(base + "/") and "/" in r[len(base) + 1:] else ""
        salida.append({"r": r, "t": titulo_doc(os.path.join(raiz, *r.split("/")), nombre), "g": sub})
    return salida


OMITIR_ARBOL = {".git", "node_modules", "__pycache__"}
SECRETOS = (".env*", "*.pem", "*.key", "id_rsa*", "id_ed25519*", "id_ecdsa*", "id_dsa*", "credentials*", "*.token",
            "*.p12", "*.pfx", "*.keystore", "*.jks")  # regla 7: nunca se listan ni se abren, aunque sean de Darwin
TOPE_ENTRADAS = 500        # entradas por carpeta en el árbol
TOPE_ARCHIVO = 200_000     # bytes que se muestran de un archivo; el resto se corta


def es_secreto(nombre):
    n = nombre.lower()
    return any(fnmatch.fnmatchcase(n, m) for m in SECRETOS)


def ruta_en_proyecto(base, rel):
    """Ruta real de `rel` dentro de la carpeta `base` (spec 097 §16, fase B), o None si sale de ella (`..`, ruta absoluta,
    enlace o unión que apunta fuera), pasa por una carpeta omitida o es un archivo de secretos. `rel` vacío es la propia base."""
    if rel is None or "\x00" in rel or len(rel) > 1000:
        return None
    rel = rel.replace("\\", "/").strip("/")
    partes = [x for x in rel.split("/") if x not in ("", ".")] if rel else []
    if any(x == ".." or ":" in x or x.lower() in OMITIR_ARBOL or es_secreto(x) for x in partes):
        return None
    base = os.path.realpath(base)
    ruta = os.path.realpath(os.path.join(base, *partes))
    try:
        if os.path.commonpath([base, ruta]) != base:
            return None
    except ValueError:
        return None
    if ruta != base and any(x.lower() in OMITIR_ARBOL or es_secreto(x) for x in os.path.relpath(ruta, base).split(os.sep)):
        return None  # un enlace dentro del proyecto que apunta a `.git` o a un secreto tampoco vale
    return ruta


def arbol_carpeta(base, rel):
    """Lo que hay en una carpeta del proyecto, sin bajar más (se abre al pulsar): {d, carpetas, archivos, mas}; None si no vale."""
    ruta = ruta_en_proyecto(base, rel)
    if ruta is None or not os.path.isdir(ruta):
        return None
    base = os.path.realpath(base)
    carpetas, archivos, mas = [], [], False
    try:
        entradas = sorted(os.scandir(ruta), key=lambda e: e.name.lower())
    except OSError:
        entradas = []
    for e in entradas:
        if e.name.lower() in OMITIR_ARBOL or es_secreto(e.name):
            continue
        try:
            real = os.path.realpath(e.path)
            if os.path.commonpath([base, real]) != base:
                continue  # enlace que sale del proyecto: ni se lista
            carpeta = os.path.isdir(real)
            tam = 0 if carpeta else os.path.getsize(real)
        except (OSError, ValueError):
            continue
        if len(carpetas) + len(archivos) >= TOPE_ENTRADAS:
            mas = True
            break
        r = os.path.relpath(os.path.join(ruta, e.name), base).replace(os.sep, "/")
        (carpetas if carpeta else archivos).append({"n": e.name, "r": r} if carpeta else {"n": e.name, "r": r, "kb": -(-tam // 1024)})
    d = "" if ruta == base else os.path.relpath(ruta, base).replace(os.sep, "/")
    return {"d": d, "carpetas": carpetas, "archivos": archivos, "mas": mas}


def leer_archivo(base, rel):
    """Un archivo del proyecto, solo para mirar: {r, texto, binario, cortado, kb}; None si no vale. Los binarios no se abren."""
    ruta = ruta_en_proyecto(base, rel)
    if ruta is None or not os.path.isfile(ruta) or es_secreto(os.path.basename(ruta)):
        return None
    tam = os.path.getsize(ruta)
    with open(ruta, "rb") as f:
        datos = f.read(TOPE_ARCHIVO)
    binario = b"\x00" in datos[:8192]
    return {"r": os.path.relpath(ruta, os.path.realpath(base)).replace(os.sep, "/"), "kb": -(-tam // 1024),
            "binario": binario, "cortado": tam > TOPE_ARCHIVO,
            "texto": "" if binario else datos.decode("utf-8", errors="replace")}


IMAGENES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".webp": "image/webp",
            ".bmp": "image/bmp", ".ico": "image/x-icon", ".svg": "image/svg+xml"}
TOPE_IMAGEN = 10_000_000   # bytes: una imagen más grande no se abre


TOPE_PIXELES = 4096 * 4096  # un TGA más grande no se convierte (memoria acotada)


def _trozo_png(tipo, datos):
    return struct.pack(">I", len(datos)) + tipo + datos + struct.pack(">I", zlib.crc32(tipo + datos) & 0xFFFFFFFF)


def tga_a_png(datos):
    """PNG a partir de un TGA (texturas de World of Warcraft), solo con la librería estándar; None si no se entiende.
    Admite color verdadero de 24 y 32 bits y gris de 8, sin comprimir (tipos 2 y 3) o con RLE (10 y 11)."""
    if len(datos) < 18:
        return None
    largo_id, tipo_mapa, tipo = datos[0], datos[1], datos[2]
    ancho, alto = struct.unpack("<HH", datos[12:16])
    bits, desc = datos[16], datos[17]
    gris = tipo in (3, 11)
    if tipo_mapa != 0 or tipo not in (2, 3, 10, 11) or not ancho or not alto or ancho * alto > TOPE_PIXELES:
        return None
    if (gris and bits != 8) or (not gris and bits not in (24, 32)):
        return None
    bpp, n = bits // 8, ancho * alto * bits // 8
    i = 18 + largo_id
    if tipo in (2, 3):
        px = datos[i:i + n]
    else:  # RLE: cada paquete repite un píxel o trae varios seguidos
        sal = bytearray()
        while len(sal) < n:
            if i >= len(datos):
                return None
            c = datos[i]
            i += 1
            k = (c & 0x7F) + 1
            if c & 0x80:
                sal += datos[i:i + bpp] * k
                i += bpp
            else:
                sal += datos[i:i + k * bpp]
                i += k * bpp
        px = bytes(sal[:n])
    if len(px) < n:
        return None
    if gris:
        color, canales = 0, 1
    else:  # el TGA guarda BGR(A); el PNG quiere RGB(A)
        canales = bpp
        color = 6 if bpp == 4 else 2
        b = bytearray(px)
        b[0::bpp], b[2::bpp] = px[2::bpp], px[0::bpp]
        if bpp == 4 and not (desc & 0x0F):  # sin bits de transparencia declarados: opaco
            b[3::4] = b"\xff" * (ancho * alto)
        px = bytes(b)
    return _png(ancho, alto, color, canales, px, abajo_arriba=not desc & 0x20)  # por defecto el TGA va de abajo arriba


def _png(ancho, alto, color, canales, px, abajo_arriba=False):
    """PNG de 8 bits por canal a partir de los píxeles en filas (color 0 gris, 2 RGB, 6 RGBA)."""
    paso = ancho * canales
    filas = range(alto - 1, -1, -1) if abajo_arriba else range(alto)
    crudo = b"".join(b"\x00" + px[f * paso:(f + 1) * paso] for f in filas)
    return (b"\x89PNG\r\n\x1a\n" + _trozo_png(b"IHDR", struct.pack(">IIBBBBB", ancho, alto, 8, color, 0, 0, 0))
            + _trozo_png(b"IDAT", zlib.compress(crudo, 6)) + _trozo_png(b"IEND", b""))


def _rgb565(c):
    r, g, b = (c >> 11) & 31, (c >> 5) & 63, c & 31
    return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))


def _dxt(datos, ancho, alto, modo):
    """RGBA de una textura DXT1 (modo 1, con transparencia de 1 bit), DXT3 (3) o DXT5 (5); None si faltan datos."""
    tam_bloque = 8 if modo == 1 else 16
    bx, by = (ancho + 3) // 4, (alto + 3) // 4
    if len(datos) < bx * by * tam_bloque:
        return None
    sal = bytearray(ancho * alto * 4)
    i = 0
    for y0 in range(0, alto, 4):
        for x0 in range(0, ancho, 4):
            alfas = None
            if modo == 3:  # 16 alfas explícitos de 4 bits
                v = int.from_bytes(datos[i:i + 8], "little")
                alfas = [((v >> (4 * k)) & 15) * 17 for k in range(16)]
                i += 8
            elif modo == 5:  # dos alfas de referencia y 16 índices de 3 bits
                a0, a1 = datos[i], datos[i + 1]
                if a0 > a1:
                    tabla = [a0, a1] + [((7 - k) * a0 + k * a1) // 7 for k in range(1, 7)]
                else:
                    tabla = [a0, a1] + [((5 - k) * a0 + k * a1) // 5 for k in range(1, 5)] + [0, 255]
                v = int.from_bytes(datos[i + 2:i + 8], "little")
                alfas = [tabla[(v >> (3 * k)) & 7] for k in range(16)]
                i += 8
            c0, c1 = struct.unpack_from("<HH", datos, i)
            r0, r1 = _rgb565(c0), _rgb565(c1)
            if c0 > c1 or modo != 1:
                colores = [r0 + (255,), r1 + (255,), tuple((2 * a + b) // 3 for a, b in zip(r0, r1)) + (255,),
                           tuple((a + 2 * b) // 3 for a, b in zip(r0, r1)) + (255,)]
            else:
                colores = [r0 + (255,), r1 + (255,), tuple((a + b) // 2 for a, b in zip(r0, r1)) + (255,), (0, 0, 0, 0)]
            ind = int.from_bytes(datos[i + 4:i + 8], "little")
            i += 8
            for k in range(16):
                x, y = x0 + (k & 3), y0 + (k >> 2)
                if x < ancho and y < alto:
                    c = colores[(ind >> (2 * k)) & 3]
                    o = (y * ancho + x) * 4
                    sal[o:o + 4] = bytes((c[0], c[1], c[2], alfas[k] if alfas else c[3]))
    return sal


def blp_a_png(datos):
    """PNG a partir de un BLP2 (texturas de World of Warcraft), solo con la librería estándar; None si no se entiende.
    Solo la imagen principal (sin las reducidas). Admite DXT1, DXT3 y DXT5, paleta de 256 colores y BGRA sin comprimir."""
    if len(datos) < 1172 or datos[:4] != b"BLP2":
        return None
    compresion, bits_alfa, tipo_alfa = datos[8], datos[9], datos[10]
    ancho, alto = struct.unpack_from("<II", datos, 12)
    inicio, largo = struct.unpack_from("<I", datos, 20)[0], struct.unpack_from("<I", datos, 84)[0]
    if not ancho or not alto or ancho * alto > TOPE_PIXELES or inicio < 1172 or inicio + largo > len(datos):
        return None
    img, n = datos[inicio:inicio + largo], ancho * alto
    if compresion == 2:
        rgba = _dxt(img, ancho, alto, 5 if tipo_alfa == 7 else (3 if bits_alfa > 1 else 1))
    elif compresion == 3:  # BGRA sin comprimir
        if len(img) < n * 4:
            return None
        rgba = bytearray(img[:n * 4])
        rgba[0::4], rgba[2::4] = img[2:n * 4:4], img[0:n * 4:4]
    elif compresion == 1:  # índices a una paleta BGRA de 256 colores y, aparte, el alfa
        paleta = datos[148:1172]
        if len(img) < n or bits_alfa not in (0, 1, 4, 8) or len(img) < n + (n * bits_alfa + 7) // 8:
            return None
        tabla = [bytes((paleta[4 * k + 2], paleta[4 * k + 1], paleta[4 * k], 255)) for k in range(256)]
        rgba = bytearray(b"".join(tabla[x] for x in img[:n]))
        if bits_alfa:
            alfa = img[n:]
            for k in range(n):
                if bits_alfa == 8:
                    a = alfa[k]
                elif bits_alfa == 4:
                    a = ((alfa[k >> 1] >> (4 * (k & 1))) & 15) * 17
                else:
                    a = 255 if (alfa[k >> 3] >> (k & 7)) & 1 else 0
                rgba[4 * k + 3] = a
    else:
        return None
    return None if rgba is None else _png(ancho, alto, 6, 4, bytes(rgba))


def leer_imagen(base, rel):
    """Bytes de una imagen del proyecto (extensión de la lista y hasta TOPE_IMAGEN), solo para mirar; None si no vale.
    Un `.tga` se entrega convertido a PNG. Se sirve como descarga (`octet-stream`): la página la pinta en un <img> desde
    un blob, donde un SVG no ejecuta nada."""
    ruta = ruta_en_proyecto(base, rel)
    ext = os.path.splitext(ruta or "")[1].lower()
    if ruta is None or not os.path.isfile(ruta) or (ext not in IMAGENES and ext not in CONVERTIR):
        return None
    if os.path.getsize(ruta) > TOPE_IMAGEN:
        return None
    with open(ruta, "rb") as f:
        datos = f.read(TOPE_IMAGEN + 1)
    return CONVERTIR[ext](datos) if ext in CONVERTIR else datos


CONVERTIR = {".tga": tga_a_png, ".blp": blp_a_png}  # texturas que el navegador no sabe pintar: se entregan en PNG


def medir(raiz, que):
    """Salida de `medir.py` con una opción de la lista cerrada; None si `que` no está en la lista."""
    opcion = MEDIR.get(que)
    if not opcion:
        return None
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    try:
        r = subprocess.run([sys.executable, os.path.join(AQUI, "medir.py"), opcion], cwd=raiz, capture_output=True,
                           text=True, encoding="utf-8", errors="replace", timeout=120, env=env)
        return (r.stdout or "") + (r.stderr or "")
    except (OSError, subprocess.SubprocessError) as e:
        return "%s: %s" % (type(e).__name__, e)


def textos_web():
    return {k: v for k, v in TEXTOS[idioma()].items() if k.startswith("web_")}


PAGINA = """<!doctype html><html lang="%(lang)s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cerebro Vivo</title><style>
:root{--f:#f6f6f2;--t:#1d1d1b;--c:#fff;--b:#d9d8d0;--a:#2f5d50}
@media(prefers-color-scheme:dark){:root{--f:#161715;--t:#e8e8e2;--c:#202220;--b:#34372f;--a:#7fc4ad}}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,sans-serif;background:var(--f);color:var(--t)}
header{padding:12px 16px;border-bottom:1px solid var(--b);display:flex;gap:12px;flex-wrap:wrap;align-items:center}
h1{font-size:17px;margin:0}nav{display:flex;gap:6px;flex-wrap:wrap}
button,input{font:inherit;color:inherit;background:var(--c);border:1px solid var(--b);border-radius:6px;padding:6px 10px}
button{cursor:pointer;box-shadow:0 3px 0 var(--b);transition:transform .06s,box-shadow .06s,background .15s}
button:hover{border-color:var(--a);box-shadow:0 3px 0 var(--a)}
button:active{transform:translateY(3px);box-shadow:none;background:var(--a);color:var(--f)}
button:disabled{opacity:.5;cursor:wait;box-shadow:none}
button.on{background:var(--a);color:var(--f);border-color:var(--a)}button.on:active{filter:brightness(.85)}
#vel{position:fixed;inset:0;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;z-index:10;padding:12px}
#caja{background:var(--c);border:1px solid var(--b);border-radius:10px;padding:16px;width:min(640px,100vw);max-height:92vh;display:flex;flex-direction:column;gap:10px}
#caja .lista{overflow:auto;border:1px solid var(--b);border-radius:6px;min-height:120px;max-height:45vh}
#caja .barra{display:flex;gap:8px;flex-wrap:wrap}#caja .ruta{font-weight:600;overflow-wrap:anywhere}
.pb{height:8px;background:var(--b);border-radius:4px;overflow:hidden;margin:4px 0 8px}.pb i{display:block;height:100%%;background:var(--a);transition:width .3s}
.fila{padding:10px 12px;border-bottom:1px solid var(--b);cursor:pointer}.fila:hover{background:var(--f)}.fila:active{background:var(--a);color:var(--f)}
#aviso{position:fixed;left:16px;right:16px;bottom:16px;max-width:560px;margin:auto;background:var(--a);color:var(--f);padding:10px 14px;border-radius:8px;z-index:20;overflow-wrap:anywhere;font-weight:600}
main{display:grid;grid-template-columns:minmax(180px,250px) minmax(180px,260px) 1fr;gap:12px;padding:12px 16px}
main.cerebro{grid-template-columns:minmax(200px,280px) 1fr}main.cerebro #lado{display:none}
@media(max-width:700px){main,main.cerebro{grid-template-columns:1fr}}
aside,section{background:var(--c);border:1px solid var(--b);border-radius:8px;padding:12px;overflow:auto;max-height:80vh}
aside a{display:block;padding:3px 0;color:var(--a);cursor:pointer;overflow-wrap:break-word}
pre{white-space:pre-wrap;word-break:break-word;margin:0;font:13px/1.5 ui-monospace,Consolas,monospace}
.m{opacity:.7;font-size:13px}
.tabs{display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px}aside input,aside select{width:100%%;margin:6px 0}
.g{font-size:12px;opacity:.7;margin:12px 0 2px;text-transform:uppercase;letter-spacing:.04em}aside a{line-height:1.35;padding:4px 0}
#pri button{font-size:16px;padding:7px 18px;font-weight:600}
#modos{padding:8px 16px;border-bottom:1px solid var(--b)}#franja{padding:8px 16px;font-weight:600;border-bottom:1px solid var(--b)}#franja:empty{display:none}
aside a.sel{font-weight:700;text-decoration:underline}.hijos{margin-left:12px;padding-left:8px;border-left:1px solid var(--b)}
aside input[type=search]{margin:0 0 8px}aside strong{display:block;margin:6px 0}section a{color:var(--a);cursor:pointer}
.md{max-width:88ch;line-height:1.65}.md h1{font-size:22px;margin:0 0 12px}.md h2{font-size:18px;margin:22px 0 8px;border-bottom:1px solid var(--b);padding-bottom:4px}
.md h3{font-size:16px;margin:18px 0 6px}.md h4,.md h5,.md h6{font-size:15px;margin:14px 0 4px}.md p{margin:8px 0}
.md ul,.md ol{margin:6px 0;padding-left:22px}.md li{margin:3px 0}.md blockquote{margin:8px 0;padding:2px 12px;border-left:3px solid var(--a);opacity:.85}
.md code{font:13px ui-monospace,Consolas,monospace;background:var(--f);border:1px solid var(--b);border-radius:4px;padding:0 4px}
.md pre{background:var(--f);border:1px solid var(--b);border-radius:6px;padding:10px;overflow:auto}.md pre code{border:0;padding:0;background:none}
.md table{border-collapse:collapse;margin:10px 0;display:block;overflow:auto}.md th,.md td{border:1px solid var(--b);padding:5px 9px;text-align:left;vertical-align:top}
.md th{background:var(--f)}.md hr{border:0;border-top:1px solid var(--b);margin:16px 0}.md a{color:var(--a)}
</style></head><body>
<header><h1>Cerebro Vivo</h1><span class="m" id="ro"></span><span id="dev" style="margin-left:auto"></span><!--SALIR--></header>
<div id="modos"><nav id="pri"></nav></div><div id="franja"></div>
<main class="cerebro"><aside id="ind"></aside><aside id="lado"></aside><section id="cuerpo"></section></main>
<script>
const K=new URLSearchParams(location.search).get('k')||'';let T={};
async function api(p){const r=await fetch(p,{headers:{'X-Clave':K}});if(!r.ok){let m=T.web_error||'error';try{m=(await r.clone().json()).error||m}catch(e){}throw new Error(m)}return r}
const $=id=>document.getElementById(id);
function limpia(n){while(n.firstChild)n.removeChild(n.firstChild)}
function pre(txt){const p=document.createElement('pre');p.textContent=txt;limpia($('cuerpo'));$('cuerpo').appendChild(p);$('cuerpo').scrollIntoView()}
function marca(id){document.querySelectorAll('aside a:not(.pr)').forEach(a=>a.classList.toggle('sel',a.dataset.id===id))}
function marcaProy(r){document.querySelectorAll('aside a.pr').forEach(a=>a.classList.toggle('sel',a.dataset.ruta===r))}
function enlace(txt,fn){const a=document.createElement('a');a.textContent=txt;a.onclick=fn;return a}
function nodo(txt,id,fn){const a=enlace(txt,fn);a.dataset.id=id;return a}
function carp(txt,cargar){const d=el('div'),a=enlace('▸ '+txt,null),h=el('div');h.className='hijos';h.style.display='none';let hecho=false;
 a.onclick=async()=>{const ab=h.style.display==='none';h.style.display=ab?'block':'none';a.textContent=(ab?'▾ ':'▸ ')+txt;
  if(ab&&!hecho){hecho=true;h.textContent=T.web_cargando;try{const n=await cargar();limpia(h);n.forEach(x=>h.appendChild(x));if(!n.length)h.appendChild(el('div',T.web_vacio)).className='m'}catch(x){hecho=false;h.textContent=x.message}}};
 d.className='cp';d.abierta=()=>h.style.display!=='none';d.abre=async()=>{if(!d.abierta())await a.onclick()};
 d.cierra=()=>{if(d.abierta()){h.style.display='none';a.textContent='▸ '+txt}};
 d.appendChild(a);d.appendChild(h);return d}
// v1.87.0: desplegar y replegar todo el árbol de la columna; el árbol de archivos se carga por carpetas, así que se abre por tandas con tope
const TOPE_DESPLEGAR=200;
async function desplegar(cont,aviso){let n=0;aviso.textContent='';
 for(;;){const t=[...cont.querySelectorAll('.cp')].filter(x=>!x.abierta());if(!t.length)return;
  if(n>=TOPE_DESPLEGAR){aviso.textContent=T.web_desplegar_tope;return}
  const lote=t.slice(0,TOPE_DESPLEGAR-n);n+=lote.length;await Promise.all(lote.map(x=>x.abre()))}}
function plegado(cont){const b=el('div'),av=el('div');b.className='m';av.className='m';
 const x=enlace(T.web_desplegar,()=>desplegar(cont,av)),y=enlace(T.web_replegar,()=>{av.textContent='';cont.querySelectorAll('.cp').forEach(c=>c.cierra())});
 x.style.display=y.style.display='inline';y.style.marginLeft='12px';b.appendChild(x);b.appendChild(y);cont.appendChild(b);cont.appendChild(av)}
async function hijosDe(c){const l=await (await api('/api/lista?c='+c+'&t=1'+qp())).json();const out=[],gr={};
 l.forEach(x=>{const f=nodo(x.t,x.r,()=>doc(x.r));f.title=x.r.replace('.brain/','');
  if(x.g){let k=gr[x.g];if(!k){k=gr[x.g]=[];out.push(carp(x.g.replace(/\\//g,' / '),async()=>k))}k.push(f)}else out.push(f)});return out}
function arbol(cont){cont.appendChild(nodo(T.web_inicio,'inicio',inicio));
 ['decisiones','lecciones','specs','biblioteca','respuestas'].forEach(c=>cont.appendChild(carp(T['web_c_'+c],()=>hijosDe(c))));
 if(modo==='cerebro')cont.appendChild(carp(T.web_medir,async()=>['skills','fabrica','ritual'].map(n=>nodo(T['web_medir_'+n],'medir-'+n,()=>medir(n)))))}
function buscador(cont){const f=document.createElement('input');f.type='search';f.placeholder=T.web_buscar;f.onkeydown=e=>{if(e.key==='Enter')buscar(f.value)};cont.appendChild(f)}
let P='';
const qp=()=>P?'&p='+encodeURIComponent(P):'';
function mostrar(n){limpia($('cuerpo'));$('cuerpo').appendChild(n);$('cuerpo').scrollTop=0;$('cuerpo').scrollIntoView()}
const RI=/(\\*\\*[^*]+\\*\\*|`[^`]+`|\\[[^\\]]+\\]\\([^)]+\\))/;
function inl(p,t){t.split(RI).forEach(x=>{if(!x)return;
 if(x.length>4&&x.slice(0,2)==='**'&&x.slice(-2)==='**'){p.appendChild(el('strong',x.slice(2,-2)))}
 else if(x.length>2&&x[0]==='`'&&x.slice(-1)==='`'){p.appendChild(el('code',x.slice(1,-1)))}
 else if(x[0]==='['&&x.indexOf('](')>0){const k=x.lastIndexOf('](');const u=x.slice(k+2,-1).trim();
  if(u.indexOf('https://')===0){const a=el('a',x.slice(1,k));a.href=u;a.target='_blank';a.rel='noopener noreferrer';p.appendChild(a)}else p.appendChild(el('span',x.slice(1,k)))}
 else p.appendChild(document.createTextNode(x))})}
function md(txt){const c=el('div');c.className='md';const L=txt.split(/\\r?\\n/);let i=0;  // los .md con saltos de línea de Windows (CRLF) colgaban la página: el título no casaba y el bucle no avanzaba
 const cel=s=>s.trim().replace(/^\\||\\|$/g,'').split('|').map(z=>z.trim());
 const sep=s=>/^\\s*\\|?\\s*:?-{2,}:?\\s*(\\|\\s*:?-{2,}:?\\s*)*\\|?\\s*$/.test(s);
 const esp=s=>/^(\\s*)([-*]|\\d+\\.)\\s+/.test(s);
 while(i<L.length){const l=L[i];
  if(!l.trim()){i++;continue}
  if(l.trim().slice(0,3)==='```'){const b=[];i++;while(i<L.length&&L[i].trim().slice(0,3)!=='```'){b.push(L[i]);i++}i++;const pr=el('pre'),co=el('code',b.join('\\n'));pr.appendChild(co);c.appendChild(pr);continue}
  const h=/^(#{1,6})\\s+(.*)$/.exec(l);if(h){const e=el('h'+h[1].length);inl(e,h[2]);c.appendChild(e);i++;continue}
  if(/^\\s*(-{3,}|\\*{3,})\\s*$/.test(l)){c.appendChild(el('hr'));i++;continue}
  if(l.indexOf('|')>=0&&i+1<L.length&&sep(L[i+1])){const t=el('table'),th=el('thead'),tb=el('tbody'),r0=el('tr');cel(l).forEach(z=>{const d=el('th');inl(d,z);r0.appendChild(d)});th.appendChild(r0);i+=2;
   while(i<L.length&&L[i].indexOf('|')>=0&&L[i].trim()){const r=el('tr');cel(L[i]).forEach(z=>{const d=el('td');inl(d,z);r.appendChild(d)});tb.appendChild(r);i++}
   t.appendChild(th);t.appendChild(tb);c.appendChild(t);continue}
  if(esp(l)){const ord=/^\\s*\\d+\\./.test(l),u=el(ord?'ol':'ul');while(i<L.length&&esp(L[i])){const m=/^(\\s*)([-*]|\\d+\\.)\\s+(.*)$/.exec(L[i]);const li=el('li');inl(li,m[3]);li.style.marginLeft=(Math.min(Math.floor(m[1].length/2),4)*16)+'px';u.appendChild(li);i++}c.appendChild(u);continue}
  if(l.trim()[0]==='>'){const b=el('blockquote'),t=[];while(i<L.length&&L[i].trim()[0]==='>'){t.push(L[i].trim().replace(/^>\\s?/,''));i++}inl(b,t.join(' '));c.appendChild(b);continue}
  const t=[];while(i<L.length&&L[i].trim()&&!/^(#{1,6}\\s|```)/.test(L[i].trim())&&!esp(L[i])&&L[i].trim()[0]!=='>'&&!(L[i].indexOf('|')>=0&&i+1<L.length&&sep(L[i+1]))){t.push(L[i].trim());i++}
  if(!t.length){t.push(l.trim());i++}  // red de seguridad: cada vuelta consume al menos una línea, pase lo que pase
  const p=el('p');inl(p,t.join(' '));c.appendChild(p)}
 return c}
async function doc(r){marca(r);try{const t=await (await api('/api/doc?r='+encodeURIComponent(r)+qp())).text();if(/\\.md$/.test(r))mostrar(md(t));else pre(t)}catch(e){pre(e.message)}}
async function inicio(){marca('inicio');try{const e=await (await api('/api/estado?'+qp().slice(1))).json();
 if(P&&!e.pendientes&&!e.registro){pre(T.web_sin_brain);return}
 const L=['## '+T.web_pendientes,'',e.pendientes,'','## '+T.web_registro,'',e.registro,'','## Git',''];
 if(e.sin_commitear!==null)L.push('- '+T.web_sin_commitear+' **'+e.sin_commitear+'**');
 if(e.sin_subir!==null)L.push('- '+T.web_sin_subir+' **'+e.sin_subir+'**');mostrar(md(L.join('\\n')))}catch(x){pre(x.message)}}
async function buscar(q){if(!q.trim())return;marca('');pre(T.web_cargando);try{
 const l=await (await api('/api/buscar?q='+encodeURIComponent(q)+qp())).json();
 if(!l.length){pre(T.web_sin_resultados);return}
 const d=el('div');l.forEach(r=>{const a=enlace(r.titulo,()=>doc(r.archivo));a.style.display='block';a.title=r.archivo.replace('.brain/','');d.appendChild(a);d.appendChild(el('div',r.archivo.replace('.brain/',''))).className='m'});
 mostrar(d)}catch(x){pre(x.message)}}
async function medir(q){marca('medir-'+q);
 pre(T.web_cargando+' '+T['web_medir_'+q]);try{pre((P?T.web_medir_solo_cerebro+'\\n\\n':'')+await (await api('/api/medir?q='+q)).text())}catch(x){pre(x.message)}}
let modo='cerebro',PROY=null;
function barra(){const ind=$('ind'),lado=$('lado');limpia(lado);document.querySelector('main').className=modo;$('franja').textContent=modo==='proyectos'?T.web_proy_mios:'';
 if(modo==='cerebro'){limpia(ind);plegado(ind);buscador(ind);arbol(ind)}
 else if(PROY){plegado(lado);buscador(lado);lado.appendChild(el('strong',PROY.nombre));lado.appendChild(nodo(T.web_proy_sub,'ficha',()=>ficha(PROY,'resumen')));arbol(lado);
  lado.appendChild(carp(T.web_arbol,()=>hijosArbol('')))}}
async function hijosArbol(d){const j=await (await api('/api/arbol?d='+encodeURIComponent(d)+qp())).json();
 const out=j.carpetas.map(c=>carp(c.n,()=>hijosArbol(c.r)));
 j.archivos.forEach(f=>{const a=nodo(f.n,'f:'+f.r,()=>verArchivo(f.r));a.title=f.r+' · '+tam(f.kb);out.push(a)});
 if(j.mas){const m=el('div',T.web_arbol_mas);m.className='m';out.push(m)}return out}
const TI={png:'image/png',jpg:'image/jpeg',jpeg:'image/jpeg',gif:'image/gif',webp:'image/webp',bmp:'image/bmp',ico:'image/x-icon',svg:'image/svg+xml',tga:'image/png',blp:'image/png'};let IMG='';
async function verImagen(r,ti){try{const b=await (await api('/api/imagen?r='+encodeURIComponent(r)+qp())).arrayBuffer();
 if(IMG)URL.revokeObjectURL(IMG);IMG=URL.createObjectURL(new Blob([b],{type:ti}));
 const d=el('div');d.appendChild(el('div',r+' · '+tam(Math.ceil(b.byteLength/1024)))).className='m';
 const i=el('img');i.src=IMG;i.alt=r;i.style.cssText='display:block;max-width:100%%;height:auto;margin-top:10px;background:var(--f);border:1px solid var(--b);border-radius:6px';
 i.onerror=()=>pre(r+'\\n\\n'+T.web_imagen_rota);d.appendChild(i);mostrar(d)}catch(x){pre(r+'\\n\\n'+T.web_imagen_no)}}
async function verArchivo(r){marca('f:'+r);pre(T.web_cargando);const ti=TI[(r.split('.').pop()||'').toLowerCase()];if(ti){verImagen(r,ti);return}try{const j=await (await api('/api/archivo?r='+encodeURIComponent(r)+qp())).json();
 if(j.binario){pre(r+'\\n\\n'+T.web_arbol_binario.replace('SS',tam(j.kb)));return}
 const aviso=j.cortado?T.web_arbol_cortado.replace('SS',tam(j.kb)):'';
 if(/\\.md$/i.test(r)){const n=md(j.texto);if(aviso)n.insertBefore(el('p',aviso),n.firstChild);mostrar(n)}else pre((aviso?aviso+'\\n\\n':'')+r+'\\n\\n'+j.texto)}catch(x){pre(x.message)}}
function pestana(m){modo=m;PROY=null;P='';document.querySelectorAll('#pri button').forEach(b=>b.classList.toggle('on',b.dataset.id===m));barra();if(m==='cerebro')inicio();else proyectos()}
function entrar(p){PROY=p;P=p.ruta;barra();marcaProy(p.ruta);ficha(p,'resumen')}
function el(t,txt,fn){const e=document.createElement(t);if(txt!==undefined)e.textContent=txt;if(fn)e.onclick=fn;return e}
async function post(a,d){const t=await (await api('/api/token?a='+a)).json();d.accion=a;d.token=t.token;
 const r=await fetch('/api/accion',{method:'POST',headers:{'X-Clave':K,'Content-Type':'application/json'},body:JSON.stringify(d)});
 let j={};try{j=await r.json()}catch(e){}if(!r.ok)throw new Error(j.error||T.web_error);return j}
function panel(p,tab){const c=$('cuerpo');limpia(c);const b=el('div');b.className='tabs';
 [['resumen',T.web_t_resumen],['pendientes',T.web_t_pendientes],['actualizar',T.web_t_actualizar],['instalar',T.web_t_instalar],['tareas',T.web_t_tareas]].concat(SERV?[['pc',T.web_t_pc]]:[]).forEach(x=>{const k=el('button',x[1],()=>ficha(p,x[0]));if(x[0]===tab)k.classList.add('on');b.appendChild(k)});
 c.appendChild(b);return c}
async function simular(p,a,d,salida){salida.textContent=T.web_cargando;d.ruta=p.ruta;try{salida.textContent=(await post(a,d)).texto}catch(x){salida.textContent=x.message}}
async function real(p,a,d,salida,msg){if(!confirm(msg+'\\n\\n'+p.ruta))return;salida.textContent=T.web_cargando;d.ruta=p.ruta;try{salida.textContent=(await post(a,d)).texto}catch(x){salida.textContent=x.message}}
async function tarea(p,a,d,salida,msg){if(!confirm(msg+'\\n\\n'+p.ruta))return;salida.textContent=T.web_cargando;d.ruta=p.ruta;
 let id;try{id=(await post(a,d)).id}catch(x){salida.textContent=x.message;return}
 const parar=el('button',T.web_tarea_parar,async()=>{try{await post('parar_tarea',{id:id})}catch(x){}});salida.parentNode.insertBefore(parar,salida);
 for(;;){await new Promise(r=>setTimeout(r,1000));let e;try{e=await (await api('/api/tarea?id='+id)).json()}catch(x){salida.textContent=x.message;break}
  salida.textContent=T['web_tarea_estado_'+e.estado]+'\\n\\n'+e.salida;if(e.estado!=='corriendo')break}
 parar.remove()}
function tareas(p,c,s){c.appendChild(el('button',T.web_tarea_pruebas,()=>tarea(p,'tarea_pruebas',{},s,T.web_confirma_tarea)));
 c.appendChild(el('button',T.web_tarea_auditor,()=>tarea(p,'tarea_auditor',{},s,T.web_confirma_tarea)));
 const ch=el('input');ch.placeholder=T.web_tarea_chat;const tx=el('input');tx.placeholder=T.web_tarea_texto;tx.style.width='100%%';
 c.appendChild(el('div'));c.appendChild(ch);c.appendChild(tx);
 c.appendChild(el('button',T.web_tarea_cerrar,()=>{if(!ch.value.trim()||!tx.value.trim())return;tarea(p,'tarea_cerrar',{chat:ch.value,texto:tx.value},s,T.web_confirma_cerrar+'\\n'+ch.value+' | '+tx.value)}));
 s.textContent=T.web_simular_ayuda}
function ficha(p,tab){marca('ficha');const c=panel(p,tab);const s=el('pre');
 if(tab==='resumen')s.textContent=[p.nombre,SERV?T.web_copia_en+' '+p.ruta:p.ruta,'',T.web_version+' '+(p.version||T.web_sin_arnes),T.web_nivel+' '+(p.nivel||'-'),T.web_version_repo+' '+p.version_repo,p.atrasado?T.web_atrasado:T.web_al_dia].join('\\n')+(p.existe?'':'\\n'+T.web_err_no_existe)
  +(p.copia?'\\n\\n'+(p.copia.guarda_algo?T.web_copia_guarda:T.web_copia_horas.replace('%%s',p.copia.horas)):'');
 else if(tab==='pendientes')s.textContent=p.pendientes||T.web_sin_pendientes;
 else if(tab==='tareas')tareas(p,c,s);
 else if(tab==='pc')pestanaPC(p,c,s);
 else if(tab==='actualizar'){c.appendChild(el('button',T.web_simular,()=>simular(p,'simular_actualizar',{},s)));
  c.appendChild(el('button',T.web_real_actualizar,()=>real(p,'actualizar_real',{},s,T.web_confirma_actualizar)));s.textContent=T.web_simular_ayuda}
 else{const n=el('select');['ligero','medio','completo'].forEach(v=>{const o=el('option',v);o.value=v;n.appendChild(o)});n.value='completo';n.style.width='auto';c.appendChild(n);
  c.appendChild(el('button',T.web_simular,()=>simular(p,'simular_instalar',{nivel:n.value},s)));
  c.appendChild(el('button',T.web_real_instalar,()=>real(p,'instalar_real',{nivel:n.value},s,T.web_confirma_instalar)));s.textContent=T.web_simular_ayuda}
 c.appendChild(s)}
function aviso(txt){let a=$('aviso');if(!a){a=el('div');a.id='aviso';document.body.appendChild(a)}a.textContent=txt;a.style.display='block';clearTimeout(a.t);a.t=setTimeout(()=>{a.style.display='none'},6000)}
function ventana(){const v=el('div');v.id='vel';const c=el('div');c.id='caja';v.appendChild(c);document.body.appendChild(v);
 const cerrar=()=>{v.remove();document.removeEventListener('keydown',tecla)};const tecla=e=>{if(e.key==='Escape')cerrar()};
 document.addEventListener('keydown',tecla);v.onclick=e=>{if(e.target===v)cerrar()};return {c:c,cerrar:cerrar}}
function previa(repo){const w=ventana(),c=w.c;
 async function ir(ruta){limpia(c);c.appendChild(el('strong',T.web_prev_titulo+' '+repo));const ay=el('div',T.web_prev_ayuda);ay.className='m';c.appendChild(ay);
  const cg=el('div',T.web_prev_cargando);c.appendChild(cg);let j;
  try{j=await post('github_contenido',{repo:repo,ruta:ruta})}catch(x){cg.textContent=x.message;const b=el('div');b.className='barra';if(ruta)b.appendChild(el('button',T.web_prev_raiz,()=>ir('')));b.appendChild(el('button',T.web_prev_cerrar,w.cerrar));c.appendChild(b);return}
  cg.remove();const r=el('div',j.ruta||T.web_prev_raiz);r.className='ruta';c.appendChild(r);
  const t=el('div');t.className='barra';if(j.padre!==null)t.appendChild(el('button',T.web_prev_subir,()=>ir(j.padre)));c.appendChild(t);
  const l=el('div');l.className='lista';j.items.forEach(f=>{const dir=f.tipo==='dir';
   const x=el('div',(dir?'\U0001F4C1 ':'\U0001F4C4 ')+f.nombre+(dir?'':' · '+tam(f.kb)),dir?()=>ir(j.ruta?j.ruta+'/'+f.nombre:f.nombre):undefined);x.className='fila'+(dir?'':' m');l.appendChild(x)});
  if(!j.items.length){const m=el('div',T.web_prev_vacia);m.className='fila m';l.appendChild(m)}c.appendChild(l);
  if(j.mas)c.appendChild(el('div',T.web_prev_mas)).className='m';
  const p=el('div');p.className='barra';p.appendChild(el('button',T.web_prev_cerrar,w.cerrar));c.appendChild(p)}
 ir('')}
function conVer(a,r){const d=el('div');a.style.display='inline';d.appendChild(a);const v=enlace(T.web_prev_ver,()=>previa(r.nombre));v.style.display='inline';v.style.fontSize='12px';v.style.marginLeft='10px';d.appendChild(v);return d}
function examinar(campo){return el('button',T.web_examinar,()=>selector(campo))}
function selector(campo){const v=el('div');v.id='vel';const c=el('div');c.id='caja';v.appendChild(c);document.body.appendChild(v);
 const cerrar=()=>{v.remove();document.removeEventListener('keydown',tecla)};const tecla=e=>{if(e.key==='Escape')cerrar()};
 document.addEventListener('keydown',tecla);v.onclick=e=>{if(e.target===v)cerrar()};
 async function ir(datos){limpia(c);c.appendChild(el('strong',T.web_sel_titulo));const ay=el('div',T.web_sel_ayuda);ay.className='m';c.appendChild(ay);
  let j;try{j=await post('listar_carpetas',datos)}catch(x){c.appendChild(el('div',x.message));const b=el('div');b.className='barra';b.appendChild(el('button',T.web_sel_unidades,()=>ir({unidades:true})));b.appendChild(el('button',T.web_sel_cancelar,cerrar));c.appendChild(b);return}
  const e=el('div');e.appendChild(el('span',T.web_sel_estas+' '));const r=el('span',j.ruta||T.web_sel_unidades);r.className='ruta';e.appendChild(r);c.appendChild(e);
  const t=el('div');t.className='barra';if(j.ruta)t.appendChild(el('button',T.web_sel_subir,()=>ir(j.padre?{ruta:j.padre}:{unidades:true})));if(j.ruta)t.appendChild(el('button',T.web_sel_unidades,()=>ir({unidades:true})));c.appendChild(t);
  const l=el('div');l.className='lista';j.carpetas.forEach(f=>{const x=el('div','\U0001F4C1 '+f.nombre,()=>ir({ruta:f.ruta}));x.className='fila';l.appendChild(x)});
  if(!j.carpetas.length){const m=el('div',T.web_sel_vacia);m.className='fila m';l.appendChild(m)}c.appendChild(l);
  if(j.mas)c.appendChild(el('div',T.web_sel_mas)).className='m';
  const p=el('div');p.className='barra';const ok=el('button',T.web_sel_elegir,()=>{campo.value=j.ruta;cerrar()});ok.className='on';if(!j.ruta)ok.disabled=true;p.appendChild(ok);p.appendChild(el('button',T.web_sel_cancelar,cerrar));c.appendChild(p)}
 ir({ruta:campo.value.trim()})}
let origen='disco';
async function proyectos(){const ind=$('ind');limpia(ind);limpia($('lado'));PROY=null;P='';
 const bs=el('div');bs.className='tabs';[['disco',SERV?T.web_en_servidor:T.web_disco],['nube',T.web_nube]].forEach(x=>{const k=el('button',x[1],()=>{origen=x[0];proyectos()});if(x[0]===origen)k.classList.add('on');bs.appendChild(k)});ind.appendChild(bs);
 if(origen==='nube'){pre(T.web_nube_ayuda);await nube(ind);return}
 pre(T.web_cargando);try{
 const d=await (await api('/api/proyectos')).json();
 if(d.servidor){  // spec 101, fase 1: en el servidor tus proyectos son las copias de GitHub; para traer otro, «Nube» → «Clonar»
  ind.appendChild(el('div',T.web_proy_mios)).className='g';
  d.proyectos.forEach(p=>{const a=enlace(p.nombre+(p.copia&&p.copia.guarda_algo?' ⚠':''),()=>entrar(p));a.className='pr';a.dataset.ruta=p.ruta;ind.appendChild(a)});
  ind.appendChild(el('div',T.web_copias_ayuda.replace('%%s',d.horas_copia))).className='m';
  if(PCOK){ind.appendChild(el('div',T.web_pc_titulo)).className='g';  // spec 101, fase 4: llevar al servidor un proyecto del PC
   ind.appendChild(enlace(T.web_pc_traer_nueva,()=>{const s=el('pre');limpia($('cuerpo'));$('cuerpo').appendChild(s);traerDePC(null,s,false).then(ok=>{if(ok){const t=s.textContent;proyectos().then(()=>pre(t))}})}))}
  pre(d.proyectos.length?T.web_elige_proyecto:T.web_copias_ninguna);return}
 ind.appendChild(el('div',T.web_anadir_dir)).className='g';
 const fb=el('input');fb.placeholder=T.web_proy_buscar_ph;ind.appendChild(fb);ind.appendChild(examinar(fb));
 ind.appendChild(el('button',T.web_cargar,async()=>{if(!fb.value.trim())return;if(!confirm(T.web_confirma_buscar+'\\n'+fb.value))return;
  try{const ruta=fb.value;await post('buscar_en_anadir',{ruta:ruta});aviso(T.web_aviso_buscar+ruta);await proyectos()}catch(x){pre(x.message)}}));
 (d.buscar_en||[]).forEach(c=>{const l=el('div',c+' ');l.className='m';l.appendChild(enlace(T.web_proy_buscar_quitar,async()=>{try{await post('buscar_en_quitar',{ruta:c});aviso(T.web_aviso_quitada+c);await proyectos()}catch(x){pre(x.message)}}));ind.appendChild(l)});
 ind.appendChild(el('div',T.web_proy_mios)).className='g';
 d.proyectos.forEach(p=>{const a=enlace(p.nombre+(p.atrasado?' \u26a0':''),()=>entrar(p));a.className='pr';a.dataset.ruta=p.ruta;ind.appendChild(a)});
 ind.appendChild(el('div',T.web_proy_de_gh)).className='g';const gh=el('div');ind.appendChild(gh);ghLocales(gh);
 ind.appendChild(el('div',T.web_anadir_suelto)).className='g';
 const f=el('input');f.placeholder=T.web_ruta;ind.appendChild(f);ind.appendChild(examinar(f));
 ind.appendChild(el('button',T.web_anadir,async()=>{if(!f.value.trim())return;if(!confirm(T.web_confirma_anadir+'\\n'+f.value))return;
  try{const ruta=f.value;await post('registrar_proyecto',{ruta:ruta});aviso(T.web_aviso_proyecto+ruta);await proyectos()}catch(x){pre(x.message)}}));
 if(d.borrar_todo){ind.appendChild(el('div',T.web_bt_titulo)).className='g';ind.appendChild(enlace(T.web_bt_titulo,borrarTodo))}  // solo en ordenadores preparados con el instalador
 pre(d.proyectos.length?T.web_elige_proyecto:T.web_sin_proyectos)}catch(x){pre(x.message)}}
// spec 097 §17: «borrar todo» simula aquí; el borrado real corre en una consola aparte y esta web se cierra
async function borrarTodo(){const c=$('cuerpo');limpia(c);c.appendChild(el('h3',T.web_bt_titulo));const sal=el('div');
 c.appendChild(el('button',T.web_bt_simular,async()=>{limpia(sal);sal.textContent=T.web_cargando;let d;try{d=await post('simular_borrar_todo',{})}catch(x){sal.textContent=x.message;return}
  limpia(sal);if(d.danado){sal.textContent=T.web_bt_danado.replace('%%s',d.registro);return}if(!d.hay){sal.textContent=T.web_bt_no_hay;return}
  sal.appendChild(el('p',T.web_bt_ayuda.replace('%%s',d.registro)));
  d.items.forEach(i=>{let t=i.tipo==='credencial'?T.web_bt_i_credencial:i.ruta+' · '+T['web_bt_e_'+i.estado]+(i.kb?' · '+tam(i.kb):'');
   if(i.peligro)t+=' · '+T.web_gh_borrar_peligro+(i.sucio?' '+T.web_gh_borrar_sucio:'')+(i.sin_subir>0?' '+T.web_gh_borrar_sin_subir.replace('NN',i.sin_subir):'')+(i.stash>0?' '+T.web_gh_borrar_stash:'');
   const e=el('div',t);if(i.peligro)e.style.color='#b00020';sal.appendChild(e)});
  d.programas.forEach(p=>sal.appendChild(el('div',p.id+' · '+T['web_bt_p_'+p.estado])));
  const caja=txt=>{const l=el('label'),k=document.createElement('input');k.type='checkbox';l.style.display='block';l.appendChild(k);l.appendChild(document.createTextNode(' '+txt));sal.appendChild(l);return k};
  const kf=d.peligro?caja(T.web_bt_forzar):null,kp=d.programas.some(p=>p.estado==='desinstalable')?caja(T.web_bt_programas):null;
  sal.appendChild(el('p',T.web_bt_autorizaciones.replace('%%s',d.autorizaciones)));
  sal.appendChild(el('button',T.web_bt_confirmar,async()=>{const t=prompt(T.web_gh_borrar_pide.replace('PP',T.web_gh_borrar_palabra));if(t===null)return;
   try{await post('borrar_todo_real',{texto:t.trim(),forzar:!!(kf&&kf.checked),programas:!!(kp&&kp.checked)});limpia(sal);sal.textContent=T.web_bt_lanzado}catch(x){sal.textContent=x.message}}))}));
 c.appendChild(sal)}
async function nube(ind){ind.appendChild(enlace(T.web_gh_clonar,github));const lista=el('div');ind.appendChild(lista);lista.textContent=T.web_cargando;let e;
 try{e=await (await api('/api/github/estado')).json()}catch(x){lista.textContent=x.message;return}
 if(!e.sesion){limpia(lista);lista.appendChild(enlace(T.web_proy_gh_entrar,github));return}
 let d;try{d=await (await api('/api/github/repos')).json()}catch(x){lista.textContent=x.message;return}
 if(!document.body.contains(lista))return;limpia(lista);
 const fuera=d.repos.filter(r=>!r.local&&!r.fork&&!r.archivado);
 fuera.forEach(r=>{const a=enlace(r.nombre.split('/')[1],()=>fichaNube(r));a.className='pr';a.dataset.ruta=r.nombre;a.title=r.nombre;lista.appendChild(a)});
 if(!fuera.length)lista.appendChild(el('div',T.web_nube_vacia)).className='m'}
function fichaNube(r){PROY=null;P='';const l=$('lado');limpia(l);marcaProy(r.nombre);const c=$('cuerpo');limpia(c);
 const s=el('pre');s.style.whiteSpace='pre-wrap';s.textContent=[r.nombre,'',tam(r.kb)+(r.privado?' \u00b7 '+T.web_gh_privado:''),'',SERV?T.web_nube_sin_clon_serv:T.web_nube_sin_clon].join('\\n');
 l.appendChild(el('button',T.web_prev_ver,()=>previa(r.nombre)));l.appendChild(el('button',T.web_gh_clonar,()=>github(r.nombre)));l.appendChild(s)}
async function ghLocales(gh){gh.textContent=T.web_cargando;let e;try{e=await (await api('/api/github/estado')).json()}catch(x){gh.textContent=x.message;return}
 if(!e.sesion){gh.textContent='';gh.appendChild(enlace(T.web_proy_gh_entrar,github));return}
 let d;try{d=await (await api('/api/github/repos')).json()}catch(x){gh.textContent=x.message;return}
 if(!document.body.contains(gh))return;gh.textContent='';let n=0;
 d.repos.filter(r=>r.anadible).forEach(r=>{n++;const a=enlace(r.nombre.split('/')[1]+(r.sin_arnes?' ('+T.web_gh_sin_arnes+')':''),async()=>{
  if(!confirm(T.web_confirma_anadir+'\\n'+r.local))return;
  try{await post('registrar_proyecto',{ruta:r.local});const p=(await (await api('/api/proyectos')).json()).proyectos.find(q=>q.ruta.toLowerCase()===r.local.toLowerCase());if(p)entrar(p);else proyectos()}catch(x){pre(x.message)}});
  a.title=r.local;gh.appendChild(conVer(a,r))});
 if(!n)gh.appendChild(el('div',T.web_proy_gh_ninguno)).className='m'}
function tam(kb){return kb>=1048576?(kb/1048576).toFixed(1)+' GB':(kb>=1024?(kb/1024).toFixed(1)+' MB':kb+' KB')}
async function github(elegido){pre(T.web_cargando);let e;try{e=await (await api('/api/github/estado')).json()}catch(x){pre(x.message);return}
 const c=$('cuerpo');limpia(c);c.appendChild(el('div',T['web_gh_almacen_'+e.almacen]||''));
 if(!e.sesion){const s=el('pre');c.appendChild(el('button',T.web_gh_entrar,()=>ghEntrar(c,s)));
  if(e.en_curso){c.appendChild(el('button',T.web_gh_comprobar,()=>{limpia(s);const m=el('div',T.web_gh_esperando);s.appendChild(m);ghEsperar(m,1)}))}c.appendChild(s);return}
 c.appendChild(el('button',T.web_gh_salir,async()=>{try{await post('github_salir',{})}catch(x){}github()}));
 c.appendChild(el('button',T.web_gh_actualizar,github));const s=el('div');c.appendChild(s);s.textContent=T.web_cargando;
 let d;try{d=await (await api('/api/github/repos')).json()}catch(x){if(x.message===T.web_gh_err_sesion){github()}else s.textContent=x.message;return}
 limpia(s);s.appendChild(el('p',T.web_gh_hola+' '+d.usuario));const lista=el('div'),tot=el('p');let ocultos=false;
 const fila=[];d.repos.forEach(r=>{const l=el('label');l.style.display='block';const k=document.createElement('input');k.type='checkbox';k.checked=typeof elegido==='string'?r.nombre===elegido:r.marcado;k.onchange=sumar;
  l.appendChild(k);l.appendChild(document.createTextNode(' '+r.nombre+' · '+tam(r.kb)+(r.privado?' · '+T.web_gh_privado:'')+(r.fork?' · '+T.web_gh_fork:'')+(r.archivado?' · '+T.web_gh_archivado:'')));
  const est=el('span',' · '+(r.local?T.web_gh_local_si.replace('PP',r.local)+(r.sin_arnes?' · '+T.web_gh_sin_arnes:''):T.web_gh_local_no+(r.parecida?' · '+T.web_gh_parecida.replace('PP',r.parecida):'')));est.style.color=r.local?'var(--a)':'';est.style.opacity=r.local?'1':'.65';l.appendChild(est);
  const vb=el('button',T.web_prev_ver,e=>{e.preventDefault();previa(r.nombre)});vb.style.marginLeft='10px';vb.style.padding='1px 10px';l.appendChild(vb);
  fila.push({r:r,k:k,l:l});lista.appendChild(l)});
 let filtro='',solo=typeof elegido==='string';const vis=f=>(!solo||f.r.nombre===elegido)&&(!(f.r.fork||f.r.archivado)||ocultos||f.r.nombre===elegido)&&(filtro===''||(filtro==='si')===!!f.r.local);
 function sumar(){let n=0,kb=0;fila.forEach(f=>{const v=vis(f);f.l.style.display=v?'block':'none';if(f.k.checked&&v){n++;kb+=f.r.kb}});tot.textContent=T.web_gh_total.replace('%%d',n).replace('%%s',tam(kb))}
 const todo=el('input');todo.type='checkbox';todo.onchange=()=>{fila.forEach(f=>{if(vis(f))f.k.checked=todo.checked});sumar()};
 const tl=el('label');tl.appendChild(todo);tl.appendChild(document.createTextNode(' '+T.web_gh_marcar_todo));tl.style.marginRight='12px';
 const fs=el('select');[['',T.web_gh_filtro_todos],['si',T.web_gh_filtro_si],['no',T.web_gh_filtro_no]].forEach(x=>{const o=el('option',x[1]);o.value=x[0];fs.appendChild(o)});fs.style.width='auto';fs.onchange=()=>{filtro=fs.value;todo.checked=false;sumar()};
 if(solo){const vt=el('button',T.web_gh_filtro_todos,()=>{solo=false;vt.remove();fila.forEach(f=>{f.k.checked=f.r.nombre===elegido});todo.checked=false;sumar()});s.appendChild(vt)}  // venía de «Clonar» en un proyecto: solo ese, con salida a la lista
 s.appendChild(tl);s.appendChild(fs);s.appendChild(el('button',T.web_gh_ver_ocultos,()=>{ocultos=!ocultos;todo.checked=false;sumar()}));s.appendChild(tot);
 if(!d.repos.length)s.appendChild(el('p',T.web_gh_sin_repos));if(d.cortado)s.appendChild(el('p',T.web_gh_cortado));s.appendChild(lista);
 if(d.instalaciones.some(i=>i.seleccion!=='all')||!d.repos.length){s.appendChild(el('p',T.web_gh_solo_algunos));
  const a=el('a',d.instalar);if(d.instalar.indexOf('https://github.com/')===0)a.href=d.instalar;a.target='_blank';a.rel='noopener noreferrer';s.appendChild(a)}
 const cl=el('div'),fc=el('input'),sal=el('div');fc.value=d.carpeta||'';fc.style.width='70%%';fc.readOnly=SERV;cl.appendChild(el('p',SERV?T.web_gh_clon_carpeta_serv:T.web_gh_clon_carpeta));cl.appendChild(fc);
 const sel=()=>fila.filter(f=>f.k.checked&&vis(f)).map(f=>f.r.nombre);
 cl.appendChild(el('button',T.web_gh_clon_simular,()=>ghSimular(sel,fc,sal)));cl.appendChild(el('button',T.web_gh_borrar_simular,()=>ghSimularBorrado(sel,fc,sal)));cl.appendChild(sal);s.appendChild(cl);
 sumar()}
async function ghSimular(sel,fc,sal){limpia(sal);const n=sel();if(!n.length){sal.textContent=T.web_gh_err_clon_vacio;return}
 let d;try{d=await post('github_simular_clonado',{repos:n,carpeta:fc.value})}catch(x){sal.textContent=x.message;return}
 sal.appendChild(el('p',T.web_gh_clon_resumen.replace('NN',d.nuevos).replace('SS',tam(d.kb)).replace('LL',tam(Math.round(d.libre/1024)))+' '+d.carpeta));
 d.repos.forEach(r=>sal.appendChild(el('div',r.nombre+' → '+r.local+' · '+T['web_gh_clon_e_'+r.estado]+(r.superficial?' · '+T.web_gh_clon_superficial:''))));
 if(SERV)d.repos.forEach(r=>sal.appendChild(botonScript(r.nombre)));
 if(!d.cabe){sal.appendChild(el('p',T.web_gh_clon_sin_espacio));return}
 // spec 101, fase 4: si ya están en el servidor no hay nada que clonar, pero se pueden guardar en el PC igual
 const ya=d.repos.filter(r=>r.estado==='saltado').map(r=>(r.local||'').split('/').pop()).filter(x=>x);
 if(!d.nuevos){if(SERV&&ya.length){if(!PCOK){sal.appendChild(el('p',T.web_pc_sin_navegador));return}
   sal.appendChild(el('button',T.web_pc_guardar_ya,async()=>{const dir=await elegirCarpeta('readwrite');if(!dir)return;const res=el('div');sal.appendChild(res);
    for(const nom of ya){const s=el('p');res.appendChild(s);try{await guardarEnPC(nom,dir,s)}catch(x){s.textContent=nom+': '+x.message}}}))}return}
 sal.appendChild(el('p',T.web_gh_clon_no_viaja));
 // spec 101, fase 4: en el servidor, «Guardar como»: primero se elige la carpeta del PC (el navegador lo exige en el clic), luego se clona
 // en el servidor y, al acabar, se copia a esa carpeta (con .git: en el PC queda un repositorio de verdad)
 const clonar=async dir=>{sal.textContent=T.web_cargando;let j;try{j=await post('github_clonar',{repos:n,carpeta:fc.value})}catch(x){sal.textContent=x.message;return}
  const e=await ghSeguir(sal,j.id);if(!dir||!e)return;const res=el('div');sal.appendChild(res);
  for(const r of e.repos.filter(r=>r.estado==='ok'||r.estado==='saltado')){const s=el('p');res.appendChild(s);const nom=(r.local||'').split('/').pop();
   try{await guardarEnPC(nom,dir,s)}catch(x){s.textContent=nom+': '+x.message;s.appendChild(botonScript(r.nombre))}}};
 if(SERV&&PCOK)sal.appendChild(el('button',T.web_pc_clonar_guardar,async()=>{const dir=await elegirCarpeta('readwrite');if(dir)clonar(dir)}));
 sal.appendChild(el('button',SERV?T.web_pc_clonar_solo:T.web_gh_clon_confirmar,async()=>{if(!SERV&&!confirm(T.web_gh_clon_confirma+'\\n'+d.carpeta))return;clonar(null)}));
 if(SERV&&!PCOK)sal.appendChild(el('p',T.web_pc_sin_navegador))}
async function ghSimularBorrado(sel,fc,sal){limpia(sal);const n=sel();if(!n.length){sal.textContent=T.web_gh_err_clon_vacio;return}
 let d;try{d=await post('github_simular_borrado',{repos:n,carpeta:fc.value})}catch(x){sal.textContent=x.message;return}
 d.repos.forEach(r=>{let t=r.nombre+' · ';if(r.estado!=='borrable'){t+=T.web_gh_borrar_no_clonado}else{t+=r.local+' · '+tam(r.kb);
   if(r.peligro){t+=' · '+T.web_gh_borrar_peligro+(r.sucio?' '+T.web_gh_borrar_sucio:'')+(r.sin_subir>0?' '+T.web_gh_borrar_sin_subir.replace('NN',r.sin_subir):'')+(r.stash>0?' '+T.web_gh_borrar_stash:'')}}
  const e=el('div',t);if(r.peligro)e.style.color='#b00020';sal.appendChild(e)});
 if(!d.borrables){sal.appendChild(el('p',T.web_gh_borrar_nada));return}
 sal.appendChild(el('p',T.web_gh_borrar_resumen.replace('NN',d.borrables).replace('SS',tam(d.kb))));
 let forzar=false;if(d.peligro){const l=el('label'),k=document.createElement('input');k.type='checkbox';k.onchange=()=>{forzar=k.checked};l.appendChild(k);l.appendChild(document.createTextNode(' '+T.web_gh_borrar_forzar));sal.appendChild(l)}
 sal.appendChild(el('button',T.web_gh_borrar_confirmar,async()=>{const t=prompt(T.web_gh_borrar_pide.replace('PP',T.web_gh_borrar_palabra));if(t===null)return;
  let j;try{j=await post('github_borrar',{repos:n,carpeta:fc.value,texto:t.trim(),forzar:forzar})}catch(x){sal.textContent=x.message;return}
  ghSeguir(sal,j.id)}))}
// v1.100.3: el servidor escribe un .bat que clona el repositorio (sin claves) y el navegador lo descarga; sirve cuando es demasiado grande para copiarlo por la web
function botonScript(nombre){const d=el('div'),m=el('div');d.style.margin='6px 0';
 const b=el('button',T.web_pc_script+(nombre?' ('+nombre+')':''),async()=>{m.textContent='';try{let nom=nombre,h=null;
  // se elige dónde guardarlo (Chrome y Edge); el diálogo va primero porque pide un clic reciente. Si el navegador lo rechaza o no lo tiene, descarga normal
  if('showSaveFilePicker' in window){try{h=await window.showSaveFilePicker({suggestedName:'clonar-'+nombre.split('/').pop()+'.bat'})}catch(e){if(e.name==='AbortError')return;h=null}}
  if(nom.indexOf('/')<0){const l=await (await api('/api/github/repos')).json(),f=l.repos.find(x=>x.nombre.split('/').pop()===nom);if(!f)throw new Error(T.web_pc_script_err);nom=f.nombre}  // desde un proyecto solo se sabe la carpeta: se busca su dueño en GitHub
  const r=await api('/api/github/script?r='+encodeURIComponent(nom));
  const bl=await r.blob();
  if(h){try{const w=await h.createWritable();await w.write(bl);await w.close();m.textContent=T.web_pc_script_guardado;return}catch(e){h=null}}
  const u=URL.createObjectURL(bl),a=document.createElement('a');a.href=u;a.download='clonar-'+nom.split('/').pop()+'.bat';document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(u),5000);
  m.textContent=T.web_pc_script_aviso}catch(x){m.textContent=x.message||T.web_pc_script_err}});
 d.appendChild(b);d.appendChild(m);return d}
function barraProgreso(pct){const b=el('div'),i=el('i');b.className='pb';i.style.width=pct+'%%';b.appendChild(i);return b}
async function ghSeguir(sal,id){limpia(sal);const p=el('div'),b=el('button',T.web_gh_clon_parar,async()=>{try{await post('github_parar_clonado',{id:id})}catch(x){}});sal.appendChild(b);sal.appendChild(p);
 for(;;){let e;try{e=await (await api('/api/github/clonado?id='+encodeURIComponent(id))).json()}catch(x){p.textContent=x.message;return}
  limpia(p);e.repos.forEach(r=>{const t=r.nota&&r.nota.indexOf('web_')===0?T[r.nota]:r.nota;
   p.appendChild(el('div',r.nombre+' · '+T['web_gh_clon_e_'+r.estado]+(r.arnes===true?' · '+T.web_gh_clon_arnes_si:(r.arnes===false?' · '+T.web_gh_clon_arnes_no:''))+(r.env?' · '+T.web_gh_clon_env:'')+(t?' · '+t:'')+(r.avance!==undefined?' · '+r.avance+' %%':'')));if(r.avance!==undefined)p.appendChild(barraProgreso(r.avance))});
  if(e.estado!=='corriendo'){p.appendChild(el('p',(e.estado==='parado'?T.web_gh_clon_parado+' ':'')+(e.tipo==='borrar'?T.web_gh_borrar_fin.replace('AA',e.borrados):T.web_gh_clon_fin.replace('AA',e.clonados)).replace('BB',e.saltados).replace('CC',e.fallidos)));if(e.clonados&&e.tipo!=='borrar')p.appendChild(el('p',T.web_gh_clon_no_viaja));b.disabled=true;return e}
  await new Promise(r=>setTimeout(r,2000));if(!document.body.contains(p))return}}
async function ghEntrar(c,s){let d;try{d=await post('github_iniciar',{})}catch(x){s.textContent=x.message;return}
 limpia(s);const g=el('div',d.codigo);g.style.cssText='font:700 32px ui-monospace,Consolas,monospace;letter-spacing:4px;margin:8px 0';
 s.appendChild(el('div',T.web_gh_codigo));s.appendChild(g);s.appendChild(el('div',T.web_gh_abre));
 const a=el('a',T.web_gh_abrir);a.style.cssText='display:inline-block;margin:6px 0;padding:6px 12px;border:1px solid var(--a);border-radius:6px';
 if(d.direccion.indexOf('https://github.com/')===0){a.href=d.direccion;a.target='_blank';a.rel='noopener noreferrer'}
 s.appendChild(el('div',d.direccion));s.appendChild(a);const m=el('div',T.web_gh_esperando);s.appendChild(m);ghEsperar(m,d.espera||5)}
async function ghEsperar(m,espera){
 for(;;){await new Promise(r=>setTimeout(r,espera*1000));if(!document.body.contains(m))return;let j;try{j=await post('github_sondear',{})}catch(x){m.textContent=x.message;return}
  if(j.estado==='pendiente'){espera=j.espera||espera;continue}
  if(j.estado==='ok'){github();return}m.textContent=T['web_gh_'+j.estado]||T.web_error;return}}
// spec 101, fase 4: carpeta del PC. El navegador (Chrome y Edge) abre la carpeta con permiso del usuario y compara huellas con la copia
// de paso del servidor: solo viaja lo distinto. Servidor → PC no borra nada del PC fuera de .git; PC → servidor deja el servidor igual que el PC.
let SERV=false;const PCOK='showDirectoryPicker' in window;
const SALTAR=['node_modules','__pycache__','.venv','venv','.pytest_cache','.mypy_cache','.tox'],MB=1048576;
const noViaja=r=>r==='.git/hooks'||r.indexOf('.git/hooks/')===0,esGit=r=>r.indexOf('.git/')===0;
async function huella(buf){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',buf))].map(b=>b.toString(16).padStart(2,'0')).join('')}
async function leerPC(dir,pre,out,dirs){for await(const [n,h] of dir.entries()){const r=pre+n;if(noViaja(r))continue;
  if(h.kind==='directory'){if(SALTAR.includes(n))continue;dirs.push(r);await leerPC(h,r+'/',out,dirs)}else out.push({r:r,h:h});
  if(out.length>20000)throw new Error(T.web_pc_err_muchos)}return out}
async function listaServ(n){const r=await fetch('/api/copia/lista?n='+encodeURIComponent(n),{headers:{'X-Clave':K}});if(r.status===404)return null;
 if(!r.ok)throw new Error(T.web_error);const l=await r.json();if(l.cortado)throw new Error(T.web_pc_err_muchos);return l}
function b64(buf){const u=new Uint8Array(buf);let s='';for(let i=0;i<u.length;i+=32768)s+=String.fromCharCode.apply(null,u.subarray(i,i+32768));return btoa(s)}
async function bajarA(dir,partes){for(const p of partes)dir=await dir.getDirectoryHandle(p,{create:true});return dir}
async function elegirCarpeta(modo){try{return await window.showDirectoryPicker({mode:modo})}catch(e){if(e.name==='AbortError')return null;alert(T.web_pc_err_carpeta+'\\n'+e.name+': '+e.message);return null}}
async function guardarEnPC(nombre,dir,sal){sal.textContent=T.web_cargando;
 const l=await listaServ(nombre);if(!l)throw new Error(T.web_pc_err_sin_copia);
 const dest=dir.name===nombre?dir:await dir.getDirectoryHandle(nombre,{create:true});
 const enPC={},dirsPC=[];(await leerPC(dest,'',[],dirsPC)).forEach(f=>{enPC[f.r]=f.h});
 const serv=new Set(l.archivos.map(a=>a.r)),escribir=[];let pisa=0;
 for(const a of l.archivos){const h=enPC[a.r];if(h){if(a.r==='.git/config')continue;  // la configuración de git del PC no se pisa
   const f=await h.getFile();if(f.size===a.b&&await huella(await f.arrayBuffer())===a.h)continue;if(!esGit(a.r))pisa++}escribir.push(a)}
 const borrar=Object.keys(enPC).filter(r=>esGit(r)&&r!=='.git/config'&&!serv.has(r));
 const sobran=Object.keys(enPC).filter(r=>!esGit(r)&&!serv.has(r)).length;
 if(pisa&&!confirm(T.web_pc_confirma_pisar.replace('NN',pisa)+'\\n'+dest.name))return null;
 for(const c of l.carpetas)await bajarA(dest,c.split('/'));
 const bar=barraProgreso(0);if(sal.parentNode)sal.parentNode.insertBefore(bar,sal.nextSibling);
 let i=0;for(const a of escribir){i++;sal.textContent=T.web_pc_guardando.replace('AA',i).replace('BB',escribir.length);bar.firstChild.style.width=Math.round((i-1)*100/escribir.length)+'%%';
  const partes=a.r.split('/'),fn=partes.pop(),d=await bajarA(dest,partes);
  const buf=await (await api('/api/copia/archivo?n='+encodeURIComponent(nombre)+'&r='+encodeURIComponent(a.r))).arrayBuffer();
  const w=await (await d.getFileHandle(fn,{create:true})).createWritable();await w.write(buf);await w.close()}
 bar.firstChild.style.width='100%%';
 for(const r of borrar){const partes=r.split('/'),fn=partes.pop();try{let d=dest;for(const p of partes)d=await d.getDirectoryHandle(p);await d.removeEntry(fn)}catch(e){}}
 const t=T.web_pc_guardado.replace('PP',dest.name).replace('AA',escribir.length)+(sobran?' '+T.web_pc_sobran.replace('NN',sobran):'');sal.textContent=t;return t}
async function guardarBoton(nombre,sal){if(!PCOK){sal.textContent=T.web_pc_sin_navegador;return}const dir=await elegirCarpeta('readwrite');if(!dir)return;
 try{await guardarEnPC(nombre,dir,sal)}catch(x){sal.textContent=x.message}}
async function traerDePC(nombre,sal,guarda){if(!PCOK){sal.textContent=T.web_pc_sin_navegador;return}const dir=await elegirCarpeta('read');if(!dir)return;
 try{await dir.getDirectoryHandle('.git')}catch(e){sal.textContent=T.web_pc_err_sin_git;return}
 if(!nombre){nombre=dir.name;if(!/^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(nombre)){sal.textContent=T.web_pc_err_nombre;return}}
 else if(dir.name!==nombre&&!confirm(T.web_pc_confirma_otro.replace('AA',dir.name).replace('BB',nombre)))return;
 sal.textContent=T.web_cargando;try{
  const l=await listaServ(nombre),serv={};(l?l.archivos:[]).forEach(a=>{serv[a.r]=a});
  const dirs=[],pc=await leerPC(dir,'',[],dirs),subir=[];let nuevos=0,cambiados=0,total=0;
  for(const f of pc){const file=await f.h.getFile();if(file.size>12*MB)throw new Error(T.web_pc_err_grande.replace('PP',f.r));
   total+=file.size;if(total>500*MB)throw new Error(T.web_pc_err_muchos);const s=serv[f.r];
   if(s&&(f.r==='.git/config'||(s.b===file.size&&await huella(await file.arrayBuffer())===s.h)))continue;  // la configuración de git del servidor no se pisa
   if(s)cambiados++;else nuevos++;subir.push({r:f.r,file:file})}
  const enPC=new Set(pc.map(f=>f.r)),borrar=Object.keys(serv).filter(r=>!enPC.has(r)&&r!=='.git/config');
  if(!subir.length&&!borrar.length){sal.textContent=T.web_pc_igual;return}
  let msg=T.web_pc_resumen_traer.replace('AA',nuevos).replace('BB',cambiados).replace('CC',borrar.length)+'\\n'+(l?nombre:T.web_pc_nueva.replace('PP',nombre));
  if(guarda)msg=T.web_pc_aviso_guarda+'\\n\\n'+msg;if(!confirm(msg))return;
  subir.sort((a,b)=>esGit(a.r)-esGit(b.r));  // primero los archivos del proyecto, .git al final
  let lote=[],tam=0,hechos=0;
  const enviar=async fin=>{await post('copia_subir',{nombre:nombre,archivos:lote,carpetas:fin?dirs:[],borrar:fin?borrar:[],fin:fin});
   hechos+=lote.length;lote=[];tam=0;sal.textContent=T.web_pc_subiendo.replace('AA',hechos).replace('BB',subir.length)};
  for(const f of subir){const buf=await f.file.arrayBuffer();if(tam+buf.byteLength>8*MB&&lote.length)await enviar(false);lote.push({r:f.r,b:b64(buf)});tam+=buf.byteLength}
  await enviar(true);sal.textContent=T.web_pc_traido.replace('AA',subir.length).replace('BB',borrar.length).replace('PP',nombre);return true
 }catch(x){sal.textContent=x.message}}
function pestanaPC(p,c,s){const n=p.ruta.split('/').pop();s.textContent=PCOK?T.web_pc_ayuda:T.web_pc_sin_navegador;
 if(SERV)c.appendChild(botonScript(n));  // v1.100.3: si es demasiado grande para copiarlo por la web, un .bat que clona en el PC
 if(!PCOK)return;
 c.appendChild(el('button',T.web_pc_guardar,()=>guardarBoton(n,s)));
 c.appendChild(el('button',T.web_pc_traer,()=>traerDePC(n,s,p.copia&&p.copia.guarda_algo)))}
async function dispositivo(){let d;try{d=await (await api('/api/dispositivo')).json()}catch(e){return}
 SERV=!!d.servidor;
 if(d.servidor)return;  // spec 101, decisión 4: en el servidor no se pide nombre de dispositivo
 const v=$('dev');limpia(v);if(!d.nombre){pedirNombre(d);return}
 v.appendChild(document.createTextNode(T.web_disp_en+' '));v.appendChild(el('b',d.nombre));
 const b=el('button',T.web_disp_cambiar,()=>pedirNombre(d));b.style.cssText='margin:0 10px 0 8px;padding:1px 10px';v.appendChild(b)}
function pedirNombre(d){const f=el('div');f.style.cssText='position:fixed;inset:0;background:rgba(0,0,0,.5);display:flex;align-items:center;justify-content:center;z-index:50';
 const c=el('div');c.style.cssText='background:var(--c);color:var(--t);border:1px solid var(--b);border-radius:10px;padding:22px;max-width:460px;width:90%%';
 c.appendChild(el('h2',T.web_disp_titulo));c.appendChild(el('p',T.web_disp_ayuda));
 const i=el('input');i.value=d.nombre||d.propuesta||'';i.maxLength=40;c.appendChild(i);const m=el('div');m.className='m';
 const g=el('button',T.web_disp_guardar,async()=>{try{
  await post('poner_dispositivo',{nombre:i.value});f.remove();dispositivo()}catch(x){m.textContent=x.message}});
 i.onkeydown=e=>{if(e.key==='Enter')g.click()};c.appendChild(g);
 if(d.nombre)c.appendChild(el('button',T.web_disp_cancelar,()=>f.remove()));  // la primera vez no se puede cerrar sin nombre
 c.appendChild(m);f.appendChild(c);document.body.appendChild(f);i.focus();i.select()}
(async()=>{try{T=await (await api('/api/textos')).json()}catch(e){document.body.textContent='?';return}
 $('ro').textContent=T.web_modo;await dispositivo();
 [['cerebro',T.web_pest_cerebro],['proyectos',T.web_proyectos]].forEach(x=>{const b=el('button',x[1],()=>pestana(x[0]));b.dataset.id=x[0];$('pri').appendChild(b)});
 $('pri').appendChild(el('button',T.web_descubrir,()=>{location.href='/descubrir?k='+encodeURIComponent(K)}));
 pestana('cerebro')})();
</script></body></html>
"""


class Manejador(http.server.BaseHTTPRequestHandler):
    server_version = "CerebroWeb"

    def log_message(self, *a):  # sin ruido en la terminal
        pass

    def _responder(self, codigo, cuerpo, tipo="text/plain; charset=utf-8", descarga=False, extra=(), csp=None):
        datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        for k, v in extra:  # cabeceras añadidas (cookies, Location)
            self.send_header(k, v)
        if getattr(self.server, "config", None) and self.server.config.seguro:
            self.send_header("Strict-Transport-Security", "max-age=31536000")
        if descarga and not any(k == "Content-Disposition" for k, _ in extra):  # se descarga: nunca se pinta como página de esta web
            self.send_header("Content-Disposition", "attachment")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", csp or "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src blob:")
        self.end_headers()
        self.wfile.write(datos)

    def _autorizado(self, consulta):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        if host not in HOSTS:  # contra «DNS rebinding»: otra web que apunte su nombre a 127.0.0.1
            return False
        clave = self.headers.get("X-Clave") or (consulta.get("k") or [""])[0]
        return hmac.compare_digest(clave.encode("utf-8"), self.server.clave.encode("utf-8"))

    def _origen_propio(self, origen):
        """El `Origin` de un POST debe ser exactamente esta web: http, un host local y el puerto del servidor. Sin la cabecera
        (clientes que no son un navegador) la petición sigue necesitando la clave en cabecera y el token; los navegadores siempre
        mandan `Origin` en un POST, y «null» o cualquier otro se rechaza."""
        puerto = self.server.server_address[1]
        return origen in {"http://%s:%d" % (h, puerto) for h in HOSTS}  # comparación literal: sin ruta, usuario ni consulta

    # ---------- modo servidor (spec 099) ----------

    def _ip(self):
        """Dirección del visitante: la última que anotó Caddy (el servidor solo escucha en 127.0.0.1, detrás de él)."""
        return (self.headers.get("X-Forwarded-For") or self.client_address[0]).split(",")[-1].strip()

    def _sesion_servidor(self):
        """(id, rol, token) de la sesión de la cookie, o None."""
        cfg = self.server.config
        token = _serv.leer_cookie(self.headers.get("Cookie"), _serv.COOKIE)
        s = _serv.sesion_valida(cfg, token)
        return (s[0], s[1], token) if s else None

    def _empezar_sesion(self, ident, respuesta=None):
        cfg = self.server.config
        if respuesta and _serv.rol_de(cfg, ident) == "admin":  # solo el administrador lista y clona: su token de GitHub vive en memoria
            import github_login as _gh
            with _capa.espacio(*_serv.espacio_de(cfg, ident)):
                _gh.guardar_sesion(respuesta)
        token = _serv.nueva_sesion(cfg, ident)
        extra = [("Set-Cookie", _serv.cookie(_serv.COOKIE, token, cfg, _serv.VIDA_SESION)),
                 ("Set-Cookie", _serv.cookie(_serv.COOKIE_ESTADO, "", cfg, 0)),
                 ("Location", "/?k=" + _serv.csrf(cfg, token))]
        _capa.anotar(_serv.espacio_de(cfg, ident)[0], {"nombre": ident, "rol": "?"}, "entrar", "", "ok")
        return self._responder(302, "", extra=extra)

    def _get_servidor(self, url, consulta):
        cfg, lim = self.server.config, self.server.limitador
        if (self.headers.get("Host") or "").lower() != cfg.host:  # solo el nombre propio de la web
            return self._responder(403, "403")
        p, ip = url.path, self._ip()
        arg = lambda n: (consulta.get(n) or [""])[0]  # noqa: E731
        if p == "/login":
            if lim.bloqueado(ip):
                return self._responder(429, _serv.pagina_mensaje("serv_demasiados"), "text/html; charset=utf-8")
            valor, firmado = _serv.nuevo_estado(cfg)
            return self._responder(302, "", extra=[("Set-Cookie", _serv.cookie(_serv.COOKIE_ESTADO, firmado, cfg, _serv.VIDA_ESTADO)),
                                                   ("Location", _serv.url_github(cfg, valor))])
        if p in ("/callback", "/entrar"):
            if lim.bloqueado(ip):
                return self._responder(429, _serv.pagina_mensaje("serv_demasiados"), "text/html; charset=utf-8")
            ident, respuesta = None, None
            if p == "/entrar":  # plan B: enlace de un solo uso pedido por SSH
                ident = _serv.validar_enlace(cfg, arg("t"), self.server.gastados)
                malo = "serv_enlace_malo"
            else:
                malo = "serv_github_falla"
                if _serv.estado_valido(cfg, _serv.leer_cookie(self.headers.get("Cookie"), _serv.COOKIE_ESTADO), arg("state")):
                    quien = _serv.intercambiar_github(cfg, arg("code"))
                    if quien and _serv.rol_de(cfg, quien["id"]):
                        ident, respuesta = quien["id"], quien.get("respuesta")
                    elif quien:
                        lim.fallo(ip)
                        return self._responder(403, _serv.pagina_mensaje("serv_sin_acceso"), "text/html; charset=utf-8")
            if not ident:
                lim.fallo(ip)
                return self._responder(400, _serv.pagina_mensaje(malo), "text/html; charset=utf-8")
            return self._empezar_sesion(ident, respuesta)
        if p == "/salir":
            s = self._sesion_servidor()
            if s:  # al salir también se olvida el token de GitHub de esa persona
                import github_login as _gh
                with _capa.espacio(*_serv.espacio_de(cfg, s[0])):
                    _gh.salir()
            return self._responder(302, "", extra=[("Set-Cookie", _serv.cookie(_serv.COOKIE, "", cfg, 0)), ("Location", "/")])
        s = self._sesion_servidor()
        if not s:
            if p == "/":
                return self._responder(200, _serv.pagina_entrada(), "text/html; charset=utf-8")
            return self._responder(401, "401")
        ident, rol, token = s
        k = self.headers.get("X-Clave") or arg("k")
        if p == "/" and not _serv.csrf_valido(cfg, token, k):  # sesión buena pero sin la clave en la dirección: se la ponemos
            return self._responder(302, "", extra=[("Location", "/?k=" + _serv.csrf(cfg, token))])
        if not _serv.csrf_valido(cfg, token, k):
            return self._responder(403, "403")
        if p == "/descubrir" or p.startswith("/api/descubrir/"):  # spec 103: datos de clientes, solo el administrador
            return _desc.privado(self, "GET", url, consulta) if rol == "admin" else self._responder(404, "404")
        sin_p = not arg("p")
        # lo que mira la memoria del propio repositorio, o gasta GitHub (aún sin inicio de sesión por usuario), solo para el administrador / nadie
        if (rol != "admin" and sin_p and p in ("/api/estado", "/api/lista", "/api/doc", "/api/buscar")) or \
                (p == "/api/medir" and rol != "admin") or (p.startswith(("/api/github/", "/api/copia/")) and rol != "admin") or \
                (p == "/api/token" and not _serv.accion_permitida(rol, arg("a"))):
            return self._responder(404, "404")
        datos, proyectos = _serv.espacio_de(cfg, ident)
        with _capa.espacio(datos, proyectos):
            return self._servir_get(url, consulta, {"nombre": ident, "rol": "dueno"}, rol)

    def do_GET(self):
        url = urllib.parse.urlsplit(self.path)
        consulta = urllib.parse.parse_qs(url.query)
        if url.path.startswith(_desc.PUBLICAS):  # spec 103: enlace del cliente y PC de casa (cada uno con su propio control)
            return _desc.publico(self, "GET", url, consulta, HOSTS)
        if getattr(self.server, "config", None):
            return self._get_servidor(url, consulta)
        if not self._autorizado(consulta):
            return self._responder(403, "403")
        if url.path == "/descubrir" or url.path.startswith("/api/descubrir/"):
            return _desc.privado(self, "GET", url, consulta)
        return self._servir_get(url, consulta, _capa.USUARIO_LOCAL, None)

    def _servir_get(self, url, consulta, usuario, rol_servidor):
        raiz, p = self.server.raiz, url.path
        arg = lambda n: (consulta.get(n) or [""])[0]  # noqa: E731
        try:
            if p in ("/api/estado", "/api/lista", "/api/doc", "/api/buscar"):  # fase C: con `p` miran la memoria de un proyecto registrado
                # spec 106: en el servidor, sin `p`, la memoria es la copia fija de cerebro-vivo (el código desplegado no trae .brain/)
                raiz = raiz_proyecto(raiz if arg("p") else (getattr(self.server, "raiz_cerebro", None) or raiz), arg("p"))
                if raiz is None:
                    return self._responder(404, "404")
            if p == "/api/imagen":  # ver imágenes del árbol (v1.84.0): mismas reglas que /api/archivo
                base = raiz_proyecto(raiz, arg("p")) if arg("p") else None
                datos = None if base is None else leer_imagen(base, arg("r"))
                return self._responder(404, "404") if datos is None else self._responder(200, datos, "application/octet-stream", descarga=True)
            if p in ("/api/arbol", "/api/archivo"):  # spec 097 §16, fase B: solo mirar, y solo proyectos registrados
                base = raiz_proyecto(raiz, arg("p")) if arg("p") else None
                res = None if base is None else (arbol_carpeta(base, arg("d")) if p == "/api/arbol" else leer_archivo(base, arg("r")))
                return self._responder(404, "404") if res is None else self._responder(200, json.dumps(res, ensure_ascii=False), "application/json; charset=utf-8")
            if p == "/":
                pagina = PAGINA % {"lang": idioma()}
                # solo en el servidor hay sesión que cerrar: botón arriba a la derecha (va a /salir, que borra la cookie y el token de GitHub)
                boton = '<a href="/salir" style="padding:6px 14px;border:1px solid var(--b);border-radius:6px;color:inherit;text-decoration:none;background:var(--c)">%s</a>' % tp("web_salir") if getattr(self.server, "config", None) else ""
                return self._responder(200, pagina.replace("<!--SALIR-->", boton), "text/html; charset=utf-8")
            if p == "/api/textos":
                return self._responder(200, json.dumps(textos_web(), ensure_ascii=False), "application/json; charset=utf-8")
            if p == "/api/estado":
                return self._responder(200, json.dumps(estado(raiz), ensure_ascii=False), "application/json; charset=utf-8")
            if p == "/api/dispositivo":  # spec 100: cómo se llama este ordenador (None si aún no se le puso nombre) y qué se propone
                if getattr(self.server, "config", None):  # spec 101, decisión 4: en el servidor no hay nombre de dispositivo
                    return self._responder(200, json.dumps({"servidor": True}), "application/json; charset=utf-8")
                return self._responder(200, json.dumps({"servidor": False, "nombre": _capa.leer_dispositivo(),
                                                        "propuesta": _capa.propuesta_dispositivo()}, ensure_ascii=False),
                                       "application/json; charset=utf-8")
            if p == "/api/lista":
                l = lista_titulos(raiz, arg("c")) if arg("t") else lista(raiz, arg("c"))
                return self._responder(404, "404") if l is None else self._responder(200, json.dumps(l), "application/json; charset=utf-8")
            if p == "/api/doc":
                ruta = ruta_segura(raiz, arg("r"))
                texto = leer(ruta) if ruta else None
                return self._responder(404, "404") if texto is None else self._responder(200, texto)
            if p == "/api/buscar":
                res = [r for r in _buscar.buscar(raiz, arg("q")[:200], 15) if ruta_segura(raiz, r["archivo"])]  # un enlace que salga de .brain/ no se muestra
                return self._responder(200, json.dumps(res, ensure_ascii=False), "application/json; charset=utf-8")
            if p == "/api/proyectos":
                codigo, res = _capa.ejecutar(raiz, usuario, "ver_proyectos")
                return self._responder(codigo, json.dumps(res, ensure_ascii=False), "application/json; charset=utf-8")
            if p in ("/api/github/estado", "/api/github/repos"):  # spec 097, fase 2: solo mirar; el token de GitHub nunca sale del servidor
                codigo, res = _capa.ejecutar(raiz, usuario, "github_" + p.rsplit("/", 1)[1])
                return self._responder(codigo, json.dumps(res, ensure_ascii=False), "application/json; charset=utf-8")
            if p == "/api/copia/lista":  # spec 101, fase 4: huellas de la copia de paso (solo en el servidor; en local no hay copias)
                res = _capa.ver_lista_copia(arg("n"))
                return self._responder(404, "404") if res is None else self._responder(200, json.dumps(res, ensure_ascii=False), "application/json; charset=utf-8")
            if p == "/api/copia/archivo":  # spec 101, fase 4: un archivo de la copia, para guardarlo en la carpeta del PC
                datos = _capa.leer_de_copia(arg("n"), arg("r"))
                return self._responder(404, "404") if datos is None else self._responder(200, datos, "application/octet-stream", descarga=True)
            if p == "/api/github/script":  # v1.100.3: .bat que clona un repositorio en la carpeta donde se guarde (sin claves; nombre validado)
                import clonar_repos as _cl
                import github_login as _gh
                try:
                    rep = arg("r").rpartition("/")[2]
                    # un addon de WoW (un .toc en la raíz de su copia del servidor) lleva además el enlace con la carpeta AddOns del juego
                    nombre, texto = _cl.script_clonado(arg("r"), _capa.addon_wow_de_copia(rep) if _cl.nombre_valido(rep) else None)
                except _gh.ErrorGitHub as e:
                    return self._responder(e.codigo, json.dumps({"error": e.texto()}, ensure_ascii=False), "application/json; charset=utf-8")
                return self._responder(200, texto, "application/octet-stream", descarga=True,
                                       extra=[("Content-Disposition", 'attachment; filename="%s"' % nombre)])
            if p == "/api/github/clonado":  # spec 097, fase 3: cómo va el clonado (solo mirar)
                e = _capa.estado_clonado(arg("id"))
                return self._responder(404, "404") if e is None else self._responder(200, json.dumps(e, ensure_ascii=False), "application/json; charset=utf-8")
            if p == "/api/token":  # un token de un solo uso por acción que cambia algo (spec 090, 12.2)
                a = arg("a")
                if a not in _capa.ACCIONES or a in ("ver_proyectos", "github_estado", "github_repos"):  # las de solo mirar no piden token
                    return self._responder(404, "404")
                return self._responder(200, json.dumps({"token": self.server.nuevo_token(a)}), "application/json; charset=utf-8")
            if p == "/api/tarea":
                e = _capa.estado_tarea(arg("id"))
                return self._responder(404, "404") if e is None else self._responder(200, json.dumps(e, ensure_ascii=False), "application/json; charset=utf-8")
            if p == "/api/medir":
                salida = medir(raiz, arg("q"))
                return self._responder(404, "404") if salida is None else self._responder(200, salida)
        except Exception as e:  # una petición mala no tumba el servidor
            return self._responder(500, type(e).__name__)
        return self._responder(404, "404")

    def _no_permitido(self):
        self._responder(405, "405")  # ningún método escribe documentos; solo POST /api/accion, con permiso, y para la capa de reglas

    def do_POST(self):
        url = urllib.parse.urlsplit(self.path)
        if url.path.startswith(_desc.PUBLICAS):  # spec 103: el cliente responde y el PC de casa sube
            return _desc.publico(self, "POST", url, urllib.parse.parse_qs(url.query), HOSTS)
        if url.path.startswith("/api/descubrir/"):
            return self._post_descubrir(url)
        if url.path != "/api/accion":
            return self._no_permitido()
        origen = self.headers.get("Origin")
        servidor = getattr(self.server, "config", None)
        sesion = None
        if servidor:  # modo servidor: sesión (cookie) + clave de la sesión en cabecera + origen exacto de esta web + nombre de host propio
            sesion = self._sesion_servidor()
            ok = bool(sesion) and (self.headers.get("Host") or "").lower() == servidor.host \
                and _serv.csrf_valido(servidor, sesion[2], self.headers.get("X-Clave")) \
                and (origen is None or origen == servidor.url_base)
            if not ok:
                return self._responder(403, "403")
        elif not self._autorizado({}) or (origen is not None and not self._origen_propio(origen)):
            return self._responder(403, "403")  # la clave solo vale en la cabecera, y el origen, si viene, ha de ser esta misma web (esquema, host y puerto)
        if "application/json" not in (self.headers.get("Content-Type") or ""):
            return self._responder(415, "415")
        try:
            largo = int(self.headers.get("Content-Length") or 0)
            tope = TOPE_SUBIDA if servidor and sesion[1] == "admin" else TOPE_CUERPO  # sesión ya comprobada arriba
            datos = json.loads(self.rfile.read(largo).decode("utf-8")) if 0 < largo <= tope else None
        except (ValueError, OSError, RecursionError):  # un JSON anidado hasta el infinito no corta la conexión
            datos = None
        if not isinstance(datos, dict) or not isinstance(datos.get("accion"), str):
            return self._responder(400, "400")
        if not self.server.gastar_token(datos.get("token"), datos["accion"]):
            return self._responder(403, "403")
        if servidor:
            ident, rol, _t = sesion
            if not _serv.accion_permitida(rol, datos["accion"]):  # lista cerrada por rol, antes de la de la capa de reglas
                _capa.anotar(_serv.espacio_de(servidor, ident)[0], {"nombre": ident, "rol": rol}, datos["accion"], "", "denegado")
                return self._responder(403, json.dumps({"error": tp("web_err_permiso")}), "application/json; charset=utf-8")
            carpeta, limite = _serv.espacio_de(servidor, ident)
            with _capa.espacio(carpeta, limite):
                codigo, res = _capa.ejecutar(self.server.raiz, {"nombre": ident, "rol": "dueno"}, datos["accion"], datos.get("ruta"), datos)
        else:
            codigo, res = _capa.ejecutar(self.server.raiz, _capa.USUARIO_LOCAL, datos["accion"], datos.get("ruta"), datos)
        self._responder(codigo, json.dumps(res, ensure_ascii=False), "application/json; charset=utf-8")

    def _post_descubrir(self, url):
        """Spec 103: mismas barreras que /api/accion (sesión de administrador o clave local, clave en cabecera, origen y host
        exactos); las órdenes de Descubrimiento no pasan por la capa de reglas de proyectos."""
        origen = self.headers.get("Origin")
        servidor = getattr(self.server, "config", None)
        if servidor:
            sesion = self._sesion_servidor()
            ok = bool(sesion) and sesion[1] == "admin" and (self.headers.get("Host") or "").lower() == servidor.host \
                and _serv.csrf_valido(servidor, sesion[2], self.headers.get("X-Clave")) \
                and (origen is None or origen == servidor.url_base)
        else:
            ok = self._autorizado({}) and (origen is None or self._origen_propio(origen))
        if not ok:
            return self._responder(403, "403")
        return _desc.privado(self, "POST", url, urllib.parse.parse_qs(url.query))

    do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _no_permitido


def crear(raiz=RAIZ, puerto=0, config=None):
    """Servidor ligado solo a 127.0.0.1 (no arranca el bucle). Devuelve (servidor, clave).
    Con `config` (spec 099) funciona en modo servidor: detrás de Caddy, con entrada por GitHub y una carpeta por usuario."""
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", puerto), Manejador)
    srv.raiz = raiz
    srv.config = config
    if config:  # modo servidor: un token de GitHub por usuario, en memoria; sin usuario (modo local) todo sigue igual
        import github_login as _gh
        if not isinstance(_gh.ALMACEN, _gh.AlmacenPorClave):
            _gh.ALMACEN = _gh.AlmacenPorClave(lambda: (_capa._ESPACIO.get() or (None,))[0], _gh.ALMACEN)
    srv.gastados = _serv.Gastados()
    srv.limitador = _serv.Limitador()
    srv.clave = secrets.token_urlsafe(16)
    srv.tokens = {}
    srv.cerrojo = threading.Lock()

    def nuevo_token(accion):
        token = secrets.token_urlsafe(16)
        with srv.cerrojo:
            ahora = time.monotonic()
            for k in [k for k, (_, vence) in srv.tokens.items() if vence < ahora]:
                del srv.tokens[k]
            srv.tokens[token] = (accion, ahora + VIDA_TOKEN)
        return token

    def gastar_token(token, accion):
        """Verdadero una sola vez, para la acción para la que se pidió y mientras no caduque."""
        if not isinstance(token, str):
            return False
        with srv.cerrojo:
            valor = srv.tokens.pop(token, None)
        return bool(valor) and valor[0] == accion and valor[1] >= time.monotonic()

    srv.nuevo_token, srv.gastar_token = nuevo_token, gastar_token
    return srv, srv.clave


def revisar_copias(config):
    """Spec 101, fase 1: pasa `limpiar_copias` por la carpeta de cada usuario. Un usuario que falla no para a los demás."""
    base = os.path.join(config.datos, "usuarios")
    try:
        idents = sorted(os.listdir(base))
    except OSError:
        return {}
    res = {}
    for ident in idents:
        datos, proyectos = os.path.join(base, ident, "datos"), os.path.join(base, ident, "proyectos")
        if _serv.id_valido(ident) and os.path.isdir(proyectos):
            try:
                res[ident] = _capa.limpiar_copias(datos, proyectos)
            except Exception as e:  # noqa: BLE001
                print("revisar_copias: %s (%s)" % (ident, type(e).__name__), file=sys.stderr, flush=True)
    return res


URL_CEREBRO = "https://github.com/forxa-ken/cerebro-vivo.git"  # spec 106: la memoria que enseña el botón «Cerebro» del servidor
RAMA_CEREBRO = "main"
TIEMPO_GIT = 120           # regla 8: tiempo máximo de cada orden de git contra GitHub


def carpeta_cerebro(config):
    """Dónde guarda el servidor la copia fija de cerebro-vivo (dentro de su única carpeta con permiso de escritura)."""
    return os.path.join(config.datos, "cerebro-vivo")


def actualizar_cerebro(destino, url=URL_CEREBRO, correr=subprocess.run):
    """Spec 106: deja en `destino` la copia al día de cerebro-vivo (clon superficial la primera vez; luego fetch + reset).
    Plan B: si algo falla se queda la copia anterior y se devuelve False; nunca lanza error. Solo se lee, no se ejecuta nada de ella."""
    def git(*args, cwd=None):
        r = correr(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=TIEMPO_GIT)
        if r.returncode != 0:
            raise OSError((r.stderr or "").strip()[:200] or "git falló")
    try:
        if os.path.isdir(os.path.join(destino, ".git")):
            git("fetch", "--depth", "1", "origin", RAMA_CEREBRO, cwd=destino)
            git("reset", "--hard", "FETCH_HEAD", cwd=destino)
        else:
            os.makedirs(os.path.dirname(destino), exist_ok=True)
            git("clone", "--depth", "1", "--branch", RAMA_CEREBRO, url, destino)
        return True
    except (OSError, subprocess.SubprocessError) as e:
        print("actualizar_cerebro: %s (se queda la copia anterior)" % e, file=sys.stderr, flush=True)
        return False


def _vigilar_copias(config, parar, cada=3600):
    while True:
        revisar_copias(config)
        actualizar_cerebro(carpeta_cerebro(config))  # spec 106: al arrancar y cada hora
        if parar.wait(cada):
            return


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    args = list(sys.argv[1:] if argv is None else argv)
    puerto, abrir = 0, True
    if "--no-abrir" in args:
        abrir = False
    if "--puerto" in args:
        try:
            puerto = int(args[args.index("--puerto") + 1])
        except (IndexError, ValueError):
            print(tp("web_uso"))
            return 1
    if "--servidor" in args:  # spec 099: sin navegador, sin clave en pantalla; la configuración sale del entorno
        try:
            cfg = _serv.desde_entorno()
        except ValueError as e:
            print(tp(str(e)))
            return 1
        srv, _ = crear(RAIZ, puerto or 5001, cfg)  # puerto fijo (Caddy apunta a él)
        srv.raiz_cerebro = carpeta_cerebro(cfg)  # spec 106: el botón «Cerebro» lee esta copia de GitHub, no el código desplegado
        print(tp("serv_arrancada") % (srv.server_address[1], cfg.url_base), flush=True)
        parar = threading.Event()  # al arrancar y luego cada hora: borra las copias de paso caducadas que no guardan nada
        threading.Thread(target=_vigilar_copias, args=(cfg, parar), daemon=True).start()
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            parar.set()
            srv.server_close()
        return 0
    srv, clave = crear(RAIZ, puerto)
    url = "http://127.0.0.1:%d/?k=%s" % (srv.server_address[1], clave)
    print(tp("web_arrancada") % url, flush=True)
    if abrir:
        threading.Timer(0.3, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
