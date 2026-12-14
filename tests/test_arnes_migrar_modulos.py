# -*- coding: utf-8 -*-
"""Spec 109: `--migrar-modulos` añade la regla y el mapa a un proyecto ya instalado; el instalador los pone de serie."""
import importlib.util
import os
import shutil
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PLANTILLAS = os.path.join(".brain", "biblioteca", "kit-arranque", "plantillas")


def cargar(nombre, ruta):
    espec = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(espec)
    espec.loader.exec_module(modulo)
    return modulo


sys.path.insert(0, os.path.join(RAIZ, ".brain", "guardianes"))
act = cargar("actualizar_mod", os.path.join(RAIZ, ".brain", "guardianes", "actualizar_arnes.py"))
CONSTITUCION = "# Constitución\r\n\r\n1. **Uno:** a.\r\n7. **Siete:** b.\r\n"


class TestMigrarModulos(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = self.tmp.name
        os.makedirs(os.path.join(self.p, PLANTILLAS))
        for n in ("constitution.md", "modulos.md"):
            shutil.copyfile(os.path.join(RAIZ, PLANTILLAS, n), os.path.join(self.p, PLANTILLAS, n))
        self.escribir(".brain/constitution.md", CONSTITUCION)

    def tearDown(self):
        self.tmp.cleanup()

    def escribir(self, rel, texto):
        ruta = os.path.join(self.p, rel)
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8", newline="") as f:
            f.write(texto)

    def leer(self, rel):
        with open(os.path.join(self.p, rel), encoding="utf-8", newline="") as f:
            return f.read()

    def test_simular_no_escribe(self):
        res = act.migrar_modulos(self.p, simular=True)
        self.assertEqual((1, 1), (len(res["creados"]), len(res["modificados"])))
        self.assertEqual(CONSTITUCION, self.leer(".brain/constitution.md"))
        self.assertFalse(os.path.exists(os.path.join(self.p, act.MAPA_MODULOS)))

    def test_aplica_una_vez_y_repetir_no_cambia_nada(self):
        act.migrar_modulos(self.p)
        texto = self.leer(".brain/constitution.md")
        self.assertTrue(texto.startswith(CONSTITUCION))
        self.assertIn("\r\n8. **Por módulos:**", texto)
        self.assertIn("no se reorganiza código sin orden de ", texto)
        self.assertNotIn("{{", texto)
        self.assertNotIn("{{", self.leer(act.MAPA_MODULOS))
        self.assertTrue(os.path.isdir(os.path.join(self.p, act.COPIAS)))
        res = act.migrar_modulos(self.p)
        self.assertEqual(([], []), (res["creados"], res["modificados"]))
        self.assertEqual(texto, self.leer(".brain/constitution.md"))

    def test_no_pisa_un_mapa_existente(self):
        self.escribir(act.MAPA_MODULOS, "mi mapa\n")
        act.migrar_modulos(self.p)
        self.assertEqual("mi mapa\n", self.leer(act.MAPA_MODULOS))

    def test_sin_plantillas_nuevas_no_toca_nada(self):
        os.remove(os.path.join(self.p, PLANTILLAS, "modulos.md"))
        res = act.migrar_modulos(self.p)
        self.assertTrue(res["avisos"])
        self.assertEqual(CONSTITUCION, self.leer(".brain/constitution.md"))


class TestInstalar(unittest.TestCase):
    def instalar(self, nivel):
        kit = cargar("instalar_mod", os.path.join(RAIZ, ".brain", "biblioteca", "kit-arranque", "instalar.py"))
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        kit.instalar(tmp.name, "Prueba", "Ana", ias=["claude"], idioma="español", pruebas="python -m unittest", nivel=nivel)
        return tmp.name

    def test_nivel_completo_lleva_regla_mapa_y_prueba(self):
        p = self.instalar("completo")
        for rel in (act.MAPA_MODULOS, "tests/test_cerebro_modulos.py", ".brain/guardianes/modulos.py"):
            self.assertTrue(os.path.isfile(os.path.join(p, rel)), rel)
        with open(os.path.join(p, ".brain", "constitution.md"), encoding="utf-8") as f:
            self.assertIn("architecture/modulos.md", f.read())

    def test_nivel_medio_no_lleva_ni_mapa_ni_regla(self):
        p = self.instalar("medio")
        self.assertFalse(os.path.exists(os.path.join(p, act.MAPA_MODULOS)))
        with open(os.path.join(p, ".brain", "constitution.md"), encoding="utf-8") as f:
            self.assertNotIn("architecture/modulos.md", f.read())


if __name__ == "__main__":
    unittest.main()
