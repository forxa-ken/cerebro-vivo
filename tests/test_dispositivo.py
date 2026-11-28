# -*- coding: utf-8 -*-
"""Spec 100, fase 1: el nombre del dispositivo (guardar, leer, validar)."""

import json
import os
import shutil
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, ".brain", "guardianes"))
import textos  # noqa: E402
import web_proyectos as capa  # noqa: E402


class TestDispositivo(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        antes = capa.CARPETA_DISPOSITIVO
        capa.CARPETA_DISPOSITIVO = self.d
        self.addCleanup(setattr, capa, "CARPETA_DISPOSITIVO", antes)

    def test_sin_archivo_no_hay_nombre(self):
        self.assertIsNone(capa.leer_dispositivo())

    def test_guardar_y_leer(self):
        self.assertEqual(capa.guardar_dispositivo("PC de Darwin"), (True, "PC de Darwin"))
        self.assertEqual(capa.leer_dispositivo(), "PC de Darwin")
        with open(os.path.join(self.d, "dispositivo.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["nombre"], "PC de Darwin")
        self.assertFalse(os.path.exists(os.path.join(self.d, "dispositivo.json.tmp")))  # no queda el temporal

    def test_los_espacios_sobrantes_se_limpian(self):
        self.assertEqual(capa.guardar_dispositivo("  Servidor   Hetzner  ")[1], "Servidor Hetzner")

    def test_nombres_no_validos_se_rechazan_y_no_pisan_el_anterior(self):
        capa.guardar_dispositivo("Bueno")
        for malo in ("", "   ", "a" * 41, "a\nb", "a\tb", "a\x00b", "a\x7fb", None, 5, ["x"]):
            self.assertEqual(capa.guardar_dispositivo(malo), (False, "web_disp_err"), repr(malo))
        self.assertEqual(capa.leer_dispositivo(), "Bueno")

    def test_el_limite_de_40_caracteres_vale(self):
        self.assertTrue(capa.guardar_dispositivo("a" * 40)[0])

    def test_un_archivo_roto_se_trata_como_sin_nombre(self):
        for contenido in ("{no es json", "[]", '{"nombre": 5}', '{"nombre": "a\\nb"}'):
            with open(os.path.join(self.d, "dispositivo.json"), "w", encoding="utf-8") as f:
                f.write(contenido)
            self.assertIsNone(capa.leer_dispositivo(), contenido)

    def test_si_no_se_puede_escribir_lo_dice_sin_romper(self):
        archivo = os.path.join(self.d, "es-un-archivo")
        with open(archivo, "w") as f:
            f.write("x")
        capa.CARPETA_DISPOSITIVO = os.path.join(archivo, "dentro")  # una carpeta que no se puede crear
        self.assertEqual(capa.guardar_dispositivo("X"), (False, "web_disp_err_guardar"))

    def test_la_propuesta_es_un_nombre_valido_o_vacia(self):
        p = capa.propuesta_dispositivo()
        self.assertTrue(p == "" or capa.nombre_dispositivo_valido(p) == p)

    def test_la_accion_es_del_dueno_y_los_textos_estan_en_los_dos_idiomas(self):
        self.assertEqual(capa.ACCIONES["poner_dispositivo"], "dueno")
        for clave in ("web_disp_en", "web_disp_titulo", "web_disp_ayuda", "web_disp_guardar", "web_disp_cambiar", "web_disp_cancelar",
                      "web_disp_err", "web_disp_err_guardar", "web_salir"):
            for idioma in ("es", "en"):
                self.assertTrue(textos.TEXTOS[idioma].get(clave), (idioma, clave))


if __name__ == "__main__":
    unittest.main()
