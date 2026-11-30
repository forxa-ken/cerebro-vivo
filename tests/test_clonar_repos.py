# -*- coding: utf-8 -*-
"""Spec 097, fase 3: clonado. Sin red y sin GitHub real: listado y token simulados; git simulado o contra un repositorio local de verdad."""
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GUARD = os.path.join(RAIZ, ".brain", "guardianes")
sys.path.insert(0, GUARD)
import clonar_repos as cl  # noqa: E402
import github_login as gh  # noqa: E402
import web_proyectos as capa  # noqa: E402

SECRETO = "falso-acceso-CLON-789"


def repo(nombre, kb=100, privado=True):
    return {"nombre": nombre, "privado": privado, "fork": False, "archivado": False, "kb": kb, "marcado": True, "instalacion": "yo"}


def git(*args, cwd=None):
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t"] + list(args), cwd=cwd, check=True, capture_output=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="clon-prueba-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.carpeta = os.path.join(self.tmp, "Proyectos")
        self.listado = {"usuario": "yo", "repos": [repo("yo/uno"), repo("yo/dos"), repo("otro/uno")], "cortado": False}
        viejo = (gh.repositorios, gh._token, cl.GIT, cl.URL, dict(cl._SIMULACIONES))
        gh.repositorios, gh._token = (lambda: self.listado), (lambda: SECRETO)
        import borrar_todo as bt   # el clonado apunta en el registro de instalación: nunca en el real de este ordenador
        viejo_reg, bt.RUTA_REGISTRO = bt.RUTA_REGISTRO, os.path.join(self.tmp, "CerebroVivo", "instalacion.json")
        self.addCleanup(setattr, bt, "RUTA_REGISTRO", viejo_reg)
        cl._SIMULACIONES.clear()
        cl._ACTIVO[0] = None
        self.addCleanup(self._restaurar, viejo)

    def _restaurar(self, v):
        gh.repositorios, gh._token, cl.GIT, cl.URL = v[:4]
        cl._SIMULACIONES.clear()
        cl._ACTIVO[0] = None

    def esperar(self, ident):
        cl._TRABAJOS[ident]["hilo"].join(20)
        return cl.estado(ident)

    def datos(self, *nombres):
        return {"repos": list(nombres), "carpeta": self.carpeta}


class Falso:
    """git simulado: apunta cada llamada y crea la carpeta destino como haría un clon."""

    def __init__(self, codigos=None):
        self.llamadas, self.codigos = [], list(codigos or [])

    def __call__(self, args, env, timeout, parar):
        self.llamadas.append((list(args), dict(env)))
        c = self.codigos.pop(0) if self.codigos else 0
        if c == 0:
            os.makedirs(os.path.join(args[-1], ".git"))
            with open(os.path.join(args[-1], ".git", "config"), "w") as f:
                f.write('[remote "origin"]\n\turl = %s\n' % cl.URL("x"))
        else:
            os.makedirs(args[-1], exist_ok=True)   # un clon a medias
        return c, "fatal: algo\n"


