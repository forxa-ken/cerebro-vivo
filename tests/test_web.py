# -*- coding: utf-8 -*-
"""Spec 090, fase 1: la web local es de solo lectura, solo escucha en 127.0.0.1, exige la clave y no sale de `.brain/`."""
import importlib.util
import json
import os
import shutil
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_espec = importlib.util.spec_from_file_location("web", os.path.join(RAIZ, ".brain", "guardianes", "web.py"))
web = importlib.util.module_from_spec(_espec)
_espec.loader.exec_module(web)


def poner(raiz, rel, texto):
    ruta = os.path.join(raiz, *rel.split("/"))
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        f.write(texto)


class TestWeb(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        poner(self.d, ".brain/pendientes.md", "# Pendientes\n- uno\n")
        poner(self.d, ".brain/decisions.log", "linea 1\nlinea final\n")
        poner(self.d, ".brain/lecciones/a.md", "# Lección de heredocs\n\nUn heredoc roto.\n")
        poner(self.d, ".brain/guardianes/guardianes.json", '{"secreto": "no"}')
        poner(self.d, "fuera.md", "# fuera de .brain\n")
        self.srv, self.clave = web.crear(self.d, 0)
        self.puerto = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self._parar)

    def _parar(self):
        self.srv.shutdown()
        self.srv.server_close()

    def pedir(self, ruta, clave="auto", metodo="GET", host=None):
        cab = {}
        if clave == "auto":
            clave = self.clave
        if clave is not None:
            cab["X-Clave"] = clave
        if host:
            cab["Host"] = host
        req = urllib.request.Request("http://127.0.0.1:%d%s" % (self.puerto, ruta), headers=cab, method=metodo,
                                     data=b"x" if metodo != "GET" else None)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, ""

    def test_solo_escucha_en_loopback(self):
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")

    def test_sin_clave_o_con_clave_mala_no_atiende(self):
        self.assertEqual(self.pedir("/api/estado", clave=None)[0], 403)
        self.assertEqual(self.pedir("/api/estado", clave="mala")[0], 403)
        self.assertEqual(self.pedir("/?k=mala", clave=None)[0], 403)
        self.assertEqual(self.pedir("/?k=" + self.clave, clave=None)[0], 200)

    def test_host_ajeno_se_rechaza(self):
        self.assertEqual(self.pedir("/api/estado", host="malo.example")[0], 403)
        self.assertEqual(self.pedir("/api/estado", host="localhost:%d" % self.puerto)[0], 200)

    def test_ningun_metodo_escribe(self):
        for m in ("POST", "PUT", "DELETE", "PATCH"):
            self.assertEqual(self.pedir("/api/doc?r=.brain/pendientes.md", metodo=m)[0], 405, m)

    def test_estado_y_documentos(self):
        c, cuerpo = self.pedir("/api/estado")
        e = json.loads(cuerpo)
        self.assertEqual(c, 200)
        self.assertIn("uno", e["pendientes"])
        self.assertEqual(e["registro"], "linea final")
        self.assertEqual(self.pedir("/api/doc?r=.brain/lecciones/a.md")[1].splitlines()[0], "# Lección de heredocs")
        self.assertEqual(json.loads(self.pedir("/api/lista?c=lecciones")[1]), [".brain/lecciones/a.md"])
        self.assertEqual(self.pedir("/api/lista?c=nada")[0], 404)

    def test_no_sale_de_brain_ni_sirve_otros_tipos(self):
        for r in ("fuera.md", "../fuera.md", ".brain/../fuera.md", ".brain/%2e%2e/fuera.md", ".brain/guardianes/guardianes.json",
                  "/etc/passwd", "C:/Windows/win.ini", ".brain"):
            self.assertEqual(self.pedir("/api/doc?r=" + r)[0], 404, r)
        self.assertIsNone(web.ruta_segura(self.d, ".brain/lecciones/../../fuera.md"))

    def test_buscador(self):
        c, cuerpo = self.pedir("/api/buscar?q=heredocs")
        self.assertEqual(c, 200)
        self.assertEqual(json.loads(cuerpo)[0]["archivo"], ".brain/lecciones/a.md")

    def test_buscador_no_muestra_enlaces_que_salen_de_brain(self):
        poner(self.d, "../" + os.path.basename(self.d) + "_ajeno/secreto.md", "# Secreto de heredocs\n")
        ajeno = os.path.join(os.path.dirname(self.d), os.path.basename(self.d) + "_ajeno", "secreto.md")
        self.addCleanup(shutil.rmtree, os.path.dirname(ajeno), True)
        try:
            os.symlink(ajeno, os.path.join(self.d, ".brain", "lecciones", "enlace.md"))
        except (OSError, NotImplementedError):
            self.skipTest("sin permiso para crear enlaces simbólicos")
        archivos = [r["archivo"] for r in json.loads(self.pedir("/api/buscar?q=heredocs")[1])]
        self.assertNotIn(".brain/lecciones/enlace.md", archivos)
        self.assertEqual(self.pedir("/api/doc?r=.brain/lecciones/enlace.md")[0], 404)

    def test_estado_con_archivos_grandes_enseña_el_final(self):
        poner(self.d, ".brain/pendientes.md", "x" * 30000 + "\nFINAL\n")
        poner(self.d, ".brain/decisions.log", "a\n" * 600000 + "ultima\n")
        e = json.loads(self.pedir("/api/estado")[1])
        self.assertIn("FINAL", e["pendientes"])
        self.assertEqual(e["registro"], "ultima")

    def test_ningun_metodo_deja_rastro(self):
        antes = sorted(os.listdir(os.path.join(self.d, ".brain")))
        for m in ("POST", "PUT", "DELETE"):
            self.pedir("/api/doc?r=.brain/pendientes.md", metodo=m)
        self.assertEqual(sorted(os.listdir(os.path.join(self.d, ".brain"))), antes)
        with open(os.path.join(self.d, ".brain", "pendientes.md"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "# Pendientes\n- uno\n")

    def test_medir_solo_acepta_la_lista_cerrada(self):
        self.assertEqual(self.pedir("/api/medir?q=skills%20--proyecto%20x")[0], 404)
        self.assertEqual(self.pedir("/api/medir?q=%3B%20rm%20-rf")[0], 404)
        self.assertEqual(sorted(web.MEDIR), ["fabrica", "ritual", "skills"])

    def _proyecto_registrado(self, con_brain=True):
        """Un proyecto ajeno, registrado en la lista de la web, con su propia memoria."""
        otro = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, otro, True)
        if con_brain:
            poner(otro, ".brain/pendientes.md", "# Pendientes ajenos\n- cosa del otro\n")
            poner(otro, ".brain/lecciones/z.md", "# Lección del otro\n\nTexto.\n")
        poner(otro, "secreto.md", "# no\n")
        poner(self.d, web._capa.ARCHIVO_PROYECTOS, json.dumps({"proyectos": [{"nombre": "Otro", "ruta": otro}]}))
        return otro

    def test_fase_c_botones_leen_la_memoria_del_proyecto_elegido(self):
        otro = self._proyecto_registrado()
        q = "&p=" + urllib.parse.quote(otro)
        self.assertIn("cosa del otro", json.loads(self.pedir("/api/estado?x=1" + q)[1])["pendientes"])
        l = json.loads(self.pedir("/api/lista?c=lecciones&t=1" + q)[1])
        self.assertEqual([x["t"] for x in l], ["Lección del otro"])
        self.assertIn("Texto", self.pedir("/api/doc?r=.brain/lecciones/z.md" + q)[1])
        self.assertEqual(self.pedir("/api/doc?r=.brain/lecciones/z.md")[0], 404)  # sin `p`, solo Cerebro
        self.assertEqual(self.pedir("/api/doc?r=secreto.md" + q)[0], 404)  # fuera de .brain/ del proyecto

    def test_fase_c_proyecto_no_registrado_o_sin_brain(self):
        otro = self._proyecto_registrado(con_brain=False)
        ajeno = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ajeno, True)
        poner(ajeno, ".brain/pendientes.md", "# x\n")
        for p in (ajeno, "../..", "C:/Windows"):
            self.assertEqual(self.pedir("/api/estado?p=" + urllib.parse.quote(p))[0], 404, p)
        self.assertEqual(json.loads(self.pedir("/api/lista?c=lecciones&t=1&p=" + urllib.parse.quote(otro))[1]), [])

    def test_fase_c_titulos_y_subcarpetas(self):
        poner(self.d, ".brain/lecciones/sub/b.md", "sin titulo\n")
        l = {x["r"]: x for x in json.loads(self.pedir("/api/lista?c=lecciones&t=1")[1])}
        self.assertEqual(l[".brain/lecciones/a.md"]["t"], "Lección de heredocs")
        self.assertEqual(l[".brain/lecciones/sub/b.md"]["t"], "b.md")
        self.assertEqual(l[".brain/lecciones/sub/b.md"]["g"], "sub")
        self.assertEqual(l[".brain/lecciones/a.md"]["g"], "")

    def test_fase_c_markdown_sin_html_ni_enlaces_peligrosos(self):
        self.assertNotIn("insertAdjacentHTML", web.PAGINA)
        self.assertNotIn("document.write", web.PAGINA)
        self.assertIn("indexOf('https://')===0", web.PAGINA)  # solo los enlaces https se vuelven enlaces

    def _arbol(self, otro, d=""):
        return self.pedir("/api/arbol?p=%s&d=%s" % (urllib.parse.quote(otro), urllib.parse.quote(d)))

    def _archivo(self, otro, r):
        return self.pedir("/api/archivo?p=%s&r=%s" % (urllib.parse.quote(otro), urllib.parse.quote(r)))

    def test_fase_b_arbol_por_carpetas_y_solo_lectura(self):
        otro = self._proyecto_registrado()
        poner(otro, "src/app.py", "print('hola')\n")
        poner(otro, ".git/config", "[core]\n")
        poner(otro, "node_modules/x/i.js", "x\n")
        for s in (".env", ".env.local", "clave.pem", "id_rsa", "id_rsa.pub", "credentials.json", "gh.token", "Servidor.KEY"):
            poner(otro, s, "SECRETO\n")
        antes = sorted(os.listdir(otro))
        c, t = self._arbol(otro)
        self.assertEqual(c, 200)
        j = json.loads(t)
        self.assertEqual({x["n"] for x in j["carpetas"]}, {".brain", "src"})  # sin .git ni node_modules
        self.assertEqual({x["n"] for x in j["archivos"]}, {"secreto.md"})  # los secretos ni se listan
        sub = json.loads(self._arbol(otro, "src")[1])  # cada carpeta se pide aparte
        self.assertEqual([x["r"] for x in sub["archivos"]], ["src/app.py"])
        self.assertIn("hola", json.loads(self._archivo(otro, "src/app.py")[1])["texto"])
        for s in (".env", "clave.pem", "id_rsa", "credentials.json", "gh.token", "Servidor.KEY", ".git/config", "node_modules/x/i.js"):
            self.assertEqual(self._archivo(otro, s)[0], 404, s)
        self.assertEqual(sorted(os.listdir(otro)), antes)  # nada se escribe
        for m in ("POST", "PUT", "DELETE"):
            self.assertEqual(self.pedir("/api/archivo?p=x&r=y", metodo=m)[0], 405)

    def test_fase_b_no_sale_del_proyecto(self):
        otro = self._proyecto_registrado()
        ajeno = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, ajeno, True)
        poner(ajeno, "fuera.txt", "AJENO\n")
        for d in ("..", "../..", ajeno, "C:/Windows", "src/../../", "/etc"):
            self.assertEqual(self._arbol(otro, d)[0], 404, d)
            self.assertEqual(self._archivo(otro, d + "/fuera.txt")[0], 404, d)
        self.assertEqual(self._archivo(otro, "../" + os.path.basename(ajeno) + "/fuera.txt")[0], 404)
        # sin proyecto o con uno no registrado, nada (tampoco el propio Cerebro por esta vía)
        self.assertEqual(self.pedir("/api/arbol?d=")[0], 404)
        self.assertEqual(self._arbol(ajeno)[0], 404)
        self.assertEqual(self.pedir("/api/arbol?d=", clave=None)[0], 403)
        # un enlace que sale del proyecto ni se lista ni se abre
        enlace = os.path.join(otro, "enlace")
        try:
            os.symlink(ajeno, enlace, target_is_directory=True)
        except (OSError, NotImplementedError):
            if os.name != "nt":
                raise
            import subprocess  # en Windows sin permiso de enlaces: una unión de carpeta (mklink /J), que no lo pide
            subprocess.run(["cmd", "/c", "mklink", "/J", enlace, ajeno], capture_output=True, timeout=20)
        self.assertTrue(os.path.isdir(enlace))
        nombres = {x["n"] for x in json.loads(self._arbol(otro)[1])["carpetas"]}
        self.assertNotIn("enlace", nombres)
        self.assertEqual(self._arbol(otro, "enlace")[0], 404)
        self.assertEqual(self._archivo(otro, "enlace/fuera.txt")[0], 404)
        poner(otro, ".env", "SECRETO\n")
        try:
            os.symlink(os.path.join(otro, ".env"), os.path.join(otro, "inocente.txt"))
        except (OSError, NotImplementedError):
            return  # un enlace a un archivo necesita permiso en Windows: esta parte solo se prueba donde se pueda
        self.assertEqual(self._archivo(otro, "inocente.txt")[0], 404)  # apunta a un secreto

    def test_fase_b_binarios_grandes_y_carpetas_enormes(self):
        otro = self._proyecto_registrado()
        with open(os.path.join(otro, "foto.png"), "wb") as f:
            f.write(b"\x89PNG\x00\x00datos")
        poner(otro, "grande.log", "x" * (web.TOPE_ARCHIVO + 5000))
        b = json.loads(self._archivo(otro, "foto.png")[1])
        self.assertTrue(b["binario"])
        self.assertEqual(b["texto"], "")
        g = json.loads(self._archivo(otro, "grande.log")[1])
        self.assertTrue(g["cortado"])
        self.assertEqual(len(g["texto"]), web.TOPE_ARCHIVO)
        os.makedirs(os.path.join(otro, "muchos"))
        for i in range(web.TOPE_ENTRADAS + 20):
            open(os.path.join(otro, "muchos", "f%04d.txt" % i), "w").close()
        j = json.loads(self._arbol(otro, "muchos")[1])
        self.assertTrue(j["mas"])
        self.assertEqual(len(j["archivos"]), web.TOPE_ENTRADAS)

    def _imagen(self, otro, r):
        req = urllib.request.Request("http://127.0.0.1:%d/api/imagen?p=%s&r=%s" % (self.puerto, urllib.parse.quote(otro), urllib.parse.quote(r)),
                                     headers={"X-Clave": self.clave})
        try:
            with urllib.request.urlopen(req, timeout=10) as res:
                return res.status, res.read(), res.headers
        except urllib.error.HTTPError as e:
            return e.code, b"", e.headers

    def test_imagenes_del_arbol(self):
        otro = self._proyecto_registrado()
        png = b"\x89PNG\r\n\x1a\n\x00\x00datos"
        for n in ("Media/logo.png", "foto.JPG", ".env.png", "programa.exe"):
            ruta = os.path.join(otro, *n.split("/"))
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(ruta, "wb") as f:
                f.write(png)
        poner(otro, "dibujo.svg", "<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>")
        c, datos, cab = self._imagen(otro, "Media/logo.png")
        self.assertEqual((c, datos), (200, png))
        # se sirve como descarga: abierta directamente nunca se pinta como página de esta web (un SVG no ejecuta nada)
        self.assertEqual(cab["Content-Type"], "application/octet-stream")
        self.assertEqual(cab["Content-Disposition"], "attachment")
        self.assertEqual(cab["X-Content-Type-Options"], "nosniff")
        c, _, cab = self._imagen(otro, "dibujo.svg")
        self.assertEqual((c, cab["Content-Type"]), (200, "application/octet-stream"))
        self.assertEqual(self._imagen(otro, "foto.JPG")[0], 200)
        for r in (".env.png", "programa.exe", "../x.png", "secreto.md", "no.png"):  # secreto, no es imagen, sale, no existe
            self.assertEqual(self._imagen(otro, r)[0], 404, r)
        with open(os.path.join(otro, "enorme.png"), "wb") as f:
            f.write(b"\x00" * (web.TOPE_IMAGEN + 1))
        self.assertEqual(self._imagen(otro, "enorme.png")[0], 404)
        self.assertEqual(self.pedir("/api/imagen?r=x.png")[0], 404)  # sin proyecto registrado, nada
        # la página solo deja pintar imágenes desde blobs creados por ella misma
        self.assertIn("img-src blob:", self._imagen(otro, "Media/logo.png")[2]["Content-Security-Policy"])

    @staticmethod
    def _pixeles_png(png):
        """(ancho, alto, tipo de color, filas sin el byte de filtro) de un PNG hecho por `tga_a_png`."""
        import struct
        import zlib
        assert png[:8] == b"\x89PNG\r\n\x1a\n"
        ancho, alto, _, color = struct.unpack(">IIBB", png[16:26])
        i, idat = 8, b""
        while i < len(png):
            n = struct.unpack(">I", png[i:i + 4])[0]
            if png[i + 4:i + 8] == b"IDAT":
                idat += png[i + 8:i + 8 + n]
            i += 12 + n
        crudo = zlib.decompress(idat)
        paso = len(crudo) // alto
        return ancho, alto, color, [crudo[f * paso + 1:(f + 1) * paso] for f in range(alto)]

    def test_tga_se_ve_como_png(self):
        # 2x2, 32 bits, de abajo arriba, sin comprimir (tipo 2): fila de abajo azul y verde, de arriba rojo y blanco
        cab = bytes([0, 0, 2]) + bytes(9) + bytes([2, 0, 2, 0, 32, 8])
        abajo = bytes([255, 0, 0, 255, 0, 255, 0, 255])  # BGRA: azul, verde
        arriba = bytes([0, 0, 255, 255, 255, 255, 255, 128])  # rojo, blanco medio transparente
        ancho, alto, color, filas = self._pixeles_png(web.tga_a_png(cab + abajo + arriba))
        self.assertEqual((ancho, alto, color), (2, 2, 6))
        self.assertEqual(filas[0], bytes([255, 0, 0, 255, 255, 255, 255, 128]))  # arriba primero, en RGBA
        self.assertEqual(filas[1], bytes([0, 0, 255, 255, 0, 255, 0, 255]))
        # el mismo con RLE (tipo 10), 24 bits y origen arriba: un paquete repetido de 3 y uno suelto
        cab = bytes([0, 0, 10]) + bytes(9) + bytes([2, 0, 2, 0, 24, 0x20])
        rle = bytes([0x82, 0, 0, 255]) + bytes([0x00, 255, 0, 0])  # 3 rojos, 1 azul
        _, _, color, filas = self._pixeles_png(web.tga_a_png(cab + rle))
        self.assertEqual(color, 2)
        self.assertEqual(filas, [bytes([255, 0, 0, 255, 0, 0]), bytes([255, 0, 0, 0, 0, 255])])
        # rotos, recortados, enormes o de tipos que no se entienden: no se convierten (y no revientan)
        for malo in (b"", b"x" * 17, cab + rle[:3], bytes([0, 1, 1]) + bytes(9) + bytes([2, 0, 2, 0, 8, 0]),
                     bytes([0, 0, 2]) + bytes(9) + bytes([255, 255, 255, 255, 32, 0])):
            self.assertIsNone(web.tga_a_png(malo))
        # por la web: se pide como imagen y llega en PNG
        otro = self._proyecto_registrado()
        with open(os.path.join(otro, "textura.tga"), "wb") as f:
            f.write(bytes([0, 0, 10]) + bytes(9) + bytes([2, 0, 2, 0, 24, 0x20]) + rle)
        c, datos, _ = self._imagen(otro, "textura.tga")
        self.assertEqual((c, datos[:4]), (200, b"\x89PNG"))
        with open(os.path.join(otro, "roto.tga"), "wb") as f:
            f.write(b"no es un tga")
        self.assertEqual(self._imagen(otro, "roto.tga")[0], 404)

    @staticmethod
    def _blp(compresion, bits_alfa, tipo_alfa, ancho, alto, img, paleta=bytes(1024)):
        import struct
        cab = b"BLP2" + struct.pack("<I", 1) + bytes([compresion, bits_alfa, tipo_alfa, 0]) + struct.pack("<II", ancho, alto)
        cab += struct.pack("<16I", 1172, *([0] * 15)) + struct.pack("<16I", len(img), *([0] * 15)) + paleta
        return cab + img

    def test_blp_se_ve_como_png(self):
        # DXT1 4x4: todo rojo (c0 = rojo puro en 565, índices 0)
        rojo = bytes([0x00, 0xF8, 0, 0]) + bytes(4)
        _, _, color, filas = self._pixeles_png(web.blp_a_png(self._blp(2, 0, 0, 4, 4, rojo)))
        self.assertEqual(color, 6)
        self.assertEqual(filas[0], bytes([255, 0, 0, 255]) * 4)
        # DXT1 con alfa de 1 bit: c0 <= c1 y el índice 3 es transparente
        trans = bytes([0, 0, 0xFF, 0xFF]) + bytes([0xFF] * 4)
        _, _, _, filas = self._pixeles_png(web.blp_a_png(self._blp(2, 1, 0, 4, 4, trans)))
        self.assertEqual(filas[3], bytes(16))
        # DXT5 (el de WoW): el primer píxel opaco (alfa 255), el resto transparente (alfa 0); blanco
        indices = sum(1 << (3 * k) for k in range(1, 16)).to_bytes(6, "little")
        dxt5 = bytes([255, 0]) + indices + bytes([0xFF, 0xFF, 0, 0]) + bytes(4)
        _, _, _, filas = self._pixeles_png(web.blp_a_png(self._blp(2, 8, 7, 4, 4, dxt5)))
        self.assertEqual(filas[0][:8], bytes([255, 255, 255, 255, 255, 255, 255, 0]))
        # DXT3: alfa explícito de 4 bits (15 -> 255)
        dxt3 = bytes([0xFF] * 8) + bytes([0x1F, 0, 0, 0]) + bytes(4)
        _, _, _, filas = self._pixeles_png(web.blp_a_png(self._blp(2, 4, 1, 4, 4, dxt3)))
        self.assertEqual(filas[0][:4], bytes([0, 0, 255, 255]))
        # sin comprimir (BGRA) y de tamaño que no es múltiplo de 4
        _, _, _, filas = self._pixeles_png(web.blp_a_png(self._blp(3, 8, 0, 1, 1, bytes([1, 2, 3, 4]))))
        self.assertEqual(filas, [bytes([3, 2, 1, 4])])
        # paleta (BGRA) con alfa de 8 bits aparte
        paleta = bytes([10, 20, 30, 0]) + bytes(1020)
        _, _, _, filas = self._pixeles_png(web.blp_a_png(self._blp(1, 8, 0, 2, 1, bytes([0, 0, 200, 100]), paleta)))
        self.assertEqual(filas, [bytes([30, 20, 10, 200, 30, 20, 10, 100])])
        # rotos: firma ajena, recortado, desplazamiento fuera del archivo, tipo desconocido, enorme
        bueno = self._blp(2, 0, 0, 4, 4, rojo)
        for malo in (b"", b"BLP1" + bueno[4:], bueno[:1172], bueno[:20] + bytes([255, 255, 0, 0]) + bueno[24:],
                     self._blp(9, 0, 0, 4, 4, rojo), self._blp(2, 0, 0, 8, 8, rojo), self._blp(2, 0, 0, 65535, 65535, rojo)):
            self.assertIsNone(web.blp_a_png(malo))
        # por la web: llega en PNG
        otro = self._proyecto_registrado()
        with open(os.path.join(otro, "Textura.BLP"), "wb") as f:
            f.write(bueno)
        c, datos, _ = self._imagen(otro, "Textura.BLP")
        self.assertEqual((c, datos[:4]), (200, b"\x89PNG"))

    def test_fase_a_clonar_y_borrar_solo_tocan_lo_que_se_ve(self):
        # lo marcado pero oculto por el filtro (o por «forks y archivados») nunca viaja a clonar ni a borrar
        self.assertIn("filter(f=>f.k.checked&&vis(f))", web.PAGINA)
        self.assertIn("if(vis(f))f.k.checked=todo.checked", web.PAGINA)  # «marcar todo» solo marca lo visible

    def test_spec_098_tres_columnas(self):
        # índice, subíndice y contenido; en Cerebro el subíndice se oculta (dos columnas)
        p = web.PAGINA
        for marca in ('id="ind"', 'id="lado"', 'id="cuerpo"', 'id="franja"', "main.cerebro #lado{display:none}"):
            self.assertIn(marca, p)
        # Disco y Nube, «Añadir directorio / Cargar» y árbol que se despliega dentro de la columna
        for marca in ("T.web_disco", "T.web_nube", "T.web_anadir_dir", "T.web_cargar", "function carp(", "function arbol("):
            self.assertIn(marca, p)
        # Nube solo lista lo que no está clonado ni es fork o archivado
        self.assertIn("filter(r=>!r.local&&!r.fork&&!r.archivado)", p)
        # la barra de secciones de arriba ya no existe
        self.assertNotIn('id="nav"', p)

    def test_sin_funciones_js_repetidas(self):
        # v1.102.1: dos «function barra» (layout y progreso) se pisaban: la segunda anulaba a la primera y,
        # al pulsar Proyectos o un repositorio de Nube, el subíndice con las opciones quedaba oculto
        import re
        nombres = re.findall(r"^(?:async\s+)?function\s+([A-Za-z_$][\w$]*)\s*\(", web.PAGINA, re.M)  # solo primer nivel: las anidadas (sangradas) no chocan
        repetidos = sorted({n for n in nombres if nombres.count(n) > 1})
        self.assertEqual(repetidos, [], "funciones JS definidas dos veces: %s" % repetidos)

    def test_nube_ya_en_servidor_ofrece_guardar_en_pc(self):
        # v1.98.1: si todo lo marcado ya tiene copia en el servidor, «Simular» ofrece guardarlo en el PC en vez de quedarse en blanco
        p = web.PAGINA
        for marca in ("r.estado==='saltado'", "T.web_pc_guardar_ya", "if(!d.nuevos){if(SERV&&ya.length)"):
            self.assertIn(marca, p)

    def test_desplegar_y_replegar_todo(self):
        # v1.87.0: arriba de cada columna de árbol, «Desplegar todo» y «Replegar todo»; desplegar va por tandas con tope
        p = web.PAGINA
        for marca in ("function desplegar(", "function plegado(", "TOPE_DESPLEGAR=200", "T.web_desplegar_tope",
                      "plegado(ind);buscador(ind)", "plegado(lado);buscador(lado)"):
            self.assertIn(marca, p)

    def test_textos_en_los_dos_idiomas_y_pagina_sin_inyeccion(self):
        es = {k for k in web.TEXTOS["es"] if k.startswith("web_")}
        en = {k for k in web.TEXTOS["en"] if k.startswith("web_")}
        self.assertEqual(es, en)
        self.assertTrue(es)
        pagina = web.PAGINA
        self.assertNotIn("innerHTML", pagina)  # los documentos se pintan con textContent
        usadas = {x for x in __import__("re").findall(r"T\.(web_\w+)", pagina)}
        self.assertTrue(usadas <= es, usadas - es)


