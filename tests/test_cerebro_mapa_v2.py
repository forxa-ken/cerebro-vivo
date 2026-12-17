# -*- coding: utf-8 -*-
"""Spec 111: mapa de módulos, versión 2 (interior de cada módulo, specs y avance, zonas y fotos)."""
import base64
import builtins
import os
import re
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(__file__))
from test_cerebro_mapa import Base, datos_incrustados, fila  # noqa: E402
import mapa  # noqa: E402
import modulos  # noqa: E402
import textos  # noqa: E402

CABECERA_ZONA = ("# Mapa\n\n| Módulo | Qué hace | Carpeta | Entrada | Usa | Pruebas | Zona |\n"
                 "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |\n")
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 40
JPG = b"\xff\xd8\xff\xe0" + b"\x00" * 40
WEBP = b"RIFF\x00\x00\x00\x00WEBP" + b"\x00" * 40


def escribir_bytes(raiz, rel, datos):
    ruta = os.path.join(raiz, rel)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "wb") as f:
        f.write(datos)


class TestInterior(Base):
    def nodo(self, nombre):
        return next(n for n in datos_incrustados(self.html())["nodos"] if n["nombre"] == nombre)

    def test_agrupa_codigo_pruebas_y_otros(self):
        escribir_bytes(self.raiz, "app/avisos/enviar.py", b"x = 1\n")
        self.escribir("app/avisos/test_enviar.py", "")
        self.escribir("app/avisos/LEEME.md", "texto")
        self.mapa(fila("avisos", "`app/avisos`", pruebas="tests/test_avisos.py"))
        a = self.nodo("avisos")["archivos"]
        self.assertEqual([f[0] for f in a["codigo"]], ["app/avisos/enviar.py"])
        self.assertEqual(sorted(f[0] for f in a["pruebas"]), ["app/avisos/test_enviar.py", "tests/test_avisos.py"])
        self.assertEqual([f[0] for f in a["otros"]], ["app/avisos/LEEME.md"])
        self.assertEqual(a["n"], [1, 2, 1])
        ruta, tam, fecha = a["codigo"][0]
        self.assertEqual(tam, len("x = 1\n"))
        self.assertRegex(fecha, r"^\d{4}-\d{2}-\d{2}$")
        self.assertRegex(a["ultimo"], r"^\d{4}-\d{2}-\d{2}$")

    def test_ignora_carpetas_de_trabajo_y_secretos(self):
        self.escribir("app/avisos/bien.py", "")
        for rel in ("app/avisos/__pycache__/x.pyc", "app/avisos/node_modules/m.js", "app/avisos/.git/config",
                    "app/avisos/entorno/pyvenv.cfg", "app/avisos/entorno/lib/z.py", "app/avisos/.env",
                    "app/avisos/.env.local", "app/avisos/clave.pem"):
            self.escribir(rel, "secreto")
        self.mapa(fila("avisos", "`app/avisos`"))
        rutas = [f[0] for g in ("codigo", "pruebas", "otros") for f in self.nodo("avisos")["archivos"][g]]
        self.assertEqual(rutas, ["app/avisos/bien.py"])

    def test_respeta_archivos_secretos_de_la_configuracion(self):
        self.escribir("app/avisos/bien.py", "")
        self.escribir("app/avisos/claves.txt", "secreto")
        self.mapa(fila("avisos", "`app/avisos`"))
        ruta, _ = mapa.generar(self.raiz, {"secretos": {"archivos_secretos": ["claves.txt"]}})
        with open(ruta, encoding="utf-8") as f:
            nodo = next(n for n in datos_incrustados(f.read())["nodos"] if n["nombre"] == "avisos")
        self.assertEqual([f[0] for g in ("codigo", "otros") for f in nodo["archivos"][g]], ["app/avisos/bien.py"])

    def test_no_abre_el_contenido_de_los_archivos(self):
        self.escribir("app/avisos/enviar.py", "x")
        self.mapa(fila("avisos", "`app/avisos`", pruebas="tests/test_avisos.py"))
        abiertos = []
        real = builtins.open

        def espia(archivo, *a, **k):
            abiertos.append(str(archivo))
            return real(archivo, *a, **k)
        with mock.patch("builtins.open", espia):
            mapa.generar(self.raiz)
        propios = [a for a in abiertos if "enviar.py" in a or "test_avisos.py" in a]
        self.assertEqual(propios, [])

    def test_tope_por_modulo_cuenta_y_avisa(self):
        for i in range(230):
            self.escribir("app/avisos/f%03d.py" % i, "")
        self.mapa(fila("avisos", "`app/avisos`"))
        a = self.nodo("avisos")["archivos"]
        self.assertEqual(len(a["codigo"]), 200)
        self.assertEqual(a["n"][0], 230)
        self.assertEqual(a["omitidos"], 30)

    def test_tope_total(self):
        for i in range(4):
            self.escribir("app/avisos/a%d.py" % i, "")
            self.escribir("app/cobros/c%d.py" % i, "")
        self.mapa(fila("avisos", "`app/avisos`"), fila("cobros", "`app/cobros`"))
        with mock.patch.object(mapa, "MAX_TOTAL", 5):
            datos, mensajes = mapa.construir(self.raiz)
        nodos = {n["nombre"]: n for n in datos["nodos"]}
        self.assertEqual(len(nodos["avisos"]["archivos"]["codigo"]), 4)
        self.assertEqual(len(nodos["cobros"]["archivos"]["codigo"]), 1)
        self.assertEqual(nodos["cobros"]["archivos"]["n"][0], 4)
        self.assertEqual(nodos["cobros"]["archivos"]["omitidos"], 3)

    def test_modulo_sin_carpeta_o_por_crear_no_trae_archivos(self):
        self.mapa(fila("avisos", "-"), fila("cobros", "`app/nueva` (por crear)"))
        for nombre in ("avisos", "cobros"):
            self.assertEqual(self.nodo(nombre)["archivos"]["n"], [0, 0, 0])

    def test_no_sale_de_la_raiz_del_proyecto(self):
        self.mapa(fila("avisos", "`../fuera`"))
        self.assertEqual(self.nodo("avisos")["archivos"]["n"], [0, 0, 0])