class TestValidaciones(Base):
    def test_nombres_de_carpeta(self):
        for bueno in ("proyecto", "a.b-c_d", "Duoplanning"):
            self.assertTrue(cl.nombre_valido(bueno), bueno)
        for malo in ("", ".", "..", "a/b", "a\\b", "x y", "con", "NUL", "com1.txt", "abc.", "a:b", "../x", 5, None):
            self.assertFalse(cl.nombre_valido(malo), repr(malo))

    def test_script_de_clonado(self):
        nombre, texto = cl.script_clonado("forxa-ken/yu-gi-wow")
        self.assertEqual(nombre, "clonar-yu-gi-wow.bat")
        self.assertIn('git clone "https://github.com/forxa-ken/yu-gi-wow.git"', texto)
        self.assertIn('cd /d "%~dp0"', texto)            # clona donde esté guardado el archivo
        self.assertIn("pause", texto)                    # la ventana no se cierra de golpe
        self.assertIn("where git", texto)                # avisa si falta git
        self.assertIn("\r\n", texto)
        self.assertNotIn("token", texto.lower())         # sin claves
        self.assertEqual(texto.count("git clone"), 1)

    def test_boton_del_script_tambien_en_la_pestana_mi_pc(self):
        import web
        self.assertIn("if(SERV)c.appendChild(botonScript(n))", web.PAGINA)
        self.assertIn("api('/api/github/repos')", web.PAGINA)  # desde un proyecto se busca el dueno del repositorio
        self.assertIn("showSaveFilePicker", web.PAGINA)  # se elige dónde guardar el .bat (con descarga normal como plan B)

    def test_nombre_de_addon_de_wow(self):
        self.assertEqual(cl.nombre_de_addon(["README.md", "YuGiWow.toc", "main.lua"]), "YuGiWow")
        self.assertEqual(cl.nombre_de_addon(["Mi_Mainline.toc", "Mi_Classic.toc", "Mi-Cata.toc"]), "Mi")  # sufijos de version del juego
        for sin in ([], ["README.md"], ["a b.toc"], ["x&y.toc"], ["con.toc"], [".toc"], None, "x.toc"):
            self.assertIsNone(cl.nombre_de_addon(sin), repr(sin))

    def test_script_con_enlace_a_addons_solo_si_es_un_addon(self):
        _, normal = cl.script_clonado("forxa-ken/otro")
        self.assertNotIn("mklink", normal)
        self.assertNotIn("AddOns", normal)
        nombre, wow = cl.script_clonado("forxa-ken/yu-gi-wow", "YuGiWow")
        self.assertIn('mklink /J "%ADD%\YuGiWow" "%~dp0yu-gi-wow"', wow)
        self.assertIn("World of Warcraft", wow)
        self.assertIn("goto wow", wow)
        self.assertEqual(wow.count("git clone"), 1)
        for malo in ("a b", "x&calc", "..", "a/b", "", 5):
            with self.assertRaises(gh.ErrorGitHub, msg=repr(malo)):
                cl.script_clonado("forxa-ken/yu-gi-wow", malo)

    def test_deteccion_de_addon_en_la_copia_del_servidor(self):
        os.makedirs(os.path.join(self.tmp, "mi-addon"))
        open(os.path.join(self.tmp, "mi-addon", "MiAddon.toc"), "w").close()
        os.makedirs(os.path.join(self.tmp, "otro"))
        open(os.path.join(self.tmp, "otro", "README.md"), "w").close()
        with capa.espacio(self.tmp, self.tmp):
            self.assertEqual(capa.addon_wow_de_copia("mi-addon"), "MiAddon")
            self.assertIsNone(capa.addon_wow_de_copia("otro"))
            self.assertIsNone(capa.addon_wow_de_copia("no-existe"))
            self.assertIsNone(capa.addon_wow_de_copia("../x"))

    def test_script_de_clonado_rechaza_nombres_peligrosos(self):
        for malo in ("", "solo", "a/b/c", "a/b & calc", "a/b\"&calc&\"", "a/..", "../x", "a/b%PATH%", "a/b\nc", "x y/z", "a/con",
                     "a/" + "b" * 300, None, 5, ["a/b"]):
            with self.assertRaises(gh.ErrorGitHub, msg=repr(malo)):
                cl.script_clonado(malo)

    def test_carpeta_relativa_vacia_o_dentro_de_brain_se_rechaza(self):
        for mala in ("", "   ", "relativa/x", None, 5, os.path.join(self.tmp, ".brain", "x"), "x" * 600):
            with self.assertRaises(gh.ErrorGitHub, msg=repr(mala)):
                cl._carpeta(mala)

    def test_carpeta_dentro_de_otro_repositorio_se_rechaza(self):
        os.makedirs(os.path.join(self.tmp, "otro", ".git"))
        with self.assertRaises(gh.ErrorGitHub):
            cl._carpeta(os.path.join(self.tmp, "otro", "sub"))

    def test_carpeta_nueva_se_acepta_sin_crearla(self):
        ruta, _ = cl._carpeta(self.carpeta)
        self.assertFalse(os.path.exists(ruta))


