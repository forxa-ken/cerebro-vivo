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
import base64
import re
import sys
import time
import webbrowser

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.abspath(os.path.join(AQUI, "..", ".."))
sys.path.insert(0, AQUI)
from textos import t, tp, idioma  # noqa: E402
import diagramas  # noqa: E402
import modulos  # noqa: E402
import secretos  # noqa: E402

CARPETA = os.path.join(".brain", "mapa")
ARCHIVO = "mapa.html"
MAX_RECOMENDADO = 40
ANCHO, ALTO, HUECO_X, HUECO_Y = 230, 108, 120, 26
# spec 111: interior de cada módulo, specs, pendientes y fotos
MAX_POR_MODULO, MAX_TOTAL = 200, 5000
MAX_FOTO, MAX_FOTOS = 300 * 1024, 3 * 1024 * 1024
IMAGENES = ".brain/architecture/mapa-imagenes"
SPECS = ".brain/specs"
PENDIENTES = ".brain/pendientes.md"
IGNORAR_CARPETAS = {"__pycache__", ".git", "node_modules", ".venv", "venv", "env", ".tox", ".mypy_cache", ".pytest_cache"}
EXT_CODIGO = {".py", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".lua", ".go", ".rs", ".java", ".kt", ".c", ".h", ".cpp", ".hpp",
              ".cs", ".rb", ".php", ".sh", ".ps1", ".bat", ".sql", ".swift", ".gd", ".html", ".css"}