class TestSpecsYAvance(Base):
    def spec(self, num, titulo, modulos_texto):
        self.escribir(".brain/specs/%03d-algo.md" % num, "# Spec %d: %s\n\n## 1. Qué\nhola\n\n## 5. Módulos que toca\n%s\n\n## 6. Otra cosa\navisos\n"
                      % (num, titulo, modulos_texto))

    def pendientes(self, falta="", espera=""):
        self.escribir(".brain/pendientes.md", "# Pendientes\n\n## Falta programar (IA)\n%s\n\n## Esperando tu prueba (Darwin)\n%s\n\n## Acciones tuyas\n" % (falta, espera))

    def nodos(self):
        return {n["nombre"]: n for n in datos_incrustados(self.html())["nodos"]}

    def test_specs_por_coincidencia_exacta_en_su_apartado(self):
        self.spec(7, "Cobrar más", "- **Cambian:** **cobros** y base.")
        self.spec(8, "Otra", "- **Cambian:** cobros-nuevos.")  # no es el nombre exacto
        self.mapa(fila("avisos", "`app/avisos`"), fila("cobros", "`app/cobros`"), fila("base", "`app/base`"))
        n = self.nodos()
        self.assertEqual([s["num"] for s in n["cobros"]["specs"]], [7])
        self.assertEqual(n["cobros"]["specs"][0]["titulo"], "Cobrar más")
        self.assertEqual([s["num"] for s in n["base"]["specs"]], [7])
        self.assertEqual(n["avisos"]["specs"], [])  # «avisos» solo sale en otro apartado: no se inventa

    def test_pendientes_que_citan_esas_specs(self):
        self.spec(7, "Cobrar más", "cobros")
        self.spec(9, "Algo", "avisos")
        self.pendientes(falta="- **3:** (spec 7) cobrar con tarjeta. Falta programar.\n- **4:** (specs 5, 9) avisos.",
                        espera="- **5:** (spec 9, v1.2) avisos probados.")
        self.mapa(fila("avisos", "`app/avisos`"), fila("cobros", "`app/cobros`"), fila("base", "`app/base`"))
        n = self.nodos()
        self.assertEqual([p["n"] for p in n["cobros"]["pend"]], [3])
        self.assertEqual([p["n"] for p in n["avisos"]["pend"]], [4, 5])
        self.assertEqual(n["cobros"]["avance"], "falta")
        self.assertEqual(n["avisos"]["avance"], "falta")
        self.assertIsNone(n["base"]["avance"])

    def test_rangos_de_specs(self):
        self.assertEqual(mapa._numeros("(specs 097, 099-101) web"), {97, 99, 100, 101})
        self.assertEqual(mapa._numeros("sin nada"), set())

    def test_espera_y_al_dia(self):
        self.spec(7, "Cobrar", "cobros")
        self.spec(9, "Avisar", "avisos")
        self.pendientes(espera="- **5:** (spec 9) avisos hechos.")
        self.mapa(fila("avisos", "`app/avisos`"), fila("cobros", "`app/cobros`"), fila("base", "`app/base`"))
        n = self.nodos()
        self.assertEqual(n["avisos"]["avance"], "espera")
        self.assertEqual(n["cobros"]["avance"], "al_dia")  # tiene spec y nada pendiente
        self.assertIsNone(n["base"]["avance"])  # sin spec que lo nombre: no se dice nada

    def test_sin_formato_de_pendientes_no_hay_insignias(self):
        self.spec(7, "Cobrar", "cobros")
        self.escribir(".brain/pendientes.md", "# Cosas por hacer\n\n- hacer algo (spec 7)\n")
        self.mapa(fila("cobros", "`app/cobros`"))
        n = self.nodos()
        self.assertIsNone(n["cobros"]["avance"])
        self.assertEqual(n["cobros"]["pend"], [])
        self.assertNotIn("av-falta", self.html().split("<script")[0].split("<main>")[1])

    def test_sin_pendientes_ni_specs_no_falla(self):
        self.mapa(fila("cobros", "`app/cobros`"))
        n = self.nodos()
        self.assertEqual(n["cobros"]["specs"], [])
        self.assertIsNone(n["cobros"]["avance"])

    def test_formato_en_ingles(self):
        self.spec(7, "Charge", "cobros")
        self.escribir(".brain/pendientes.md", "# Pending\n\n## To program (AI)\n- **1:** (spec 7) charge.\n\n## Waiting for your test (Darwin)\n")
        self.mapa(fila("cobros", "`app/cobros`"))
        self.assertEqual(self.nodos()["cobros"]["avance"], "falta")


