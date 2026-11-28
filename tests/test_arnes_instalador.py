#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Spec 097 §17, fase 4b: el instalador `instalar_cerebro.ps1`. Se ejecuta de verdad con PowerShell, pero con winget y git
falsos (scripts de Python que apuntan sus llamadas), un PATH mínimo y %LOCALAPPDATA% en una carpeta temporal: no instala nada,
no usa la red y no toca el registro real. Comprueba además que el registro que escribe es el que entiende `borrar_todo.py`."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

RAIZ = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
PS1 = os.path.join(RAIZ, "instalar_cerebro.ps1")
BAT = os.path.join(RAIZ, "instalar_cerebro.bat")
sys.path.insert(0, os.path.join(RAIZ, ".brain", "guardianes"))
import borrar_todo as bt  # noqa: E402
import clonar_repos as cl  # noqa: E402
import github_login as gh  # noqa: E402

SYS32 = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32")
POWERSHELL = os.path.join(SYS32, "WindowsPowerShell", "v1.0", "powershell.exe")
URL_ARNES = "https://github.com/forxa-ken/cerebro-vivo.git"

FALSO_WINGET = r'''
import os, sys
a = sys.argv[1:]
with open(os.environ["FALSO_LOG"], "a", encoding="utf-8") as f:
    f.write("winget " + " ".join(a) + "\n")
ident = a[a.index("--id") + 1] if "--id" in a else ""
instalados = [x for x in os.environ.get("FALSO_INSTALADOS", "").split(",") if x]
if a[0] == "list":
    sys.exit(0 if ident in instalados else 1)
if a[0] == "install":
    sys.exit(1 if ident in os.environ.get("FALSO_FALLA", "").split(",") else 0)
sys.exit(2)
'''

FALSO_GIT = r'''
import os, sys
a = sys.argv[1:]
with open(os.environ["FALSO_LOG"], "a", encoding="utf-8") as f:
    f.write("git " + " ".join(a) + " | hooks=" + os.environ.get("GIT_CONFIG_VALUE_0", "") + "\n")
if a[0] == "clone":
    url, destino = a[-2], a[-1]
    os.makedirs(os.path.join(destino, ".git"))
    with open(os.path.join(destino, "a-medias.txt"), "w") as f:
        f.write("x")
    if os.environ.get("FALSO_GIT_FALLA"):
        sys.exit(128)
    with open(os.path.join(destino, ".git", "config"), "w") as f:
        f.write('[core]\n\tbare = false\n[remote "origin"]\n\turl = %s\n' % url)
    for n in ("manifiesto.json", "VERSION"):
        with open(os.path.join(destino, n), "w") as f:
            f.write("1")
    sys.exit(0)
sys.exit(2)
'''


def _envoltorio(carpeta, nombre, codigo):
    py = os.path.join(carpeta, nombre + ".py")
    with open(py, "w", encoding="utf-8") as f:
        f.write(codigo)
    cmd = os.path.join(carpeta, nombre + ".cmd")
    with open(cmd, "w", encoding="ascii", newline="\r\n") as f:
        f.write('@"%s" "%s" %%*\n@exit /b %%ERRORLEVEL%%\n' % (sys.executable, py))
    return cmd


