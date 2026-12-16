#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Mapa interactivo de los módulos del proyecto (spec 110). Solo librería estándar.

  python .brain/guardianes/mapa.py [--abrir]

Lee la tabla de `.brain/architecture/modulos.md` (spec 109) y escribe `.brain/mapa/mapa.html`: un solo archivo, sin
dependencias y sin red (política de contenido `default-src 'none'`), con una tarjeta por módulo, líneas de «quién usa a
quién», buscador, zoom, arrastre y una ficha lateral. El texto del mapa entra en la página como texto, nunca como HTML.
Sin mapa o con la tabla vacía no genera nada. Es solo lectura: no cambia ningún módulo. El archivo se rehace cuando se
quiera y no se sube a Git (`.brain/mapa/` va en el `.gitignore`)."""
import argparse
import html
import json
import os
import sys
import webbrowser

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from textos import t, tp, idioma  # noqa: E402
import diagramas  # noqa: E402
import modulos  # noqa: E402

CARPETA = os.path.join(".brain", "mapa")
ARCHIVO = "mapa.html"
MAX_RECOMENDADO = 40
ANCHO, ALTO, HUECO_X, HUECO_Y = 230, 78, 120, 26

CSS = """
:root{--fondo:#f5f6f8;--panel:#fff;--tinta:#1c2330;--suave:#667085;--borde:#d5d9e0;--linea:#8a94a6;--resalte:#2f6fed;
--e-completo:#2e9d57;--e-sin_pruebas:#d9a21b;--e-sin_carpeta:#e07a2b;--e-por_crear:#3b82c4;--e-con_fallos:#d23c3c;--e-fuera:#8a94a6}
@media(prefers-color-scheme:dark){:root{--fondo:#12161d;--panel:#1b212b;--tinta:#e6e9ef;--suave:#98a2b3;--borde:#323a47;--linea:#6b7686;--resalte:#6b9bff}}
*{box-sizing:border-box}html,body{height:100%;margin:0}
body{font:14px/1.4 system-ui,Segoe UI,Roboto,sans-serif;background:var(--fondo);color:var(--tinta);display:flex;flex-direction:column}
header{display:flex;gap:10px;align-items:center;padding:8px 12px;background:var(--panel);border-bottom:1px solid var(--borde)}
header h1{font-size:15px;margin:0;flex:1}
input[type=search]{width:240px;padding:6px 9px;border:1px solid var(--borde);border-radius:6px;background:var(--fondo);color:var(--tinta)}
button{font:inherit;color:var(--tinta);background:var(--panel);border:1px solid var(--borde);border-radius:6px;padding:5px 10px;cursor:pointer}
button:hover{border-color:var(--resalte)}
main{flex:1;display:flex;min-height:0}
#vista{flex:1;position:relative;overflow:hidden;cursor:grab;touch-action:none}
#vista.arrastra{cursor:grabbing}
#lienzo{position:absolute;left:0;top:0;transform-origin:0 0}
#lineas{position:absolute;left:0;top:0;overflow:visible;pointer-events:none}
.ln{fill:none;stroke:var(--linea);stroke-width:1.6;marker-end:url(#fl);transition:opacity .15s}
.ln.ciclo{stroke-dasharray:7 5}.ln.on{stroke:var(--resalte);stroke-width:2.6;marker-end:url(#flh)}
#fl path{fill:var(--linea)}#flh path{fill:var(--resalte)}
.card{position:absolute;width:@ANCHOpx;height:@ALTOpx;padding:8px 10px 8px 14px;background:var(--panel);border:1px solid var(--borde);
border-radius:8px;overflow:hidden;cursor:pointer;transition:opacity .15s,box-shadow .15s;user-select:none}
.card::before{content:"";position:absolute;left:0;top:0;bottom:0;width:6px;background:var(--col)}
.card b{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.card span{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;color:var(--suave);font-size:12px}
.card.e-fuera{border-style:dashed;background:transparent}.card.e-por_crear{border-style:dashed}
.e-completo{--col:var(--e-completo)}.e-sin_pruebas{--col:var(--e-sin_pruebas)}.e-sin_carpeta{--col:var(--e-sin_carpeta)}
.e-por_crear{--col:var(--e-por_crear)}.e-con_fallos{--col:var(--e-con_fallos)}.e-fuera{--col:var(--e-fuera)}
.dim .card:not(.on),.dim .ln:not(.on){opacity:.15}
.card.sel{box-shadow:0 0 0 2px var(--resalte)}.card.nada{opacity:.15}.card.coincide{box-shadow:0 0 0 2px var(--e-sin_pruebas)}
#ctl{position:absolute;right:12px;bottom:12px;display:flex;gap:6px}
aside{width:340px;max-width:42%;overflow:auto;background:var(--panel);border-left:1px solid var(--borde);padding:14px}
aside h2{font-size:16px;margin:0 0 6px}aside h3{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--suave);margin:14px 0 4px}
aside p,aside ul{margin:0}aside ul{padding-left:18px}aside code{font-size:12px}
.chip{display:inline-block;padding:1px 9px;border-radius:99px;color:#fff;font-size:12px;background:var(--col)}
.enlace{display:inline;border:0;padding:0;background:none;color:var(--resalte);text-decoration:underline}
.ley{display:flex;align-items:center;gap:8px;margin:3px 0;font-size:12px}
.ley i{display:inline-block;width:14px;height:14px;border-radius:3px;background:var(--col)}
.ley svg{width:30px;height:10px}.ley path{stroke:var(--linea);stroke-width:2;fill:none}
details{margin-top:12px;font-size:12px}details li{margin:3px 0}
.vacio{color:var(--suave)}
""".replace("@ANCHO", str(ANCHO)).replace("@ALTO", str(ALTO))

JS = r"""
(function(){
var D=JSON.parse(document.getElementById('datos').textContent),T=D.t,N=D.nodos,E=D.lineas;
var vista=document.getElementById('vista'),lienzo=document.getElementById('lienzo'),ficha=document.getElementById('ficha');
var W=D.ancho_tarjeta,H=D.alto_tarjeta,tx=0,ty=0,k=1,elegido=null,tarjetas=[];
function el(tag,cls,txt){var e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e;}
function aplicar(){lienzo.style.transform='translate('+tx+'px,'+ty+'px) scale('+k+')';}
function trazo(l){var d=N[l.de],p=N[l.a],dy=d.y+H/2,py=p.y+H/2,s;
 if(p.x+W<=d.x){var m=(d.x-(p.x+W))/2;s='M'+d.x+' '+dy+'C'+(d.x-m)+' '+dy+' '+(p.x+W+m)+' '+py+' '+(p.x+W)+' '+py;}
 else if(p.x>d.x){s='M'+(d.x+W)+' '+dy+'C'+(d.x+W+60)+' '+dy+' '+(p.x-60)+' '+py+' '+p.x+' '+py;}
 else{s='M'+(d.x+W)+' '+dy+'C'+(d.x+W+90)+' '+dy+' '+(p.x+W+90)+' '+py+' '+(p.x+W)+' '+py;}
 return s;}
var svg='<svg id="lineas" width="'+D.ancho+'" height="'+D.alto+'"><defs>'+
 '<marker id="fl" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10z"/></marker>'+
 '<marker id="flh" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0L10 5L0 10z"/></marker></defs>';
E.forEach(function(l,i){svg+='<path class="ln'+(l.ciclo?' ciclo':'')+'" data-i="'+i+'" d="'+trazo(l)+'"/>';});
lienzo.innerHTML=svg+'</svg>';
var trazos=lienzo.querySelectorAll('.ln');
N.forEach(function(n,i){var c=el('div','card e-'+n.estado);c.style.left=n.x+'px';c.style.top=n.y+'px';
 c.appendChild(el('b','',n.nombre));c.appendChild(el('span','',n.hace||''));c.title=n.nombre;
 c.addEventListener('mouseenter',function(){resaltar(i);});c.addEventListener('mouseleave',function(){resaltar(null);});
 c.addEventListener('click',function(ev){ev.stopPropagation();elegir(i);});lienzo.appendChild(c);tarjetas.push(c);});
function resaltar(i){var vec={};
 if(i===null){lienzo.classList.remove('dim');tarjetas.forEach(function(c){c.classList.remove('on');});trazos.forEach(function(p){p.classList.remove('on');});return;}
 lienzo.classList.add('dim');vec[i]=1;
 E.forEach(function(l,j){var on=(l.de===i||l.a===i);trazos[j].classList.toggle('on',on);if(on){vec[l.de]=1;vec[l.a]=1;}});
 tarjetas.forEach(function(c,j){c.classList.toggle('on',!!vec[j]);});}
function lista(ids){var u=el('ul');if(!ids.length){return el('p','vacio',T.f_nada);}
 ids.forEach(function(j){var li=el('li'),b=el('button','enlace',N[j].nombre);b.addEventListener('click',function(){elegir(j);centrar(j);});li.appendChild(b);u.appendChild(li);});return u;}
function campo(tit,cont){ficha.appendChild(el('h3','',tit));ficha.appendChild(cont);}
function elegir(i){elegido=i;tarjetas.forEach(function(c,j){c.classList.toggle('sel',j===i);});ficha.textContent='';
 if(i===null){ficha.appendChild(el('p','vacio',T.ficha_vacia));return;}
 var n=N[i];ficha.appendChild(el('h2','',n.nombre));
 var chip=el('span','chip e-'+n.estado,T['e_'+n.estado]);ficha.appendChild(chip);
 if(n.fuera)ficha.appendChild(el('p','vacio',T.ficha_fuera));
 if(n.ciclo)ficha.appendChild(el('p','',T.ficha_ciclo));
 if(!n.fuera){campo(T.f_hace,el('p','',n.hace||'-'));
  var car=el('p');if(n.carpeta.length){n.carpeta.forEach(function(r,j){if(j)car.appendChild(document.createTextNode(', '));car.appendChild(el('code','',r));});}else{car.textContent='-';}
  campo(T.f_carpeta,car);campo(T.f_entrada,el('p','',n.entrada||'-'));}
 campo(T.f_usa,lista(n.usa));campo(T.f_usado_por,lista(n.usado));
 if(!n.fuera){var pr=el('p');if(n.pruebas.length){n.pruebas.forEach(function(r,j){if(j)pr.appendChild(document.createTextNode(', '));pr.appendChild(el('code','',r));});}else{pr.textContent='-';}
  campo(T.f_pruebas,pr);}}
function centrar(j){var r=vista.getBoundingClientRect();tx=r.width/2-(N[j].x+W/2)*k;ty=r.height/2-(N[j].y+H/2)*k;aplicar();}
function ajustar(){var r=vista.getBoundingClientRect();k=Math.min(r.width/(D.ancho+40),r.height/(D.alto+40),1.2);if(k<0.1)k=0.1;
 tx=(r.width-D.ancho*k)/2;ty=(r.height-D.alto*k)/2;aplicar();}
function zoom(f,mx,my){var nk=Math.min(2.5,Math.max(0.1,k*f));f=nk/k;tx=mx-(mx-tx)*f;ty=my-(my-ty)*f;k=nk;aplicar();}
function centroZoom(f){var r=vista.getBoundingClientRect();zoom(f,r.width/2,r.height/2);}
vista.addEventListener('wheel',function(e){e.preventDefault();var r=vista.getBoundingClientRect();zoom(e.deltaY<0?1.12:1/1.12,e.clientX-r.left,e.clientY-r.top);},{passive:false});
var arr=null,movido=false;
vista.addEventListener('pointerdown',function(e){if(e.target.closest('.card')||e.target.closest('#ctl'))return;
 movido=false;arr={x:e.clientX,y:e.clientY,tx:tx,ty:ty};vista.setPointerCapture(e.pointerId);vista.classList.add('arrastra');});
vista.addEventListener('pointermove',function(e){if(!arr)return;if(Math.abs(e.clientX-arr.x)+Math.abs(e.clientY-arr.y)>4)movido=true;tx=arr.tx+e.clientX-arr.x;ty=arr.ty+e.clientY-arr.y;aplicar();});
function suelta(){arr=null;vista.classList.remove('arrastra');}
vista.addEventListener('pointerup',suelta);vista.addEventListener('pointercancel',suelta);
document.getElementById('mas').addEventListener('click',function(){centroZoom(1.25);});
document.getElementById('menos').addEventListener('click',function(){centroZoom(1/1.25);});
document.getElementById('todo').addEventListener('click',ajustar);
document.getElementById('ctl').addEventListener('click',function(e){e.stopPropagation();});
var q=document.getElementById('buscar'),res=document.getElementById('resultado');
function norm(s){return (s||'').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g,'');}
q.addEventListener('input',function(){var v=norm(q.value.trim()),n=0,primero=null;
 N.forEach(function(m,i){var ok=!v||norm(m.nombre+' '+m.hace).indexOf(v)>=0;tarjetas[i].classList.toggle('nada',!ok);tarjetas[i].classList.toggle('coincide',!!v&&ok);if(v&&ok){n++;if(primero===null)primero=i;}});
 res.textContent=(v&&!n)?T.sin_resultados:'';});
q.addEventListener('keydown',function(e){if(e.key==='Enter'){var c=lienzo.querySelector('.card.coincide');if(c){var i=tarjetas.indexOf(c);elegir(i);centrar(i);}}});
document.addEventListener('keydown',function(e){if(e.key==='Escape'){elegir(null);q.value='';q.dispatchEvent(new Event('input'));}});
vista.addEventListener('click',function(){if(movido){movido=false;return;}elegir(null);});
var av=document.getElementById('avisos');
if(D.avisos.length){var u=el('ul');D.avisos.forEach(function(a){u.appendChild(el('li','',a));});av.appendChild(el('summary','',T.avisos_titulo+' ('+D.avisos.length+')'));av.appendChild(u);}else{av.remove();}
lienzo.style.width=D.ancho+'px';lienzo.style.height=D.alto+'px';
elegir(null);ajustar();window.addEventListener('resize',function(){if(elegido===null)ajustar();});
})();
"""


def _json_seguro(datos):
    """JSON que se puede meter en una etiqueta script: ningún `<`, `>` ni `&` se escribe tal cual."""
    return (json.dumps(datos, ensure_ascii=True, separators=(",", ":"))
            .replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))


def _estado(m, fallos, avisos):
    nombre = m["nombre"]
    if m["por_crear"]:
        return "por_crear"
    citados = [tp("modulos_carpeta_falta") % (nombre, p) for p in m["rutas"]]
    citados += [tp("modulos_prueba_falta") % (nombre, p) for p in m["pruebas"]]
    if any(c in fallos for c in citados):
        return "con_fallos"
    if tp("modulos_sin_carpeta") % nombre in avisos:
        return "sin_carpeta"
    if tp("modulos_sin_pruebas") % nombre in avisos:
        return "sin_pruebas"
    return "completo"


def _ordenar(n, aristas, capa):
    """Orden de las tarjetas dentro de cada columna para que se crucen pocas líneas (media de los vecinos)."""
    capas = {}
    for i in range(n):
        capas.setdefault(capa[i], []).append(i)
    pos = {i: k for col in capas.values() for k, i in enumerate(col)}
    vecinos = {i: [] for i in range(n)}
    for e in aristas:
        vecinos[e["a"]].append(e["b"])
        vecinos[e["b"]].append(e["a"])
    claves = sorted(capas)
    for vuelta in range(4):
        for c in (claves if vuelta % 2 == 0 else reversed(claves)):
            capas[c].sort(key=lambda i: (sum(pos[v] for v in vecinos[i]) / len(vecinos[i]) if vecinos[i] else pos[i], pos[i]))
            for k, i in enumerate(capas[c]):
                pos[i] = k
    return capas


def construir(raiz, cfg=None):
    """(datos de la página, mensajes del comando) o (None, mensajes) si no hay mapa de módulos."""
    cfg = cfg or {}
    lang = idioma(cfg)
    lista = modulos.leer_mapa(raiz)
    if not lista:
        return None, [t(lang, "mapa_sin_mapa")]
    fallos, avisos = modulos.revisar(raiz, cfg)
    mensajes = []
    nodos = [{"nombre": m["nombre"], "hace": m["que_hace"], "carpeta": m["rutas"], "entrada": m["entrada"],
              "pruebas": m["pruebas"], "estado": _estado(m, fallos, avisos), "fuera": False} for m in lista]
    por_nombre = {}
    for i, n in enumerate(nodos):
        por_nombre.setdefault(n["nombre"].lower(), i)
    aristas, vistas = [], set()
    for i, m in enumerate(lista):
        for nombre in m["usa"]:
            j = por_nombre.get(nombre.lower())
            if j is None:  # nombre que no es un módulo del mapa: tarjeta punteada «fuera del mapa»
                j = len(nodos)
                nodos.append({"nombre": nombre, "hace": "", "carpeta": [], "entrada": "", "pruebas": [], "estado": "fuera", "fuera": True})
                por_nombre[nombre.lower()] = j
            if j == i or (i, j) in vistas:
                continue
            vistas.add((i, j))
            aristas.append({"a": j, "b": i})  # a = lo usado (a la izquierda), b = quien lo usa
            if nodos[j]["fuera"]:
                mensajes.append(t(lang, "mapa_aviso_fuera", m["nombre"], nombre))
    n = len(nodos)
    capa, atras = diagramas._capas(list(range(n)), aristas)
    enciclo = set()
    for k in atras:
        e = aristas[k]
        enciclo.update((e["a"], e["b"]))
        mensajes.append(t(lang, "mapa_aviso_ciclo", "%s ↔ %s" % (nodos[e["b"]]["nombre"], nodos[e["a"]]["nombre"])))
    capas = _ordenar(n, aristas, capa)
    alto_max = max(len(col) for col in capas.values()) * (ALTO + HUECO_Y) - HUECO_Y
    for c, col in capas.items():
        y0 = (alto_max - (len(col) * (ALTO + HUECO_Y) - HUECO_Y)) / 2
        for k, i in enumerate(col):
            nodos[i]["x"], nodos[i]["y"] = c * (ANCHO + HUECO_X), round(y0 + k * (ALTO + HUECO_Y))
    for i, nd in enumerate(nodos):
        nd["usa"] = [e["a"] for e in aristas if e["b"] == i]
        nd["usado"] = [e["b"] for e in aristas if e["a"] == i]
        nd["ciclo"] = i in enciclo
    lineas = [{"de": e["b"], "a": e["a"], "ciclo": k in atras} for k, e in enumerate(aristas)]
    if len(lista) > MAX_RECOMENDADO:
        mensajes.append(t(lang, "mapa_mas_de_40", len(lista)))
    textos = {"f_hace": t(lang, "mapa_f_hace"), "f_carpeta": t(lang, "mapa_f_carpeta"), "f_entrada": t(lang, "mapa_f_entrada"),
              "f_usa": t(lang, "mapa_f_usa"), "f_usado_por": t(lang, "mapa_f_usado_por"), "f_pruebas": t(lang, "mapa_f_pruebas"),
              "f_nada": t(lang, "mapa_f_nada"), "ficha_vacia": t(lang, "mapa_ficha_vacia"), "ficha_ciclo": t(lang, "mapa_ficha_ciclo"),
              "ficha_fuera": t(lang, "mapa_ficha_fuera"), "sin_resultados": t(lang, "mapa_sin_resultados"),
              "avisos_titulo": t(lang, "mapa_avisos_titulo"), "e_completo": t(lang, "mapa_e_completo"),
              "e_sin_pruebas": t(lang, "mapa_e_sin_pruebas"), "e_sin_carpeta": t(lang, "mapa_e_sin_carpeta"),
              "e_por_crear": t(lang, "mapa_e_por_crear"), "e_con_fallos": t(lang, "mapa_e_con_fallos"), "e_fuera": t(lang, "mapa_e_fuera")}
    datos = {"nodos": nodos, "lineas": lineas, "t": textos, "avisos": mensajes + avisos + fallos,
             "ancho": (max(capa.values()) + 1) * (ANCHO + HUECO_X) - HUECO_X, "alto": alto_max,
             "ancho_tarjeta": ANCHO, "alto_tarjeta": ALTO}
    return datos, mensajes


def pagina(datos, nombre_proyecto, lang):
    """El HTML completo, ya con los datos escapados."""
    titulo = "%s · %s" % (t(lang, "mapa_titulo"), nombre_proyecto)
    leyenda = "".join('<div class="ley e-%s"><i></i>%s</div>' % (e, html.escape(datos["t"]["e_" + e]))
                      for e in ("completo", "sin_pruebas", "sin_carpeta", "por_crear", "con_fallos", "fuera"))
    leyenda += ('<div class="ley"><svg viewBox="0 0 30 10"><path d="M0 5H30"/></svg>%s</div>'
                '<div class="ley"><svg viewBox="0 0 30 10"><path stroke-dasharray="6 4" d="M0 5H30"/></svg>%s</div>'
                % (html.escape(t(lang, "mapa_l_usa")), html.escape(t(lang, "mapa_l_ciclo"))))
    return (
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; img-src data:">\n'
        "<title>%s</title>\n<style>%s</style></head>\n<body>\n"
        '<header><h1>%s</h1><input id="buscar" type="search" placeholder="%s" autocomplete="off"><span id="resultado" class="vacio"></span></header>\n'
        '<main><div id="vista"><div id="lienzo"></div>'
        '<div id="ctl"><button id="menos" type="button">&minus;</button><button id="mas" type="button">+</button>'
        '<button id="todo" type="button">%s</button></div></div>\n'
        '<aside><div id="ficha"></div><h3>%s</h3>%s<details id="avisos"></details><p class="vacio">%s</p></aside></main>\n'
        '<script id="datos" type="application/json">%s</script>\n<script>%s</script>\n</body></html>\n'
    ) % (lang, html.escape(titulo), CSS, html.escape(titulo), html.escape(t(lang, "mapa_buscar")),
         html.escape(t(lang, "mapa_ver_todo")), html.escape(t(lang, "mapa_l_titulo")), leyenda,
         html.escape(t(lang, "mapa_pie")), _json_seguro(datos), JS)


def generar(raiz, cfg=None):
    """(ruta del archivo o None, mensajes). No escribe nada si el proyecto no tiene mapa de módulos."""
    cfg = cfg or {}
    lang = idioma(cfg)
    datos, mensajes = construir(raiz, cfg)
    if datos is None:
        return None, mensajes
    carpeta = os.path.join(raiz, CARPETA)
    os.makedirs(carpeta, exist_ok=True)
    ruta = os.path.join(carpeta, ARCHIVO)
    nombre = os.path.basename(os.path.abspath(raiz))
    with open(ruta, "w", encoding="utf-8", newline="\n") as f:
        f.write(pagina(datos, nombre, lang))
    with open(os.path.join(carpeta, ".gitignore"), "w", encoding="utf-8", newline="\n") as f:
        f.write("*\n")  # red de seguridad: el mapa se rehace y no se sube a Git
    return ruta, [t(lang, "mapa_escrito", os.path.join(CARPETA, ARCHIVO).replace("\\", "/"), len(datos["nodos"]) - sum(1 for n in datos["nodos"] if n["fuera"]))] + mensajes


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    cfg = modulos.cargar_config()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--abrir", action="store_true", help=t(cfg, "mapa_ayuda_abrir"))
    args = ap.parse_args(argv)
    ruta, mensajes = generar(RAIZ, cfg)
    for m in mensajes:
        print(m)
    if ruta and args.abrir:
        try:
            webbrowser.open("file:///" + ruta.replace("\\", "/").lstrip("/"))
        except Exception:
            print(t(cfg, "mapa_no_abre"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