class TestSimulacion(Base):
    def test_no_toca_el_disco_y_clasifica(self):
        os.makedirs(os.path.join(self.carpeta, "dos"))                      # existe y es otra cosa
        os.makedirs(os.path.join(self.carpeta, "uno", ".git"))              # ya clonado
        with open(os.path.join(self.carpeta, "uno", ".git", "config"), "w") as f:
            f.write('[remote "origin"]\n\turl = https://github.com/yo/uno.git\n')
        antes = sorted(os.listdir(self.carpeta))
        r = cl.simular(self.datos("yo/uno", "yo/dos", "otro/uno"))
        self.assertEqual(sorted(os.listdir(self.carpeta)), antes)
        estados = {i["nombre"]: (i["estado"], i["local"]) for i in r["repos"]}
        self.assertEqual(estados["yo/uno"], ("saltado", "uno"))
        self.assertEqual(estados["yo/dos"], ("conflicto", "dos"))
        self.assertEqual(estados["otro/uno"], ("nuevo", "otro-uno"))        # mismo nombre, otro dueño: carpeta propietario-nombre
        self.assertEqual((r["nuevos"], r["kb"], r["cabe"]), (1, 100, True))

    def test_lo_que_no_esta_en_el_listado_se_rechaza(self):
        for malo in ("yo/tres", "../x", "yo/../../x", "https://evil.com/x.git", ""):
            with self.assertRaises(gh.ErrorGitHub, msg=malo):
                cl.simular(self.datos(malo))

    def test_nombre_inseguro_aunque_el_listado_lo_traiga(self):
        self.listado["repos"].append(repo("yo/con"))
        with self.assertRaises(gh.ErrorGitHub):
            cl.simular(self.datos("yo/con"))

    def test_seleccion_vacia_o_mal_formada(self):
        for mala in ({}, {"repos": []}, {"repos": "yo/uno", "carpeta": self.carpeta}, {"repos": [1], "carpeta": self.carpeta}):
            with self.assertRaises(gh.ErrorGitHub):
                cl.simular(mala)

    def test_sin_espacio_no_guarda_la_simulacion(self):
        viejo = shutil.disk_usage
        shutil.disk_usage = lambda p: shutil._ntuple_diskusage(10, 9, 1)
        self.addCleanup(setattr, shutil, "disk_usage", viejo)
        r = cl.simular(self.datos("yo/uno"))
        self.assertFalse(r["cabe"])
        with self.assertRaises(gh.ErrorGitHub):
            cl.clonar(self.datos("yo/uno"))


