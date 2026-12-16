# -*- coding: utf-8 -*-
"""Spec 110: el mapa interactivo de los módulos (mapa.py) y lo que lee de modulos.py."""
import json
import os
import re
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, ".brain", "guardianes"))
import mapa  # noqa: E402
import modulos  # noqa: E402
import textos  # noqa: E402

CABECERA = ("# Mapa\n\n| Módulo | Qué hace | Carpeta | Entrada | Usa | Pruebas |\n"
            "| :--- | :--- | :--- | :--- | :--- | :--- |\n")


def datos_incrustados(html):
    """Los datos que lleva la página, leídos como lo haría el navegador."""
    m = re.search(r'<script id="datos" type="application/json">(.*?)</script>', html, re.S)
    return json.loads(m.group(1))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = self.tmp.name
        for carpeta in ("app/avisos", "app/cobros", "app/base"):
            os.makedirs(os.path.join(self.raiz, carpeta))
        for p in ("avisos", "cobros", "base"):
            self.escribir("tests/test_%s.py" % p, "")

    def tearDown(self):
        self.tmp.cleanup()

    def escribir(self, rel, texto):
        ruta = os.path.join(self.raiz, rel)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(texto)

    def mapa(self, *filas):
        self.escribir(modulos.MAPA, CABECERA + "".join(filas))

    def html(self, cfg=None):
        ruta, mensajes = mapa.generar(self.raiz, cfg)
        self.assertTrue(ruta, mensajes)
        with open(ruta, encoding="utf-8") as f:
            return f.read()


def fila(nombre, carpeta="-", usa="nada", pruebas="-", hace="hace algo", entrada="entrar()"):
    return "| %s | %s | %s | %s | %s | %s |\n" % (nombre, hace, carpeta, entrada, usa, pruebas)


class TestLeerMapaAmpliado(Base):
    def test_devuelve_lo_de_antes_y_lo_nuevo(self):
        self.mapa(fila("avisos", "`app/avisos`", "base, cobros", "tests/test_avisos.py", "manda avisos", "enviar()"))
        m = modulos.leer_mapa(self.raiz)[0]
        self.assertEqual(("avisos", ["app/avisos"], ["tests/test_avisos.py"], False),
                         (m["nombre"], m["rutas"], m["pruebas"], m["por_crear"]))
        self.assertEqual(("manda avisos", "enviar()", ["base", "cobros"]), (m["que_hace"], m["entrada"], m["usa"]))

    def test_usa_nada_es_lista_vacia_y_no_repite(self):
        self.mapa(fila("a", usa="nada"), fila("b", usa="a, A, a"), fila("c", usa="-"))
        usa = [m["usa"] for m in modulos.leer_mapa(self.raiz)]
        self.assertEqual([[], ["a"], []], usa)


