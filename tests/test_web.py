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