class TestZonas(Base):
    def mapa_zonas(self, *filas):
        self.escribir(modulos.MAPA, CABECERA_ZONA + "".join(filas))

    def test_leer_mapa_devuelve_zona_vacia_si_no_hay_columna(self):
        self.mapa(fila("avisos", "`app/avisos`"))
        self.assertEqual(modulos.leer_mapa(self.raiz)[0]["zona"], "")

    def test_leer_mapa_devuelve_la_zona(self):
        self.mapa_zonas("| avisos | hace | `app/avisos` | e() | nada | - | Memoria |\n", "| cobros | hace | `app/cobros` | e() | nada | - |  |\n")
        zonas = [m["zona"] for m in modulos.leer_mapa(self.raiz)]
        self.assertEqual(zonas, ["Memoria", ""])

    def test_sin_zonas_el_mapa_sale_como_antes(self):
        self.mapa(fila("avisos", "`app/avisos`", "base"), fila("base", "`app/base`"))
        d = datos_incrustados(self.html())
        self.assertEqual(d["zonas"], [])
        ys = sorted(n["y"] for n in d["nodos"])
        self.assertEqual(ys[0], 0)

    def test_con_zonas_hay_recuadros_y_no_se_pisan_las_tarjetas(self):
        self.mapa_zonas("| avisos | hace | `app/avisos` | e() | nada | - | Alfa |\n",
                        "| cobros | hace | `app/cobros` | e() | nada | - | Beta |\n",
                        "| base | hace | `app/base` | e() | nada | - | Alfa |\n")
        d = datos_incrustados(self.html())
        self.assertEqual(sorted(z["nombre"] for z in d["zonas"]), ["Alfa", "Beta"])
        por = {n["nombre"]: n for n in d["nodos"]}
        for nombre, zona in (("avisos", "Alfa"), ("base", "Alfa"), ("cobros", "Beta")):
            n = por[nombre]
            dentro = [z for z in d["zonas"] if z["nombre"] == zona and z["x"] <= n["x"] and z["y"] <= n["y"]
                      and n["x"] + d["ancho_tarjeta"] <= z["x"] + z["w"] and n["y"] + d["alto_tarjeta"] <= z["y"] + z["h"]]
            self.assertTrue(dentro, nombre)
        for a in d["zonas"]:
            for b in d["zonas"]:
                if a is not b and a["x"] == b["x"]:
                    self.assertTrue(a["y"] + a["h"] <= b["y"] or b["y"] + b["h"] <= a["y"])
        for n in d["nodos"]:
            self.assertGreaterEqual(n["y"] - 30, 0 - 1)
            self.assertLessEqual(n["y"] + d["alto_tarjeta"], d["alto"])


