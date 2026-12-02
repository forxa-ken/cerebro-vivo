# -*- coding: utf-8 -*-
"""Spec 099, fase 2: modo servidor de la web (entrada con GitHub, usuarios, carpeta por usuario, permisos por rol)."""
import http.client
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GUARD = os.path.join(RAIZ, ".brain", "guardianes")
sys.path.insert(0, GUARD)


def _cargar(nombre):
    espec = importlib.util.spec_from_file_location(nombre, os.path.join(GUARD, nombre + ".py"))
    m = importlib.util.module_from_spec(espec)
    espec.loader.exec_module(m)
    return m


import web_proyectos as capa  # noqa: E402  (los mismos módulos que usa web.py: así los cambios de las pruebas se ven)
import web_servidor as serv  # noqa: E402
web = _cargar("web")

ADMIN, USER, EXTRA = "100000000000000001", "100000000000000002", "100000000000000003"
HOST = "cerebro.test"
BASE = "https://" + HOST


def config(d, admins=(ADMIN,)):
    return serv.Config(d, BASE, "cid", "csec", "secreto-de-prueba-" * 4, admins)


class TestPiezas(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.cfg = config(self.d)

    def test_token_firmado_caducado_y_manipulado(self):
        t = serv.firmar(self.cfg.secreto, {"u": "1", "exp": time.time() + 60})
        self.assertEqual(serv.verificar(self.cfg.secreto, t)["u"], "1")
        self.assertIsNone(serv.verificar(self.cfg.secreto, t, ahora=time.time() + 120))      # caducado
        self.assertIsNone(serv.verificar(self.cfg.secreto, t[:-3] + "AAA"))                   # firma cambiada
        self.assertIsNone(serv.verificar(b"otra-clave-distinta-de-la-buena-123", t))          # otra clave
        for raro in ("", "x", "a.b", "..", None):
            self.assertIsNone(serv.verificar(self.cfg.secreto, raro))

    def test_id_de_github_solo_cifras_nunca_una_ruta(self):
        for malo in ("../x", "1/2", "..\\..", "abc", "", "1" * 40, None, 123456):
            self.assertFalse(serv.id_valido(malo), malo)
            with self.assertRaises(ValueError):
                serv.espacio_de(self.cfg, malo) if malo is not None else (_ for _ in ()).throw(ValueError())
        self.assertTrue(serv.id_valido(USER))

    def test_baja_corta_la_sesion_abierta(self):
        serv.alta(self.d, USER, "usuario")
        t = serv.nueva_sesion(self.cfg, USER)
        self.assertEqual(serv.sesion_valida(self.cfg, t), (USER, "usuario"))
        serv.baja(self.d, USER)
        self.assertIsNone(serv.sesion_valida(self.cfg, t))

    def test_un_token_de_otro_tipo_no_vale_como_sesion(self):
        e = serv.firmar(self.cfg.secreto, {"t": "estado", "s": "x", "u": ADMIN, "exp": time.time() + 60})
        self.assertIsNone(serv.sesion_valida(self.cfg, e))

    def test_roles_y_listas_cerradas(self):
        self.assertTrue(serv.accion_permitida("admin", "tarea_pruebas"))
        for accion in ("tarea_pruebas", "actualizar_real", "github_clonar", "borrar_todo_real", "github_estado", "cualquier_cosa"):
            self.assertFalse(serv.accion_permitida("usuario", accion), accion)
        for accion in ("github_clonar", "github_estado", "github_repos", "github_simular_clonado", "github_parar_clonado"):
            self.assertTrue(serv.accion_permitida("admin", accion), accion)  # fase 4: el administrador lista y clona
        for accion in ("github_borrar", "github_simular_borrado", "github_iniciar", "github_sondear", "github_contenido",
                       "borrar_todo_real", "simular_borrar_todo"):
            self.assertFalse(serv.accion_permitida("admin", accion), accion)  # borrar y el código de dispositivo siguen cerrados
        self.assertFalse(serv.accion_permitida(None, "ver_proyectos"))

    def test_alta_valida_y_carpeta_por_usuario(self):
        with self.assertRaises(ValueError):
            serv.alta(self.d, "../malo")
        with self.assertRaises(ValueError):
            serv.alta(self.d, USER, "superadmin")
        serv.alta(self.d, USER, "usuario", "Ana")
        datos, proyectos = serv.espacio_de(self.cfg, USER)
        self.assertTrue(os.path.isdir(datos) and os.path.isdir(proyectos))
        self.assertTrue(os.path.realpath(proyectos).startswith(os.path.realpath(self.d)))
        self.assertEqual(serv.rol_de(self.cfg, ADMIN), "admin")  # los del entorno entran siempre
        self.assertEqual(serv.rol_de(self.cfg, USER), "usuario")
        self.assertIsNone(serv.rol_de(self.cfg, EXTRA))

    def test_limitador(self):
        lim = serv.Limitador(maximo=3, ventana=60)
        for _ in range(3):
            self.assertFalse(lim.bloqueado("1.2.3.4"))
            lim.fallo("1.2.3.4")
        self.assertTrue(lim.bloqueado("1.2.3.4"))
        self.assertFalse(lim.bloqueado("5.6.7.8"))

    def test_enlace_de_emergencia_vale_una_vez(self):
        g = serv.Gastados()
        enlace = serv.enlace_emergencia(self.cfg, ADMIN)
        t = enlace.split("t=", 1)[1]
        self.assertEqual(serv.validar_enlace(self.cfg, t, g), ADMIN)
        self.assertIsNone(serv.validar_enlace(self.cfg, t, g))
        with self.assertRaises(ValueError):
            serv.enlace_emergencia(self.cfg, EXTRA)  # sin acceso, no hay enlace

    def test_configuracion_del_entorno(self):
        with self.assertRaises(ValueError):
            serv.desde_entorno({})
        with self.assertRaises(ValueError):  # http en un dominio público no vale
            serv.desde_entorno({"CEREBRO_DATOS": self.d, "CEREBRO_URL_BASE": "http://cerebro.lobohook.eu",
                                "CEREBRO_GITHUB_ID": "a", "CEREBRO_GITHUB_SECRETO": "b"})
        c = serv.desde_entorno({"CEREBRO_DATOS": self.d, "CEREBRO_URL_BASE": BASE, "CEREBRO_GITHUB_ID": "a",
                                "CEREBRO_GITHUB_SECRETO": "b", "CEREBRO_ADMIN_IDS": ADMIN + ", mala"})
        self.assertEqual(c.admins, frozenset([ADMIN]))
        self.assertGreaterEqual(len(c.secreto), 32)
        self.assertEqual(c.secreto, serv.desde_entorno({"CEREBRO_DATOS": self.d, "CEREBRO_URL_BASE": BASE,
                                                        "CEREBRO_GITHUB_ID": "a", "CEREBRO_GITHUB_SECRETO": "b"}).secreto)  # se reutiliza

    def test_github_sin_red_devuelve_none(self):
        antes = serv._pedir
        serv._pedir = lambda req: (_ for _ in ()).throw(OSError("sin red"))
        self.addCleanup(setattr, serv, "_pedir", antes)
        self.assertIsNone(serv.intercambiar_github(self.cfg, "codigo"))
        self.assertIsNone(serv.intercambiar_github(self.cfg, ""))

    def _simular_pedir(self, respuestas):
        """Cambia la llamada de red por respuestas fijas (una por llamada) y guarda las peticiones hechas."""
        hechas = []
        lista = list(respuestas)

        def falsa(req):
            hechas.append(req)
            return lista.pop(0)
        antes = serv._pedir
        serv._pedir = falsa
        self.addCleanup(setattr, serv, "_pedir", antes)
        return hechas

    def test_github_devuelve_el_id_numerico_y_no_manda_el_secreto_a_la_api(self):
        hechas = self._simular_pedir([{"access_token": "tok-falso"}, {"id": 4242424, "login": "forxa"}])
        self.assertEqual(serv.intercambiar_github(self.cfg, "codigo"), {"id": "4242424", "nombre": "forxa", "respuesta": {"access_token": "tok-falso", "expires_in": None}})
        self.assertEqual(hechas[0].full_url, "https://github.com/login/oauth/access_token")
        self.assertEqual(hechas[1].full_url, "https://api.github.com/user")
        self.assertNotIn(b"client_secret", hechas[1].data or b"")
        self.assertEqual(hechas[1].get_header("Authorization"), "Bearer tok-falso")

    def test_github_error_dentro_del_json_no_deja_entrar(self):
        # GitHub responde 200 aunque el código sea malo: {"error": ...} sin access_token
        hechas = self._simular_pedir([{"error": "bad_verification_code"}])
        self.assertIsNone(serv.intercambiar_github(self.cfg, "codigo"))
        self.assertEqual(len(hechas), 1)  # ni siquiera llega a preguntar quién es
        self._simular_pedir([{"access_token": "t"}, {"login": "sin-id"}])
        self.assertIsNone(serv.intercambiar_github(self.cfg, "codigo"))

    def test_id_de_usuario_de_github(self):
        class R:
            def __init__(self, texto):
                self.t = texto

            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self, n):
                return self.t.encode("utf-8")
        self.assertEqual(serv.id_de_usuario("forxa-ken", lambda req, timeout: R('{"id": 777, "login": "forxa-ken"}')), "777")
        self.assertIsNone(serv.id_de_usuario("forxa-ken", lambda req, timeout: R('{"message": "Not Found"}')))
        for raro in ("", "../x", "a b", "-malo", "x" * 60, None):
            self.assertIsNone(serv.id_de_usuario(raro, lambda req, timeout: R('{"id": 1}')), raro)


