# -*- coding: utf-8 -*-
"""Spec 103, fase 1: descubrir procesos de negocio (núcleo, IA a elegir, BPMN, informe, enlace del cliente, PC de casa y web).
Con un ejemplo inventado; ninguna prueba llama a un servicio de IA de verdad."""
import http.client
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import xml.etree.ElementTree as ET

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
GUARD = os.path.join(RAIZ, ".brain", "guardianes")
sys.path.insert(0, GUARD)

import descubrir as D  # noqa: E402
import descubrir_ia as IA  # noqa: E402
import descubrir_casa as CASA  # noqa: E402
import web_descubrir as WD  # noqa: E402
from textos import TEXTOS  # noqa: E402

BPMN_NS = "{http://www.omg.org/spec/BPMN/20100524/MODEL}"


def hallazgo(**kw):
    h = {"tipo": "paso", "descripcion": "Recibir el pedido por correo", "responsable": "Ventas", "fuente": "n1",
         "cita": "nos llegan los pedidos por correo", "estado": "inferido", "fase": "hoy", "orden": 1}
    h.update(kw)
    return h


class Base(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.base, True)
        self.p = D.crear_proyecto(self.base, "Panadería Ejemplo", "Pedidos", "es")
        self.nota = D.nueva_fuente(self.base, self.p["id"], "nota", "Nos llegan los pedidos por correo y Ana los apunta en Excel.")

    def lista(self, *hs):
        return [dict(h, fuente=self.nota["id"]) for h in hs]


class TestNucleo(Base):
    def test_datos_fuera_de_brain(self):
        with self.assertRaises(ValueError):
            D.carpeta_base(env={"CEREBRO_DESCUBRIR": os.path.join(self.base, ".brain", "x")})
        self.assertTrue(os.path.isdir(D.carpeta_base(env={"CEREBRO_DESCUBRIR": os.path.join(self.base, "clientes")})))

    def test_id_de_proyecto_nunca_es_una_ruta(self):
        for malo in ("../x", "..", "abc", "", None, "0" * 13):
            with self.assertRaises(ValueError):
                D.leer(self.base, malo)

    def test_guia_base_y_respuestas(self):
        hechas, total = D.progreso_guia(self.p)
        self.assertEqual((hechas, total), (0, sum(len(b[2]) for b in D.GUIA["es"])))
        D.responder(self.base, self.p["id"], "pasos1", "Llega un correo")
        D.cambiar_guia(self.base, self.p["id"], "pasos", "¿Hay temporada alta?")
        p = D.leer(self.base, self.p["id"])
        self.assertEqual(D.progreso_guia(p), (1, total + 1))
        self.assertIn("Llega un correo", D.texto_para_analizar(p))
        self.assertEqual(len(D.GUIA["es"]), len(D.GUIA["en"]))
        for (a, _, qa), (b, _, qb) in zip(D.GUIA["es"], D.GUIA["en"]):
            self.assertEqual((a, len(qa)), (b, len(qb)))

    def test_grabar_exige_consentimiento(self):
        with self.assertRaises(PermissionError):
            D.guardar_audio(self.base, self.p["id"], b"abc", "audio/webm")
        D.registrar_consentimiento(self.base, self.p["id"], "Ana")
        with self.assertRaises(ValueError):
            D.guardar_audio(self.base, self.p["id"], b"abc", "text/html")
        f = D.guardar_audio(self.base, self.p["id"], b"abc", "audio/webm;codecs=opus")
        self.assertEqual(f["estado"], "por_transcribir")
        ruta, _ = D.ruta_audio(self.base, self.p["id"], f["id"])
        self.assertTrue(ruta.startswith(self.base))

    def test_esquema_rechaza_sin_cita_o_estado_raro(self):
        fuentes = {self.nota["id"]}
        self.assertEqual(D.validar_hallazgo(hallazgo(fuente=self.nota["id"]), fuentes), [])
        self.assertIn("cita", D.validar_hallazgo(hallazgo(fuente=self.nota["id"], cita=""), fuentes))
        self.assertIn("estado", D.validar_hallazgo(hallazgo(fuente=self.nota["id"], estado="seguro"), fuentes))
        self.assertIn("tipo", D.validar_hallazgo(hallazgo(fuente=self.nota["id"], tipo="otro"), fuentes))
        self.assertIn("fuente", D.validar_hallazgo(hallazgo(fuente="nadie"), fuentes))
        self.assertIn("orden", D.validar_hallazgo(hallazgo(fuente=self.nota["id"], orden="1"), fuentes))

    def test_uno_malo_y_no_se_guarda_ninguno(self):
        with self.assertRaises(ValueError):
            D.anadir_hallazgos(self.base, self.p["id"], self.lista(hallazgo(), hallazgo(cita="")), "prueba")
        self.assertEqual(D.leer(self.base, self.p["id"])["hallazgos"], [])

    def test_lo_de_la_ia_entra_como_inferido(self):
        D.anadir_hallazgos(self.base, self.p["id"], self.lista(hallazgo(estado="confirmado")), "IA")
        self.assertEqual(D.leer(self.base, self.p["id"])["hallazgos"][0]["estado"], "inferido")

    def test_editar_confirmar_borrar_y_versiones(self):
        h = D.anadir_hallazgos(self.base, self.p["id"], self.lista(hallazgo()), "IA")[0]
        D.editar_hallazgo(self.base, self.p["id"], h["id"], {"estado": "confirmado", "descripcion": "Recibir pedido"})
        p = D.leer(self.base, self.p["id"])
        self.assertEqual((p["hallazgos"][0]["estado"], p["hallazgos"][0]["descripcion"]), ("confirmado", "Recibir pedido"))
        with self.assertRaises(ValueError):
            D.editar_hallazgo(self.base, self.p["id"], h["id"], {"estado": "x"})
        D.editar_hallazgo(self.base, self.p["id"], h["id"], None)
        self.assertEqual(D.leer(self.base, self.p["id"])["hallazgos"], [])
        self.assertGreaterEqual(len(D.versiones(self.base, self.p["id"])), 3)

    def test_manual_con_su_estado(self):
        h = D.anadir_manual(self.base, self.p["id"], {"tipo": "regla", "descripcion": "Pedidos > 500 € los aprueba el jefe",
                                                       "estado": "confirmado"})
        self.assertEqual((h["estado"], h["fuente"]), ("confirmado", "manual"))