class TestTexto(unittest.TestCase):
    """Sin ejecutar nada: el archivo en sí."""

    def setUp(self):
        with open(PS1, "rb") as f:
            self.bytes = f.read()
        self.texto = self.bytes.decode("utf-8-sig")

    def test_lleva_bom_para_que_powershell_5_lea_los_acentos(self):
        self.assertTrue(self.bytes.startswith(b"\xef\xbb\xbf"))

    def test_los_programas_son_los_que_borrar_todo_sabe_desinstalar(self):
        bloque = re.search(r"\$VERSIONES = \[ordered\]@\{(.*?)\n\}", self.texto, re.S).group(1)
        versiones = dict(re.findall(r"'([\w.]+)'\s*=\s*'([\d.]+)'", bloque))
        self.assertEqual(sorted(versiones), sorted(bt.PROGRAMAS))
        self.assertTrue(all(v for v in versiones.values()))      # todas con versión fijada

    def test_instala_con_id_exacto_version_y_origen_winget(self):
        linea = [l for l in self.texto.splitlines() if "@('install'" in l][0]
        for trozo in ("'--id'", "'-e'", "'--version'", "'--source', 'winget'", "'--accept-source-agreements'"):
            self.assertIn(trozo, linea)
        self.assertNotIn("accept-package-agreements", self.texto)   # las licencias las acepta la persona, no el script

    def test_textos_es_en_con_las_mismas_claves(self):
        def claves(nombre):
            bloque = re.search(r"\$%s = @\{(.*?)\n\}" % nombre, self.texto, re.S).group(1)
            return re.findall(r"^\s+(\w+)\s+=", bloque, re.M)
        es, en = claves("TEXTOS_ES"), claves("TEXTOS_EN")
        self.assertEqual(sorted(es), sorted(en))
        self.assertGreater(len(es), 30)
        usadas = set(re.findall(r"\(T '(\w+)'", self.texto)) | {"aviso_claude", "aviso_codex", "aviso_antigravity"}
        self.assertEqual(usadas - set(es), set())

    def test_no_descarga_otros_scripts_ni_guarda_secretos(self):
        bajo = self.texto.lower()
        for prohibido in ("invoke-webrequest", "invoke-restmethod", "downloadstring", "downloadfile", "iex ", "invoke-expression", "github_pat", "extraheader"):
            self.assertNotIn(prohibido, bajo)

    def test_el_bat_no_cambia_la_politica_del_equipo(self):
        with open(BAT, encoding="ascii") as f:
            bat = f.read()
        self.assertIn('-ExecutionPolicy Bypass -File "%~dp0instalar_cerebro.ps1" %*', bat)
        self.assertNotIn("Set-ExecutionPolicy", bat)


class TestPaquete(unittest.TestCase):
    """generar_instalador.py: el ZIP que se adjunta a la versión publicada (fase 4c)."""

    def test_zip_reproducible_con_bat_crlf_ps1_con_bom_y_huella(self):
        import hashlib, zipfile
        sys.path.insert(0, RAIZ)
        import generar_instalador as gi
        tmp = tempfile.mkdtemp(prefix="paquete-")
        self.addCleanup(shutil.rmtree, tmp, True)
        _, ruta, huella = gi.generar(os.path.join(tmp, "a"))
        _, ruta2, huella2 = gi.generar(os.path.join(tmp, "b"))
        self.assertEqual(huella, huella2)                                  # misma entrada, misma huella
        with open(ruta, "rb") as f:
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(), huella)
        with open(ruta + ".sha256", encoding="ascii") as f:
            self.assertEqual(f.read(), "%s  %s\n" % (huella, gi.NOMBRE))
        with zipfile.ZipFile(ruta) as z:
            self.assertEqual(sorted(z.namelist()), ["LEEME.txt", "instalar_cerebro.bat", "instalar_cerebro.ps1"])
            bat, ps1 = z.read("instalar_cerebro.bat"), z.read("instalar_cerebro.ps1")
        self.assertEqual(bat.count(b"\n"), bat.count(b"\r\n"))
        self.assertTrue(ps1.startswith(b"\xef\xbb\xbf"))
        with open(PS1, "rb") as f:
            self.assertEqual(ps1, f.read())


