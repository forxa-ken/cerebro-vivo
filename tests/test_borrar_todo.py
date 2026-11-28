# -*- coding: utf-8 -*-
"""Spec 097 §17, fase 4a: «borrar todo». Solo borra lo apuntado en el registro de instalación, comprueba cada carpeta otra vez,
nunca toca carpetas protegidas, avisa del trabajo sin guardar y exige simulación y palabra. Todo en una carpeta temporal:
registro, clones y almacén del permiso son de prueba; git y winget no se ejecutan."""
import json
import os
import shutil
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GUARD = os.path.join(RAIZ, ".brain", "guardianes")
sys.path.insert(0, GUARD)
import borrar_todo as bt  # noqa: E402
import clonar_repos as cl  # noqa: E402
import github_login as gh  # noqa: E402
import web_proyectos as capa  # noqa: E402
from github_login import ErrorGitHub  # noqa: E402


def clon(ruta, nombre, extra=()):
    os.makedirs(os.path.join(ruta, ".git"))
    with open(os.path.join(ruta, ".git", "config"), "w", encoding="utf-8") as f:
        f.write('[remote "origin"]\n\turl = https://github.com/%s.git\n' % nombre)
    with open(os.path.join(ruta, "LEEME.md"), "w", encoding="utf-8") as f:
        f.write("x" * 3000)
    for n in extra:
        with open(os.path.join(ruta, n), "w", encoding="utf-8") as f:
            f.write("1")


class GitFalso:
    """Dice «trabajo sin guardar» solo para las carpetas de `sucias`."""

    def __init__(self, sucias=()):
        self.sucias = {os.path.normcase(s) for s in sucias}

    def __call__(self, args, env, timeout, parar):
        ruta = os.path.normcase(args[1])
        if args[2] == "status" and ruta in self.sucias:
            return 0, " M LEEME.md\n"
        return 0, ""


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="borrar-todo-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        v = (bt.RUTA_REGISTRO, bt.LANZAR, bt.SALIR, cl.GIT, cl.URL, gh.ALMACEN, bt._SIMULADA[0], bt.AHORA)
        self.addCleanup(self._restaurar, v)
        bt.RUTA_REGISTRO = os.path.join(self.tmp, "LocalAppData", "CerebroVivo", "instalacion.json")
        cl.GIT, cl.URL = GitFalso(), (lambda n: "https://github.com/%s.git" % n)
        gh.ALMACEN = gh.AlmacenMemoria()
        gh.ALMACEN.guardar('{"acceso": "falso"}')
        bt._SIMULADA[0] = None
        self.trabajo = os.path.join(self.tmp, "Proyectos")
        self.uno, self.dos = os.path.join(self.trabajo, "uno"), os.path.join(self.trabajo, "dos")
        self.arnes = os.path.join(self.trabajo, "cerebro-vivo")
        clon(self.uno, "yo/uno")
        clon(self.dos, "yo/dos")
        clon(self.arnes, bt.REPO_ARNES, ("manifiesto.json", "VERSION"))
        self.ajena = os.path.join(self.trabajo, "ajena")
        clon(self.ajena, "otro/ajena")

    def _restaurar(self, v):
        bt.RUTA_REGISTRO, bt.LANZAR, bt.SALIR, cl.GIT, cl.URL, gh.ALMACEN, bt._SIMULADA[0], bt.AHORA = v

    def registro(self, **extra):
        r = {"version": 1, "arnes": self.arnes, "carpeta_trabajo": {"ruta": self.trabajo, "creada": True},
             "clones": [{"nombre": "yo/uno", "ruta": self.uno}, {"nombre": "yo/dos", "ruta": self.dos}],
             "programas": [{"id": "Git.Git", "antes": False}, {"id": "Python.Python.3.12", "antes": True}]}
        r.update(extra)
        os.makedirs(os.path.dirname(bt.RUTA_REGISTRO), exist_ok=True)
        with open(bt.RUTA_REGISTRO, "w", encoding="utf-8") as f:
            json.dump(r, f)
        return r

    def leer(self):
        with open(bt.RUTA_REGISTRO, encoding="utf-8") as f:
            return json.load(f)


class TestSinRegistro(Base):
    def test_sin_registro_no_hay_nada_que_borrar(self):
        s = bt.simular()
        self.assertFalse(s["hay"])
        self.assertEqual(s["items"], [])
        self.assertEqual(bt.borrar(True, True)[0]["borrados"], 0)
        self.assertFalse(bt.apuntar_clon("yo/uno", self.uno))   # el clonado no crea el registro: eso solo lo hace el instalador
        self.assertFalse(os.path.exists(bt.RUTA_REGISTRO))
        self.assertTrue(os.path.isdir(self.uno))
        self.assertEqual(gh.ALMACEN.leer(), '{"acceso": "falso"}')   # sin registro, ni el permiso se toca

    def test_registro_danado_no_borra_nada(self):
        os.makedirs(os.path.dirname(bt.RUTA_REGISTRO))
        with open(bt.RUTA_REGISTRO, "w") as f:
            f.write("{no es json")
        self.assertTrue(bt.simular()["danado"])
        self.assertEqual(bt.borrar(True, True)[0]["borrados"], 0)
        self.assertTrue(os.path.isdir(self.uno))


