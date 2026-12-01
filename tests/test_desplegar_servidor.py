# -*- coding: utf-8 -*-
"""Spec 099, fase 3: piezas puras del despliegue de la web del cerebro (nada de red ni de servidor)."""
import importlib.util
import os
import tarfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
_e = importlib.util.spec_from_file_location("desplegar_servidor", os.path.join(RAIZ, "desplegar_servidor.py"))
dep = importlib.util.module_from_spec(_e)
_e.loader.exec_module(dep)


class TestDesplegar(unittest.TestCase):
    def test_solo_sube_lo_publico(self):
        lista = dep.archivos_a_subir(RAIZ)
        for debe in (".brain/guardianes/web.py", ".brain/guardianes/web_servidor.py", ".brain/guardianes/web_proyectos.py", "manifiesto.json", "VERSION"):
            self.assertIn(debe, lista)
        for rel in lista:
            self.assertFalse(rel.startswith((".brain/pendientes", ".brain/decisions", ".brain/traspaso", ".brain/archive")), rel)
            self.assertNotIn(".env", rel.split("/")[-1])
            self.assertTrue(os.path.isfile(os.path.join(RAIZ, *rel.split("/"))), rel)

    def test_el_paquete_lleva_exactamente_esos_archivos_sin_dueno(self):
        ruta = dep.empaquetar(RAIZ)
        self.addCleanup(os.unlink, ruta)
        with tarfile.open(ruta) as t:
            nombres = t.getnames()
            self.assertEqual(sorted(nombres), sorted(dep.archivos_a_subir(RAIZ)))
            self.assertTrue(all(m.uid == 0 and m.gid == 0 and not m.name.startswith(("/", "..")) for m in t.getmembers()))

    def test_el_servicio_va_aislado_y_con_limites(self):
        u = dep.texto_unidad()
        for linea in ("User=cerebro", "NoNewPrivileges=true", "ProtectSystem=strict", "ProtectHome=true", "ReadWritePaths=/var/lib/cerebro",
                      "MemoryMax=512M", "CPUQuota=50%", "--servidor --puerto 5001"):
            self.assertIn(linea, u)
        self.assertNotIn("lobohook", u.lower())  # ni usuario ni carpetas de LoboHook

    def test_bloque_de_caddy(self):
        self.assertEqual(dep.bloque_caddy(), "app.cerebrovivo.eu {\n\treverse_proxy 127.0.0.1:5001\n}\n"
                                             "cerebro.lobohook.eu {\n\tredir https://app.cerebrovivo.eu{uri} permanent\n}\n")

    def test_spec_102_fase_1b_mover_la_app(self):
        # Caddyfile tal como estaba en el servidor el 2026-11-29 (LoboHook, la app y la página)
        antes = ("lobohook.eu {\n\treverse_proxy 127.0.0.1:5000\n}\n\ncerebro.lobohook.eu {\n\treverse_proxy 127.0.0.1:5001\n}\n\n"
                 + dep.bloque_caddy_pagina())
        despues = dep.caddy_con_app_movida(antes)
        self.assertIn("app.cerebrovivo.eu {\n\treverse_proxy 127.0.0.1:5001\n}\n", despues)
        self.assertIn("cerebro.lobohook.eu {\n\tredir https://app.cerebrovivo.eu{uri} permanent\n}\n", despues)
        self.assertNotIn("cerebro.lobohook.eu {\n\treverse_proxy", despues)
        self.assertTrue(despues.startswith("lobohook.eu {\n\treverse_proxy 127.0.0.1:5000\n}\n"))  # LoboHook intacto
        self.assertIn(dep.bloque_caddy_pagina(), despues)  # la página intacta
        self.assertIsNone(dep.caddy_con_app_movida(despues))  # dos veces no cambia nada
        with self.assertRaises(ValueError):  # sin el bloque viejo exacto no se adivina
            dep.caddy_con_app_movida("lobohook.eu {\n\treverse_proxy 127.0.0.1:5000\n}\n")

    def test_spec_102_bloque_de_caddy_de_la_pagina(self):
        b = dep.bloque_caddy_pagina()
        self.assertTrue(b.startswith("cerebrovivo.eu {\n\troot * /var/www/cerebrovivo\n"))
        self.assertIn("\tfile_server\n", b)
        self.assertIn("www.cerebrovivo.eu, info.cerebrovivo.eu {\n\tredir https://cerebrovivo.eu{uri} permanent\n}\n", b)
        self.assertNotIn("reverse_proxy", b)  # solo archivos: ni el cerebro ni LoboHook
        self.assertNotIn("lobohook", b.lower())

    def test_spec_102_la_pagina_sube_solo_lo_publico_y_cambios(self):
        import shutil
        import subprocess
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        for rel in ("index.html", "datos.js", "comprobar_idiomas.py", ".nojekyll", "img/a.png", ".oculta/x.js"):
            os.makedirs(os.path.dirname(os.path.join(d, rel)) or d, exist_ok=True)
            with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
                f.write("x")
        with open(os.path.join(d, "sin_seguir.js"), "w", encoding="utf-8") as f:
            f.write("x")
        subprocess.run(["git", "init", "-q", d], check=True)
        subprocess.run(["git", "-C", d, "add", "index.html", "datos.js", "comprobar_idiomas.py", ".nojekyll", "img/a.png", ".oculta/x.js"], check=True)
        pares = dep.archivos_pagina(d, RAIZ)
        self.assertEqual([p[0] for p in pares], ["CAMBIOS.md", "datos.js", "img/a.png", "index.html"])
        self.assertEqual(dict(pares)["CAMBIOS.md"], os.path.join(RAIZ, "CAMBIOS.md"))
        ruta = dep.empaquetar(pares=pares)
        self.addCleanup(os.unlink, ruta)
        with tarfile.open(ruta) as t:
            self.assertEqual(sorted(t.getnames()), ["CAMBIOS.md", "datos.js", "img/a.png", "index.html"])
        with self.assertRaises(FileNotFoundError):
            dep.archivos_pagina(os.path.join(d, "no-existe"), RAIZ)

    def test_entorno_sin_secretos_y_completo_solo_con_todo(self):
        base = dep.texto_entorno()
        self.assertIn("CEREBRO_URL_BASE=https://app.cerebrovivo.eu", base)
        self.assertFalse(dep.entorno_completo(base))
        lleno = dep.poner_en_entorno(base, {"CEREBRO_GITHUB_ID": "1", "CEREBRO_GITHUB_SECRETO": "s", "CEREBRO_ADMIN_IDS": "2"})
        self.assertTrue(dep.entorno_completo(lleno))
        self.assertIn("CEREBRO_DATOS=/var/lib/cerebro", lleno)  # lo demás no se toca
        self.assertFalse(dep.entorno_completo(dep.poner_en_entorno(lleno, {"CEREBRO_GITHUB_SECRETO": ""})))

    def test_un_manifiesto_con_archivo_privado_se_rechaza(self):
        import json
        import shutil
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        with open(os.path.join(d, "manifiesto.json"), "w", encoding="utf-8") as f:
            json.dump({"archivos": {".brain/pendientes.md": "x"}}, f)
        with self.assertRaises(ValueError):
            dep.archivos_a_subir(d)

    def test_mirar_si_existe_el_entorno_se_hace_con_sudo(self):
        # Fallo real (2026-11-28): /etc/cerebro es de root y su grupo; sin sudo, «test -f» no veía el archivo, se creyó que no existía
        # y el despliegue VACIÓ los datos de GitHub ya configurados. Esto vigila que no vuelva (no prueba el servidor, solo el texto de la orden).
        with open(os.path.join(RAIZ, "desplegar_servidor.py"), encoding="utf-8") as f:
            codigo = f.read()
        self.assertIn("sudo test -f %s && echo con_entorno", codigo)
        self.assertNotIn("; test -f %s && echo con_entorno", codigo)

    def test_podar_copias_deja_solo_las_ultimas_dos(self):
        import shutil
        import subprocess
        import tempfile
        d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, d, True)
        nombres = ["antes-20261128-100000", "antes-20261129-100000", "antes-20261130-100000", "antes-20261130-120000"]
        for n in nombres:
            with open(os.path.join(d, n + ".tar.gz"), "w") as f:
                f.write("x")
        with open(os.path.join(d, "otro.txt"), "w") as f:
            f.write("no se toca")
        orden = dep.comando_podar_copias(d.replace("\\", "/"), 2).replace("sudo ", "", 1)
        r = subprocess.run(["sh", "-c", orden.split("sh -c ", 1)[1].strip('"')], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(sorted(os.listdir(d)),
                         ["antes-20261130-100000.tar.gz", "antes-20261130-120000.tar.gz", "otro.txt"])

    def test_la_copia_se_poda_a_dos(self):
        # Orden de Darwin 2026-12-01: solo las 2 últimas copias (5 copias de 3,3 GB llenaron 16 GB).
        with open(os.path.join(RAIZ, "desplegar_servidor.py"), encoding="utf-8") as f:
            codigo = f.read()
        self.assertIn("ordenes.append(comando_podar_copias())", codigo)
        self.assertEqual(dep.COPIAS_MAX, 2)


if __name__ == "__main__":
    unittest.main()