class TestClonadoSimulado(Base):
    def test_sin_simulacion_o_distinta_o_caducada_no_clona(self):
        cl.GIT = Falso()
        with self.assertRaises(gh.ErrorGitHub):
            cl.clonar(self.datos("yo/uno"))
        cl.simular(self.datos("yo/uno"))
        with self.assertRaises(gh.ErrorGitHub):                              # otra lista
            cl.clonar(self.datos("yo/uno", "yo/dos"))
        with self.assertRaises(gh.ErrorGitHub):                              # otra carpeta
            cl.clonar({"repos": ["yo/uno"], "carpeta": os.path.join(self.tmp, "otra")})
        hora = [time.time()]
        cl.AHORA = lambda: hora[0]
        self.addCleanup(setattr, cl, "AHORA", time.time)
        cl._SIMULACIONES[(("yo/uno",), cl._carpeta(self.carpeta)[0])] = hora[0]
        hora[0] += cl.VIDA_SIMULACION + 1
        with self.assertRaises(gh.ErrorGitHub):
            cl.clonar(self.datos("yo/uno"))
        self.assertEqual(cl.GIT.llamadas, [])

    def test_una_simulacion_autoriza_un_solo_clonado(self):
        cl.GIT = Falso()
        cl.simular(self.datos("yo/uno"))
        self.esperar(cl.clonar(self.datos("yo/uno"))["id"])
        with self.assertRaises(gh.ErrorGitHub):
            cl.clonar(self.datos("yo/uno"))

    def test_el_token_solo_va_en_el_entorno_del_hijo(self):
        f = cl.GIT = Falso()
        cl.simular(self.datos("yo/uno"))
        r = self.esperar(cl.clonar(self.datos("yo/uno"))["id"])
        self.assertEqual(r["clonados"], 1)
        args, env = f.llamadas[0]
        self.assertNotIn(SECRETO, " ".join(args))
        import base64
        cab = base64.b64encode(("x-access-token:" + SECRETO).encode()).decode()
        valores = [v for k, v in env.items() if k.startswith("GIT_CONFIG_VALUE_")]
        self.assertTrue(any(cab in v for v in valores))                      # sí viaja, pero solo ahí
        self.assertNotIn(SECRETO, "".join(v for k, v in os.environ.items()))
        self.assertEqual(env["GIT_TERMINAL_PROMPT"], "0")
        self.assertIn("--no-recurse-submodules", args)
        self.assertIn(("core.hooksPath", os.devnull), [(env["GIT_CONFIG_KEY_%d" % i], env["GIT_CONFIG_VALUE_%d" % i]) for i in range(int(env["GIT_CONFIG_COUNT"]))])
        self.assertNotIn(SECRETO, repr(r))                                   # ni en lo que ve la web

    def test_grande_va_superficial(self):
        self.listado["repos"][0]["kb"] = cl.UMBRAL_SUPERFICIAL_KB
        f = cl.GIT = Falso()
        cl.simular(self.datos("yo/uno", "yo/dos"))
        self.esperar(cl.clonar(self.datos("yo/uno", "yo/dos"))["id"])
        con_depth = [a for a, _ in f.llamadas if "--depth" in a]
        self.assertEqual(len(f.llamadas), 2)
        self.assertEqual(len(con_depth), 1)

    def test_fallo_reintenta_una_vez_y_conserva_lo_parcial(self):
        f = cl.GIT = Falso([1, 1, 0])        # uno falla dos veces; dos sale bien
        cl.simular(self.datos("yo/uno", "yo/dos"))
        r = self.esperar(cl.clonar(self.datos("yo/uno", "yo/dos"))["id"])
        self.assertEqual(len(f.llamadas), 3)
        est = {i["nombre"]: i for i in r["repos"]}
        self.assertEqual(est["yo/uno"]["estado"], "fallido")
        self.assertEqual(est["yo/dos"]["estado"], "ok")                      # el fallo de uno no frena a los demás
        self.assertEqual(len([n for n in os.listdir(self.carpeta) if n.startswith("uno.parcial-")]), 2)   # los dos intentos se conservan
        self.assertFalse(os.path.exists(os.path.join(self.carpeta, "uno")))

    def test_conflicto_aparecido_despues_de_simular_no_se_pisa(self):
        f = cl.GIT = Falso()
        cl.simular(self.datos("yo/uno"))
        os.makedirs(os.path.join(self.carpeta, "uno"))
        with open(os.path.join(self.carpeta, "uno", "mio.txt"), "w") as m:
            m.write("importante")
        r = self.esperar(cl.clonar(self.datos("yo/uno"))["id"])
        self.assertEqual(r["repos"][0]["estado"], "conflicto")
        self.assertEqual(f.llamadas, [])
        self.assertTrue(os.path.exists(os.path.join(self.carpeta, "uno", "mio.txt")))

    def test_sin_sesion_falla_sin_llamar_a_git(self):
        f = cl.GIT = Falso()
        cl.simular(self.datos("yo/uno"))
        gh._token = lambda: None
        r = self.esperar(cl.clonar(self.datos("yo/uno"))["id"])
        self.assertEqual(r["repos"][0]["estado"], "fallido")
        self.assertEqual(f.llamadas, [])

    def test_parar_detiene_y_lo_no_empezado_queda_pendiente(self):
        liberar = threading.Event()

        def lento(args, env, timeout, parar):
            while not parar():
                liberar.wait(0.05)
            os.makedirs(args[-1], exist_ok=True)
            return -3, ""
        cl.GIT = lento
        cl.simular(self.datos("yo/uno", "yo/dos"))
        ident = cl.clonar(self.datos("yo/uno", "yo/dos"))["id"]
        with self.assertRaises(gh.ErrorGitHub):                              # mientras corre, otro clonado no entra
            cl.simular(self.datos("yo/dos"))
            cl.clonar(self.datos("yo/dos"))
        time.sleep(0.2)
        cl.parar({"id": ident})
        r = self.esperar(ident)
        self.assertEqual(r["estado"], "parado")
        self.assertEqual([i["estado"] for i in r["repos"]], ["parado", "pendiente"])
        with self.assertRaises(gh.ErrorGitHub):
            cl.parar({"id": ident})
        with self.assertRaises(gh.ErrorGitHub):
            cl.parar({"id": "no-existe"})

    def test_barra_de_progreso_mientras_clona(self):
        hecho, seguir = threading.Event(), threading.Event()

        def con_datos(args, env, timeout, parar):
            os.makedirs(args[-1], exist_ok=True)
            with open(os.path.join(args[-1], "pack"), "wb") as f:
                f.write(b"x" * 1024 * 50)          # 50 KB ya descargados
            hecho.set()
            seguir.wait(10)
            return 0, ""
        cl.GIT = con_datos
        self.listado["repos"][0]["kb"] = 100       # el repositorio pesa 100 KB: va por la mitad
        cl.simular(self.datos("yo/uno"))
        ident = cl.clonar(self.datos("yo/uno"))["id"]
        self.assertTrue(hecho.wait(10))
        medio = cl.estado(ident)["repos"][0]
        seguir.set()
        fin = self.esperar(ident)["repos"][0]
        self.assertEqual(medio["estado"], "clonando")
        self.assertEqual(medio["avance"], 50)
        self.assertNotIn("avance", fin)

    def test_estado_de_un_clonado_inexistente(self):
        self.assertIsNone(cl.estado("nada"))
        self.assertIsNone(cl.estado(None))


