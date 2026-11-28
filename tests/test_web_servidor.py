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

    def test_no_se_registra_ni_se_busca_fuera(self):
        with capa.espacio(self.datos, self.prop):
            self.assertEqual(capa.registrar(self.repo, self.fuera), (False, "web_err_ruta"))
            self.assertEqual(capa.cambiar_buscar_en(self.repo, self.fuera), (False, "web_err_ruta"))
            propio = os.path.join(self.prop, "mi")
            os.makedirs(propio)
            ok, _ = capa.registrar(self.repo, propio)
            self.assertTrue(ok)
            self.assertEqual([p["ruta"] for p in capa.cargar_proyectos(self.repo)], [propio])
        self.assertEqual(capa.cargar_proyectos(self.repo), [])  # fuera del espacio, la lista del repo sigue vacía
        self.assertTrue(os.path.isfile(os.path.join(self.datos, ".brain", "web_proyectos.json")))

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
        a = os.path.join(self.prop, "a")
        os.makedirs(a)
        with capa.espacio(self.datos, self.prop):
            self.assertTrue(capa.registrar(self.repo, a)[0])
        with capa.espacio(otro_d, otro_p):
            self.assertEqual(capa.cargar_proyectos(self.repo), [])
            self.assertEqual(capa.registrar(self.repo, a), (False, "web_err_ruta"))  # la carpeta del otro no se puede registrar

    def test_la_carpeta_contenedora_no_es_un_proyecto(self):
        """La carpeta «proyectos» del usuario guarda los clones: ni se registra ni se muestra si ya estaba apuntada."""
        with capa.espacio(self.datos, self.prop):
            self.assertEqual(capa.registrar(self.repo, self.prop), (False, "web_err_es_contenedor"))
            capa._guardar_proyectos(self.repo, [{"nombre": "proyectos", "ruta": self.prop}])  # apuntada por una versión anterior
            self.assertEqual(capa.cargar_proyectos(self.repo), [])
            dentro = os.path.join(self.prop, "uno")
            os.makedirs(dentro)
            self.assertTrue(capa.registrar(self.repo, dentro)[0])
            self.assertEqual([p["nombre"] for p in capa.cargar_proyectos(self.repo)], ["uno"])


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

    def test_post_exige_origen_y_clave(self):
        ck, k = self.entrar()
        cuerpo = {"accion": "listar_carpetas", "token": "x"}
        self.assertEqual(self.pedir("/api/accion", "POST", {"Cookie": ck, "Origin": BASE}, cuerpo)[0], 403)                      # sin clave
        self.assertEqual(self.pedir("/api/accion", "POST", {"Cookie": ck, "X-Clave": k, "Origin": "https://malo.example"}, cuerpo)[0], 403)
        self.assertEqual(self.pedir("/api/accion", "POST", {"X-Clave": k, "Origin": BASE}, cuerpo)[0], 403)                      # sin cookie
        s, t, _ = self.pedir("/api/token?a=listar_carpetas", cab={"Cookie": ck, "X-Clave": k})
        self.assertEqual(s, 200)
        token = json.loads(t)["token"]
        s, res, _ = self.pedir("/api/accion", "POST", {"Cookie": ck, "X-Clave": k, "Origin": BASE}, {"accion": "listar_carpetas", "token": token})
        self.assertEqual(s, 200, res)
        self.assertEqual(os.path.realpath(json.loads(res)["ruta"]), os.path.realpath(serv.espacio_de(self.cfg, ADMIN)[1]))  # empieza en SU carpeta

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

    def test_el_administrador_pone_nombre_y_queda_en_la_carpeta_de_datos(self):
        self.addCleanup(setattr, capa, "CARPETA_DISPOSITIVO", None)
        ck, k = self.entrar()
        cab = {"Cookie": ck, "X-Clave": k}
        s, t, _ = self.pedir("/api/dispositivo", cab=cab)
        self.assertEqual(s, 200)
        self.assertIsNone(json.loads(t)["nombre"])  # aún sin nombre: la web lo pedirá
        self.assertEqual(self._poner_nombre(ck, k, "  Servidor   Hetzner ")[1], {"nombre": "Servidor Hetzner"})
        self.assertEqual(json.loads(self.pedir("/api/dispositivo", cab=cab)[1])["nombre"], "Servidor Hetzner")
        self.assertTrue(os.path.isfile(os.path.join(self.datos, "dispositivo.json")))
        self.assertEqual(self._poner_nombre(ck, k, "x\ny")[0], 400)  # un salto de línea no vale
        self.assertEqual(json.loads(self.pedir("/api/dispositivo", cab=cab)[1])["nombre"], "Servidor Hetzner")

    def test_un_usuario_corriente_no_puede_cambiar_el_nombre(self):
        ck, k = self.entrar({"id": USER, "nombre": "ana"})
        self.assertEqual(self.pedir("/api/dispositivo", cab={"Cookie": ck, "X-Clave": k})[0], 200)  # verlo, sí
        self.assertIn(self._poner_nombre(ck, k, "Mio")[0], (403, 404))  # ni siquiera da el token de esa acción
        self.assertFalse(os.path.exists(os.path.join(self.datos, "dispositivo.json")))

    def test_la_pagina_trae_el_sitio_del_nombre_y_el_boton_salir(self):
        ck, k = self.entrar()
        s, html, _ = self.pedir("/?k=" + k, cab={"Cookie": ck})
        self.assertEqual(s, 200)
        self.assertIn('id="dev"', html)
        self.assertIn('href="/salir"', html)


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
