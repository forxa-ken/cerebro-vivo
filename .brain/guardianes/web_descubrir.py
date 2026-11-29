#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Spec 103, fase 1: la pestaña «Descubrimiento» de la web (pensada primero para móvil y tablet).

Tres puertas, cada una con su control:
- `/descubrir` y `/api/descubrir/*`: solo Darwin (en el servidor, sesión de administrador + clave de la sesión; en local, la
  clave de arranque). Las comprobaciones las hace `web.py` antes de llamar a `privado()`.
- `/c/<enlace>` y `/api/c/<enlace>/*`: el cliente, con su enlace personal (caduca y se revoca). Solo ve y responde hallazgos.
- `/api/casa/*`: el PC de casa, con el token personal en la cabecera `Authorization: Bearer …` (se revoca desde la web).
Los fallos de enlace o token cuentan en el limitador de intentos de la web.
Solo librería estándar."""

import json
import os
import urllib.parse

import descubrir as D
import descubrir_ia as IA
from textos import TEXTOS, idioma

TOPE_JSON = 2 * 1024 * 1024
CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; "
       "img-src 'self' blob: data:; media-src 'self' blob:")
PUBLICAS = ("/c/", "/api/c/", "/api/casa/")


def textos_pagina(lang=None):
    lang = "en" if (lang or idioma()) == "en" else "es"
    return {k: v for k, v in TEXTOS[lang].items() if k.startswith(("desc_", "web_salir"))}


def _json_seguro(datos):
    return json.dumps(datos, ensure_ascii=False).replace("</", "<\\/")


def _ok(h, datos, codigo=200):
    return h._responder(codigo, json.dumps(datos, ensure_ascii=False), "application/json; charset=utf-8")


def _error(h, e, codigo=400):
    clave = e.args[0] if getattr(e, "args", None) and isinstance(e.args[0], str) else "desc_err_general"
    extra = {"detalle": e.args[2]} if clave == "desc_err_esquema" and len(e.args) > 2 else {}
    return _ok(h, dict({"error": D.tx(idioma(), clave) if clave in TEXTOS["es"] else clave}, **extra), codigo)


def _cuerpo_json(h):
    try:
        largo = int(h.headers.get("Content-Length") or 0)
        if "application/json" not in (h.headers.get("Content-Type") or "") or not 0 < largo <= TOPE_JSON:
            return None
        datos = json.loads(h.rfile.read(largo).decode("utf-8"))
        return datos if isinstance(datos, dict) else None
    except (ValueError, OSError, RecursionError):
        return None


def _base(h):
    return D.carpeta_base(getattr(h.server, "config", None))


def _host_bueno(h, hosts_locales):
    host = (h.headers.get("Host") or "").lower()
    cfg = getattr(h.server, "config", None)
    if cfg:
        return host == cfg.host
    return host.rsplit(":", 1)[0].strip("[]") in hosts_locales


# ---------- puertas públicas: cliente y PC de casa ----------

def publico(h, metodo, url, consulta, hosts_locales):
    if not _host_bueno(h, hosts_locales):
        return h._responder(403, "403")
    lim, ip = h.server.limitador, h._ip()
    if lim.bloqueado(ip):
        return h._responder(429, "429")
    base = _base(h)
    p = url.path
    arg = lambda n: (consulta.get(n) or [""])[0]  # noqa: E731
    try:
        if p.startswith("/api/casa/"):
            auth = h.headers.get("Authorization") or ""
            if not auth.startswith("Bearer ") or not D.token_casa_valido(base, auth[7:].strip()):
                lim.fallo(ip)
                return h._responder(401, "401")
            return _casa(h, metodo, p[len("/api/casa/"):], arg, base)
        trozos = p.split("/")
        enlace = urllib.parse.unquote(trozos[2] if p.startswith("/c/") else trozos[3] if len(trozos) > 3 else "")
        pid = D.proyecto_de_enlace(base, enlace)
        if not pid:
            lim.fallo(ip)
            return h._responder(404, D.tx(idioma(), "desc_enlace_malo"), "text/plain; charset=utf-8")
        if p.startswith("/c/") and metodo == "GET":
            lang = D.leer(base, pid)["idioma"]
            return h._responder(200, PAGINA_CLIENTE.replace("/*T*/{}", _json_seguro(textos_pagina(lang)))
                                .replace("/*E*/''", _json_seguro(enlace)).replace("%(lang)s", lang),
                                "text/html; charset=utf-8", csp=CSP)
        accion = trozos[4] if len(trozos) > 4 else ""
        if metodo == "GET" and accion == "datos":
            return _ok(h, D.vista_cliente(D.leer(base, pid)))
        if metodo == "POST" and accion == "responder":
            d = _cuerpo_json(h)
            if d is None:
                return h._responder(400, "400")
            return _ok(h, D.respuesta_cliente(base, pid, d.get("hallazgo"), d.get("veredicto"), d.get("comentario", "")))
    except KeyError:
        return h._responder(404, "404")
    except (ValueError, PermissionError) as e:
        return _error(h, e)
    except Exception as e:  # noqa: BLE001
        return h._responder(500, type(e).__name__)
    return h._responder(404, "404")


def _casa(h, metodo, accion, arg, base):
    if metodo == "GET" and accion == "pendientes":
        return _ok(h, D.pendientes_casa(base))
    if metodo == "GET" and accion == "audio":
        ruta, nombre = D.ruta_audio(base, arg("p"), arg("f"))
        with open(ruta, "rb") as f:
            return h._responder(200, f.read(), "application/octet-stream", descarga=True)
    if metodo == "GET" and accion == "envio":
        return _ok(h, IA.texto_de_envio(base, arg("p"), arg("e")))
    if metodo == "POST":
        d = _cuerpo_json(h)
        if d is None:
            return h._responder(400, "400")
        if accion == "transcripcion":
            return _ok(h, D.guardar_transcripcion(base, d.get("proyecto"), d.get("fuente"), d.get("texto")))
        if accion == "hallazgos":
            return _ok(h, {"hallazgos": IA.resultado_de_casa(base, d.get("proyecto"), d.get("envio"), d.get("hallazgos"))})
    return h._responder(404, "404")


# ---------- puerta de Darwin ----------

def privado(h, metodo, url, consulta):
    """Ya autenticado por web.py (y, en el servidor, administrador)."""
    base = _base(h)
    p = url.path
    arg = lambda n: (consulta.get(n) or [""])[0]  # noqa: E731
    try:
        if metodo == "GET":
            return _privado_get(h, p, arg, base)
        if p == "/api/descubrir/audio":  # subida en bruto: el cuerpo es el audio
            largo = int(h.headers.get("Content-Length") or 0)
            if not 0 < largo <= D.TOPE_AUDIO:
                return _error(h, ValueError("desc_err_grande"), 413)
            return _ok(h, D.guardar_audio(base, arg("id"), h.rfile.read(largo), h.headers.get("Content-Type"), arg("nombre")))
        d = _cuerpo_json(h)
        if d is None:
            return h._responder(400, "400")
        return _privado_post(h, p.rsplit("/", 1)[1], d, base)
    except KeyError:
        return h._responder(404, "404")
    except (ValueError, PermissionError) as e:
        return _error(h, e, 403 if isinstance(e, PermissionError) else 400)
    except Exception as e:  # noqa: BLE001  una petición mala no tumba la conexión ni enseña detalles
        return h._responder(500, type(e).__name__)


def _privado_get(h, p, arg, base):
    if p == "/descubrir":
        k = arg("k")
        return h._responder(200, PAGINA.replace("/*T*/{}", _json_seguro(textos_pagina()))
                            .replace("/*K*/''", _json_seguro(k)).replace("%(lang)s", idioma()),
                            "text/html; charset=utf-8", csp=CSP)
    que = p[len("/api/descubrir/"):]
    if que == "proyectos":
        return _ok(h, {"proyectos": D.listar(base), "casa": D.estado_token_casa(base), "servicios": IA.disponibles(),
                       "defecto": IA.servicio_por_defecto(), "gasto": round(IA.gasto_mes(base), 4), "tope": IA.tope_mes()})
    if que == "proyecto":
        pr = D.leer(base, arg("id"))
        hechas, total = D.progreso_guia(pr)
        return _ok(h, dict(pr, enlaces=[{k: e[k] for k in ("creado", "vence", "revocado")} for e in pr["enlaces"]],
                           progreso=[hechas, total], consentimiento_texto=D.texto_consentimiento(pr["idioma"]),
                           analizables=D.fuentes_analizables(pr)))
    if que == "audio":
        ruta, nombre = D.ruta_audio(base, arg("id"), arg("f"))
        ext = os.path.splitext(nombre)[1]
        tipo = next((m for m, x in D.EXT_AUDIO.items() if x == ext), "application/octet-stream")
        with open(ruta, "rb") as f:
            return h._responder(200, f.read(), tipo)
    if que == "svg":
        return h._responder(200, D.svg(D.leer(base, arg("id")), arg("fase") if arg("fase") in ("hoy", "propuesto") else "hoy"),
                            "image/svg+xml; charset=utf-8")
    if que == "bpmn":
        pr = D.leer(base, arg("id"))
        fase = arg("fase") if arg("fase") in ("hoy", "propuesto") else "hoy"
        return h._responder(200, D.bpmn(pr, fase), "application/xml; charset=utf-8", descarga=True,
                            extra=[("Content-Disposition", 'attachment; filename="proceso-%s-%s.bpmn"' % (pr["id"], fase))])
    if que == "informe":
        return h._responder(200, D.informe(D.leer(base, arg("id")), arg("lang")), "text/html; charset=utf-8", csp=CSP)
    if que == "versiones":
        return _ok(h, D.versiones(base, arg("id")))
    return h._responder(404, "404")


def _privado_post(h, accion, d, base):
    pid = d.get("id")
    if accion == "crear":
        return _ok(h, D.crear_proyecto(base, d.get("cliente"), d.get("proceso"), d.get("idioma", "es")))
    if accion == "borrar":
        D.borrar_proyecto(base, pid)
        return _ok(h, {"ok": True})
    if accion == "ajustar":
        if d.get("servicio") and d["servicio"] not in IA.SERVICIOS:
            raise ValueError("desc_err_servicio_no")
        return _ok(h, D.ajustar(base, pid, d.get("servicio"), d.get("idioma")))
    if accion == "responder":
        return _ok(h, D.responder(base, pid, d.get("pregunta"), d.get("texto")))
    if accion == "guia":
        return _ok(h, D.cambiar_guia(base, pid, d.get("bloque"), d.get("texto"), d.get("quitar")))
    if accion == "fuente":
        return _ok(h, D.nueva_fuente(base, pid, d.get("tipo"), d.get("texto"), d.get("nombre", "")))
    if accion == "borrar_fuente":
        D.borrar_fuente(base, pid, d.get("fuente"))
        return _ok(h, {"ok": True})
    if accion == "consentimiento":
        return _ok(h, D.registrar_consentimiento(base, pid, d.get("quien")))
    if accion == "preparar":
        return _ok(h, IA.preparar(D.leer(base, pid), d.get("fuentes")))
    if accion == "analizar":
        return _ok(h, IA.analizar(base, pid, d.get("servicio"), d.get("huella"), d.get("fuentes")))
    if accion == "hallazgo":
        if d.get("nuevo"):
            return _ok(h, D.anadir_manual(base, pid, d.get("hallazgo")))
        return _ok(h, D.editar_hallazgo(base, pid, d.get("hallazgo_id"), None if d.get("borrar") else d.get("cambios") or {}))
    if accion == "enlace":
        if d.get("revocar"):
            D.revocar_enlaces(base, pid)
            return _ok(h, {"ok": True})
        return _ok(h, {"enlace": D.nuevo_enlace(base, pid)})
    if accion == "token_casa":
        if d.get("revocar"):
            D.revocar_token_casa(base)
            return _ok(h, {"ok": True})
        return _ok(h, {"token": D.nuevo_token_casa(base)})
    return h._responder(404, "404")


# ---------- páginas ----------

ESTILO = """<style>
:root{--f:#f6f6f2;--t:#1d1d1b;--c:#fff;--b:#d9d8d0;--a:#2f5d50;--r:#a33}
@media(prefers-color-scheme:dark){:root{--f:#161715;--t:#e8e8e2;--c:#202220;--b:#34372f;--a:#7fc4ad;--r:#e88}}
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,sans-serif;background:var(--f);color:var(--t)}
header{position:sticky;top:0;z-index:5;background:var(--f);padding:10px 12px;border-bottom:1px solid var(--b);display:flex;gap:8px;align-items:center;flex-wrap:wrap}
h1{font-size:18px;margin:0;flex:1}h2{font-size:17px;margin:14px 0 6px}h3{font-size:15px;margin:12px 0 4px}
main{padding:10px 12px 90px;max-width:900px;margin:auto}
button,input,select,textarea{font:inherit;color:inherit;background:var(--c);border:1px solid var(--b);border-radius:8px;padding:10px 12px;min-height:44px}
button{cursor:pointer;font-weight:600}button.p{background:var(--a);color:var(--f);border-color:var(--a)}button.r{color:var(--r)}
button:disabled{opacity:.5}textarea{width:100%;min-height:80px;resize:vertical}input,select{width:100%}
.c{background:var(--c);border:1px solid var(--b);border-radius:10px;padding:12px;margin:10px 0}
.fila{display:flex;gap:8px;flex-wrap:wrap;align-items:center}.fila>*{flex:1 1 auto}.fila>button{flex:0 0 auto}
.tabs{display:flex;gap:6px;overflow-x:auto;padding-bottom:4px}.tabs button{flex:0 0 auto}.tabs button.on{background:var(--a);color:var(--f)}
.m{opacity:.7;font-size:14px}.e{display:inline-block;font-size:12px;padding:2px 8px;border-radius:10px;border:1px solid var(--b)}
.e.confirmado{background:var(--a);color:var(--f)}.e.pendiente{border-color:var(--r);color:var(--r)}
pre{white-space:pre-wrap;word-break:break-word;font:13px/1.45 ui-monospace,Consolas,monospace;max-height:50vh;overflow:auto;background:var(--f);padding:8px;border-radius:6px}
.d{overflow:auto;background:#fff;border-radius:8px;border:1px solid var(--b);touch-action:pan-x pan-y pinch-zoom}
#aviso{position:fixed;left:12px;right:12px;bottom:12px;max-width:560px;margin:auto;background:var(--a);color:var(--f);padding:12px 14px;border-radius:10px;z-index:20;font-weight:600}
#aviso:empty{display:none}.grab{font-size:20px;padding:16px;width:100%}.grab.on{background:var(--r);color:#fff}
blockquote{margin:6px 0;padding:2px 10px;border-left:3px solid var(--a);opacity:.85}
</style>"""

PAGINA = """<!doctype html><html lang="%(lang)s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#2f5d50"><title>Cerebro Vivo · Descubrimiento</title>""" + ESTILO + """</head><body>
<header><h1 id="tit"></h1><button id="volver" hidden></button></header><main id="m"></main><div id="aviso"></div>
<script>
const T=/*T*/{};const K=/*K*/'';
const $=id=>document.getElementById(id);
function el(tag,txt,fn,cls){const e=document.createElement(tag);if(txt!=null)e.textContent=txt;if(fn)e.onclick=fn;if(cls)e.className=cls;return e}
function aviso(t){$('aviso').textContent=t;clearTimeout(aviso.t);aviso.t=setTimeout(()=>$('aviso').textContent='',4000)}
async function api(ruta,datos,crudo){const o={headers:{'X-Clave':K}};
 if(datos!==undefined){o.method='POST';if(crudo){o.body=datos;o.headers['Content-Type']=crudo}else{o.body=JSON.stringify(datos);o.headers['Content-Type']='application/json'}}
 const sep=ruta.includes('?')?'&':'?';const r=await fetch(ruta+sep+'k='+encodeURIComponent(K),o);
 const tipo=r.headers.get('Content-Type')||'';const res=tipo.includes('json')?await r.json():await r.text();
 if(!r.ok){aviso((res&&res.error)||T.desc_w_error+' '+r.status);throw new Error(r.status)}return res}
let P=null,VISTA='guia',INICIO=null;
function titulo(t,volver){$('tit').textContent=t;$('volver').hidden=!volver;$('volver').textContent='← '+T.desc_w_volver;$('volver').onclick=volver}
function ir(url){location.href=url+(url.includes('?')?'&':'?')+'k='+encodeURIComponent(K)}

async function inicio(){P=null;titulo(T.desc_w_titulo,()=>{location.href='/?k='+encodeURIComponent(K)});const m=$('m');m.textContent='';
 INICIO=await api('/api/descubrir/proyectos');
 const n=el('div',null,null,'c');n.appendChild(el('h2',T.desc_w_nuevo));
 const cli=el('input');cli.placeholder=T.desc_w_cliente;const pro=el('input');pro.placeholder=T.desc_w_proceso;
 const idi=el('select');[['es','Español'],['en','English']].forEach(x=>{const o=el('option',x[1]);o.value=x[0];idi.appendChild(o)});
 [cli,pro,idi].forEach(x=>{x.style.margin='4px 0';n.appendChild(x)});
 n.appendChild(el('button',T.desc_w_crear,async()=>{const p=await api('/api/descubrir/crear',{cliente:cli.value,proceso:pro.value,idioma:idi.value});abrir(p.id)},'p'));
 m.appendChild(n);
 m.appendChild(el('h2',T.desc_w_proyectos));
 if(!INICIO.proyectos.length)m.appendChild(el('p',T.desc_w_sin_proyectos,null,'m'));
 INICIO.proyectos.forEach(p=>{const c=el('div',null,()=>abrir(p.id),'c');c.style.cursor='pointer';c.appendChild(el('b',p.cliente));
  c.appendChild(el('div',p.proceso));c.appendChild(el('div',T.desc_w_resumen_proy.replace('%d',p.hallazgos).replace('%d',p.por_transcribir),null,'m'));m.appendChild(c)});
 const a=el('div',null,null,'c');a.appendChild(el('h2',T.desc_w_ajustes));
 a.appendChild(el('div',T.desc_w_gasto.replace('%s',INICIO.gasto.toFixed(2)).replace('%s',INICIO.tope.toFixed(2)),null,'m'));
 a.appendChild(el('h3',T.desc_w_casa));a.appendChild(el('p',INICIO.casa.activo?T.desc_w_casa_activo.replace('%s',INICIO.casa.creado):T.desc_w_casa_no,null,'m'));
 const f=el('div',null,null,'fila');
 f.appendChild(el('button',T.desc_w_casa_nuevo,async()=>{if(INICIO.casa.activo&&!confirm(T.desc_w_casa_anula))return;const r=await api('/api/descubrir/token_casa',{});
  const pre=el('pre',r.token);a.appendChild(el('p',T.desc_w_casa_copia,null,'m'));a.appendChild(pre)}));
 if(INICIO.casa.activo)f.appendChild(el('button',T.desc_w_revocar,async()=>{await api('/api/descubrir/token_casa',{revocar:true});inicio()},'r'));
 a.appendChild(f);m.appendChild(a)}

async function abrir(id,vista){if(vista)VISTA=vista;P=await api('/api/descubrir/proyecto?id='+id);if(!INICIO)INICIO=await api('/api/descubrir/proyectos');pintar()}
async function recargar(){P=await api('/api/descubrir/proyecto?id='+P.id);pintar()}
function pintar(){titulo(P.cliente+' · '+P.proceso,inicio);const m=$('m');m.textContent='';const t=el('div',null,null,'tabs');
 [['guia',T.desc_w_t_guia+' '+P.progreso[0]+'/'+P.progreso[1]],['fuentes',T.desc_w_t_fuentes],['analizar',T.desc_w_t_analizar],
  ['hallazgos',T.desc_w_t_hallazgos+' ('+P.hallazgos.length+')'],['resultado',T.desc_w_t_resultado],['cliente',T.desc_w_t_cliente]]
 .forEach(x=>{const b=el('button',x[1],()=>{VISTA=x[0];recargar().catch(()=>pintar())});if(x[0]===VISTA)b.classList.add('on');t.appendChild(b)});
 m.appendChild(t);const c=el('div');m.appendChild(c);({guia,fuentes,analizar,hallazgos,resultado,cliente})[VISTA](c)}

function guia(c){P.guia.forEach(b=>{const s=el('div',null,null,'c');s.appendChild(el('h2',b.titulo));
 b.preguntas.forEach(q=>{s.appendChild(el('div',q.texto,null,'m'));const ta=el('textarea');ta.value=q.respuesta;ta.placeholder=T.desc_w_respuesta;
  let reloj;const guardar=async()=>{if(ta.value===q.respuesta)return;await api('/api/descubrir/responder',{id:P.id,pregunta:q.id,texto:ta.value});q.respuesta=ta.value;P.progreso[0]=P.guia.reduce((n,b)=>n+b.preguntas.filter(x=>x.respuesta.trim()).length,0);
   document.querySelector('.tabs button').textContent=T.desc_w_t_guia+' '+P.progreso[0]+'/'+P.progreso[1];aviso(T.desc_w_guardado)};
  ta.oninput=()=>{clearTimeout(reloj);reloj=setTimeout(guardar,1500)};ta.onblur=guardar;s.appendChild(ta)});
 const f=el('div',null,null,'fila');const nueva=el('input');nueva.placeholder=T.desc_w_pregunta_nueva;f.appendChild(nueva);
 f.appendChild(el('button','+',async()=>{await api('/api/descubrir/guia',{id:P.id,bloque:b.id,texto:nueva.value});recargar()}));s.appendChild(f);c.appendChild(s)})}

let GRAB=null;
function fuentes(c){const k=el('div',null,null,'c');k.appendChild(el('h2',T.desc_w_consentimiento));
 if(P.consentimiento){k.appendChild(el('p',T.desc_w_consent_ok.replace('%s',P.consentimiento.quien).replace('%s',P.consentimiento.fecha),null,'m'))}
 else{k.appendChild(el('blockquote',P.consentimiento_texto));const q=el('input');q.placeholder=T.desc_w_consent_quien;k.appendChild(q);
  k.appendChild(el('button',T.desc_w_consent_acepta,async()=>{if(!q.value.trim())return aviso(T.desc_w_consent_quien);await api('/api/descubrir/consentimiento',{id:P.id,quien:q.value});recargar()},'p'))}
 c.appendChild(k);
 const g=el('div',null,null,'c');g.appendChild(el('h2',T.desc_w_grabar));
 const bg=el('button',GRAB?T.desc_w_parar:T.desc_w_empezar,null,'grab'+(GRAB?' on':''));bg.disabled=!P.consentimiento||!navigator.mediaDevices;
 if(!P.consentimiento)g.appendChild(el('p',T.desc_w_grabar_sin_consent,null,'m'));
 bg.onclick=async()=>{if(GRAB){GRAB.stop();return}
  try{const flujo=await navigator.mediaDevices.getUserMedia({audio:true});const trozos=[];const r=new MediaRecorder(flujo);GRAB=r;
   r.ondataavailable=e=>{if(e.data.size)trozos.push(e.data)};
   r.onstop=async()=>{flujo.getTracks().forEach(x=>x.stop());GRAB=null;const blob=new Blob(trozos,{type:r.mimeType||'audio/webm'});aviso(T.desc_w_subiendo);
    await api('/api/descubrir/audio?id='+P.id+'&nombre='+encodeURIComponent(new Date().toLocaleString()),blob,(r.mimeType||'audio/webm').split(';')[0]);aviso(T.desc_w_guardado);recargar()};
   r.start(10000);pintar()}catch(e){aviso(T.desc_w_sin_micro)}};
 g.appendChild(bg);
 const sub=el('input');sub.type='file';sub.accept='audio/*,.txt,.md';sub.disabled=!P.consentimiento;sub.onchange=async()=>{const f=sub.files[0];if(!f)return;
  if(f.type.startsWith('audio/')){aviso(T.desc_w_subiendo);await api('/api/descubrir/audio?id='+P.id+'&nombre='+encodeURIComponent(f.name),f,f.type)}
  else{await api('/api/descubrir/fuente',{id:P.id,tipo:'archivo',texto:await f.text(),nombre:f.name})}recargar()};
 g.appendChild(el('div',T.desc_w_subir,null,'m'));g.appendChild(sub);c.appendChild(g);
 const n=el('div',null,null,'c');n.appendChild(el('h2',T.desc_w_nota));const ta=el('textarea');ta.placeholder=T.desc_w_nota_ayuda;n.appendChild(ta);
 n.appendChild(el('button',T.desc_w_guardar,async()=>{await api('/api/descubrir/fuente',{id:P.id,tipo:'nota',texto:ta.value});recargar()},'p'));c.appendChild(n);
 c.appendChild(el('h2',T.desc_w_t_fuentes));
 P.fuentes.filter(f=>f.id!=='guia').forEach(f=>{const s=el('div',null,null,'c');s.appendChild(el('b',T['desc_w_f_'+f.tipo]+' · '+(f.nombre||f.fecha)));
  if(f.tipo==='audio'){s.appendChild(el('span',' '+T['desc_w_a_'+f.estado],null,'m'));const au=el('audio');au.controls=true;au.preload='none';au.style.width='100%';
   au.src='/api/descubrir/audio?id='+P.id+'&f='+f.id+'&k='+encodeURIComponent(K);s.appendChild(au)}
  else{const pr=el('pre',f.texto.slice(0,600)+(f.texto.length>600?'…':''));s.appendChild(pr)}
  s.appendChild(el('button',T.desc_w_borrar,async()=>{if(confirm(T.desc_w_seguro)){await api('/api/descubrir/borrar_fuente',{id:P.id,fuente:f.id});recargar()}},'r'));c.appendChild(s)})}

function analizar(c){const s=el('div',null,null,'c');s.appendChild(el('h2',T.desc_w_t_analizar));s.appendChild(el('p',T.desc_w_analizar_ayuda,null,'m'));
 const marcas={};P.analizables.forEach(id=>{const f=P.fuentes.find(x=>x.id===id);const l=el('label');l.style.display='block';const ch=el('input');ch.type='checkbox';ch.checked=true;ch.style.width='auto';ch.style.minHeight='0';
  marcas[id]=ch;l.appendChild(ch);l.appendChild(document.createTextNode(' '+(id==='guia'?T.desc_guia:(T['desc_w_f_'+f.tipo]+' · '+(f.nombre||f.fecha)))));s.appendChild(l)});
 if(!P.analizables.length)s.appendChild(el('p',T.desc_err_nada,null,'m'));
 const sel=el('select');INICIO.servicios.forEach(x=>{const o=el('option',x.nombre+' · '+T[x.pais]);o.value=x.id;sel.appendChild(o)});sel.value=P.servicio||INICIO.defecto;
 sel.onchange=()=>api('/api/descubrir/ajustar',{id:P.id,servicio:sel.value}).then(r=>P.servicio=r.servicio);
 s.appendChild(el('div',T.desc_w_servicio,null,'m'));s.appendChild(sel);const zona=el('div');
 s.appendChild(el('button',T.desc_w_ver_texto,async()=>{const fs=Object.keys(marcas).filter(k=>marcas[k].checked);const r=await api('/api/descubrir/preparar',{id:P.id,fuentes:fs});
  zona.textContent='';const sv=r.servicios.find(x=>x.id===sel.value)||{};
  zona.appendChild(el('p',T.desc_w_sale.replace('%s',(sv.nombre||sel.value)+' · '+(T[sv.pais]||'')).replace('%d',r.tokens).replace('%s',(sv.coste||0).toFixed(4)),null,'m'));
  zona.appendChild(el('pre',r.texto));
  zona.appendChild(el('button',T.desc_w_aprobar,async e=>{e.target.disabled=true;aviso(T.desc_w_analizando);try{const x=await api('/api/descubrir/analizar',{id:P.id,servicio:sel.value,huella:r.huella,fuentes:fs});
   aviso(x.estado==='hecho'?T.desc_w_analizado.replace('%d',x.hallazgos):T.desc_w_en_casa);VISTA=x.estado==='hecho'?'hallazgos':'analizar';recargar()}catch(err){e.target.disabled=false}},'p'))},'p'));
 s.appendChild(zona);c.appendChild(s);
 if(P.envios.length){const h=el('div',null,null,'c');h.appendChild(el('h3',T.desc_w_envios));P.envios.slice().reverse().forEach(e=>h.appendChild(el('div',e.fecha+' · '+e.servicio+' · '+T['desc_w_e_'+e.estado]+(e.hallazgos!=null?' · '+e.hallazgos:''),null,'m')));c.appendChild(h)}}

const TIPOS=['participante','paso','regla','dato','sistema','excepcion','duda'],ESTADOS=['inferido','pendiente','confirmado'];
function fuenteDe(id){return P.fuentes.find(f=>f.id===id)}
function hallazgos(c){const filtro=el('select');[['',T.desc_w_todos]].concat(ESTADOS.map(e=>[e,T['desc_w_s_'+e]])).forEach(x=>{const o=el('option',x[1]);o.value=x[0];filtro.appendChild(o)});
 filtro.value=hallazgos.f||'';filtro.onchange=()=>{hallazgos.f=filtro.value;pintar()};c.appendChild(filtro);
 c.appendChild(el('button',T.desc_w_nuevo_hallazgo,()=>editor(c,null)));
 P.hallazgos.filter(h=>!hallazgos.f||h.estado===hallazgos.f).forEach(h=>{const s=el('div',null,null,'c');
  const cab=el('div');cab.appendChild(el('span',T['desc_w_s_'+h.estado],null,'e '+h.estado));cab.appendChild(el('b',' '+T['desc_w_tipo_'+h.tipo]));
  if(h.tipo==='paso')cab.appendChild(el('span',' · '+T['desc_fase_'+(h.fase||'hoy')]+(h.orden!=null?' #'+h.orden:''),null,'m'));s.appendChild(cab);
  s.appendChild(el('div',h.descripcion));if(h.responsable)s.appendChild(el('div','👤 '+h.responsable,null,'m'));
  const cita=el('blockquote','«'+h.cita+'»');s.appendChild(cita);const f=fuenteDe(h.fuente);
  if(f&&f.de_audio&&h.minuto!=null){s.appendChild(el('button','▶ '+T.desc_w_escuchar+' '+Math.floor(h.minuto)+':00',()=>{const au=el('audio');au.src='/api/descubrir/audio?id='+P.id+'&f='+f.de_audio+'&k='+encodeURIComponent(K);
   au.controls=true;au.style.width='100%';s.appendChild(au);au.currentTime=h.minuto*60;au.play()}))}
  if(h.cliente)s.appendChild(el('div',T.desc_w_dice_cliente+': '+T['desc_w_v_'+h.cliente.veredicto]+(h.cliente.comentario?' — '+h.cliente.comentario:''),null,'m'));
  const b=el('div',null,null,'fila');
  b.appendChild(el('button','✓ '+T.desc_w_confirmar,()=>cambiar(h,{estado:'confirmado'})));b.appendChild(el('button','? '+T.desc_w_pendiente,()=>cambiar(h,{estado:'pendiente'})));
  b.appendChild(el('button','✎',()=>editor(s,h)));b.appendChild(el('button','🗑',async()=>{if(confirm(T.desc_w_seguro)){await api('/api/descubrir/hallazgo',{id:P.id,hallazgo_id:h.id,borrar:true});recargar()}},'r'));
  s.appendChild(b);c.appendChild(s)})}
async function cambiar(h,cambios){await api('/api/descubrir/hallazgo',{id:P.id,hallazgo_id:h.id,cambios:cambios});recargar()}
function editor(c,h){const s=el('div',null,null,'c');const v=h||{tipo:'paso',descripcion:'',responsable:'',estado:'confirmado',fase:'hoy',orden:null,cita:''};
 const tipo=el('select');TIPOS.forEach(x=>{const o=el('option',T['desc_w_tipo_'+x]);o.value=x;tipo.appendChild(o)});tipo.value=v.tipo;
 const des=el('textarea');des.value=v.descripcion;des.placeholder=T.desc_w_descripcion;const res=el('input');res.value=v.responsable;res.placeholder=T.desc_w_responsable;
 const fase=el('select');[['hoy',T.desc_fase_hoy],['propuesto',T.desc_fase_propuesto],['','—']].forEach(x=>{const o=el('option',x[1]);o.value=x[0];fase.appendChild(o)});fase.value=v.fase;
 const ord=el('input');ord.type='number';ord.placeholder=T.desc_w_orden;ord.value=v.orden==null?'':v.orden;
 const cita=el('textarea');cita.value=v.cita;cita.placeholder=T.desc_w_cita;
 const est=el('select');ESTADOS.forEach(x=>{const o=el('option',T['desc_w_s_'+x]);o.value=x;est.appendChild(o)});est.value=v.estado;
 [tipo,des,res,fase,ord,cita,est].forEach(x=>{x.style.margin='4px 0';s.appendChild(x)});
 s.appendChild(el('button',T.desc_w_guardar,async()=>{const d={tipo:tipo.value,descripcion:des.value,responsable:res.value,fase:fase.value,orden:ord.value===''?null:parseInt(ord.value,10),cita:cita.value,estado:est.value};
  if(h)await api('/api/descubrir/hallazgo',{id:P.id,hallazgo_id:h.id,cambios:d});else await api('/api/descubrir/hallazgo',{id:P.id,nuevo:true,hallazgo:d});recargar()},'p'));
 c.prepend(s);s.scrollIntoView()}

async function resultado(c){for(const fase of ['hoy','propuesto']){const s=el('div',null,null,'c');s.appendChild(el('h2',T['desc_inf_'+fase]));
  const d=el('div',null,null,'d');d.innerHTML=await api('/api/descubrir/svg?id='+P.id+'&fase='+fase);s.appendChild(d);
  s.appendChild(el('button','⬇ BPMN',()=>ir('/api/descubrir/bpmn?id='+P.id+'&fase='+fase)));c.appendChild(s)}
 const i=el('div',null,null,'c');i.appendChild(el('h2',T.desc_w_informe));const f=el('div',null,null,'fila');
 ['es','en'].forEach(l=>f.appendChild(el('button',T.desc_w_abrir_informe+' ('+l.toUpperCase()+')',()=>window.open('/api/descubrir/informe?id='+P.id+'&lang='+l+'&k='+encodeURIComponent(K)))));
 i.appendChild(f);i.appendChild(el('p',T.desc_w_informe_ayuda,null,'m'));c.appendChild(i);
 const v=el('div',null,null,'c');v.appendChild(el('h3',T.desc_w_versiones));(await api('/api/descubrir/versiones?id='+P.id)).slice(0,10).forEach(x=>v.appendChild(el('div',x.fecha+' · '+x.motivo+' · '+x.hallazgos,null,'m')));c.appendChild(v);
 const z=el('div',null,null,'c');z.appendChild(el('button',T.desc_w_borrar_proyecto,async()=>{if(confirm(T.desc_w_borrar_proyecto_seguro)){await api('/api/descubrir/borrar',{id:P.id});inicio()}},'r'));c.appendChild(z)}

function cliente(c){const s=el('div',null,null,'c');s.appendChild(el('h2',T.desc_w_t_cliente));s.appendChild(el('p',T.desc_w_cliente_ayuda,null,'m'));
 const zona=el('div');s.appendChild(el('button',T.desc_w_enlace_nuevo,async()=>{const r=await api('/api/descubrir/enlace',{id:P.id});const url=location.origin+'/c/'+encodeURIComponent(r.enlace);
  zona.textContent='';zona.appendChild(el('pre',url));const f=el('div',null,null,'fila');
  if(navigator.share)f.appendChild(el('button',T.desc_w_compartir,()=>navigator.share({title:P.proceso,url:url}).catch(()=>{})));
  f.appendChild(el('button','WhatsApp',()=>window.open('https://wa.me/?text='+encodeURIComponent(url))));
  f.appendChild(el('button',T.desc_w_copiar,()=>navigator.clipboard.writeText(url).then(()=>aviso(T.desc_w_copiado))));zona.appendChild(f)},'p'));
 s.appendChild(zona);const activos=P.enlaces.filter(e=>!e.revocado&&e.vence*1000>Date.now()).length;s.appendChild(el('p',T.desc_w_enlaces_activos.replace('%d',activos),null,'m'));
 if(activos)s.appendChild(el('button',T.desc_w_revocar,async()=>{await api('/api/descubrir/enlace',{id:P.id,revocar:true});recargar()},'r'));c.appendChild(s);
 const r=el('div',null,null,'c');r.appendChild(el('h3',T.desc_w_respuestas));P.hallazgos.filter(h=>h.cliente).forEach(h=>r.appendChild(el('div',T['desc_w_v_'+h.cliente.veredicto]+' · '+h.descripcion+(h.cliente.comentario?' — '+h.cliente.comentario:''),null,'m')));c.appendChild(r)}
inicio();
</script></body></html>"""

PAGINA_CLIENTE = """<!doctype html><html lang="%(lang)s"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex"><title>…</title>""" + ESTILO + """</head><body>
<header><h1 id="tit"></h1></header><main id="m"></main><div id="aviso"></div>
<script>
const T=/*T*/{};const E=/*E*/'';const $=id=>document.getElementById(id);
function el(tag,txt,fn,cls){const e=document.createElement(tag);if(txt!=null)e.textContent=txt;if(fn)e.onclick=fn;if(cls)e.className=cls;return e}
function aviso(t){$('aviso').textContent=t;setTimeout(()=>$('aviso').textContent='',3500)}
const B='/api/c/'+encodeURIComponent(E)+'/';
async function cargar(){const r=await fetch(B+'datos');if(!r.ok){$('m').textContent=T.desc_enlace_malo;return}const d=await r.json();
 document.title=d.proceso;$('tit').textContent=d.cliente+' · '+d.proceso;const m=$('m');m.textContent='';m.appendChild(el('p',T.desc_c_ayuda,null,'m'));
 d.hallazgos.forEach(h=>{const s=el('div',null,null,'c');s.appendChild(el('b',T['desc_w_tipo_'+h.tipo]));s.appendChild(el('div',h.descripcion));
  if(h.responsable)s.appendChild(el('div','👤 '+h.responsable,null,'m'));
  if(h.cliente)s.appendChild(el('div',T.desc_c_ya+': '+T['desc_w_v_'+h.cliente.veredicto],null,'m'));
  const com=el('textarea');com.placeholder=T.desc_c_comentario;const f=el('div',null,null,'fila');
  [['confirmo','✓'],['corrijo','✎'],['no_es_asi','✗']].forEach(v=>f.appendChild(el('button',v[1]+' '+T['desc_w_v_'+v[0]],async()=>{
   if(v[0]!=='confirmo'&&!com.value.trim())return aviso(T.desc_c_falta);
   const r=await fetch(B+'responder',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({hallazgo:h.id,veredicto:v[0],comentario:com.value})});
   aviso(r.ok?T.desc_c_gracias:T.desc_w_error);if(r.ok)cargar()},v[0]==='confirmo'?'p':'')));
  s.appendChild(com);s.appendChild(f);m.appendChild(s)})}
cargar();
</script></body></html>"""
