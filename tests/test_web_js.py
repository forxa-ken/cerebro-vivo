# -*- coding: utf-8 -*-
"""El JavaScript de la página de la web (web.py) tiene que ser sintácticamente válido, en español y en inglés.
Un error de sintaxis (por ejemplo, un parámetro que se llama igual que una variable de su función) deja la web en blanco, y las
pruebas del servidor no lo ven porque no ejecutan el navegador. Si no hay Node.js en el equipo, la prueba se salta."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(RAIZ, ".brain", "guardianes"))
import web  # noqa: E402


@unittest.skipUnless(shutil.which("node"), "sin Node.js no se puede comprobar el JavaScript")
class TestJsDeLaPagina(unittest.TestCase):
    def test_la_sintaxis_es_valida(self):
        for lang in ("es", "en"):
            js = re.search(r"<script>(.*)</script>", web.PAGINA % {"lang": lang}, re.S).group(1)
            with tempfile.TemporaryDirectory() as d:
                ruta = os.path.join(d, "pagina.js")
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write(js)
                r = subprocess.run(["node", "--check", ruta], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr[:600])


if __name__ == "__main__":
    unittest.main()