class TestSimular(Base):
    def test_dice_que_borraria_sin_tocar_nada(self):
        self.registro()
        s = bt.simular()
        est = {i["ruta"]: i["estado"] for i in s["items"] if i["ruta"]}
        self.assertEqual(est[self.uno], "borrable")
        self.assertEqual(est[self.arnes], "borrable")
        self.assertEqual(est[self.trabajo], "si_vacia")
        self.assertNotIn(self.ajena, est)   # lo no apuntado ni aparece
        self.assertIn("credencial", [i["tipo"] for i in s["items"]])
        self.assertEqual({p["id"]: p["estado"] for p in s["programas"]}, {"Git.Git": "desinstalable", "Python.Python.3.12": "ya_estaba"})
        self.assertGreater(s["kb"], 0)
        self.assertFalse(s["peligro"])
        self.assertTrue(os.path.isdir(self.uno) and os.path.isdir(self.arnes))

    def test_rechaza_lo_que_no_es_el_clon_apuntado(self):
        casa = os.path.expanduser("~")
        self.registro(clones=[{"nombre": "yo/uno", "ruta": self.ajena},          # otro origin
                              {"nombre": "yo/uno", "ruta": casa},                # carpeta del usuario
                              {"nombre": "yo/uno", "ruta": os.path.join(self.tmp, "no-existe")},
                              {"nombre": "../x", "ruta": self.uno},              # nombre raro
                              {"nombre": "yo/uno", "ruta": "relativa\\uno"}],
                      arnes=self.uno,                                            # el «arnés» no tiene manifiesto
                      programas=[{"id": "Malo & del C:\\", "antes": False}])
        est = [i["estado"] for i in bt.simular()["items"] if i["tipo"] in ("clon", "arnes")]
        self.assertEqual(est, ["rechazado", "rechazado", "no_esta", "rechazado", "no_esta", "rechazado"])
        self.assertEqual(bt.simular()["programas"][0]["estado"], "rechazado")
        res, ids = bt.borrar(True, True)
        self.assertEqual((res["borrados"], ids), (0, []))
        self.assertTrue(os.path.isdir(self.ajena) and os.path.isdir(self.uno))

    def test_carpetas_protegidas(self):
        for p in (os.path.expanduser("~"), os.path.dirname(os.path.expanduser("~")), tempfile.gettempdir(),
                  os.environ.get("SystemRoot", "C:\\Windows"), os.path.abspath(os.sep)):
            self.assertFalse(bt._ruta_segura(p), p)
        self.assertTrue(bt._ruta_segura(self.uno))

    @unittest.skipUnless(hasattr(os, "symlink"), "sin enlaces")
    def test_un_enlace_no_se_sigue(self):
        enlace = os.path.join(self.trabajo, "enlace")
        try:
            os.symlink(self.uno, enlace, target_is_directory=True)
        except OSError:
            self.skipTest("crear enlaces pide permiso en este Windows")
        self.registro(clones=[{"nombre": "yo/uno", "ruta": enlace}])
        self.assertEqual(bt.simular()["items"][0]["estado"], "rechazado")

    def test_avisa_del_trabajo_sin_guardar(self):
        self.registro()
        cl.GIT = GitFalso([self.dos])
        s = bt.simular()
        dos = [i for i in s["items"] if i["ruta"] == self.dos][0]
        self.assertTrue(dos["peligro"] and dos["sucio"])
        self.assertTrue(s["peligro"])


