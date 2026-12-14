# -*- coding: utf-8 -*-
"""Spec 109: el mapa de módulos del proyecto (`.brain/architecture/modulos.md`) cuadra con sus carpetas."""
import os
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, ".brain", "guardianes"))
import modulos  # noqa: E402

CABECERA = ("# Mapa\n\n| Módulo | Qué hace | Carpeta | Entrada | Usa | Pruebas |\n"
            "| :--- | :--- | :--- | :--- | :--- | :--- |\n")


def fila(nombre, carpeta, pruebas):
    return "| %s | hace algo | `%s` | entrar() | nada | %s |\n" % (nombre, carpeta, pruebas)


class TestMapaDelProyecto(unittest.TestCase):
    def test_el_mapa_del_proyecto_cuadra(self):
        fallos = modulos.analizar(RAIZ, modulos.cargar_config())
        self.assertEqual([], fallos, "\n".join(fallos))


class TestComprobaciones(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.raiz = self.tmp.name
        for carpeta in ("app/avisos", "app/cobros"):
            os.makedirs(os.path.join(self.raiz, carpeta))
        self.escribir("tests/test_avisos.py", "")
        self.escribir("tests/test_cobros.py", "")

    def tearDown(self):
        self.tmp.cleanup()

    def escribir(self, rel, texto):
        ruta = os.path.join(self.raiz, rel)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(texto)

    def mapa(self, *filas):
        self.escribir(modulos.MAPA, CABECERA + "".join(filas) + "\n## Cómo se rellena\n| a | b |\n")

    def analizar(self, raiz_modulos=""):
        return modulos.analizar(self.raiz, {"modulos_raiz": raiz_modulos})

    def test_sin_mapa_o_vacio_no_comprueba_nada(self):
        self.assertEqual([], self.analizar("app"))
        self.mapa()
        self.assertEqual([], self.analizar("app"))

    def test_mapa_correcto(self):
        self.mapa(fila("avisos", "app/avisos", "tests/test_avisos.py"),
                  fila("cobros", "app\\cobros/", "`tests/test_cobros.py`, tests/test_avisos.py"))
        self.assertEqual([], self.analizar("app"))
        self.assertEqual(["avisos", "cobros"], [m["nombre"] for m in modulos.leer_mapa(self.raiz)])

    def test_carpeta_o_prueba_que_no_existe(self):
        self.mapa(fila("avisos", "app/correo", "tests/test_no.py"))
        fallos = self.analizar()
        self.assertEqual(2, len(fallos))
        self.assertIn("app/correo", fallos[0])
        self.assertIn("tests/test_no.py", fallos[1])

    def test_modulo_sin_carpeta_o_sin_pruebas_avisa_pero_no_falla(self):
        self.mapa(fila("avisos", "", "-"))
        fallos, avisos = modulos.revisar(self.raiz, {})
        self.assertEqual([], fallos)
        self.assertEqual(2, len(avisos))

    def test_modulo_por_crear_no_exige_que_exista(self):
        for marca in ("app/correo` (por crear) `", "app/correo` (to be created) `"):
            self.mapa(fila("correo", marca, "tests/test_correo.py"))
            fallos, avisos = modulos.revisar(self.raiz, {})
            self.assertEqual([], fallos)
            self.assertEqual(1, len(avisos))

    def test_modulo_por_crear_no_puede_ir_dentro_de_otro(self):
        self.mapa(fila("avisos", "app/avisos", "tests/test_avisos.py"),
                  fila("correo", "app/avisos/correo (por crear)", "-"))
        self.assertEqual(1, len(self.analizar()))

    def test_proyecto_plano_con_un_archivo_por_funcionalidad(self):
        for n in ("avisos.lua", "cobros.lua", "cobros_ui.lua"):
            self.escribir(n, "")
        self.mapa(fila("avisos", "avisos.lua", "-"), fila("cobros", "cobros.lua, cobros_ui.lua", "-"))
        self.assertEqual([], self.analizar())
        self.mapa(fila("avisos", "avisos.lua", "-"), fila("cobros", "cobros.lua, avisos.lua", "-"))
        self.assertEqual(1, len(self.analizar()))

    def test_archivos_listados_cubren_su_subcarpeta(self):
        self.escribir("app/avisos/correo.py", "")
        self.escribir("app/cobros/pago.py", "")
        self.mapa(fila("avisos", "app/avisos/correo.py", "-"), fila("cobros", "app/cobros", "-"))
        self.assertEqual([], self.analizar("app"))

    def test_pruebas_compartidas_avisa(self):
        self.mapa(fila("avisos", "app/avisos", "tests/test_avisos.py"),
                  fila("cobros", "app/cobros", "tests/test_cobros.py, tests\\test_avisos.py"))
        fallos, avisos = modulos.revisar(self.raiz, {})
        self.assertEqual([], fallos)
        self.assertEqual(1, len(avisos))

    def test_una_barra_escapada_no_corre_las_columnas(self):
        self.mapa("| avisos | hace algo | `app/avisos` | `enviar(t: str \\| None)` | nada | tests/test_avisos.py |\n")
        self.assertEqual(([], []), modulos.revisar(self.raiz, {}))

    def test_no_sale_del_proyecto(self):
        self.mapa(fila("avisos", "../fuera", "tests/test_avisos.py"))
        self.assertEqual(1, len(self.analizar()))

    def test_no_hay_modulos_dentro_de_modulos(self):
        os.makedirs(os.path.join(self.raiz, "app", "avisos", "correo"))
        self.mapa(fila("avisos", "app/avisos", "tests/test_avisos.py"),
                  fila("correo", "app/avisos/correo", "tests/test_avisos.py"))
        self.assertEqual(1, len(self.analizar()))

    def test_carpetas_con_el_mismo_comienzo_no_son_una_dentro_de_otra(self):
        os.makedirs(os.path.join(self.raiz, "app", "avisos2"))
        self.mapa(fila("avisos", "app/avisos", "tests/test_avisos.py"),
                  fila("avisos2", "app/avisos2", "tests/test_avisos.py"))
        self.assertEqual([], self.analizar())

    def test_subcarpeta_de_la_raiz_fuera_del_mapa(self):
        os.makedirs(os.path.join(self.raiz, "app", "__pycache__"))
        self.mapa(fila("avisos", "app/avisos", "tests/test_avisos.py"))
        self.assertEqual([], self.analizar())
        fallos = self.analizar("app")
        self.assertEqual(1, len(fallos))
        self.assertIn("app/cobros", fallos[0])
        self.assertEqual(1, len(self.analizar("no_existe")))


if __name__ == "__main__":
    unittest.main()