class TestEspacio(unittest.TestCase):
    """La capa de reglas, dentro del espacio de un usuario: nada fuera de su carpeta."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.cfg = config(self.d)
        self.datos, self.prop = serv.espacio_de(self.cfg, USER)
        self.fuera = os.path.join(self.d, "fuera")
        os.makedirs(self.fuera)
        self.repo = os.path.join(self.d, "repo")
        os.makedirs(self.repo)

    def _copia(self, nombre, base=None):
        """Una carpeta con `.git` dentro de la carpeta del usuario: para la web del servidor, eso es una copia de GitHub."""
        ruta = os.path.join(base or self.prop, nombre)
        os.makedirs(os.path.join(ruta, ".git"))
        return ruta

    def test_en_el_servidor_no_se_registra_nada_a_mano(self):
        """Spec 101, fase 1: no hay lista guardada; registrar se niega siempre, también dentro de su carpeta."""
        propio = os.path.join(self.prop, "mi")
        os.makedirs(propio)
        with capa.espacio(self.datos, self.prop):
            for ruta in (self.fuera, propio, self.prop):
                self.assertEqual(capa.registrar(self.repo, ruta), (False, "web_err_servidor_copias"), ruta)
            self.assertEqual(capa.cambiar_buscar_en(self.repo, self.fuera), (False, "web_err_ruta"))
            self.assertEqual(capa.cargar_proyectos(self.repo), [])  # «mi» no tiene .git: no es una copia
        self.assertFalse(os.path.exists(os.path.join(self.datos, ".brain", "web_proyectos.json")))
        for accion in ("registrar_proyecto", "buscar_en_anadir", "buscar_en_quitar", "listar_carpetas", "poner_dispositivo"):
            for rol in ("usuario", "admin"):
                self.assertFalse(serv.accion_permitida(rol, accion), (rol, accion))

    def test_mis_proyectos_son_las_copias_de_su_carpeta(self):
        b, a = self._copia("b"), self._copia("A")
        os.makedirs(os.path.join(self.prop, "sin_git"))
        self._copia(".oculta")
        capa._guardar_proyectos(self.repo, [{"nombre": "viejo", "ruta": self.fuera}])  # una lista local no cuenta en el servidor
        with capa.espacio(self.datos, self.prop):
            self.assertEqual([(p["nombre"], p["ruta"]) for p in capa.cargar_proyectos(self.repo)], [("A", a), ("b", b)])
            self.assertEqual(capa._registrado(self.repo, b)["nombre"], "b")
            self.assertIsNone(capa._registrado(self.repo, self.fuera))

    def test_el_selector_de_carpetas_no_sale(self):
        os.makedirs(os.path.join(self.prop, "a"))
        with capa.espacio(self.datos, self.prop):
            for pedida in (self.fuera, os.path.dirname(self.prop), "/", "C:\\", os.path.join(self.prop, "..", "..")):
                ok, res = capa.listar_carpetas(self.repo, pedida)
                self.assertTrue(ok)
                self.assertEqual(os.path.realpath(res["ruta"]), os.path.realpath(self.prop), pedida)
                self.assertEqual(res["padre"], "")
            ok, res = capa.listar_carpetas(self.repo, None, True)  # «unidades»: no enseña discos
            self.assertEqual(os.path.realpath(res["ruta"]), os.path.realpath(self.prop))
            self.assertEqual([c["nombre"] for c in res["carpetas"]], ["a"])

    def test_dos_usuarios_no_se_ven(self):
        otro_d, otro_p = serv.espacio_de(self.cfg, EXTRA)
        a = self._copia("a")
        with capa.espacio(otro_d, otro_p):
            self.assertEqual(capa.cargar_proyectos(self.repo), [])
            self.assertIsNone(capa._registrado(self.repo, a))  # la copia del otro no se puede abrir

    # ---- spec 101, fase 4: carpeta del PC ⇄ copia de paso
    def test_rutas_relativas_validas(self):
        for buena in ("a.txt", "a/b.txt", ".git/HEAD", "src/.env.example"):
            self.assertIsNotNone(capa.rel_valida(buena), buena)
        for mala in ("", "../x", "a/../../x", "/etc/passwd", "a\\b", "C:x", "a//b", "a/./b", "a/", "x\x00y", 3, None):
            self.assertIsNone(capa.rel_valida(mala), mala)

    def _escribe(self, base, rel, texto):
        ruta = os.path.join(base, *rel.split("/"))
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(texto)

    def test_lista_y_lectura_de_una_copia(self):
        c = self._copia("p")
        self._escribe(c, "a.txt", "hola")
        self._escribe(c, "src/b.py", "x = 1\n")
        self._escribe(c, "node_modules/m/i.js", "no")
        self._escribe(c, ".git/HEAD", "ref: refs/heads/main\n")
        self._escribe(c, ".git/hooks/pre-commit", "#!/bin/sh\n")
        os.makedirs(os.path.join(c, ".git", "refs", "tags"))
        with capa.espacio(self.datos, self.prop):
            l = capa.ver_lista_copia("p")
            self.assertEqual(sorted(a["r"] for a in l["archivos"]), [".git/HEAD", "a.txt", "src/b.py"])
            self.assertIn(".git/refs/tags", l["carpetas"])  # git necesita carpetas aunque estén vacías
            self.assertFalse(any("hooks" in x or "node_modules" in x for x in l["carpetas"]))
            self.assertFalse(l["cortado"])
            a = [x for x in l["archivos"] if x["r"] == "a.txt"][0]
            self.assertEqual(a["h"], __import__("hashlib").sha256(b"hola").hexdigest())
            self.assertEqual(capa.leer_de_copia("p", "a.txt"), b"hola")
            for mala in ("../p/a.txt", "/a.txt", "nada.txt", "src"):
                self.assertIsNone(capa.leer_de_copia("p", mala), mala)
            for nombre in ("..", "no-existe", "a/b", ".git"):
                self.assertIsNone(capa.ver_lista_copia(nombre), nombre)
        self.assertIsNone(capa.ver_lista_copia("p"))  # fuera del servidor no hay copias
        otro_d, otro_p = serv.espacio_de(self.cfg, EXTRA)
        with capa.espacio(otro_d, otro_p):
            self.assertIsNone(capa.leer_de_copia("p", "a.txt"))  # la copia de otro usuario no se lee

    def test_subir_crea_escribe_y_borra_sin_salirse(self):
        import base64
        b = lambda t: base64.b64encode(t.encode("utf-8")).decode("ascii")  # noqa: E731
        with capa.espacio(self.datos, self.prop):
            codigo, res = capa.subir_a_copia({"nombre": "nuevo", "carpetas": [".git/refs/heads", "../fuera"],
                                              "archivos": [{"r": ".git/HEAD", "b": b("ref")}, {"r": ".git/config", "b": b("[core]")},
                                                           {"r": "a.txt", "b": b("uno")}, {"r": ".git/hooks/post-checkout", "b": b("mal")}]})
            self.assertEqual((codigo, res), (200, {"escritos": 3, "borrados": 0}))
            n = os.path.join(self.prop, "nuevo")
            self.assertTrue(os.path.isdir(os.path.join(n, ".git", "refs", "heads")))
            self.assertFalse(os.path.exists(os.path.join(n, ".git", "hooks")))  # los hooks nunca viajan
            self.assertFalse(os.path.exists(os.path.join(self.prop, "fuera")))
            self.assertEqual([p["nombre"] for p in capa.cargar_proyectos(self.repo)], ["nuevo"])
            codigo, res = capa.subir_a_copia({"nombre": "nuevo", "archivos": [{"r": ".git/config", "b": b("[remote] token")}],
                                              "borrar": ["a.txt", "../x", ".git/config"]})
            self.assertEqual((codigo, res), (200, {"escritos": 0, "borrados": 1}))
            with open(os.path.join(n, ".git", "config"), encoding="utf-8") as f:
                self.assertEqual(f.read(), "[core]")  # la configuración de git que ya hay no se pisa ni se borra
            for malo in ({"nombre": "nuevo", "archivos": [{"r": "../../escapa.txt", "b": b("x")}]},
                         {"nombre": "nuevo", "archivos": [{"r": "a.txt", "b": "no es base64!"}]},
                         {"nombre": "../x", "archivos": [{"r": "a.txt", "b": b("x")}]},
                         {"nombre": "nuevo", "archivos": "no es lista"}):
                self.assertEqual(capa.subir_a_copia(malo)[0], 400, malo)
            self.assertFalse(os.path.exists(os.path.join(self.d, "escapa.txt")))
            self.assertEqual(capa.subir_a_copia({"nombre": "otro", "borrar": ["a.txt"]})[0], 400)  # sin archivos no se crea nada
        self.assertEqual(capa.ejecutar(self.repo, capa.USUARIO_LOCAL, "copia_subir", None, {"nombre": "x"})[0], 404)  # en local, no existe
        self.assertTrue(serv.accion_permitida("admin", "copia_subir"))
        self.assertFalse(serv.accion_permitida("usuario", "copia_subir"))

    # ---- spec 101, fase 1: caducidad de las copias de paso
    def _riesgo(self, peligro):
        import clonar_repos as cl
        antes = cl._riesgo
        cl._riesgo = lambda ruta: {"peligro": peligro(ruta) if callable(peligro) else peligro}
        self.addCleanup(setattr, cl, "_riesgo", antes)

    def test_una_copia_sin_fecha_empieza_a_contar_y_no_se_borra(self):
        a = self._copia("a")
        self._riesgo(False)
        self.assertEqual(capa.limpiar_copias(self.datos, self.prop, ahora=1000.0), [])
        self.assertTrue(os.path.isdir(a))
        self.assertEqual(capa._leer_uso(self.datos), {"a": 1000.0})

    def test_caduca_a_las_48_horas_solo_si_no_guarda_nada(self):
        a, b, c = self._copia("a"), self._copia("b"), self._copia("c")
        self._riesgo(lambda ruta: os.path.basename(ruta) == "b")  # «b» tiene trabajo sin subir
        hora = 3600
        with capa.espacio(self.datos, self.prop):
            capa.marcar_uso(a, ahora=0.0)
            capa.marcar_uso(b, ahora=0.0)
            capa.marcar_uso(c, ahora=float(10 * hora))
        res = dict(capa.limpiar_copias(self.datos, self.prop, ahora=float(48 * hora + 1)))
        self.assertEqual(res, {"a": "borrada", "b": "guardada"})
        self.assertFalse(os.path.exists(a))
        self.assertTrue(os.path.isdir(b) and os.path.isdir(c))
        self.assertEqual(sorted(capa._leer_uso(self.datos)), ["b", "c"])  # la borrada sale del archivo

    def test_si_git_falla_o_esta_ocupada_no_se_borra(self):
        a = self._copia("a")
        with capa.espacio(self.datos, self.prop):
            capa.marcar_uso(a, ahora=0.0)
        self._riesgo(lambda ruta: 1 / 0)
        self.assertEqual(capa.limpiar_copias(self.datos, self.prop, ahora=1e9), [("a", "guardada")])
        self._riesgo(False)
        with capa.CERROJO_ESTADO:
            capa.OCUPADOS.add(capa._clave(a))
        self.addCleanup(capa.OCUPADOS.discard, capa._clave(a))
        self.assertEqual(capa.limpiar_copias(self.datos, self.prop, ahora=1e9), [])
        self.assertTrue(os.path.isdir(a))

    def test_usarla_aleja_la_caducidad_y_no_escribe_a_cada_rato(self):
        a = self._copia("a")
        with capa.espacio(self.datos, self.prop):
            capa.marcar_uso(a, ahora=100.0)
            capa.marcar_uso(a, ahora=200.0)  # menos de 10 minutos después: no se vuelve a escribir
            self.assertEqual(capa._leer_uso(self.datos), {"a": 100.0})
            capa.marcar_uso(a, ahora=100.0 + capa.GUARDAR_USO_CADA)
            self.assertEqual(capa._leer_uso(self.datos), {"a": 100.0 + capa.GUARDAR_USO_CADA})
            self._riesgo(False)
            ficha = capa.info(self.repo, {"nombre": "a", "ruta": a})
        self.assertIn("copia", ficha)
        capa.marcar_uso(a, ahora=1e9)  # fuera del servidor no apunta nada
        self.assertEqual(capa._leer_uso(self.datos), {"a": 100.0 + capa.GUARDAR_USO_CADA})

    def test_la_revision_pasa_por_cada_usuario_y_salta_lo_que_no_es_un_id(self):
        self._copia("a")
        otro_d, otro_p = serv.espacio_de(self.cfg, EXTRA)
        self._copia("b", otro_p)
        os.makedirs(os.path.join(self.cfg.datos, "usuarios", "..raro", "proyectos", "c", ".git"))
        self._riesgo(False)
        self.assertEqual(web.revisar_copias(self.cfg), {USER: [], EXTRA: []})  # primera vez: solo empiezan a contar
        self.assertIn("a", capa._leer_uso(self.datos))
        self.assertIn("b", capa._leer_uso(otro_d))

    def test_copia_real_de_git_limpia_se_borra_y_con_un_commit_sin_subir_no(self):
        import subprocess
        def git(*a, cwd=None):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "init.defaultBranch=main"] + list(a), cwd=cwd,
                           check=True, capture_output=True)
        origen = os.path.join(self.d, "origen.git")
        git("init", "--bare", origen)
        semilla = os.path.join(self.d, "semilla")
        git("clone", origen, semilla)
        with open(os.path.join(semilla, "x.txt"), "w") as f:
            f.write("x")
        git("add", ".", cwd=semilla)
        git("commit", "-m", "x", cwd=semilla)
        git("push", "origin", "HEAD", cwd=semilla)
        limpia, sucia = os.path.join(self.prop, "limpia"), os.path.join(self.prop, "sucia")
        git("clone", origen, limpia)
        git("clone", origen, sucia)
        with open(os.path.join(sucia, "y.txt"), "w") as f:
            f.write("y")
        git("add", ".", cwd=sucia)
        git("commit", "-m", "y", cwd=sucia)  # commit que no está en GitHub
        with capa.espacio(self.datos, self.prop):
            capa.marcar_uso(limpia, ahora=0.0)
            capa.marcar_uso(sucia, ahora=0.0)
        self.assertEqual(dict(capa.limpiar_copias(self.datos, self.prop, ahora=1e9)), {"limpia": "borrada", "sucia": "guardada"})
        self.assertFalse(os.path.exists(limpia))
        self.assertTrue(os.path.isfile(os.path.join(sucia, "y.txt")))


class TestHTTP(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.repo = os.path.join(self.d, "repo")
        os.makedirs(os.path.join(self.repo, ".brain"))
        for n in ("manifiesto.json", "VERSION"):
            with open(os.path.join(self.repo, n), "w", encoding="utf-8") as f:
                f.write("{}" if n.endswith("json") else "1.0.0")
        with open(os.path.join(self.repo, ".brain", "pendientes.md"), "w", encoding="utf-8") as f:
            f.write("# Pendientes privados del dueño\n")
        self.datos = os.path.join(self.d, "datos")
        self.cfg = config(self.datos)
        serv.alta(self.datos, USER, "usuario")
        self.srv, _ = web.crear(self.repo, 0, self.cfg)
        self.puerto = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self._parar)
        self.quien = {"id": ADMIN, "nombre": "x"}
        antes = serv.intercambiar_github
        serv.intercambiar_github = lambda cfg, codigo: self.quien
        self.addCleanup(setattr, serv, "intercambiar_github", antes)

    def _parar(self):
        self.srv.shutdown()
        self.srv.server_close()

    def pedir(self, ruta, metodo="GET", cab=None, cuerpo=None, host=HOST):
        c = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        h = {"Host": host}
        h.update(cab or {})
        if cuerpo is not None:
            cuerpo = json.dumps(cuerpo)
            h.setdefault("Content-Type", "application/json")
        c.request(metodo, ruta, body=cuerpo, headers=h)
        r = c.getresponse()
        datos = r.read().decode("utf-8", "replace")
        cabs = r.getheaders()
        c.close()
        return r.status, datos, cabs

    def entrar(self, quien=None):
        """Recorre /login → /callback y devuelve (cookie de sesión, clave de la sesión)."""
        self.quien = quien or self.quien
        s, _, cabs = self.pedir("/login")
        self.assertEqual(s, 302)
        sc = [v for k, v in cabs if k == "Set-Cookie"][0].split(";")[0]
        loc = [v for k, v in cabs if k == "Location"][0]
        self.assertTrue(loc.startswith("https://github.com/login/oauth/authorize?"))
        estado = loc.split("state=")[1].split("&")[0]
        s, _, cabs = self.pedir("/callback?code=abc&state=" + estado, cab={"Cookie": sc})
        if s != 302:
            return None, None
        cookies = [v.split(";")[0] for k, v in cabs if k == "Set-Cookie" and "cerebro_sesion=" in v]
        loc = [v for k, v in cabs if k == "Location"][0]
        return cookies[0], loc.split("k=")[1]

    def test_sin_sesion_no_se_ve_nada(self):
        self.assertEqual(self.pedir("/")[0], 200)  # solo la página de entrada
        self.assertIn("/login", self.pedir("/")[1])
        for ruta in ("/api/estado", "/api/proyectos", "/api/lista?c=pendientes", "/api/medir?q=skills"):
            self.assertEqual(self.pedir(ruta)[0], 401, ruta)
        self.assertEqual(self.pedir("/api/accion", "POST", cuerpo={"accion": "ver_proyectos"})[0], 403)

    def test_host_ajeno_rechazado(self):
        self.assertEqual(self.pedir("/", host="malo.example")[0], 403)
        self.assertEqual(self.pedir("/login", host="127.0.0.1")[0], 403)

    def test_entrada_completa_de_un_administrador(self):
        ck, k = self.entrar()
        self.assertIn("cerebro_sesion=", ck)
        s, _, cabs = self.pedir("/callback?code=1&state=x", cab={"Cookie": ck})  # reutilizar la sesión como «estado» no vale
        self.assertEqual(s, 400)
        todas = dict(cabs)
        self.assertNotIn("Location", todas)
        s, cuerpo, _ = self.pedir("/api/proyectos", cab={"Cookie": ck, "X-Clave": k})
        self.assertEqual(s, 200, cuerpo)
        s, cuerpo, _ = self.pedir("/api/estado", cab={"Cookie": ck, "X-Clave": k})
        self.assertEqual(s, 200)
        self.assertIn("pendientes", cuerpo)  # el administrador sí ve la memoria del repositorio

    def test_la_cookie_lleva_las_banderas_de_seguridad(self):
        s, _, cabs = self.pedir("/login")
        c = [v for k, v in cabs if k == "Set-Cookie"][0]
        for bandera in ("HttpOnly", "Secure", "SameSite=Lax", "Max-Age="):
            self.assertIn(bandera, c)
        self.assertIn("Strict-Transport-Security", dict(cabs))

    def test_sin_clave_de_sesion_no_hay_api(self):
        ck, k = self.entrar()
        self.assertEqual(self.pedir("/api/proyectos", cab={"Cookie": ck})[0], 403)
        self.assertEqual(self.pedir("/api/proyectos", cab={"Cookie": ck, "X-Clave": "mala"})[0], 403)
        s, _, cabs = self.pedir("/", cab={"Cookie": ck})  # la página con sesión pero sin clave: se la añade
        self.assertEqual(s, 302)
        self.assertIn("/?k=" + k, dict(cabs)["Location"])

    def test_un_usuario_no_dado_de_alta_no_entra(self):
        self.assertEqual(self.entrar({"id": EXTRA, "nombre": "intruso"}), (None, None))

    def test_github_caido_no_deja_entrar(self):
        serv.intercambiar_github = lambda cfg, codigo: None
        self.assertEqual(self.entrar(), (None, None))

    def test_estado_falso_no_deja_entrar(self):
        s, _, _ = self.pedir("/callback?code=abc&state=inventado")
        self.assertEqual(s, 400)

    def test_usuario_normal_no_ve_la_memoria_del_repo_ni_ejecuta(self):
        ck, k = self.entrar({"id": USER, "nombre": "ana"})
        cab = {"Cookie": ck, "X-Clave": k}
        for ruta in ("/api/estado", "/api/lista?c=pendientes", "/api/doc?r=.brain/pendientes.md", "/api/buscar?q=pendientes", "/api/medir?q=skills",
                     "/api/github/estado", "/api/token?a=tarea_pruebas"):
            self.assertEqual(self.pedir(ruta, cab=cab)[0], 404, ruta)
        self.assertEqual(self.pedir("/api/proyectos", cab=cab)[0], 200)
        cab_post = dict(cab, Origin=BASE)
        for accion in ("tarea_pruebas", "actualizar_real", "github_clonar", "borrar_todo_real"):
            s, _, _ = self.pedir("/api/accion", "POST", cab_post, {"accion": accion, "token": "x"})
            self.assertEqual(s, 403, accion)

    def test_carpeta_del_pc_ida_y_vuelta_por_http(self):
        """Spec 101, fase 4: el administrador sube archivos a su copia (cuerpo grande) y los vuelve a leer; un usuario normal, nada."""
        import base64
        ck, k = self.entrar()
        cab = {"Cookie": ck, "X-Clave": k}
        grande = "x" * 20000  # más que el tope normal de 4 KB de una petición
        s, t, _ = self.pedir("/api/token?a=copia_subir", cab=cab)
        self.assertEqual(s, 200)
        cuerpo = {"accion": "copia_subir", "token": json.loads(t)["token"], "nombre": "proy", "fin": True,
                  "archivos": [{"r": ".git/HEAD", "b": base64.b64encode(b"ref: refs/heads/main\n").decode()},
                               {"r": "docs/g.txt", "b": base64.b64encode(grande.encode()).decode()}]}
        s, res, _ = self.pedir("/api/accion", "POST", dict(cab, Origin=BASE), cuerpo)
        self.assertEqual(s, 200, res)
        s, l, _ = self.pedir("/api/copia/lista?n=proy", cab=cab)
        self.assertEqual(s, 200)
        self.assertEqual(sorted(a["r"] for a in json.loads(l)["archivos"]), [".git/HEAD", "docs/g.txt"])
        s, contenido, cabs = self.pedir("/api/copia/archivo?n=proy&r=docs/g.txt", cab=cab)
        self.assertEqual((s, contenido), (200, grande))
        self.assertEqual(dict(cabs)["Content-Disposition"], "attachment")
        self.assertEqual(self.pedir("/api/copia/archivo?n=proy&r=../../usuarios.json", cab=cab)[0], 404)
        self.assertEqual(self.pedir("/api/copia/lista?n=proy", cab={"Cookie": ck})[0], 403)  # sin la clave de la sesión
        ck2, k2 = self.entrar({"id": USER, "nombre": "ana"})
        cab2 = {"Cookie": ck2, "X-Clave": k2}
        for ruta in ("/api/copia/lista?n=proy", "/api/copia/archivo?n=proy&r=docs/g.txt", "/api/token?a=copia_subir"):
            self.assertEqual(self.pedir(ruta, cab=cab2)[0], 404, ruta)
        cuerpo["token"] = "x"
        self.assertEqual(self.pedir("/api/accion", "POST", dict(cab2, Origin=BASE), cuerpo)[0], 400)  # cuerpo grande: no se lee

    def test_script_para_clonar_en_el_pc(self):
        """v1.100.3: el administrador descarga un .bat que clona; un usuario normal, nada; un nombre peligroso, error."""
        ck, k = self.entrar()
        cab = {"Cookie": ck, "X-Clave": k}
        s, t, cabs = self.pedir("/api/github/script?r=forxa-ken/yu-gi-wow", cab=cab)
        self.assertEqual(s, 200)
        self.assertIn('git clone "https://github.com/forxa-ken/yu-gi-wow.git"', t)
        self.assertIn("clonar-yu-gi-wow.bat", dict(cabs)["Content-Disposition"])
        self.assertEqual(self.pedir("/api/github/script?r=a/b%26calc", cab=cab)[0], 400)
        self.assertEqual(self.pedir("/api/github/script?r=forxa-ken/yu-gi-wow", cab={"Cookie": ck})[0], 403)
        ck2, k2 = self.entrar({"id": USER, "nombre": "ana"})
        self.assertEqual(self.pedir("/api/github/script?r=forxa-ken/yu-gi-wow", cab={"Cookie": ck2, "X-Clave": k2})[0], 404)

    def test_post_exige_origen_y_clave(self):
        ck, k = self.entrar()
        cuerpo = {"accion": "simular_actualizar", "ruta": "/no/existe", "token": "x"}
        self.assertEqual(self.pedir("/api/accion", "POST", {"Cookie": ck, "Origin": BASE}, cuerpo)[0], 403)                      # sin clave
        self.assertEqual(self.pedir("/api/accion", "POST", {"Cookie": ck, "X-Clave": k, "Origin": "https://malo.example"}, cuerpo)[0], 403)
        self.assertEqual(self.pedir("/api/accion", "POST", {"X-Clave": k, "Origin": BASE}, cuerpo)[0], 403)                      # sin cookie
        s, t, _ = self.pedir("/api/token?a=simular_actualizar", cab={"Cookie": ck, "X-Clave": k})
        self.assertEqual(s, 200)
        cuerpo["token"] = json.loads(t)["token"]
        s, res, _ = self.pedir("/api/accion", "POST", {"Cookie": ck, "X-Clave": k, "Origin": BASE}, cuerpo)
        self.assertEqual(s, 404, res)  # pasa las puertas de seguridad; luego no hay tal copia en SU carpeta

    def test_baja_corta_la_sesion_en_caliente(self):
        ck, k = self.entrar({"id": USER, "nombre": "ana"})
        self.assertEqual(self.pedir("/api/proyectos", cab={"Cookie": ck, "X-Clave": k})[0], 200)
        serv.baja(self.datos, USER)
        self.assertEqual(self.pedir("/api/proyectos", cab={"Cookie": ck, "X-Clave": k})[0], 401)

    def test_limite_de_intentos_responde_429(self):
        for _ in range(8):
            self.pedir("/callback?code=1&state=mal")
        self.assertEqual(self.pedir("/callback?code=1&state=mal")[0], 429)
        self.assertEqual(self.pedir("/login")[0], 429)

    def test_enlace_de_emergencia_entra_una_sola_vez(self):
        t = serv.enlace_emergencia(self.cfg, ADMIN).split("t=", 1)[1]
        s, _, cabs = self.pedir("/entrar?t=" + t)
        self.assertEqual(s, 302)
        self.assertTrue([v for k, v in cabs if k == "Set-Cookie" and "cerebro_sesion=" in v])
        self.assertEqual(self.pedir("/entrar?t=" + t)[0], 400)

    def test_salir_borra_la_cookie(self):
        s, _, cabs = self.pedir("/salir")
        self.assertEqual(s, 302)
        self.assertIn("Max-Age=0", [v for k, v in cabs if k == "Set-Cookie"][0])

    # ---- spec 100, fase 1: nombre del dispositivo
    def _poner_nombre(self, ck, k, nombre):
        s, t, _ = self.pedir("/api/token?a=poner_dispositivo", cab={"Cookie": ck, "X-Clave": k})
        if s != 200:
            return s, {}
        s, t, _ = self.pedir("/api/accion", "POST", {"Cookie": ck, "X-Clave": k, "Origin": BASE},
                             {"accion": "poner_dispositivo", "nombre": nombre, "token": json.loads(t)["token"]})
        return s, json.loads(t)

    def test_dispositivo_sin_sesion_no_se_ve(self):
        self.assertEqual(self.pedir("/api/dispositivo")[0], 401)

    def test_en_el_servidor_no_hay_nombre_de_dispositivo(self):
        """Spec 101, decisión 4: ni se pide ni se guarda; ni el administrador puede ponerlo."""
        for quien in (None, {"id": USER, "nombre": "ana"}):
            ck, k = self.entrar(quien) if quien else self.entrar()
            s, t, _ = self.pedir("/api/dispositivo", cab={"Cookie": ck, "X-Clave": k})
            self.assertEqual((s, json.loads(t)), (200, {"servidor": True}))
            self.assertIn(self._poner_nombre(ck, k, "Mio")[0], (403, 404))
        self.assertFalse(os.path.exists(os.path.join(self.datos, "dispositivo.json")))
        s, html, _ = self.pedir("/?k=" + k, cab={"Cookie": ck})
        self.assertNotIn("cv_dispositivo", html)  # el nombre por navegador (localStorage) ya no existe

    def test_la_pagina_trae_el_sitio_del_nombre_y_el_boton_salir(self):
        ck, k = self.entrar()
        s, html, _ = self.pedir("/?k=" + k, cab={"Cookie": ck})
        self.assertEqual(s, 200)
        self.assertIn('id="dev"', html)
        self.assertIn('href="/salir"', html)

    def test_cerebro_fijo_el_administrador_lee_la_copia_y_no_el_codigo_desplegado(self):
        """Spec 106: con `raiz_cerebro` el botón Cerebro enseña la copia fija de GitHub; sin ella, lo de siempre."""
        copia = web.carpeta_cerebro(self.cfg)
        os.makedirs(os.path.join(copia, ".brain"))
        with open(os.path.join(copia, ".brain", "pendientes.md"), "w", encoding="utf-8") as f:
            f.write("# Memoria fija de cerebro-vivo\n")
        self.srv.raiz_cerebro = copia
        ck, k = self.entrar()
        cab = {"Cookie": ck, "X-Clave": k}
        s, t, _ = self.pedir("/api/doc?r=.brain/pendientes.md", cab=cab)
        self.assertEqual(s, 200)
        self.assertIn("Memoria fija", t)
        self.assertNotIn("privados del dueño", t)
        del self.srv.raiz_cerebro
        self.assertIn("privados del dueño", self.pedir("/api/doc?r=.brain/pendientes.md", cab=cab)[1])

    def test_cerebro_fijo_sin_copia_todavia_no_rompe(self):
        self.srv.raiz_cerebro = web.carpeta_cerebro(self.cfg)  # aún no existe (primer arranque sin red)
        ck, k = self.entrar()
        s, _, _ = self.pedir("/api/estado", cab={"Cookie": ck, "X-Clave": k})
        self.assertIn(s, (200, 404))


class TestCerebroFijoGit(unittest.TestCase):
    """Spec 106: la copia fija se clona y se actualiza con git de verdad (contra un repositorio local) y aguanta los fallos."""
    def setUp(self):
        import subprocess
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self.git = lambda *a, cwd=None: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t"] + list(a), cwd=cwd,
                                                       check=True, capture_output=True)
        self.origen = os.path.join(self.d, "origen")
        os.makedirs(os.path.join(self.origen, ".brain"))
        self.git("init", "-b", web.RAMA_CEREBRO, cwd=self.origen)
        self._versionar("uno")
        self.destino = os.path.join(self.d, "datos", "cerebro-vivo")

    def _versionar(self, texto):
        with open(os.path.join(self.origen, ".brain", "pendientes.md"), "w", encoding="utf-8") as f:
            f.write(texto)
        self.git("add", "-A", cwd=self.origen)
        self.git("commit", "-m", texto, cwd=self.origen)

    def _texto(self):
        with open(os.path.join(self.destino, ".brain", "pendientes.md"), encoding="utf-8") as f:
            return f.read()

    def test_clona_la_primera_vez_y_despues_se_pone_al_dia(self):
        self.assertTrue(web.actualizar_cerebro(self.destino, self.origen))
        self.assertEqual(self._texto(), "uno")
        self._versionar("dos")
        self.assertTrue(web.actualizar_cerebro(self.destino, self.origen))
        self.assertEqual(self._texto(), "dos")

    def test_si_falla_se_queda_la_copia_anterior_y_no_lanza_error(self):
        self.assertTrue(web.actualizar_cerebro(self.destino, self.origen))
        shutil.rmtree(self.origen, onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))  # GitHub «caído»
        self.assertFalse(web.actualizar_cerebro(self.destino, self.origen))
        self.assertEqual(self._texto(), "uno")

    def test_sin_git_o_con_tiempo_agotado_devuelve_falso(self):
        import subprocess
        def sin_git(*a, **k):
            raise FileNotFoundError("git")
        def lento(*a, **k):
            raise subprocess.TimeoutExpired("git", 1)
        self.assertFalse(web.actualizar_cerebro(self.destino, self.origen, correr=sin_git))
        self.assertFalse(web.actualizar_cerebro(self.destino, self.origen, correr=lento))


class TestGitHubEnElServidor(TestHTTP):
    """Spec 099, fase 4: el administrador lista y clona SUS repositorios con el token de su entrada; nadie más, y solo en su carpeta."""

    def setUp(self):
        super().setUp()
        import base64
        import borrar_todo as bt
        import clonar_repos as cl
        import github_login as gh
        self.base64, self.gh, self.cl = base64, gh, cl
        self.llamadas, self.git = [], []
        viejo = (gh.HTTP, cl.GIT, cl.URL, bt.RUTA_REGISTRO)
        self.addCleanup(lambda: (setattr(gh, "HTTP", viejo[0]), setattr(cl, "GIT", viejo[1]), setattr(cl, "URL", viejo[2]),
                                 setattr(bt, "RUTA_REGISTRO", viejo[3])))
        bt.RUTA_REGISTRO = os.path.join(self.d, "sin-registro", "instalacion.json")

        def http(metodo, url, datos=None, token=None):
            self.llamadas.append((url, token))
            if url.endswith("/user"):
                return 200, {"login": "dueno-" + str(token)}
            if "/user/installations?" in url:
                return 200, {"installations": [{"id": 7, "account": {"login": "dueno", "type": "User"}, "repository_selection": "all"}]}
            if "/repositories" in url:
                return 200, {"repositories": [{"full_name": "dueno/peque", "private": True, "size": 10}]}
            return 404, {}

        def git(args, env, timeout, parar):
            destino = args[-1]
            self.git.append((args, env))
            os.makedirs(os.path.join(destino, ".git"))
            with open(os.path.join(destino, ".git", "config"), "w", encoding="utf-8") as f:
                f.write('[remote "origin"]\n\turl = https://github.com/dueno/peque.git\n')
            return 0, ""
        gh.HTTP, cl.GIT = http, git

    def entrar_con(self, ident, token):
        return self.entrar({"id": ident, "nombre": "x", "respuesta": {"access_token": token, "expires_in": 28800}})

    def get_json(self, ruta, ck, k):
        s, t, _ = self.pedir(ruta, cab={"Cookie": ck, "X-Clave": k})
        return s, (json.loads(t) if t.startswith("{") else t)

    def accion(self, ck, k, nombre, **datos):
        s, t, _ = self.pedir("/api/token?a=" + nombre, cab={"Cookie": ck, "X-Clave": k})
        if s != 200:
            return s, {}
        cuerpo = dict(datos, accion=nombre, token=json.loads(t)["token"])
        s, t, _ = self.pedir("/api/accion", "POST", {"Cookie": ck, "X-Clave": k, "Origin": BASE}, cuerpo)
        return s, json.loads(t)

    def test_el_administrador_ve_que_tiene_sesion_y_lista_con_su_token(self):
        ck, k = self.entrar_con(ADMIN, "tok-admin")
        s, e = self.get_json("/api/github/estado", ck, k)
        self.assertEqual((s, e["sesion"]), (200, True))
        s, r = self.get_json("/api/github/repos", ck, k)
        self.assertEqual(s, 200, r)
        self.assertEqual([x["nombre"] for x in r["repos"]], ["dueno/peque"])
        self.assertEqual(os.path.realpath(r["carpeta"]), os.path.realpath(serv.espacio_de(self.cfg, ADMIN)[1]))
        self.assertTrue(all(t == "tok-admin" for _, t in self.llamadas))

    def test_sin_haber_entrado_con_github_no_hay_sesion(self):
        ck, k = self.entrar()   # sin «respuesta» (por ejemplo, entrada por el enlace de emergencia)
        s, e = self.get_json("/api/github/estado", ck, k)
        self.assertEqual((s, e["sesion"]), (200, False))

    def test_el_token_de_un_usuario_no_lo_usa_otro(self):
        serv.alta(self.datos, EXTRA, "admin")
        ck1, k1 = self.entrar_con(ADMIN, "tok-uno")
        ck2, k2 = self.entrar_con(EXTRA, "tok-dos")
        self.get_json("/api/github/repos", ck2, k2)
        self.get_json("/api/github/repos", ck1, k1)
        self.assertEqual({t for _, t in self.llamadas}, {"tok-uno", "tok-dos"})
        self.assertEqual([t for u, t in self.llamadas if u.endswith("/user")], ["tok-dos", "tok-uno"])

    def test_el_usuario_normal_no_toca_github(self):
        ck, k = self.entrar_con(USER, "tok-ana")
        self.assertEqual(self.pedir("/api/github/repos", cab={"Cookie": ck, "X-Clave": k})[0], 404)
        for accion in ("github_clonar", "github_simular_clonado", "github_repos"):
            self.assertEqual(self.accion(ck, k, accion, repos=["dueno/peque"])[0], 404, accion)
        self.assertEqual(self.llamadas, [])   # su token ni se guardó

    def test_borrar_y_el_codigo_de_dispositivo_no_se_abren_en_el_servidor(self):
        ck, k = self.entrar_con(ADMIN, "tok-admin")
        for accion in ("github_borrar", "github_simular_borrado", "github_iniciar", "github_sondear", "github_contenido"):
            self.assertEqual(self.pedir("/api/token?a=" + accion, cab={"Cookie": ck, "X-Clave": k})[0], 404, accion)   # ni token se da
            s, _, _ = self.pedir("/api/accion", "POST", {"Cookie": ck, "X-Clave": k, "Origin": BASE}, {"accion": accion, "token": "x"})
            self.assertEqual(s, 403, accion)

    def test_clona_solo_en_su_carpeta_aunque_el_navegador_pida_otra_y_con_su_token(self):
        ck, k = self.entrar_con(ADMIN, "tok-admin")
        propia = os.path.realpath(serv.espacio_de(self.cfg, ADMIN)[1])
        ajena = os.path.join(self.d, "ajena")
        s, sim = self.accion(ck, k, "github_simular_clonado", repos=["dueno/peque"], carpeta=ajena)
        self.assertEqual(s, 200, sim)
        self.assertEqual(os.path.realpath(sim["carpeta"]), propia)   # lo que pidió el navegador se ignora
        s, j = self.accion(ck, k, "github_clonar", repos=["dueno/peque"], carpeta=ajena)
        self.assertEqual(s, 200, j)
        for _ in range(100):
            _, e = self.get_json("/api/github/clonado?id=" + j["id"], ck, k)
            if e["estado"] != "corriendo":
                break
            time.sleep(0.05)
        self.assertEqual((e["estado"], e["clonados"]), ("terminado", 1), e)
        self.assertTrue(os.path.isdir(os.path.join(propia, "peque", ".git")))
        self.assertFalse(os.path.exists(ajena))
        args, env = self.git[0]
        cab = env["GIT_CONFIG_VALUE_%d" % (int(env["GIT_CONFIG_COUNT"]) - 1)]   # el hilo del clonado usó el token de ESTE usuario
        self.assertEqual(self.base64.b64decode(cab.split("basic ")[1]).decode(), "x-access-token:tok-admin")
        self.assertNotIn("tok-admin", " ".join(args))

    def test_salir_olvida_el_token(self):
        ck, k = self.entrar_con(ADMIN, "tok-admin")
        self.assertTrue(self.get_json("/api/github/estado", ck, k)[1]["sesion"])
        self.pedir("/salir", cab={"Cookie": ck})
        ck2, k2 = self.entrar({"id": ADMIN, "nombre": "x"})   # vuelve a entrar, esta vez sin token de GitHub
        self.assertFalse(self.get_json("/api/github/estado", ck2, k2)[1]["sesion"])


for _n in [n for n in dir(TestHTTP) if n.startswith("test_")]:   # las pruebas heredadas ya corren en TestHTTP: aquí solo las nuevas
    setattr(TestGitHubEnElServidor, _n, None)


if __name__ == "__main__":
    unittest.main()