GUION_NODE = r"""
const fs=require('fs');const html=fs.readFileSync(process.argv[2],'utf8');
function grab(n){const i=html.indexOf('function '+n+'(');let d=0,k=html.indexOf('{',i);for(;k<html.length;k++){if(html[k]=='{')d++;else if(html[k]=='}'){d--;if(!d)break}}return html.slice(i,k+1)}
const mk=()=>({children:[],style:{},appendChild(c){this.children.push(c)}});
global.document={createElement:()=>mk(),createTextNode:()=>mk()};global.el=()=>mk();
eval(html.match(/const RI=.*;/)[0].replace('const RI','global.RI')+';'+grab('inl')+';'+grab('md')+';global.md=md;');
md(fs.readFileSync(process.argv[3],'utf8'));console.log('ok');
"""


@unittest.skipUnless(shutil.which("node"), "sin node no se puede ejecutar el dibujador de la página")
class TestDibujoMarkdown(unittest.TestCase):
    """El dibujador de documentos de la página no se cuelga con saltos de línea de Windows ni con líneas raras (colgó «Lecciones»)."""

    def correr(self, texto):
        import subprocess
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        for nombre, contenido in (("p.html", web.PAGINA.replace("%%", "%")), ("g.js", GUION_NODE), ("t.md", None)):
            with open(os.path.join(d, nombre), "w", encoding="utf-8", newline="") as f:
                f.write(contenido if contenido is not None else texto)
        try:
            r = subprocess.run(["node", os.path.join(d, "g.js"), os.path.join(d, "p.html"), os.path.join(d, "t.md")],
                               capture_output=True, text=True, timeout=20)
        except subprocess.TimeoutExpired:
            self.fail("el dibujador se quedó en un bucle")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "ok"), r.stderr[-300:])

    def test_saltos_de_linea_de_windows(self):
        self.correr("# Título\r\n\r\ntexto uno\r\ntexto dos\r\n\r\n- punto a\r\n- punto b\r\n\r\n## Otro\r\n\r\n> cita\r\n\r\n| a | b |\r\n|---|---|\r\n| 1 | 2 |\r\n")

    def test_lineas_raras_no_cuelgan(self):
        self.correr("  ## con sangría\n\n```\nsin cerrar\n\n#\n\n-\n\n|\n\n \n\n> \n")


if __name__ == "__main__":
    unittest.main()