SECCION_TOCA = re.compile(r"^##\s+(?:\d+\.\s*)?(?:Módulos que toca|Modules touched|Modules it touches)\b", re.I)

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
[hidden]{display:none!important}
.card{padding-bottom:6px}
.card .pie{position:absolute;left:14px;right:8px;bottom:6px;display:flex;gap:6px;align-items:center;white-space:nowrap;overflow:hidden;font-size:11px;color:var(--suave)}
.card .res{display:none;overflow:hidden;text-overflow:ellipsis}.cerca .card .res{display:inline;flex-basis:100%;order:2}.cerca .card .pie{flex-wrap:wrap}
.ins{display:inline-block;flex:none;padding:0 8px;border-radius:99px;color:#fff;font-size:11px;font-style:normal;background:var(--av)}
.av-falta{--av:#c98a0a}.av-espera{--av:#3b82c4}.av-al_dia{--av:#2e9d57}
.zona{position:absolute;border:1.5px dashed var(--borde);border-radius:12px;background:rgba(127,140,160,.07);pointer-events:none}
.zona b{position:absolute;left:12px;top:5px;font-size:12px;letter-spacing:.04em;text-transform:uppercase;color:var(--suave)}
#interior{flex:1;overflow:auto;padding:12px 18px}
#barra{display:flex;gap:10px;align-items:center;margin-bottom:10px}#migas{color:var(--suave)}#migas b{color:var(--tinta)}
#interior h3{font-size:12px;text-transform:uppercase;letter-spacing:.04em;color:var(--suave);margin:16px 0 4px}
#interior table{width:100%;border-collapse:collapse;font-size:13px}
#interior td{padding:3px 8px;border-bottom:1px solid var(--borde)}#interior td.n{text-align:right;white-space:nowrap;color:var(--suave)}
#interior tr.sel td{background:rgba(47,111,237,.12)}
aside figure{margin:10px 0 0}aside figure img{max-width:100%;border-radius:6px;border:1px solid var(--borde)}aside figcaption{font-size:11px;color:var(--suave)}
.bt{margin:8px 0 0}.ley i.ins{width:auto;height:auto;border-radius:99px;background:var(--av);margin:0}
""".replace("@ANCHO", str(ANCHO)).replace("@ALTO", str(ALTO))

JS = r"""
(function(){
var D=JSON.parse(document.getElementById('datos').textContent),T=D.t,N=D.nodos,E=D.lineas;
var vista=document.getElementById('vista'),lienzo=document.getElementById('lienzo'),ficha=document.getElementById('ficha');
var W=D.ancho_tarjeta,H=D.alto_tarjeta,tx=0,ty=0,k=1,elegido=null,dentro=null,tarjetas=[];
var inter=document.getElementById('interior');
function el(tag,cls,txt){var e=document.createElement(tag);if(cls)e.className=cls;if(txt!==undefined)e.textContent=txt;return e;}
function aplicar(){lienzo.style.transform='translate('+tx+'px,'+ty+'px) scale('+k+')';lienzo.classList.toggle('cerca',k>=1);}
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
D.zonas.forEach(function(z){var d=el('div','zona');d.style.cssText='left:'+z.x+'px;top:'+z.y+'px;width:'+z.w+'px;height:'+z.h+'px';d.appendChild(el('b','',z.nombre));lienzo.insertBefore(d,lienzo.firstChild);});
var trazos=lienzo.querySelectorAll('.ln');
N.forEach(function(n,i){var c=el('div','card e-'+n.estado);c.style.left=n.x+'px';c.style.top=n.y+'px';
 c.appendChild(el('b','',n.nombre));c.appendChild(el('span','hace',n.hace||''));c.title=n.nombre;
 var pie=el('div','pie');if(n.avance)pie.appendChild(el('i','ins av-'+n.avance,T['a_'+n.avance]));
 if(n.archivos){var res=el('span','res',T.resumen.replace('{c}',n.archivos.n[0]).replace('{p}',n.archivos.n[1]).replace('{f}',n.archivos.ultimo||'-'));pie.appendChild(res);}
 c.appendChild(pie);
 c.addEventListener('dblclick',function(ev){ev.stopPropagation();entrar(i);});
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
 if(n.avance){ficha.appendChild(document.createTextNode(' '));ficha.appendChild(el('i','ins av-'+n.avance,T['a_'+n.avance]));}
 if(n.zona)campo(T.f_zona,el('p','',n.zona));
 if(n.archivos){var be=el('button','bt',T.entrar);be.type='button';be.addEventListener('click',function(){entrar(i);});ficha.appendChild(be);}
 if(n.foto){var fg=el('figure'),im=document.createElement('img');im.src=n.foto.src;im.alt=n.nombre;fg.appendChild(im);fg.appendChild(el('figcaption','',n.foto.pie));ficha.appendChild(fg);}
 if(n.fuera)ficha.appendChild(el('p','vacio',T.ficha_fuera));
 if(n.ciclo)ficha.appendChild(el('p','',T.ficha_ciclo));
 if(!n.fuera){campo(T.f_hace,el('p','',n.hace||'-'));
  var car=el('p');if(n.carpeta.length){n.carpeta.forEach(function(r,j){if(j)car.appendChild(document.createTextNode(', '));car.appendChild(el('code','',r));});}else{car.textContent='-';}
  campo(T.f_carpeta,car);campo(T.f_entrada,el('p','',n.entrada||'-'));}
 campo(T.f_usa,lista(n.usa));campo(T.f_usado_por,lista(n.usado));
 if(!n.fuera){var pr=el('p');if(n.pruebas.length){n.pruebas.forEach(function(r,j){if(j)pr.appendChild(document.createTextNode(', '));pr.appendChild(el('code','',r));});}else{pr.textContent='-';}
  campo(T.f_pruebas,pr);
  if(n.specs.length){var us=el('ul');n.specs.forEach(function(sp){us.appendChild(el('li','','spec '+sp.num+': '+sp.titulo));});campo(T.f_specs,us);}
  if(n.pend.length){var up=el('ul');n.pend.forEach(function(pt){up.appendChild(el('li','',pt.n+': '+pt.texto));});campo(T.f_pendientes,up);}}}
function humano(b){return b<1024?b+' B':b<1048576?(b/1024).toFixed(1)+' KB':(b/1048576).toFixed(1)+' MB';}
function fichaArchivo(n,g,f){ficha.textContent='';ficha.appendChild(el('h2','',f[0].split('/').pop()));
 var p1=el('p');p1.appendChild(el('code','',f[0]));campo(T.f_ruta,p1);campo(T.f_modulo,el('p','',n.nombre));
 campo(T.f_grupo,el('p','',T['i_'+g]));campo(T.f_tamano,el('p','',humano(f[1])));campo(T.f_fecha,el('p','',f[2]));}
function entrar(i){var n=N[i];if(!n||!n.archivos)return;dentro=i;elegir(i);vista.hidden=true;inter.hidden=false;inter.textContent='';
 var barra=el('div');barra.id='barra';var vb=el('button','',T.volver);vb.type='button';vb.addEventListener('click',salir);barra.appendChild(vb);
 var mg=el('span');mg.id='migas';mg.appendChild(document.createTextNode(D.proyecto+' › '));mg.appendChild(el('b','',n.nombre));barra.appendChild(mg);inter.appendChild(barra);
 var A=n.archivos,filas=[];
 ['codigo','pruebas','otros'].forEach(function(g,gi){var cuantos=A.n[gi];inter.appendChild(el('h3','',T['i_'+g]+' ('+cuantos+')'));
  if(!A[g].length){inter.appendChild(el('p','vacio',T.i_vacio));return;}
  var tb=el('table'),tbody=el('tbody');
  A[g].forEach(function(f){var tr=el('tr'),t1=el('td'),b=el('button','enlace',f[0]);b.type='button';t1.appendChild(b);tr.appendChild(t1);
   tr.appendChild(el('td','n',humano(f[1])));tr.appendChild(el('td','n',f[2]));
   b.addEventListener('click',function(){filas.forEach(function(r){r.classList.remove('sel');});tr.classList.add('sel');fichaArchivo(n,g,f);});
   filas.push(tr);tbody.appendChild(tr);});
  tb.appendChild(tbody);inter.appendChild(tb);});
 if(A.omitidos)inter.appendChild(el('p','vacio',T.i_mas.replace('{n}',A.omitidos).replace('{max}',D.max_por_modulo)));
 inter.scrollTop=0;}
function salir(){if(dentro===null)return;dentro=null;inter.hidden=true;vista.hidden=false;inter.textContent='';aplicar();}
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
document.addEventListener('keydown',function(e){if(e.key==='Escape'){if(dentro!==null){salir();return;}elegir(null);q.value='';q.dispatchEvent(new Event('input'));}});
vista.addEventListener('click',function(){if(movido){movido=false;return;}elegir(null);});
var av=document.getElementById('avisos');
if(D.avisos.length){var u=el('ul');D.avisos.forEach(function(a){u.appendChild(el('li','',a));});av.appendChild(el('summary','',T.avisos_titulo+' ('+D.avisos.length+')'));av.appendChild(u);}else{av.remove();}
lienzo.style.width=D.ancho+'px';lienzo.style.height=D.alto+'px';
elegir(null);ajustar();window.addEventListener('resize',function(){if(elegido===null&&dentro===null)ajustar();});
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


def _fecha(ts):
    return time.strftime("%Y-%m-%d", time.localtime(ts))


def _es_secreto(nombre, extra):
    n = nombre.lower()
    return n.startswith(".env") or n.endswith((".pem", ".key", ".p12", ".pfx")) or n in ("id_rsa", "id_ed25519") or n in extra


def _recorrer(raiz, rel, extra):
    """(ruta relativa, tamaño, fecha en segundos) de cada archivo bajo `rel` (un archivo o una carpeta del proyecto).
    Solo mira nombre, tamaño y fecha: nunca abre el contenido. Salta carpetas de trabajo, entornos virtuales, enlaces
    y archivos de secretos."""
    ruta = modulos._dentro(raiz, rel)
    if ruta is None or os.path.islink(ruta):
        return
    if os.path.isfile(ruta):
        if not _es_secreto(os.path.basename(ruta), extra):
            st = os.stat(ruta)
            yield rel.replace("\\", "/"), st.st_size, st.st_mtime
        return
    for base, carpetas, archivos in os.walk(ruta):
        carpetas[:] = sorted(c for c in carpetas if c not in IGNORAR_CARPETAS and not os.path.islink(os.path.join(base, c))
                             and not os.path.isfile(os.path.join(base, c, "pyvenv.cfg")))
        for a in sorted(archivos):
            f = os.path.join(base, a)
            if _es_secreto(a, extra) or os.path.islink(f):
                continue
            try:
                st = os.stat(f)
            except OSError:
                continue
            yield os.path.relpath(f, raiz).replace("\\", "/"), st.st_size, st.st_mtime


def _grupo(rel, pruebas):
    nombre = rel.rsplit("/", 1)[-1].lower()
    partes = rel.lower().split("/")[:-1]
    if rel in pruebas or nombre.startswith("test_") or nombre.endswith(("_test.py", ".test.js", ".test.ts", ".spec.js", ".spec.ts")) \
            or any(p in ("tests", "test", "__tests__") for p in partes):
        return "pruebas"
    return "codigo" if os.path.splitext(nombre)[1] in EXT_CODIGO else "otros"


def _archivos_modulo(raiz, m, extra, restan):
    """Los archivos de un módulo en tres grupos (código, pruebas, otros), con tope por módulo y en total.
    `restan`: cuántos archivos se pueden listar aún en todo el mapa. Devuelve (datos, cuántos se han listado)."""
    pruebas = {p.replace("\\", "/") for p in m["pruebas"]}
    vistos, todos = set(), []
    for rel in list(m["rutas"]) + list(m["pruebas"]):
        for ruta, tam, ts in _recorrer(raiz, rel, extra):
            if ruta not in vistos:
                vistos.add(ruta)
                todos.append((ruta, tam, ts))
    cuenta = {"codigo": 0, "pruebas": 0, "otros": 0}
    clasificados = []
    for ruta, tam, ts in todos:
        g = _grupo(ruta, pruebas)
        cuenta[g] += 1
        clasificados.append((g, ruta, tam, ts))
    orden = {"codigo": 0, "pruebas": 1, "otros": 2}
    clasificados.sort(key=lambda x: (orden[x[0]], x[1].lower()))
    tope = max(0, min(MAX_POR_MODULO, restan))
    listados = {"codigo": [], "pruebas": [], "otros": []}
    for g, ruta, tam, ts in clasificados[:tope]:
        listados[g].append([ruta, tam, _fecha(ts)])
    datos = dict(listados)
    datos["n"] = [cuenta["codigo"], cuenta["pruebas"], cuenta["otros"]]
    datos["omitidos"] = len(clasificados) - min(len(clasificados), tope)
    datos["ultimo"] = _fecha(max(ts for _, _, ts in todos)) if todos else ""
    return datos, min(len(clasificados), tope)


def _numeros(texto):
    """Números de spec citados en un texto de pendientes: «spec 111», «specs 097, 099-101»."""
    res = set()
    for grupo in re.findall(r"\bspecs?\s+((?:\d{1,4}(?:\s*[-–]\s*\d{1,4})?(?:\s*(?:,|y|and|/|;)\s*|\b))+)", texto, re.I):
        for a, b in re.findall(r"(\d{1,4})(?:\s*[-–]\s*(\d{1,4}))?", grupo):
            a, b = int(a), int(b) if b else int(a)
            if a <= b <= a + 30:
                res.update(range(a, b + 1))
    return res


def _leer_specs(raiz):
    """[{num, titulo, toca}] de .brain/specs: `toca` es el texto de su apartado «Módulos que toca»."""
    carpeta = os.path.join(raiz, *SPECS.split("/"))
    res = []
    try:
        nombres = sorted(os.listdir(carpeta))
    except OSError:
        return res
    for nombre in nombres:
        m = re.match(r"(\d+)[-_].*\.md$", nombre)
        if not m or nombre.endswith(".en.md"):
            continue
        try:
            with open(os.path.join(carpeta, nombre), encoding="utf-8-sig") as f:
                lineas = f.read().splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        titulo = next((l.lstrip("# ").strip() for l in lineas if l.startswith("#")), nombre)
        titulo = re.sub(r"^(?:Spec|Especificación)\s+\d+\s*[:.\-]\s*", "", titulo, flags=re.I)
        toca, dentro = [], False
        for l in lineas:
            if SECCION_TOCA.match(l):
                dentro = True
            elif dentro and l.startswith("## "):
                break
            elif dentro:
                toca.append(l)
        res.append({"num": int(m.group(1)), "titulo": titulo[:110], "toca": "\n".join(toca)})
    return res


def _leer_pendientes(raiz):
    """(hay formato, [{n, seccion, texto, specs}]) de pendientes.md. Sin las dos secciones de siempre no hay formato."""
    try:
        with open(os.path.join(raiz, *PENDIENTES.split("/")), encoding="utf-8-sig") as f:
            lineas = f.read().splitlines()
    except (OSError, UnicodeDecodeError):
        return False, []
    seccion, formato, puntos = None, False, []
    for l in lineas:
        if l.startswith("## "):
            titulo = l[3:].strip().lower()
            seccion = "falta" if titulo.startswith(("falta programar", "to program")) else \
                "espera" if titulo.startswith(("esperando tu prueba", "waiting for your test")) else None
            formato = formato or seccion is not None
            continue
        m = re.match(r"-\s+\*\*(\d+):\*\*\s*(.*)", l)
        if m and seccion:
            puntos.append({"n": int(m.group(1)), "seccion": seccion, "texto": m.group(2)[:200], "specs": _numeros(m.group(2))})
    return formato, puntos


def _toca(texto, nombre):
    """¿El apartado «Módulos que toca» nombra exactamente a este módulo?"""
    return bool(re.search(r"(?<![\w-])" + re.escape(nombre) + r"(?![\w-])", texto))


def _foto(raiz, nombre, usado, mensajes, lang):
    """({src, pie} o None, bytes usados). Solo PNG, JPG y WEBP comprobados por su cabecera; nunca SVG."""
    if not nombre or any(c in nombre for c in '/\\:') or nombre.startswith("."):
        return None, usado
    carpeta = os.path.join(raiz, *IMAGENES.split("/"))
    cabeceras = {"png": lambda b: b.startswith(b"\x89PNG\r\n\x1a\n"), "jpg": lambda b: b.startswith(b"\xff\xd8\xff"),
                 "webp": lambda b: b[:4] == b"RIFF" and b[8:12] == b"WEBP"}
    mimes = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}
    for ext in ("png", "jpg", "webp"):
        ruta = os.path.join(carpeta, "%s.%s" % (nombre, ext))
        if not os.path.isfile(ruta):
            continue
        archivo = "%s.%s" % (nombre, ext)
        tam = os.path.getsize(ruta)
        if tam > MAX_FOTO:
            mensajes.append(t(lang, "mapa_aviso_foto", archivo, t(lang, "mapa_foto_grande")))
            return None, usado
        if usado + tam > MAX_FOTOS:
            mensajes.append(t(lang, "mapa_aviso_foto", archivo, t(lang, "mapa_foto_total")))
            return None, usado
        with open(ruta, "rb") as f:
            datos = f.read(MAX_FOTO + 1)
        if not cabeceras[ext](datos):
            mensajes.append(t(lang, "mapa_aviso_foto", archivo, t(lang, "mapa_foto_formato")))
            return None, usado
        return {"src": "data:%s;base64,%s" % (mimes[ext], base64.b64encode(datos).decode("ascii")),
                "pie": "%s · %s" % (archivo, _fecha(os.path.getmtime(ruta)))}, usado + tam
    return None, usado


def _ordenar(n, aristas, capa, zona=None):
    """Orden de las tarjetas dentro de cada columna para que se crucen pocas líneas (media de los vecinos).
    Con zonas (spec 111) las de una misma zona quedan juntas dentro de cada columna."""
    rango = {}
    for i in range(n):
        z = zona[i] if zona else ""
        if z and z not in rango:
            rango[z] = len(rango)
    rz = lambda i: rango[zona[i]] if zona and zona[i] else len(rango)  # noqa: E731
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
            capas[c].sort(key=lambda i: (rz(i), sum(pos[v] for v in vecinos[i]) / len(vecinos[i]) if vecinos[i] else pos[i], pos[i]))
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
              "pruebas": m["pruebas"], "estado": _estado(m, fallos, avisos), "fuera": False, "zona": m.get("zona", "")} for m in lista]
    # spec 111: interior, specs, pendientes, avance y foto de cada módulo
    extra = {os.path.basename(x).lower() for x in secretos.ajustes(cfg).get("archivos_secretos", [])}
    specs, (hay_formato, puntos) = _leer_specs(raiz), _leer_pendientes(raiz)
    restan, bytes_fotos, tope_avisado = MAX_TOTAL, 0, False
    for nd, m in zip(nodos, lista):
        nd["archivos"], listados = _archivos_modulo(raiz, m, extra, restan)
        if nd["archivos"]["omitidos"] and restan <= 0 and not tope_avisado:
            tope_avisado = True
            mensajes.append(t(lang, "mapa_aviso_tope_total", MAX_TOTAL, m["nombre"]))
        restan -= listados
        suyas = [sp for sp in specs if _toca(sp["toca"], m["nombre"])]
        nd["specs"] = [{"num": sp["num"], "titulo": sp["titulo"]} for sp in suyas]
        numeros = {sp["num"] for sp in suyas}
        nd["pend"] = [{"n": pt["n"], "seccion": pt["seccion"], "texto": pt["texto"]} for pt in puntos if pt["specs"] & numeros]
        secciones = {pt["seccion"] for pt in nd["pend"]}
        nd["avance"] = None if not hay_formato else "falta" if "falta" in secciones else "espera" if "espera" in secciones \
            else "al_dia" if suyas else None
        nd["foto"], bytes_fotos = _foto(raiz, m["nombre"], bytes_fotos, mensajes, lang)
    por_nombre = {}
    for i, n in enumerate(nodos):
        por_nombre.setdefault(n["nombre"].lower(), i)
    aristas, vistas = [], set()
    for i, m in enumerate(lista):
        for nombre in m["usa"]:
            j = por_nombre.get(nombre.lower())
            if j is None:  # nombre que no es un módulo del mapa: tarjeta punteada «fuera del mapa»
                j = len(nodos)
                nodos.append({"nombre": nombre, "hace": "", "carpeta": [], "entrada": "", "pruebas": [], "estado": "fuera", "fuera": True,
                              "zona": "", "archivos": None, "specs": [], "pend": [], "avance": None, "foto": None})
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
    zonas_de = [nd["zona"] for nd in nodos]
    hay_zonas = any(zonas_de)
    capas = _ordenar(n, aristas, capa, zonas_de if hay_zonas else None)
    zonas = []
    if not hay_zonas:
        alto_max = max(len(col) for col in capas.values()) * (ALTO + HUECO_Y) - HUECO_Y
        for c, col in capas.items():
            y0 = (alto_max - (len(col) * (ALTO + HUECO_Y) - HUECO_Y)) / 2
            for k, i in enumerate(col):
                nodos[i]["x"], nodos[i]["y"] = c * (ANCHO + HUECO_X), round(y0 + k * (ALTO + HUECO_Y))
    else:  # cada zona es un recuadro con título; una por columna y tramo seguido
        pos, altos = {}, {}
        for c, col in capas.items():
            y, previa = 0, None
            for k, i in enumerate(col):
                z = zonas_de[i]
                if k:
                    y += HUECO_Y + (22 if z != previa else 0)
                if z and z != previa:
                    y += 26
                pos[i] = y
                y += ALTO
                previa = z
            altos[c] = y
        alto_max = max(altos.values())
        for c, col in capas.items():
            y0 = (alto_max - altos[c]) / 2 + 14
            for i in col:
                nodos[i]["x"], nodos[i]["y"] = c * (ANCHO + HUECO_X), round(y0 + pos[i])
            tramo = None
            for i in col + [None]:
                z = zonas_de[i] if i is not None else None
                if tramo and (i is None or z != tramo["nombre"]):
                    tramo["h"] = nodos[tramo["ultimo"]]["y"] + ALTO + 10 - tramo["y"]
                    del tramo["ultimo"]
                    zonas.append(tramo)
                    tramo = None
                if i is not None and z and tramo is None:
                    tramo = {"nombre": z, "x": c * (ANCHO + HUECO_X) - 12, "y": nodos[i]["y"] - 30, "w": ANCHO + 24, "ultimo": i}
                elif tramo is not None and i is not None:
                    tramo["ultimo"] = i
        alto_max += 28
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
    for clave in ("mapa_entrar", "mapa_volver", "mapa_f_specs", "mapa_f_pendientes", "mapa_f_avance",
                  "mapa_f_zona", "mapa_f_archivo", "mapa_f_ruta", "mapa_f_tamano", "mapa_f_fecha", "mapa_f_grupo", "mapa_f_modulo", "mapa_a_falta", "mapa_a_espera", "mapa_a_al_dia", "mapa_i_codigo", "mapa_i_pruebas", "mapa_i_otros", "mapa_i_vacio", "mapa_i_mas", "mapa_resumen", "mapa_pista"):
        textos[clave[5:]] = t(lang, clave)
    datos = {"nodos": nodos, "lineas": lineas, "t": textos, "avisos": mensajes + avisos + fallos, "zonas": zonas,
             "proyecto": os.path.basename(os.path.abspath(raiz)),
             "ancho": (max(capa.values()) + 1) * (ANCHO + HUECO_X) - HUECO_X, "alto": alto_max,
             "ancho_tarjeta": ANCHO, "alto_tarjeta": ALTO, "max_por_modulo": MAX_POR_MODULO}
    return datos, mensajes


def pagina(datos, nombre_proyecto, lang):
    """El HTML completo, ya con los datos escapados."""
    titulo = "%s · %s" % (t(lang, "mapa_titulo"), nombre_proyecto)
    leyenda = "".join('<div class="ley e-%s"><i></i>%s</div>' % (e, html.escape(datos["t"]["e_" + e]))
                      for e in ("completo", "sin_pruebas", "sin_carpeta", "por_crear", "con_fallos", "fuera"))
    leyenda += ('<div class="ley"><svg viewBox="0 0 30 10"><path d="M0 5H30"/></svg>%s</div>'
                '<div class="ley"><svg viewBox="0 0 30 10"><path stroke-dasharray="6 4" d="M0 5H30"/></svg>%s</div>'
                % (html.escape(t(lang, "mapa_l_usa")), html.escape(t(lang, "mapa_l_ciclo"))))
    if any(nd.get("avance") for nd in datos["nodos"]):
        leyenda += "".join('<div class="ley"><i class="ins av-%s">%s</i></div>' % (a, html.escape(datos["t"]["a_" + a]))
                           for a in ("falta", "espera", "al_dia"))
    return (
        '<!doctype html>\n<html lang="%s"><head><meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width,initial-scale=1">\n'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; script-src \'unsafe-inline\'; img-src data:">\n'
        "<title>%s</title>\n<style>%s</style></head>\n<body>\n"
        '<header><h1>%s</h1><input id="buscar" type="search" placeholder="%s" autocomplete="off"><span id="resultado" class="vacio"></span></header>\n'
        '<main><div id="vista"><div id="lienzo"></div>'
        '<div id="ctl"><button id="menos" type="button">&minus;</button><button id="mas" type="button">+</button>'
        '<button id="todo" type="button">%s</button></div></div><div id="interior" hidden></div>\n'
        '<aside><div id="ficha"></div><h3>%s</h3>%s<details id="avisos"></details><p class="vacio">%s</p><p class="vacio">%s</p><p class="vacio">%s</p></aside></main>\n'
        '<script id="datos" type="application/json">%s</script>\n<script>%s</script>\n</body></html>\n'
    ) % (lang, html.escape(titulo), CSS, html.escape(titulo), html.escape(t(lang, "mapa_buscar")),
         html.escape(t(lang, "mapa_ver_todo")), html.escape(t(lang, "mapa_l_titulo")), leyenda,
         html.escape(datos["t"]["pista"]), html.escape(t(lang, "mapa_aviso_rutas")), html.escape(t(lang, "mapa_pie")),
         _json_seguro(datos), JS)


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