class TestBpmnEInforme(Base):
    def preparar(self):
        hs = D.anadir_hallazgos(self.base, self.p["id"], self.lista(
            hallazgo(), hallazgo(descripcion="Apuntar en Excel", responsable="Ana", orden=2),
            hallazgo(descripcion="Pedido entra solo en el sistema", responsable="Sistema", fase="propuesto", orden=1),
            hallazgo(tipo="duda", descripcion="¿Quién revisa los pedidos grandes?", fase="", orden=None),
            hallazgo(tipo="sistema", descripcion="Excel compartido", fase="", orden=None)), "IA")
        for h in hs[:3] + hs[4:]:
            D.editar_hallazgo(self.base, self.p["id"], h["id"], {"estado": "confirmado"})
        return D.leer(self.base, self.p["id"])

    def test_bpmn_es_xml_valido_con_carriles_y_pasos(self):
        p = self.preparar()
        raiz = ET.fromstring(D.bpmn(p, "hoy").encode("utf-8"))
        tareas = [t.get("name") for t in raiz.iter(BPMN_NS + "task")]
        self.assertEqual(tareas, ["Recibir el pedido por correo", "Apuntar en Excel"])
        self.assertEqual([c.get("name") for c in raiz.iter(BPMN_NS + "lane")], ["Ventas", "Ana"])
        self.assertEqual(len(list(raiz.iter(BPMN_NS + "sequenceFlow"))), 3)
        prop = ET.fromstring(D.bpmn(p, "propuesto").encode("utf-8"))
        self.assertEqual([t.get("name") for t in prop.iter(BPMN_NS + "task")], ["Pedido entra solo en el sistema"])
        vacio = ET.fromstring(D.bpmn(D.leer(self.base, self.p["id"]) if False else dict(p, hallazgos=[]), "hoy").encode("utf-8"))
        self.assertEqual(list(vacio.iter(BPMN_NS + "task")), [])

    def test_svg_sin_pasos_lo_dice(self):
        self.assertIn(TEXTOS["es"]["desc_sin_pasos"], D.svg(D.leer(self.base, self.p["id"]), "propuesto"))

    def test_bpmn_escapa_texto(self):
        D.anadir_manual(self.base, self.p["id"], {"tipo": "paso", "descripcion": 'A <b>&"x"', "estado": "confirmado", "fase": "hoy"})
        ET.fromstring(D.bpmn(D.leer(self.base, self.p["id"]), "hoy").encode("utf-8"))
        self.assertNotIn("<b>", D.svg(D.leer(self.base, self.p["id"]), "hoy"))

    def test_informe_inferidos_solo_en_dudas_y_dos_idiomas(self):
        p = self.preparar()
        D.anadir_hallazgos(self.base, self.p["id"], self.lista(hallazgo(tipo="regla", descripcion="REGLA_SIN_CONFIRMAR", fase="", orden=None)), "IA")
        p = D.leer(self.base, self.p["id"])
        es, en = D.informe(p, "es"), D.informe(p, "en")
        self.assertIn("Proceso de hoy", es)
        self.assertIn("Process today", en)
        dudas = es.split(TEXTOS["es"]["desc_inf_dudas"], 1)
        self.assertNotIn("REGLA_SIN_CONFIRMAR", dudas[0])
        self.assertIn("REGLA_SIN_CONFIRMAR", dudas[1])
        self.assertIn("Excel compartido", es)