class TestFotos(Base):
    def nodo(self, nombre="avisos"):
        ruta, mensajes = mapa.generar(self.raiz)
        with open(ruta, encoding="utf-8") as f:
            html = f.read()
        return next(n for n in datos_incrustados(html)["nodos"] if n["nombre"] == nombre), mensajes, html

    def preparar(self, nombre_archivo, datos):
        self.mapa(fila("avisos", "`app/avisos`"))
        escribir_bytes(self.raiz, ".brain/architecture/mapa-imagenes/" + nombre_archivo, datos)

    def test_acepta_png_jpg_y_webp_verdaderos(self):
        for ext, datos, mime in (("png", PNG, "image/png"), ("jpg", JPG, "image/jpeg"), ("webp", WEBP, "image/webp")):
            carpeta = os.path.join(self.raiz, ".brain", "architecture", "mapa-imagenes")
            if os.path.isdir(carpeta):
                for a in os.listdir(carpeta):
                    os.remove(os.path.join(carpeta, a))
            self.preparar("avisos." + ext, datos)
            n, mensajes, _ = self.nodo()
            self.assertTrue(n["foto"]["src"].startswith("data:%s;base64," % mime), ext)
            self.assertEqual(base64.b64decode(n["foto"]["src"].split(",", 1)[1]), datos)
            self.assertIn("avisos." + ext, n["foto"]["pie"])
            self.assertRegex(n["foto"]["pie"], r"\d{4}-\d{2}-\d{2}")

    def test_rechaza_svg(self):
        self.preparar("avisos.svg", b"<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>")
        n, mensajes, html = self.nodo()
        self.assertIsNone(n["foto"])
        self.assertNotIn("svg+xml", html)
        self.assertNotIn("alert(1)", html)

    def test_rechaza_imagen_con_cabecera_falsa(self):
        self.preparar("avisos.png", b"<svg onload=alert(1)>")
        n, mensajes, html = self.nodo()
        self.assertIsNone(n["foto"])
        self.assertTrue(any("avisos.png" in m for m in mensajes))
        self.assertNotIn("onload=alert", html)

    def test_rechaza_imagen_grande(self):
        self.preparar("avisos.png", PNG + b"\x00" * (300 * 1024))
        n, mensajes, _ = self.nodo()
        self.assertIsNone(n["foto"])
        self.assertTrue(any("300 KB" in m for m in mensajes))

    def test_tope_total_de_imagenes(self):
        self.mapa(fila("avisos", "`app/avisos`"), fila("cobros", "`app/cobros`"))
        escribir_bytes(self.raiz, ".brain/architecture/mapa-imagenes/avisos.png", PNG)
        escribir_bytes(self.raiz, ".brain/architecture/mapa-imagenes/cobros.png", PNG)
        with mock.patch.object(mapa, "MAX_FOTOS", len(PNG) + 10):
            datos, mensajes = mapa.construir(self.raiz)
        por = {n["nombre"]: n for n in datos["nodos"]}
        self.assertIsNotNone(por["avisos"]["foto"])
        self.assertIsNone(por["cobros"]["foto"])
        self.assertTrue(any("3 MB" in m for m in datos["avisos"]))

    def test_nombre_de_modulo_no_sale_de_la_carpeta(self):
        self.mapa(fila("../avisos", "-"))
        escribir_bytes(self.raiz, ".brain/architecture/avisos.png", PNG)
        n, _, _ = self.nodo("../avisos")
        self.assertIsNone(n["foto"])


