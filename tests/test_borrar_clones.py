# -*- coding: utf-8 -*-
"""Spec 097, fase 3: borrar clones. Solo lo que de verdad es el clon de un repositorio de la lista, avisando de lo que se perdería."""
import os
import pathlib
import shutil
import subprocess
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_clonar_repos import Base, capa, cl, gh, git, repo  # noqa: E402


@unittest.skipUnless(shutil.which("git"), "hace falta git")
class TestBorrado(Base):
    def setUp(self):
        super().setUp()
        self.origen = os.path.join(self.tmp, "origen")
        os.makedirs(self.origen)
        with open(os.path.join(self.origen, "a.txt"), "w") as f:
            f.write("hola")
        git("init", "-q", cwd=self.origen)
        git("add", "-A", cwd=self.origen)
        git("commit", "-q", "-m", "uno", cwd=self.origen)
        self.uri = pathlib.Path(self.origen).as_uri()
        cl.URL = lambda nombre: self.uri
        os.makedirs(self.carpeta)

    def clon(self, local):
        dest = os.path.join(self.carpeta, local)
        subprocess.run(["git", "clone", "-q", self.uri, dest], check=True, capture_output=True)
        return dest

    def borrar(self, *nombres, **extra):
        d = self.datos(*nombres)
        d.update(extra)
        return d

    def escribir(self, ruta, texto):
        with open(ruta, "w") as f:
            f.write(texto)

    def test_simular_no_borra_y_clasifica(self):
        dest = self.clon("uno")
        os.makedirs(os.path.join(self.carpeta, "dos"))                       # existe pero no es un clon
        r = cl.simular_borrado(self.datos("yo/uno", "yo/dos"))
        est = {i["nombre"]: i["estado"] for i in r["repos"]}
        self.assertEqual(est, {"yo/uno": "borrable", "yo/dos": "no_clonado"})
        self.assertEqual(r["borrables"], 1)
        self.assertFalse(r["peligro"])                                       # recién clonado: nada que perder
        self.assertTrue(os.path.isdir(dest))
        self.assertTrue(os.path.isdir(os.path.join(self.carpeta, "dos")))

    def test_avisa_de_cambios_commits_sin_subir_y_stash(self):
        self.escribir(os.path.join(self.clon("uno"), "nuevo.txt"), "sin guardar")
        sin_subir = self.clon("dos")
        self.escribir(os.path.join(sin_subir, "a.txt"), "cambio")
        git("commit", "-q", "-am", "local", cwd=sin_subir)
        self.listado["repos"].append(repo("yo/tres"))
        alijo = self.clon("tres")
        self.escribir(os.path.join(alijo, "a.txt"), "alijo")
        git("stash", cwd=alijo)
        r = cl.simular_borrado(self.datos("yo/uno", "yo/dos", "yo/tres"))
        por = {i["nombre"]: i for i in r["repos"]}
        self.assertTrue(por["yo/uno"]["sucio"] and por["yo/uno"]["peligro"])
        self.assertEqual(por["yo/dos"]["sin_subir"], 1)
        self.assertTrue(por["yo/dos"]["peligro"])
        self.assertEqual(por["yo/tres"]["stash"], 1)
        self.assertTrue(por["yo/tres"]["peligro"])
        self.assertTrue(r["peligro"])

    def test_borra_lo_limpio_y_solo_eso(self):
        limpio, ajeno = self.clon("uno"), os.path.join(self.carpeta, "mio")
        os.makedirs(ajeno)
        self.escribir(os.path.join(ajeno, "x.txt"), "mio")
        cl.simular_borrado(self.datos("yo/uno", "yo/dos"))
        r = self.esperar(cl.borrar(self.borrar("yo/uno", "yo/dos", texto="BORRAR"))["id"])
        self.assertEqual((r["tipo"], r["borrados"]), ("borrar", 1))
        self.assertFalse(os.path.exists(limpio))                             # también con .git de solo lectura
        self.assertTrue(os.path.exists(os.path.join(ajeno, "x.txt")))
        self.assertTrue(os.path.isdir(self.carpeta))                         # la carpeta elegida se queda

    def test_sin_simulacion_sin_palabra_o_caducada_no_borra(self):
        dest = self.clon("uno")
        with self.assertRaises(gh.ErrorGitHub):
            cl.borrar(self.borrar("yo/uno", texto="BORRAR"))                 # sin simulación
        cl.simular_borrado(self.datos("yo/uno"))
        for texto in (None, "", "borrar ya", "no"):
            with self.assertRaises(gh.ErrorGitHub, msg=repr(texto)):
                cl.borrar(self.borrar("yo/uno", texto=texto))
        hora = [time.time()]
        cl.AHORA = lambda: hora[0]
        self.addCleanup(setattr, cl, "AHORA", time.time)
        cl._SIMULACIONES[("borrar", ("yo/uno",), cl._carpeta(self.carpeta)[0])] = hora[0]
        hora[0] += cl.VIDA_SIMULACION + 1
        with self.assertRaises(gh.ErrorGitHub):
            cl.borrar(self.borrar("yo/uno", texto="BORRAR"))
        self.assertTrue(os.path.isdir(dest))

    def test_trabajo_sin_guardar_solo_se_borra_si_se_fuerza(self):
        dest = self.clon("uno")
        self.escribir(os.path.join(dest, "nuevo.txt"), "sin guardar")
        cl.simular_borrado(self.datos("yo/uno"))
        r = self.esperar(cl.borrar(self.borrar("yo/uno", texto="BORRAR"))["id"])
        self.assertEqual(r["repos"][0]["estado"], "saltado")
        self.assertTrue(os.path.exists(os.path.join(dest, "nuevo.txt")))     # sin `forzar`, no se toca
        cl.simular_borrado(self.datos("yo/uno"))
        r = self.esperar(cl.borrar(self.borrar("yo/uno", texto="DELETE", forzar=True))["id"])
        self.assertEqual(r["borrados"], 1)
        self.assertFalse(os.path.exists(dest))

    def test_forzar_solo_vale_si_es_exactamente_true(self):
        dest = self.clon("uno")
        self.escribir(os.path.join(dest, "n.txt"), "x")
        for falso in ("true", 1, "si"):
            cl.simular_borrado(self.datos("yo/uno"))
            self.esperar(cl.borrar(self.borrar("yo/uno", texto="BORRAR", forzar=falso))["id"])
            self.assertTrue(os.path.exists(dest), falso)

    def test_si_la_carpeta_cambia_tras_simular_no_se_borra(self):
        dest = self.clon("uno")
        cl.simular_borrado(self.datos("yo/uno"))
        self.escribir(os.path.join(dest, ".git", "config"), '[remote "origin"]\n\turl = https://github.com/otro/cosa.git\n')
        r = self.esperar(cl.borrar(self.borrar("yo/uno", texto="BORRAR"))["id"])
        self.assertEqual(r["borrados"], 0)                                   # ya no es ese clon: ni se intenta
        self.assertTrue(os.path.isdir(dest))

    def test_no_sigue_enlaces(self):
        real = self.clon("real")
        enlace = os.path.join(self.carpeta, "uno")
        if sys.platform == "win32":
            hecho = subprocess.run(["cmd", "/c", "mklink", "/J", enlace, real], capture_output=True).returncode == 0
        else:
            try:
                os.symlink(real, enlace)
                hecho = True
            except OSError:
                hecho = False
        if not hecho:
            self.skipTest("no se pudo crear el enlace")
        r = cl.simular_borrado(self.datos("yo/uno"))
        self.assertEqual(r["repos"][0]["estado"], "no_clonado")
        self.assertEqual(r["borrables"], 0)
        self.assertTrue(os.path.isdir(real))

    def test_lo_que_no_esta_en_el_listado_o_carpeta_mala_se_rechaza(self):
        for malo in ("yo/tres", "../x", ""):
            with self.assertRaises(gh.ErrorGitHub, msg=malo):
                cl.simular_borrado(self.datos(malo))
        with self.assertRaises(gh.ErrorGitHub):
            cl.simular_borrado({"repos": ["yo/uno"], "carpeta": "relativa"})

    def test_una_simulacion_autoriza_un_solo_borrado_y_no_se_mezcla_con_clonar(self):
        self.clon("uno")
        cl.simular_borrado(self.datos("yo/uno"))
        with self.assertRaises(gh.ErrorGitHub):                              # la simulación de borrar no autoriza clonar
            cl.clonar(self.datos("yo/uno"))
        self.esperar(cl.borrar(self.borrar("yo/uno", texto="BORRAR"))["id"])
        with self.assertRaises(gh.ErrorGitHub):
            cl.borrar(self.borrar("yo/uno", texto="BORRAR"))

    def test_capa_de_reglas(self):
        for a in ("github_simular_borrado", "github_borrar"):
            self.assertTrue(capa.permitido({"rol": "dueno"}, a))
            for rol in ("lectura", "colaborador", None):
                self.assertFalse(capa.permitido({"rol": rol}, a))
        raiz = os.path.join(self.tmp, "raiz")
        os.makedirs(os.path.join(raiz, ".brain"))
        dest = self.clon("uno")
        c, _ = capa.ejecutar(raiz, {"nombre": "x", "rol": "lectura"}, "github_borrar", None, self.borrar("yo/uno", texto="BORRAR"))
        self.assertEqual(c, 403)
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "github_simular_borrado", None, self.datos("yo/uno"))
        self.assertEqual(c, 200, r)
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "github_borrar", None, self.borrar("yo/uno", texto="BORRAR"))
        self.assertEqual(c, 200, r)
        self.esperar(r["id"])
        self.assertFalse(os.path.exists(dest))


if __name__ == "__main__":
    unittest.main()
