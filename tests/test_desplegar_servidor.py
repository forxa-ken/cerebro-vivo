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
        self.assertEqual(dep.bloque_caddy(), "cerebro.lobohook.eu {\n\treverse_proxy 127.0.0.1:5001\n}\n")

    def test_entorno_sin_secretos_y_completo_solo_con_todo(self):
        base = dep.texto_entorno()
        self.assertIn("CEREBRO_URL_BASE=https://cerebro.lobohook.eu", base)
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


if __name__ == "__main__":
    unittest.main()