class TestEnlaceYCasa(Base):
    def test_enlace_caduca_revoca_y_no_ve_otros(self):
        otro = D.crear_proyecto(self.base, "Otra", "Otra", "en")
        enlace = D.nuevo_enlace(self.base, self.p["id"])
        self.assertEqual(D.proyecto_de_enlace(self.base, enlace), self.p["id"])
        pid, token = enlace.split(".", 1)
        self.assertIsNone(D.proyecto_de_enlace(self.base, otro["id"] + "." + token))
        self.assertIsNone(D.proyecto_de_enlace(self.base, enlace + "x"))
        self.assertIsNone(D.proyecto_de_enlace(self.base, enlace, ahora=time.time() + 31 * 86400))
        D.revocar_enlaces(self.base, self.p["id"])
        self.assertIsNone(D.proyecto_de_enlace(self.base, enlace))
        for raro in (None, "", ".", "../x.y", "x" * 5):
            self.assertIsNone(D.proyecto_de_enlace(self.base, raro))

    def test_respuesta_del_cliente(self):
        h = D.anadir_hallazgos(self.base, self.p["id"], self.lista(hallazgo()), "IA")[0]
        D.respuesta_cliente(self.base, self.p["id"], h["id"], "confirmo")
        self.assertEqual(D.leer(self.base, self.p["id"])["hallazgos"][0]["estado"], "confirmado")
        D.respuesta_cliente(self.base, self.p["id"], h["id"], "corrijo", "Lo apunta Luis")
        h2 = D.leer(self.base, self.p["id"])["hallazgos"][0]
        self.assertEqual((h2["estado"], h2["cliente"]["comentario"]), ("pendiente", "Lo apunta Luis"))
        with self.assertRaises(ValueError):
            D.respuesta_cliente(self.base, self.p["id"], h["id"], "borrar")
        vista = D.vista_cliente(D.leer(self.base, self.p["id"]))
        self.assertNotIn("fuentes", vista)
        self.assertNotIn("enlaces", vista)

    def test_token_casa_unico_y_revocable(self):
        a = D.nuevo_token_casa(self.base)
        self.assertTrue(D.token_casa_valido(self.base, a))
        b = D.nuevo_token_casa(self.base)
        self.assertFalse(D.token_casa_valido(self.base, a))
        self.assertTrue(D.token_casa_valido(self.base, b))
        with open(os.path.join(self.base, "casa.json"), encoding="utf-8") as f:
            self.assertNotIn(b, f.read())  # solo la huella
        D.revocar_token_casa(self.base)
        self.assertFalse(D.token_casa_valido(self.base, b))

    def test_transcripcion_de_casa(self):
        D.registrar_consentimiento(self.base, self.p["id"], "Ana")
        a = D.guardar_audio(self.base, self.p["id"], b"abc", "audio/webm")
        self.assertEqual(len(D.pendientes_casa(self.base)["audios"]), 1)
        t = D.guardar_transcripcion(self.base, self.p["id"], a["id"], "[00:05] Nos llegan los pedidos")
        self.assertEqual(D.pendientes_casa(self.base)["audios"], [])
        self.assertIn(t["id"], D.fuentes_analizables(D.leer(self.base, self.p["id"])))