@unittest.skipUnless(sys.platform == "win32" and os.path.isfile(POWERSHELL), "solo Windows con PowerShell 5")
class TestEjecucion(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="instalador-")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.falsos = os.path.join(self.tmp, "falsos")
        os.makedirs(self.falsos)
        self.winget = _envoltorio(self.falsos, "winget", FALSO_WINGET)
        self.git = _envoltorio(self.falsos, "git", FALSO_GIT)
        self.lad = os.path.join(self.tmp, "LocalAppData")
        os.makedirs(self.lad)
        self.registro = os.path.join(self.lad, "CerebroVivo", "instalacion.json")
        self.log = os.path.join(self.tmp, "llamadas.log")
        self.trabajo = os.path.join(self.tmp, "Mis Proyectos")
        self.destino = os.path.join(self.trabajo, "cerebro-vivo")

    def lanzar(self, *extra, ia="", entorno=None, carpeta=None, idioma="es"):
        env = dict(os.environ)
        env.update({"PATH": SYS32 + ";" + os.path.dirname(POWERSHELL), "LOCALAPPDATA": self.lad, "FALSO_LOG": self.log})
        env.update(entorno or {})
        args = [POWERSHELL, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", PS1, "-SinPreguntas", "-NoAbrirWeb",
                "-Idioma", idioma, "-Winget", self.winget, "-Git", self.git, "-Carpeta", carpeta or self.trabajo, "-IA", ia or "ninguna"]
        p = subprocess.run(args + list(extra), env=env, capture_output=True, timeout=120)
        cod = "oem" if hasattr(__import__("codecs"), "oem_decode") else "utf-8"   # PowerShell 5 escribe con la página OEM al redirigir
        self.salida = p.stdout.decode(cod, "replace") + p.stderr.decode(cod, "replace")
        return p.returncode

    def llamadas(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log, encoding="utf-8") as f:
            return f.read().splitlines()

    def leer(self):
        with open(self.registro, "rb") as f:
            b = f.read()
        self.assertFalse(b.startswith(b"\xef\xbb\xbf"))   # sin BOM: Python lo lee con utf-8
        return json.loads(b.decode("utf-8"))

    def test_simular_no_instala_ni_escribe(self):
        self.assertEqual(self.lanzar("-Simular", ia="claude"), 0, self.salida)
        self.assertFalse(os.path.exists(self.registro))
        self.assertFalse(os.path.exists(self.trabajo))
        ll = self.llamadas()
        self.assertTrue(ll and all(l.startswith("winget list") for l in ll), ll)
        self.assertIn("Git: falta; se instala la versión 2.56.1", self.salida)
        self.assertIn("Claude Code: falta", self.salida)
        self.assertIn("administrador", self.salida)

    def test_instala_lo_que_falta_y_apunta_todo(self):
        self.assertEqual(self.lanzar(ia="claude"), 0, self.salida)
        inst = [l for l in self.llamadas() if l.startswith("winget install")]
        self.assertEqual([l.split()[3] for l in inst], ["Git.Git", "Python.Python.3.12", "Anthropic.ClaudeCode"])
        self.assertIn("--version 2.1.332", inst[2])
        clon = [l for l in self.llamadas() if l.startswith("git clone")][0]
        self.assertIn("--no-recurse-submodules", clon)
        self.assertIn("hooks=NUL", clon)                     # sin hooks del repositorio descargado
        r = self.leer()
        self.assertEqual(r["arnes"], self.destino)
        self.assertEqual(r["carpeta_trabajo"], {"ruta": self.trabajo, "creada": True})
        self.assertEqual(r["clones"], [])
        self.assertEqual(r["programas"], [{"id": "Git.Git", "antes": False}, {"id": "Python.Python.3.12", "antes": False},
                                          {"id": "Anthropic.ClaudeCode", "antes": False}])

    def test_lo_que_ya_estaba_no_se_reinstala_y_queda_como_ya_estaba(self):
        self.assertEqual(self.lanzar(entorno={"FALSO_INSTALADOS": "Git.Git"}), 0, self.salida)
        self.assertNotIn("Git.Git", " ".join(l for l in self.llamadas() if l.startswith("winget install")))
        self.assertIn({"id": "Git.Git", "antes": True}, self.leer()["programas"])

    def test_si_falla_un_programa_se_detiene_con_lo_hecho_apuntado(self):
        self.assertEqual(self.lanzar(entorno={"FALSO_FALLA": "Python.Python.3.12"}), 1, self.salida)
        r = self.leer()
        self.assertEqual(r["programas"], [{"id": "Git.Git", "antes": False}])
        self.assertNotIn("arnes", r)
        self.assertFalse(os.path.exists(self.trabajo))
        self.assertFalse(any(l.startswith("git ") for l in self.llamadas()))
        self.assertIn("No se pudo instalar Python 3.12", self.salida)

    def test_si_falla_la_descarga_no_deja_nada_a_medias(self):
        self.assertEqual(self.lanzar(entorno={"FALSO_INSTALADOS": "Git.Git,Python.Python.3.12", "FALSO_GIT_FALLA": "1"}), 1, self.salida)
        self.assertFalse(os.path.exists(self.destino))
        self.assertFalse(os.path.exists(self.trabajo))       # la carpeta la creó él y quedó vacía: fuera
        r = self.leer()
        self.assertNotIn("arnes", r)
        self.assertNotIn("carpeta_trabajo", r)

    def test_carpeta_ajena_no_se_toca(self):
        os.makedirs(self.destino)
        with open(os.path.join(self.destino, "mio.txt"), "w") as f:
            f.write("no tocar")
        self.assertEqual(self.lanzar(entorno={"FALSO_INSTALADOS": "Git.Git,Python.Python.3.12"}), 1, self.salida)
        self.assertTrue(os.path.exists(os.path.join(self.destino, "mio.txt")))
        self.assertFalse(os.path.exists(self.registro))
        self.assertIn("no es el arnés", self.salida)

    def test_registro_danado_no_se_pisa(self):
        os.makedirs(os.path.dirname(self.registro))
        with open(self.registro, "w") as f:
            f.write("{roto")
        self.assertEqual(self.lanzar(), 1, self.salida)
        with open(self.registro) as f:
            self.assertEqual(f.read(), "{roto")
        self.assertEqual(self.llamadas(), [])

    def test_segunda_vuelta_conserva_clones_y_programas_propios(self):
        self.assertEqual(self.lanzar(), 0, self.salida)
        r = self.leer()
        r["clones"] = [{"nombre": "yo/uno", "ruta": os.path.join(self.trabajo, "uno")}]
        with open(self.registro, "w", encoding="utf-8") as f:
            json.dump(r, f)
        # Ahora winget ya ve Git y Python (los puso la primera vuelta): siguen siendo del instalador, no «ya estaban».
        self.assertEqual(self.lanzar(entorno={"FALSO_INSTALADOS": "Git.Git,Python.Python.3.12"}), 0, self.salida)
        r2 = self.leer()
        self.assertEqual(r2["clones"], r["clones"])
        self.assertEqual(r2["programas"], r["programas"])
        self.assertEqual(r2["arnes"], self.destino)
        self.assertEqual(len([l for l in self.llamadas() if l.startswith("git clone")]), 1)   # no se descarga dos veces

    def test_rechaza_ia_desconocida_y_raiz_de_disco(self):
        self.assertEqual(self.lanzar(ia="gemini"), 1)
        self.assertIn("IA desconocida", self.salida)
        self.assertEqual(self.lanzar(carpeta="C:\\"), 1)
        self.assertIn("raíz de un disco", self.salida)
        self.assertFalse(os.path.exists(self.registro))

    def test_en_ingles(self):
        self.assertEqual(self.lanzar("-Simular", idioma="en"), 0, self.salida)
        self.assertIn("SIMULATION MODE", self.salida)

    def test_borrar_todo_entiende_el_registro(self):
        self.assertEqual(self.lanzar(ia="codex"), 0, self.salida)
        viejo = (bt.RUTA_REGISTRO, cl.URL, gh.ALMACEN)
        self.addCleanup(lambda: (setattr(bt, "RUTA_REGISTRO", viejo[0]), setattr(cl, "URL", viejo[1]), setattr(gh, "ALMACEN", viejo[2])))
        bt.RUTA_REGISTRO, gh.ALMACEN = self.registro, gh.AlmacenMemoria()
        cl.URL = lambda n: "https://github.com/%s.git" % n
        sim = bt.simular()
        self.assertTrue(sim["hay"])
        self.assertFalse(sim["danado"])
        arnes = [i for i in sim["items"] if i["tipo"] == "arnes"][0]
        self.assertEqual((arnes["ruta"], arnes["estado"]), (self.destino, "borrable"))
        self.assertEqual({p["id"]: p["estado"] for p in sim["programas"]},
                         {"Git.Git": "desinstalable", "Python.Python.3.12": "desinstalable", "OpenAI.Codex": "desinstalable"})


if __name__ == "__main__":
    unittest.main()
