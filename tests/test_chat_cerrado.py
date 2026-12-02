# -*- coding: utf-8 -*-
"""Spec 104: un chat traspasado queda cerrado; cualquier mensaje nuevo en él se rechaza y apunta al chat nuevo."""
import importlib.util
import json
import os
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_espec = importlib.util.spec_from_file_location("notas_abiertas", os.path.join(RAIZ, ".brain", "guardianes", "notas_abiertas.py"))
na = importlib.util.module_from_spec(_espec)
_espec.loader.exec_module(na)


class TestChatCerrado(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.makedirs(os.path.join(self.tmp.name, ".brain", "guardianes"))
        self.raiz = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def test_chat_sin_marca_no_se_bloquea(self):
        self.assertEqual(na.bloqueo({"session_id": "abc"}, self.raiz), "")

    def test_chat_cerrado_se_bloquea_y_nombra_el_nuevo(self):
        na.cerrar_chat(self.raiz, "abc", "cerebro-vivo #74")
        salida = json.loads(na.bloqueo({"session_id": "abc"}, self.raiz))
        self.assertEqual(salida["decision"], "block")
        self.assertIn("cerebro-vivo #74", salida["reason"])
        self.assertIn("CERRADO", salida["reason"])

    def test_otro_chat_no_se_ve_afectado(self):
        na.cerrar_chat(self.raiz, "abc", "nuevo")
        self.assertEqual(na.bloqueo({"session_id": "otro"}, self.raiz), "")

    def test_reabrir_quita_el_bloqueo(self):
        na.cerrar_chat(self.raiz, "abc", "nuevo")
        self.assertTrue(na.reabrir_chat(self.raiz, "abc"))
        self.assertEqual(na.bloqueo({"session_id": "abc"}, self.raiz), "")
        self.assertFalse(na.reabrir_chat(self.raiz, "abc"))

    def test_sin_session_id_no_bloquea(self):
        na.cerrar_chat(self.raiz, "abc", "nuevo")
        self.assertEqual(na.bloqueo({}, self.raiz), "")

    def test_aviso_de_chat_largo_manda_cerrar_el_chat(self):
        from_textos = importlib.util.spec_from_file_location("textos", os.path.join(RAIZ, ".brain", "guardianes", "textos.py"))
        textos = importlib.util.module_from_spec(from_textos)
        from_textos.loader.exec_module(textos)
        for idioma in ("es", "en"):
            self.assertIn("--cerrar-chat", textos.TEXTOS[idioma]["longitud_aviso"])


if __name__ == "__main__":
    unittest.main()