class TestBorrar(Base):
    def test_borra_todo_lo_apuntado_y_nada_mas(self):
        self.registro(clones=[{"nombre": "yo/uno", "ruta": self.uno}, {"nombre": "yo/dos", "ruta": self.dos}])
        shutil.rmtree(self.ajena)   # para que la carpeta de trabajo quede vacía
        avisos = []
        res, ids = bt.borrar(False, False, avisos.append)
        self.assertEqual((res["borrados"], res["saltados"], res["fallidos"]), (3, 0, 0))
        self.assertFalse(os.path.exists(self.uno) or os.path.exists(self.dos) or os.path.exists(self.arnes))
        self.assertFalse(os.path.exists(self.trabajo))          # creada por el instalador y vacía: se borra
        self.assertIsNone(gh.ALMACEN.leer())                    # el permiso de GitHub, fuera
        self.assertEqual(ids, [])                               # programas: solo con la casilla
        self.assertTrue(os.path.exists(bt.RUTA_REGISTRO))       # queda Git por desinstalar: el registro sigue
        self.assertEqual(self.leer()["clones"], [])
        self.assertTrue(avisos)

    def test_carpeta_de_trabajo_con_cosas_ajenas_se_queda(self):
        self.registro()
        bt.borrar(False, True)
        self.assertTrue(os.path.isdir(self.ajena))
        self.assertTrue(os.path.isdir(self.trabajo))

    def test_lo_que_tiene_trabajo_sin_guardar_solo_con_forzar(self):
        self.registro()
        cl.GIT = GitFalso([self.dos])
        res, _ = bt.borrar(False, False)
        self.assertEqual(res["saltados"], 1)
        self.assertTrue(os.path.isdir(self.dos))
        self.assertEqual([c["ruta"] for c in self.leer()["clones"]], [self.dos])   # sigue apuntado para otro intento
        res, _ = bt.borrar(True, False)
        self.assertFalse(os.path.exists(self.dos))

    def test_con_programas_el_registro_desaparece(self):
        self.registro()
        shutil.rmtree(self.ajena)
        res, ids = bt.borrar(False, True)
        self.assertEqual(ids, ["Git.Git"])                      # Python ya estaba: no se toca
        self.assertFalse(os.path.exists(bt.RUTA_REGISTRO))
        self.assertFalse(os.path.exists(os.path.dirname(bt.RUTA_REGISTRO)))

    def test_guion_de_desinstalar_solo_ids_permitidos(self):
        self.assertIsNone(bt.guion_desinstalar(["Malo & del C:\\"]))
        ruta = bt.guion_desinstalar(["Git.Git", "Malo & del", "OpenAI.Codex"])
        self.addCleanup(os.remove, ruta)
        with open(ruta, encoding="ascii") as f:
            texto = f.read()
        self.assertIn("winget uninstall --id Git.Git -e --source winget", texto)
        self.assertIn("--id OpenAI.Codex -e", texto)
        self.assertNotIn("Malo", texto)

    def test_apuntar_clon(self):
        self.registro(clones=[])
        self.assertTrue(bt.apuntar_clon("yo/uno", self.uno))
        self.assertTrue(bt.apuntar_clon("yo/uno", self.uno))    # repetido: no se duplica
        self.assertEqual([c["ruta"] for c in self.leer()["clones"]], [self.uno])


class TestWeb(Base):
    def setUp(self):
        super().setUp()
        self.lanzados, self.salidas = [], []
        bt.LANZAR = self.lanzados.append
        bt.SALIR = lambda: self.salidas.append(1)

    def test_exige_palabra_y_simulacion_reciente(self):
        self.registro()
        with self.assertRaises(ErrorGitHub):
            bt.borrar_web({"texto": "BORRAR"})                  # sin simular
        bt.simular_web()
        with self.assertRaises(ErrorGitHub):
            bt.borrar_web({"texto": "borrar"})                  # palabra mal escrita
        reloj = bt.AHORA
        bt.AHORA = lambda: reloj() + bt.VIDA_SIMULACION + 1
        with self.assertRaises(ErrorGitHub):
            bt.borrar_web({"texto": "BORRAR"})                  # simulación caducada
        bt.AHORA = reloj
        bt.simular_web()
        self.assertEqual(bt.borrar_web({"texto": "BORRAR", "forzar": True, "programas": "si"}), {"ok": True})
        self.assertEqual(self.lanzados[0][:2], ["--confirmado", "--esperar"])
        self.assertIn("--forzar", self.lanzados[0])
        self.assertNotIn("--programas", self.lanzados[0])       # solo con true, no con cualquier cosa
        self.assertEqual(self.salidas, [1])
        with self.assertRaises(ErrorGitHub):
            bt.borrar_web({"texto": "BORRAR"})                  # una simulación vale una sola vez
        self.assertTrue(os.path.isdir(self.uno))                # la web nunca borra por sí misma

    def test_capa_de_reglas(self):
        raiz = os.path.join(self.tmp, "raiz")
        os.makedirs(os.path.join(raiz, ".brain"))
        u = capa.USUARIO_LOCAL
        self.assertEqual(capa.ejecutar(raiz, {"nombre": "x", "rol": "colaborador"}, "simular_borrar_todo")[0], 403)
        codigo, res = capa.ejecutar(raiz, u, "simular_borrar_todo")
        self.assertEqual((codigo, res["hay"]), (200, False))
        self.registro()
        self.assertTrue(capa._hay_registro())
        self.assertEqual(capa.ejecutar(raiz, u, "borrar_todo_real", datos={"texto": "BORRAR"})[0], 409)
        self.assertEqual(capa.ejecutar(raiz, u, "simular_borrar_todo")[0], 200)
        self.assertEqual(capa.ejecutar(raiz, u, "borrar_todo_real", datos={"texto": "BORRAR"})[0], 200)
        self.assertEqual(len(self.lanzados), 1)

    def test_pagina_y_bat(self):
        import importlib.util
        espec = importlib.util.spec_from_file_location("web_bt", os.path.join(GUARD, "web.py"))
        web = importlib.util.module_from_spec(espec)
        espec.loader.exec_module(web)
        for marca in ("function borrarTodo(", "if(d.borrar_todo)", "post('simular_borrar_todo'", "post('borrar_todo_real'"):
            self.assertIn(marca, web.PAGINA)
        with open(os.path.join(RAIZ, "borrar_todo.bat"), "rb") as f:
            bat = f.read()
        self.assertIn(b'cd /d "%TEMP%"', bat)                   # nunca corre desde la carpeta que va a borrar
        self.assertIn(b"\r\n", bat)
        bat.decode("ascii")


if __name__ == "__main__":
    unittest.main()