class TestGenerar(Base):
    def test_sin_mapa_no_genera_nada(self):
        ruta, mensajes = mapa.generar(self.raiz)
        self.assertIsNone(ruta)
        self.assertIn(textos.t("es", "mapa_sin_mapa"), mensajes)
        self.assertFalse(os.path.exists(os.path.join(self.raiz, ".brain", "mapa")))

    def test_mapa_vacio_no_genera_nada(self):
        self.mapa()
        ruta, mensajes = mapa.generar(self.raiz)
        self.assertIsNone(ruta)
        self.assertFalse(os.path.exists(os.path.join(self.raiz, ".brain", "mapa")))

    def test_dos_modulos_con_dependencia(self):
        self.mapa(fila("base", "`app/base`", "nada", "tests/test_base.py"),
                  fila("avisos", "`app/avisos`", "base", "tests/test_avisos.py"))
        html = self.html()
        d = datos_incrustados(html)
        self.assertEqual(["base", "avisos"], [n["nombre"] for n in d["nodos"]])
        self.assertEqual([{"de": 1, "a": 0, "ciclo": False}], d["lineas"])
        self.assertLess(d["nodos"][0]["x"], d["nodos"][1]["x"], "lo usado va en la columna anterior")
        self.assertEqual("completo", d["nodos"][0]["estado"])

    def test_el_estado_sale_de_lo_que_comprueba_el_guardian(self):
        self.mapa(fila("completo", "`app/base`", "nada", "tests/test_base.py"),
                  fila("sinprueba", "`app/avisos`", "nada", "-"),
                  fila("mezclado", "-", "nada", "tests/test_cobros.py"),
                  fila("futuro", "`app/futuro` (por crear)", "nada", "-"),
                  fila("roto", "`app/no_existe`", "nada", "tests/test_avisos.py"))
        estados = [n["estado"] for n in datos_incrustados(self.html())["nodos"]]
        self.assertEqual(["completo", "sin_pruebas", "sin_carpeta", "por_crear", "con_fallos"], estados)

    def test_ciclo_se_dibuja_discontinuo_y_avisa(self):
        self.mapa(fila("a", "`app/base`", "b", "tests/test_base.py"), fila("b", "`app/avisos`", "a", "tests/test_avisos.py"))
        d = datos_incrustados(self.html())
        self.assertEqual(1, sum(1 for l in d["lineas"] if l["ciclo"]))
        self.assertTrue(all(n["ciclo"] for n in d["nodos"]))
        self.assertTrue(any("↔" in a for a in d["avisos"]))

    def test_nombre_desconocido_en_usa_es_tarjeta_fuera_del_mapa(self):
        self.mapa(fila("avisos", "`app/avisos`", "correo", "tests/test_avisos.py"))
        d = datos_incrustados(self.html())
        fuera = [n for n in d["nodos"] if n["fuera"]]
        self.assertEqual(["correo"], [n["nombre"] for n in fuera])
        self.assertEqual("fuera", fuera[0]["estado"])
        self.assertIn(textos.t("es", "mapa_aviso_fuera", "avisos", "correo"), d["avisos"])

    def test_celda_con_script_no_cierra_la_etiqueta(self):
        malo = "</script><script>alert(1)</script><!-- &"
        self.mapa(fila("avisos", "`app/avisos`", "nada", "tests/test_avisos.py", hace=malo, entrada="<img src=x onerror=alert(1)>"))
        html = self.html()
        self.assertEqual(2, html.count("<script"), "solo los dos script del propio mapa")
        self.assertEqual(2, html.count("</script>"))
        self.assertNotIn("<img", html)
        self.assertEqual(malo, datos_incrustados(html)["nodos"][0]["hace"])

    def test_nombre_de_proyecto_se_escapa(self):
        self.mapa(fila("avisos"))
        datos, _ = mapa.construir(self.raiz)
        pagina = mapa.pagina(datos, "<b>x</b>", "es")
        self.assertNotIn("<b>x</b>", pagina)

    def test_sin_direcciones_de_internet_y_con_politica_estricta(self):
        self.mapa(fila("avisos", "`app/avisos`", "nada", "tests/test_avisos.py"))
        html = self.html()
        self.assertNotRegex(html.lower(), r"https?:|ftp:|//[a-z]")
        self.assertIn("default-src 'none'", html)
        self.assertNotRegex(html, r"""(src|href)\s*=\s*["']?(//|\w+:)""")

    def test_mas_de_40_modulos_genera_y_avisa(self):
        self.mapa(*[fila("m%d" % i) for i in range(41)])
        ruta, mensajes = mapa.generar(self.raiz)
        self.assertTrue(os.path.isfile(ruta))
        self.assertIn(textos.t("es", "mapa_mas_de_40", 41), mensajes)

    def test_no_se_sube_a_git(self):
        self.mapa(fila("avisos"))
        ruta, _ = mapa.generar(self.raiz)
        with open(os.path.join(os.path.dirname(ruta), ".gitignore"), encoding="utf-8") as f:
            self.assertEqual("*", f.read().strip())

    def test_ingles(self):
        self.mapa(fila("avisos"))
        html = self.html({"idioma": "en"})
        self.assertIn('lang="en"', html)
        self.assertIn(textos.t("en", "mapa_buscar"), html)
        self.assertNotIn(textos.t("es", "mapa_buscar"), html)

    def test_dibujo_del_proyecto_de_prueba_sin_solapes(self):
        """Dos tarjetas de la misma columna no se pisan."""
        self.mapa(*[fila("m%d" % i) for i in range(6)])
        nodos = datos_incrustados(self.html())["nodos"]
        ys = sorted(n["y"] for n in nodos if n["x"] == 0)
        self.assertTrue(all(b - a >= mapa.ALTO for a, b in zip(ys, ys[1:])))


class TestParidad(unittest.TestCase):
    def test_las_claves_del_mapa_estan_en_los_dos_idiomas(self):
        claves = [c for c in textos.TEXTOS["es"] if c.startswith("mapa_")]
        self.assertGreater(len(claves), 30)
        for c in claves:
            self.assertIn(c, textos.TEXTOS["en"])


if __name__ == "__main__":
    unittest.main()