class TestPaginaSegura(Base):
    def test_sin_direcciones_http_con_foto_y_zonas(self):
        self.escribir(modulos.MAPA, CABECERA_ZONA + "| avisos | hace | `app/avisos` | e() | nada | - | Alfa |\n")
        escribir_bytes(self.raiz, ".brain/architecture/mapa-imagenes/avisos.png", PNG)
        html = self.html()
        self.assertNotRegex(html, r"https?://")
        self.assertIn("default-src 'none'", html)
        self.assertIn("img-src data:", html)
        self.assertIn("data:image/png;base64,", html)

    def test_textos_peligrosos_van_escapados(self):
        malo = "</script><script>alert(1)</script>"
        self.escribir(".brain/specs/007-x.md", "# Spec 7: %s\n\n## 4. Módulos que toca\ncobros\n" % malo)
        self.escribir(".brain/pendientes.md", "# P\n\n## Falta programar (IA)\n- **1:** (spec 7) %s\n\n## Esperando tu prueba (D)\n" % malo)
        self.escribir(modulos.MAPA, CABECERA_ZONA + "| cobros | %s | `app/cobros` | e() | nada | - | %s |\n" % (malo, malo))
        html = self.html()
        self.assertEqual(html.count("</script>"), 2)  # solo las dos etiquetas de la propia página
        self.assertNotIn("<script>alert(1)", html)
        d = datos_incrustados(html)
        self.assertEqual(d["nodos"][0]["zona"], malo)  # el texto llega entero, como texto

    def test_nombre_de_archivo_con_html_va_escapado(self):
        nombre = "<b>x</b>.py"
        try:
            self.escribir("app/avisos/" + nombre, "")
        except OSError:
            self.skipTest("este sistema no admite ese nombre de archivo")
        self.mapa(fila("avisos", "`app/avisos`"))
        html = self.html()
        self.assertNotIn("<b>x</b>", html)
        self.assertEqual(html.count("</script>"), 2)

    def test_la_pagina_lleva_pista_leyenda_y_aviso_de_rutas(self):
        self.mapa(fila("avisos", "`app/avisos`"))
        html = self.html()
        self.assertIn("doble clic para entrar", html)
        self.assertIn("rutas reales", html)
        self.assertNotIn("av-falta", html.split("<script")[0].split("<main>")[1])  # sin pendientes no hay insignias en la leyenda


class TestTextos(unittest.TestCase):
    def test_paridad_es_en_de_los_textos_del_mapa(self):
        es = {k for k in textos.TEXTOS["es"] if k.startswith("mapa_")}
        en = {k for k in textos.TEXTOS["en"] if k.startswith("mapa_")}
        self.assertEqual(es, en)
        for k in ("mapa_pista", "mapa_entrar", "mapa_volver", "mapa_a_falta", "mapa_f_specs", "mapa_aviso_foto"):
            self.assertIn(k, es)

    def test_la_pagina_sale_en_ingles(self):
        self.assertIn("double-click", textos.t("en", "mapa_pista"))


if __name__ == "__main__":
    unittest.main()
