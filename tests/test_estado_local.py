# -*- coding: utf-8 -*-
"""Spec 097 §16, fase A: la lista de repositorios dice cuáles están ya en este ordenador (solo mirar, sin git ni red)."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_clonar_repos import Base, capa, cl, repo  # noqa: E402


def clon_falso(dest, url):
    os.makedirs(os.path.join(dest, ".git"))
    with open(os.path.join(dest, ".git", "config"), "w") as f:
        f.write('[remote "origin"]\n\turl = %s\n' % url)


class TestEstadoLocal(Base):
    @staticmethod
    def hacer_repo_arnes(raiz):
        for n, t in (("manifiesto.json", "{}"), ("VERSION", "1.0.0")):
            with open(os.path.join(raiz, n), "w") as f:
                f.write(t)

    def test_clon_en_la_carpeta_con_el_mismo_origin(self):
        clon_falso(os.path.join(self.carpeta, "uno"), "https://github.com/yo/uno.git")
        loc = cl.estados_locales(self.listado["repos"], self.carpeta)
        self.assertEqual(loc, {"yo/uno": os.path.join(self.carpeta, "uno")})

    def test_origin_distinto_o_sin_git_no_cuenta(self):
        clon_falso(os.path.join(self.carpeta, "uno"), "https://github.com/otro/uno.git")  # es el clon de otro/uno, no de yo/uno
        os.makedirs(os.path.join(self.carpeta, "dos"))                                      # carpeta sin .git
        loc = cl.estados_locales(self.listado["repos"], self.carpeta)
        self.assertNotIn("yo/uno", loc)
        self.assertNotIn("yo/dos", loc)
        self.assertEqual(loc["otro/uno"], os.path.join(self.carpeta, "uno"))

    def test_nombre_con_prefijo_cuando_dos_repos_se_llaman_igual(self):
        clon_falso(os.path.join(self.carpeta, "otro-uno"), "https://github.com/otro/uno")
        self.assertEqual(cl.estados_locales(self.listado["repos"], self.carpeta)["otro/uno"], os.path.join(self.carpeta, "otro-uno"))

    def test_proyecto_registrado_fuera_de_la_carpeta(self):
        fuera = os.path.join(self.tmp, "en-otro-sitio", "mio")
        clon_falso(fuera, "https://github.com/yo/dos.git")
        loc = cl.estados_locales(self.listado["repos"], self.carpeta, [fuera, os.path.join(self.tmp, "no-existe")])
        self.assertEqual(loc, {"yo/dos": fuera})

    def test_clon_en_una_carpeta_vecina_con_otro_nombre_y_origin_ssh(self):
        vecina = os.path.join(self.tmp, "Proyectos Antigravity")
        clon_falso(os.path.join(vecina, "LoboHook-local"), "git@github.com:yo/uno.git")
        clon_falso(os.path.join(vecina, "otra"), "https://github.com/ajeno/uno.git")
        loc = cl.estados_locales(self.listado["repos"], self.carpeta, [], [vecina])
        self.assertEqual(loc, {"yo/uno": os.path.join(vecina, "LoboHook-local")})

    def test_hermanos_de_un_proyecto_registrado_tambien_se_miran(self):
        base = os.path.join(self.tmp, "otro-disco")
        registrado = os.path.join(base, "reg")
        clon_falso(registrado, "https://github.com/yo/dos.git")
        clon_falso(os.path.join(base, "hermano"), "https://github.com/yo/uno.git")
        loc = cl.estados_locales(self.listado["repos"], self.carpeta, [registrado])
        self.assertEqual(loc, {"yo/dos": registrado, "yo/uno": os.path.join(base, "hermano")})

    def test_carpeta_parecida_sin_git_es_pista_pero_no_cuenta(self):
        os.makedirs(os.path.join(self.carpeta, "Unidad"))                  # mismo nombre, sin .git
        repos = [repo("yo/unidad"), repo("yo/Guild-Control"), repo("yo/zzzz")]
        os.makedirs(os.path.join(self.carpeta, "Control Guild"))           # mismas palabras en otro orden
        loc = cl.estados_locales(repos, self.carpeta)
        self.assertEqual(loc, {})
        par = cl.carpetas_parecidas(repos, self.carpeta, loc)
        self.assertEqual(par["yo/Guild-Control"], os.path.join(self.carpeta, "Control Guild"))
        self.assertEqual(par["yo/unidad"], os.path.join(self.carpeta, "Unidad"))
        self.assertNotIn("yo/zzzz", par)

    def test_carpeta_ya_usada_por_otro_repo_no_es_pista(self):
        clon_falso(os.path.join(self.carpeta, "Modelo 2"), "https://github.com/yo/Modelo-2.git")
        repos = [repo("yo/Modelo-2"), repo("yo/Modelo")]
        loc = cl.estados_locales(repos, self.carpeta)
        self.assertEqual(list(loc), ["yo/Modelo-2"])
        self.assertEqual(cl.carpetas_parecidas(repos, self.carpeta, loc), {})

    def test_claves_de_nombre(self):
        self.assertEqual(cl._clave_nombre("Guild-Control"), cl._clave_nombre("Control Guild"))
        self.assertEqual(cl._clave_nombre("TraductorVoz"), cl._clave_nombre("Traductor de Voz"))
        self.assertNotEqual(cl._clave_nombre("GuildControlForever"), cl._clave_nombre("Control Guild"))

    def test_carpetas_de_busqueda_guardadas_se_usan_en_la_lista(self):
        raiz = os.path.join(self.tmp, "raiz")
        os.makedirs(os.path.join(raiz, ".brain"))
        self.hacer_repo_arnes(raiz)
        addons = os.path.join(self.tmp, "wow", "AddOns")
        clon_falso(os.path.join(addons, "Elfo"), "https://github.com/yo/uno.git")
        viejo = cl.carpeta_sugerida
        cl.carpeta_sugerida = lambda: self.carpeta
        self.addCleanup(setattr, cl, "carpeta_sugerida", viejo)
        self.listado["repos"] = [repo("yo/uno")]
        self.listado["instalaciones"], self.listado["instalar"] = [], ""
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "github_repos")
        self.assertIsNone(r["repos"][0]["local"])                                   # aún no se busca ahí
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "buscar_en_anadir", datos={"ruta": addons})
        self.assertEqual((c, r["buscar_en"]), (200, [os.path.abspath(addons)]))
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "github_repos")
        self.assertEqual(r["repos"][0]["local"], os.path.join(addons, "Elfo"))
        self.assertEqual(capa.ejecutar(raiz, capa.USUARIO_LOCAL, "ver_proyectos")[1]["buscar_en"], [os.path.abspath(addons)])
        self.assertEqual(capa.ejecutar(raiz, capa.USUARIO_LOCAL, "buscar_en_anadir", datos={"ruta": addons})[0], 400)          # repetida
        self.assertEqual(capa.ejecutar(raiz, capa.USUARIO_LOCAL, "buscar_en_anadir", datos={"ruta": "relativa"})[0], 400)       # no absoluta
        self.assertEqual(capa.ejecutar(raiz, capa.USUARIO_LOCAL, "buscar_en_anadir", datos={"ruta": os.path.join(self.tmp, "no")})[0], 400)  # no existe
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "buscar_en_quitar", datos={"ruta": addons})
        self.assertEqual((c, r["buscar_en"]), (200, []))

    def test_colaborador_no_puede_cambiar_las_carpetas_de_busqueda(self):
        raiz = os.path.join(self.tmp, "raiz")
        os.makedirs(os.path.join(raiz, ".brain"))
        self.hacer_repo_arnes(raiz)
        colab = {"nombre": "x", "rol": "colaborador"}
        self.assertEqual(capa.ejecutar(raiz, colab, "buscar_en_anadir", datos={"ruta": self.tmp})[0], 403)

    def test_selector_de_carpetas_de_la_web(self):
        """El selector va dentro de la página: el servidor solo lista nombres de carpetas (sin ocultas), sube de nivel y lista discos."""
        raiz = os.path.join(self.tmp, "raiz")
        os.makedirs(os.path.join(raiz, ".brain"))
        self.hacer_repo_arnes(raiz)
        base = os.path.join(self.tmp, "base")
        for n in ("Beta", "alfa", ".oculta"):
            os.makedirs(os.path.join(base, n))
        with open(os.path.join(base, "archivo.txt"), "w") as f:
            f.write("x")
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "listar_carpetas", datos={"ruta": base})
        self.assertEqual((c, r["ruta"], [x["nombre"] for x in r["carpetas"]]), (200, os.path.abspath(base), ["alfa", "Beta"]))  # sin ocultas ni archivos, sin distinguir mayúsculas
        self.assertEqual(r["padre"], os.path.dirname(os.path.abspath(base)))
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "listar_carpetas", datos={"ruta": "relativa"})   # ruta mala: empieza donde está el repo
        self.assertEqual((c, r["ruta"]), (200, os.path.dirname(os.path.abspath(raiz))))
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "listar_carpetas", datos={"unidades": True})
        self.assertEqual((c, r["ruta"], r["padre"]), (200, "", None))
        self.assertTrue(r["carpetas"])
        self.assertEqual(capa.ejecutar(raiz, {"nombre": "x", "rol": "colaborador"}, "listar_carpetas")[0], 403)
        self.assertEqual(sorted(os.listdir(base)), [".oculta", "Beta", "alfa", "archivo.txt"])             # no creó ni borró nada

    def test_no_crea_nada_y_ignora_nombres_raros(self):
        raros = [{"nombre": "../x/y"}, {"nombre": "a/con"}, {"nombre": 5}, "texto", {"nombre": "yo/uno"}]
        self.assertEqual(cl.estados_locales(raros, self.carpeta, [5, None]), {})
        self.assertFalse(os.path.exists(self.carpeta))

    def test_la_lista_de_la_web_trae_local(self):
        clon_falso(os.path.join(self.carpeta, "uno"), "https://github.com/yo/uno.git")
        os.makedirs(os.path.join(self.tmp, "raiz", ".brain"))
        raiz = os.path.join(self.tmp, "raiz")
        viejo = cl.carpeta_sugerida
        cl.carpeta_sugerida = lambda: self.carpeta
        self.addCleanup(setattr, cl, "carpeta_sugerida", viejo)
        self.listado["repos"] = [repo("yo/uno"), repo("yo/dos")]
        self.listado["instalaciones"] = []
        self.listado["instalar"] = ""
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "github_repos")
        self.assertEqual(c, 200, r)
        por = {x["nombre"]: x["local"] for x in r["repos"]}
        self.assertEqual(por["yo/uno"], os.path.join(self.carpeta, "uno"))
        self.assertIsNone(por["yo/dos"])
        self.assertTrue(next(x for x in r["repos"] if x["nombre"] == "yo/uno")["sin_arnes"])   # el clon no tiene .brain
        self.assertFalse(next(x for x in r["repos"] if x["nombre"] == "yo/dos")["sin_arnes"])  # no está: no aplica
        self.assertTrue(next(x for x in r["repos"] if x["nombre"] == "yo/uno")["anadible"])    # en disco y sin registrar: se puede añadir
        self.assertFalse(next(x for x in r["repos"] if x["nombre"] == "yo/dos")["anadible"])   # no está en disco
        capa.registrar(raiz, os.path.join(self.carpeta, "uno"))
        c, r = capa.ejecutar(raiz, capa.USUARIO_LOCAL, "github_repos")
        self.assertFalse(next(x for x in r["repos"] if x["nombre"] == "yo/uno")["anadible"])   # ya registrado: no se ofrece otra vez
        json.dumps(r)  # se puede mandar a la web


if __name__ == "__main__":
    unittest.main()