@unittest.skipUnless(shutil.which("git"), "hace falta git")
class TestClonadoConGitReal(Base):
    def setUp(self):
        super().setUp()
        self.origen = os.path.join(self.tmp, "origen")
        os.makedirs(os.path.join(self.origen, ".brain"))
        for nombre, texto in ((".brain/x.md", "x"), (".env.example", "A=1"), ("a.txt", "hola")):
            with open(os.path.join(self.origen, *nombre.split("/")), "w") as f:
                f.write(texto)
        git("init", "-q", cwd=self.origen)
        git("add", "-A", cwd=self.origen)
        git("commit", "-q", "-m", "uno", cwd=self.origen)
        self.uri = __import__("pathlib").Path(self.origen).as_uri()   # forma que git guarda tal cual, también en Windows
        cl.URL = lambda nombre: self.uri

    def test_clona_deja_el_origin_limpio_sin_token_y_luego_se_salta(self):
        cl.simular(self.datos("yo/uno"))
        r = self.esperar(cl.clonar(self.datos("yo/uno"))["id"])
        it = r["repos"][0]
        self.assertEqual(it["estado"], "ok", it)
        self.assertTrue(it["arnes"])
        self.assertTrue(it["env"])
        dest = os.path.join(self.carpeta, "uno")
        with open(os.path.join(dest, ".git", "config"), encoding="utf-8") as f:
            texto = f.read()
        self.assertIn('[remote "origin"]', texto)
        self.assertIn("origen", texto)                                       # el origin es la dirección limpia que se pasó, sin cabeceras
        self.assertNotIn(SECRETO, texto)
        self.assertNotIn("extraheader", texto.lower())
        self.assertTrue(os.path.exists(os.path.join(dest, "a.txt")))
        s2 = cl.simular(self.datos("yo/uno"))                                # lo ya clonado se salta
        self.assertEqual(s2["repos"][0]["estado"], "saltado")
        self.assertEqual(s2["nuevos"], 0)

    def test_no_ejecuta_hooks_del_entorno(self):
        marca = os.path.join(self.tmp, "hook-ejecutado")
        hooks = os.path.join(self.tmp, "hooks")
        os.makedirs(hooks)
        with open(os.path.join(hooks, "post-checkout"), "w", newline="\n") as f:
            f.write("#!/bin/sh\necho x > '%s'\n" % marca.replace("\\", "/"))
        os.environ["GIT_CONFIG_GLOBAL"] = os.path.join(self.tmp, "gc")   # un git global que apunta a hooks propios
        with open(os.environ["GIT_CONFIG_GLOBAL"], "w") as f:
            f.write("[core]\n\thooksPath = %s\n" % hooks.replace("\\", "/"))
        self.addCleanup(os.environ.pop, "GIT_CONFIG_GLOBAL", None)
        cl.simular(self.datos("yo/uno"))
        self.esperar(cl.clonar(self.datos("yo/uno"))["id"])
        self.assertFalse(os.path.exists(marca))


class TestCapaDeReglas(Base):
    def test_las_tres_acciones_son_solo_del_dueno(self):
        for a in ("github_simular_clonado", "github_clonar", "github_parar_clonado"):
            self.assertTrue(capa.permitido({"rol": "dueno"}, a))
            for rol in ("lectura", "colaborador", None, "otro"):
                self.assertFalse(capa.permitido({"rol": rol}, a), (a, rol))

    def test_ejecutar_deniega_sin_permiso_y_no_anota_token(self):
        cl.GIT = Falso()
        raiz = os.path.join(self.tmp, "raiz")
        os.makedirs(os.path.join(raiz, ".brain"))
        c, r = capa.ejecutar(raiz, {"nombre": "x", "rol": "lectura"}, "github_clonar", None, self.datos("yo/uno"))
        self.assertEqual(c, 403)
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "github_simular_clonado", None, self.datos("yo/uno"))
        self.assertEqual(c, 200, r)
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "github_clonar", None, self.datos("yo/uno"))
        self.assertEqual(c, 200, r)
        self.esperar(r["id"])
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "github_clonar", None, self.datos("yo/uno"))
        self.assertEqual(c, 409)                                             # simulación ya gastada
        self.assertIn("error", r)
        with open(os.path.join(raiz, ".brain", "web_actividad.log"), encoding="utf-8") as f:
            self.assertNotIn(SECRETO, f.read())

    def test_estado_por_la_capa(self):
        self.assertIsNone(capa.estado_clonado("nada"))


if __name__ == "__main__":
    unittest.main()