class RespuestaFalsa(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class TestIA(Base):
    ENV = {"DEEPSEEK_API_KEY": "k", "CEREBRO_IA_TOPE_MES": "1"}

    def abrir(self, contenido):
        self.peticiones = []

        def abrir(req, timeout):
            self.peticiones.append((req, timeout))
            return RespuestaFalsa(json.dumps({"choices": [{"message": {"content": contenido}}],
                                              "usage": {"prompt_tokens": 1000, "completion_tokens": 500}}).encode("utf-8"))
        return abrir

    def test_solo_servicios_con_clave_y_los_de_casa(self):
        ids = [s["id"] for s in IA.disponibles({})]
        self.assertEqual(ids, ["local", "claude_pc"])
        self.assertIn("deepseek", [s["id"] for s in IA.disponibles({"DEEPSEEK_API_KEY": "x"})])
        for s in IA.SERVICIOS.values():
            self.assertIn(s["pais"], TEXTOS["es"])

    def test_sin_aprobacion_no_sale_nada(self):
        abrir = self.abrir("{}")
        with self.assertRaises(PermissionError):
            IA.analizar(self.base, self.p["id"], "deepseek", "huella-falsa", env=self.ENV, abrir=abrir)
        self.assertEqual(self.peticiones, [])

    def test_texto_cambiado_tras_verlo_no_sale(self):
        prep = IA.preparar(D.leer(self.base, self.p["id"]))
        D.nueva_fuente(self.base, self.p["id"], "nota", "otra cosa")
        abrir = self.abrir("{}")
        with self.assertRaises(PermissionError):
            IA.analizar(self.base, self.p["id"], "deepseek", prep["huella"], env=self.ENV, abrir=abrir)
        self.assertEqual(self.peticiones, [])

    def test_analizar_con_servicio_elegido_tiempo_maximo_y_gasto(self):
        prep = IA.preparar(D.leer(self.base, self.p["id"]))
        contenido = "```json\n" + json.dumps({"hallazgos": self.lista(hallazgo())}) + "\n```"
        r = IA.analizar(self.base, self.p["id"], "deepseek", prep["huella"], env=self.ENV, abrir=self.abrir(contenido))
        self.assertEqual(r["hallazgos"], 1)
        req, timeout = self.peticiones[0]
        self.assertEqual(req.full_url, IA.SERVICIOS["deepseek"]["url"])
        self.assertEqual(timeout, IA.TIEMPO_MAX)
        self.assertEqual(json.loads(req.data.decode("utf-8"))["messages"][1]["content"], prep["texto"])  # lo aprobado, tal cual
        self.assertGreater(IA.gasto_mes(self.base), 0)

    def test_respuesta_mala_no_guarda(self):
        prep = IA.preparar(D.leer(self.base, self.p["id"]))
        with self.assertRaises(ValueError):
            IA.analizar(self.base, self.p["id"], "deepseek", prep["huella"], env=self.ENV, abrir=self.abrir("no es json"))
        p = D.leer(self.base, self.p["id"])
        self.assertEqual(p["hallazgos"], [])
        self.assertEqual(p["envios"][-1]["estado"], "error")

    def test_tope_de_gasto(self):
        prep = IA.preparar(D.leer(self.base, self.p["id"]))
        IA._anotar_gasto(self.base, 0.99999)
        abrir = self.abrir("{}")
        with self.assertRaises(PermissionError):
            IA.analizar(self.base, self.p["id"], "deepseek", prep["huella"], env=dict(self.ENV, CEREBRO_IA_TOPE_MES="1"), abrir=abrir)
        self.assertEqual(self.peticiones, [])

    def test_servicio_sin_clave_no_se_puede_elegir(self):
        prep = IA.preparar(D.leer(self.base, self.p["id"]))
        with self.assertRaises(ValueError):
            IA.analizar(self.base, self.p["id"], "mistral", prep["huella"], env={})

    def test_claude_en_tu_pc_queda_por_analizar_y_vuelve(self):
        prep = IA.preparar(D.leer(self.base, self.p["id"]))
        r = IA.analizar(self.base, self.p["id"], "claude_pc", prep["huella"], env={})
        self.assertEqual(r["estado"], "por_analizar")
        pend = D.pendientes_casa(self.base)["analisis"]
        self.assertEqual([e["servicio"] for e in pend], ["claude_pc"])
        d = IA.texto_de_envio(self.base, self.p["id"], r["envio"])
        self.assertEqual(d["texto"], prep["texto"])
        with self.assertRaises(ValueError):
            IA.resultado_de_casa(self.base, self.p["id"], r["envio"], self.lista(hallazgo(cita="")))
        self.assertEqual(IA.resultado_de_casa(self.base, self.p["id"], r["envio"], self.lista(hallazgo())), 1)
        self.assertEqual(D.pendientes_casa(self.base)["analisis"], [])


class TestTextos(unittest.TestCase):
    def test_claves_de_descubrir_existen_en_los_dos_idiomas(self):
        src = ""
        for n in ("descubrir.py", "descubrir_ia.py", "web_descubrir.py", "descubrir_casa.py"):
            with open(os.path.join(GUARD, n), encoding="utf-8") as f:
                src += f.read()
        fijas = {c for c in re.findall(r"\b(desc_[a-z0-9_]+)", src) if not c.endswith("_")}
        dinamicas = {"desc_w_a_" + x for x in ("por_transcribir", "transcrito")} | {"desc_w_e_" + x for x in ("por_analizar", "hecho", "error")} \
            | {"desc_w_f_" + x for x in D.FUENTES} | {"desc_w_s_" + x for x in D.ESTADOS} | {"desc_w_tipo_" + x for x in D.TIPOS} \
            | {"desc_w_v_" + x for x in ("confirmo", "corrijo", "no_es_asi")} | {"desc_fase_hoy", "desc_fase_propuesto", "desc_inf_hoy", "desc_inf_propuesto"}
        for lang in ("es", "en"):
            for c in fijas | dinamicas:
                self.assertIn(c, TEXTOS[lang], (lang, c))


@unittest.skipUnless(shutil.which("node"), "sin Node.js no se puede comprobar el JavaScript")
class TestJs(unittest.TestCase):
    def test_sintaxis_de_las_dos_paginas(self):
        for pagina in (WD.PAGINA, WD.PAGINA_CLIENTE):
            js = re.search(r"<script>(.*)</script>", pagina, re.S).group(1)
            with tempfile.TemporaryDirectory() as d:
                ruta = os.path.join(d, "p.js")
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write(js)
                r = subprocess.run(["node", "--check", ruta], capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr[:600])


class TestRefrescoDePestanas(unittest.TestCase):
    def test_cambiar_de_pestana_recarga_del_servidor(self):
        # 1.100.1: el cliente puede responder con la pestaña abierta; al cambiar de pestaña hay que traer lo último
        self.assertIn("VISTA=x[0];recargar()", WD.PAGINA)
        self.assertNotIn("VISTA=x[0];pintar()", WD.PAGINA)


class TestWebLocal(unittest.TestCase):
    """La web en modo local, de punta a punta, con la carpeta de datos en un temporal."""

    def setUp(self):
        import threading
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d, True)
        self._env = os.environ.get("CEREBRO_DESCUBRIR")
        os.environ["CEREBRO_DESCUBRIR"] = self.d
        import importlib.util
        espec = importlib.util.spec_from_file_location("web_desc_prueba", os.path.join(GUARD, "web.py"))
        self.web = importlib.util.module_from_spec(espec)
        espec.loader.exec_module(self.web)
        self.srv, self.clave = self.web.crear(RAIZ, 0)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self._parar)

    def _parar(self):
        self.srv.shutdown()
        self.srv.server_close()
        if self._env is None:
            os.environ.pop("CEREBRO_DESCUBRIR", None)
        else:
            os.environ["CEREBRO_DESCUBRIR"] = self._env

    def pedir(self, metodo, ruta, datos=None, cab=None, crudo=None, tipo=None):
        c = http.client.HTTPConnection("127.0.0.1", self.srv.server_address[1], timeout=10)
        h = {"Host": "127.0.0.1"}
        h.update(cab or {})
        cuerpo = None
        if datos is not None:
            cuerpo = json.dumps(datos).encode("utf-8")
            h["Content-Type"] = "application/json"
        if crudo is not None:
            cuerpo, h["Content-Type"] = crudo, tipo
        c.request(metodo, ruta, cuerpo, h)
        r = c.getresponse()
        return r.status, r.read(), dict(r.getheaders())

    def yo(self, metodo, ruta, datos=None, **kw):
        return self.pedir(metodo, ruta, datos, cab={"X-Clave": self.clave}, **kw)

    def test_sin_clave_no_hay_nada(self):
        self.assertEqual(self.pedir("GET", "/descubrir")[0], 403)
        self.assertEqual(self.pedir("GET", "/api/descubrir/proyectos")[0], 403)
        self.assertEqual(self.pedir("POST", "/api/descubrir/crear", {"cliente": "x", "proceso": "y"})[0], 403)
        self.assertEqual(self.pedir("GET", "/api/casa/pendientes")[0], 401)
        self.assertEqual(self.pedir("GET", "/api/descubrir/proyectos", cab={"X-Clave": self.clave, "Host": "otro.com"})[0], 403)

    def test_camino_completo(self):
        s, cuerpo, cab = self.yo("GET", "/descubrir?k=" + self.clave)
        self.assertEqual(s, 200)
        self.assertIn("media-src", cab["Content-Security-Policy"])
        s, cuerpo, _ = self.yo("POST", "/api/descubrir/crear", {"cliente": "Panadería", "proceso": "Pedidos", "idioma": "es"})
        pid = json.loads(cuerpo)["id"]
        self.yo("POST", "/api/descubrir/responder", {"id": pid, "pregunta": "pasos1", "texto": "Llega un correo"})
        s, _, _ = self.yo("POST", "/api/descubrir/audio?id=" + pid, crudo=b"abc", tipo="audio/webm")
        self.assertEqual(s, 403)  # sin consentimiento
        self.yo("POST", "/api/descubrir/consentimiento", {"id": pid, "quien": "Ana"})
        s, cuerpo, _ = self.yo("POST", "/api/descubrir/audio?id=" + pid, crudo=b"abc", tipo="audio/webm")
        self.assertEqual(s, 200)
        fid = json.loads(cuerpo)["id"]
        # PC de casa
        s, cuerpo, _ = self.yo("POST", "/api/descubrir/token_casa", {})
        token = json.loads(cuerpo)["token"]
        bearer = {"Authorization": "Bearer " + token}
        s, cuerpo, _ = self.pedir("GET", "/api/casa/pendientes", cab=bearer)
        self.assertEqual(json.loads(cuerpo)["audios"][0]["fuente"], fid)
        s, cuerpo, _ = self.pedir("GET", "/api/casa/audio?p=%s&f=%s" % (pid, fid), cab=bearer)
        self.assertEqual(cuerpo, b"abc")
        self.pedir("POST", "/api/casa/transcripcion", {"proyecto": pid, "fuente": fid, "texto": "[00:05] Ana apunta en Excel"}, cab=bearer)
        # analizar con Claude en tu PC
        s, cuerpo, _ = self.yo("POST", "/api/descubrir/preparar", {"id": pid})
        prep = json.loads(cuerpo)
        self.assertIn("Ana apunta en Excel", prep["texto"])
        s, cuerpo, _ = self.yo("POST", "/api/descubrir/analizar", {"id": pid, "servicio": "claude_pc", "huella": prep["huella"]})
        eid = json.loads(cuerpo)["envio"]
        s, cuerpo, _ = self.pedir("GET", "/api/casa/envio?p=%s&e=%s" % (pid, eid), cab=bearer)
        self.assertEqual(json.loads(cuerpo)["texto"], prep["texto"])
        h = hallazgo(fuente="guia", cita="Llega un correo")
        s, cuerpo, _ = self.pedir("POST", "/api/casa/hallazgos", {"proyecto": pid, "envio": eid, "hallazgos": [h]}, cab=bearer)
        self.assertEqual(json.loads(cuerpo)["hallazgos"], 1)
        # revisar, cliente, BPMN e informe
        p = json.loads(self.yo("GET", "/api/descubrir/proyecto?id=" + pid)[1])
        hid = p["hallazgos"][0]["id"]
        s, cuerpo, _ = self.yo("POST", "/api/descubrir/enlace", {"id": pid})
        enlace = json.loads(cuerpo)["enlace"]
        self.assertEqual(self.pedir("GET", "/c/" + enlace)[0], 200)
        s, cuerpo, _ = self.pedir("POST", "/api/c/%s/responder" % enlace, {"hallazgo": hid, "veredicto": "confirmo"})
        self.assertEqual(json.loads(cuerpo)["estado"], "confirmado")
        s, cuerpo, cab = self.yo("GET", "/api/descubrir/bpmn?id=%s&fase=hoy" % pid)
        self.assertIn("attachment", cab["Content-Disposition"])
        self.assertEqual([t.get("name") for t in ET.fromstring(cuerpo).iter(BPMN_NS + "task")], ["Recibir el pedido por correo"])
        self.assertIn(b"Recibir el pedido", self.yo("GET", "/api/descubrir/informe?id=%s&lang=en" % pid)[1])
        # revocar
        self.yo("POST", "/api/descubrir/enlace", {"id": pid, "revocar": True})
        self.assertEqual(self.pedir("GET", "/api/c/%s/datos" % enlace)[0], 404)
        self.yo("POST", "/api/descubrir/token_casa", {"revocar": True})
        self.assertEqual(self.pedir("GET", "/api/casa/pendientes", cab=bearer)[0], 401)

    def test_origen_ajeno_rechazado(self):
        s, _, _ = self.pedir("POST", "/api/descubrir/crear", {"cliente": "x", "proceso": "y"},
                             cab={"X-Clave": self.clave, "Origin": "https://malo.example"})
        self.assertEqual(s, 403)


class TestCasaPrograma(unittest.TestCase):
    def test_sin_config_avisa(self):
        with self.assertRaises(SystemExit):
            CASA._cfg({})

    def test_marcas_de_tiempo(self):
        self.assertEqual(CASA._mmss(65.4), "[01:05]")

    def test_pide_con_token_y_tiempo_maximo(self):
        vistos = []

        def abrir(req, timeout):
            vistos.append((req, timeout))
            return RespuestaFalsa(b'{"audios": [], "analisis": []}')
        r = CASA.pedir("/api/casa/pendientes", env={"CEREBRO_CASA_URL": "https://x.test/", "CEREBRO_CASA_TOKEN": "cvc_1"}, abrir=abrir)
        self.assertEqual(r["audios"], [])
        self.assertEqual(vistos[0][0].full_url, "https://x.test/api/casa/pendientes")
        self.assertEqual(vistos[0][0].get_header("Authorization"), "Bearer cvc_1")
        self.assertEqual(vistos[0][1], CASA.TIEMPO)


if __name__ == "__main__":
    unittest.main()
