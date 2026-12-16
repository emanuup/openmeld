"""Authorized catalogue snapshots, not a promise of inference entitlement.

Public metadata must never create selectable models. CLI provenance is unknown
unless its official protocol explicitly reports it. API snapshots are scoped to
a credential revision; no secret or identity is used as a cache key.
"""
import asyncio
import copy
import re
import time
from datetime import datetime, timezone

import httpx
from . import claves
from .proveedores import CLIS

ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}")
URLS = {
    "openai":"https://api.openai.com/v1/models",
    "claude":"https://api.anthropic.com/v1/models",
    "gemini":"https://generativelanguage.googleapis.com/v1beta/models",
    "openrouter":"https://openrouter.ai/api/v1/models",
    "deepseek":"https://api.deepseek.com/models",
    "groq":"https://api.groq.com/openai/v1/models",
    "mistral":"https://api.mistral.ai/v1/models",
    "xai":"https://api.x.ai/v1/models",
    "together":"https://api.together.xyz/v1/models",
}
# Only known non-chat naming conventions, when explicit capabilities are absent.
NO_TEXTO = re.compile(r"^(?:text-embedding-|whisper-|tts-|dall-e-|gpt-image-|omni-moderation-|text-moderation-|imagen-|veo-)",re.I)
_CACHE = {}
_EN_CURSO = {}
_CUPO_API = asyncio.Semaphore(2)
_CUPO_CLI = asyncio.Semaphore(2)
TTL = 300
MAX_CACHE = 128

class CatalogoError(RuntimeError):
    def __init__(self, codigo, espera=30):
        super().__init__(codigo)
        self.codigo = codigo
        self.espera = espera

def fila(id, nombre=None, **extras):
    if not isinstance(id,str) or not ID.fullmatch(id):
        return None
    nombre="".join(c for c in nombre if c.isprintable())[:200] if isinstance(nombre,str) else id
    return {"id":id,"nombre":nombre or id,**extras}

def normalizar_api(proveedor, datos):
    rows=datos if isinstance(datos,list) else datos.get("models" if proveedor=="gemini" else "data") if isinstance(datos,dict) else None
    if not isinstance(rows,list) or len(rows)>3000:
        raise CatalogoError("formato_no_confirmado")
    result=[]
    for r in rows:
        if not isinstance(r,dict): raise CatalogoError("formato_no_confirmado")
        id=r.get("name","").removeprefix("models/") if proveedor=="gemini" and isinstance(r.get("name"),str) else r.get("id")
        if not isinstance(id,str): raise CatalogoError("formato_no_confirmado")
        if r.get("lifecycle")=="retired": continue
        modalidades=r.get("output_modalities")
        if isinstance(modalidades,list) and "text" not in modalidades: continue
        if modalidades is None and NO_TEXTO.search(id): continue
        if proveedor=="gemini" and "generateContent" not in r.get("supportedGenerationMethods",[]): continue
        if proveedor=="openrouter":
            arch=r.get("architecture") or {}
            if arch.get("output_modalities") and "text" not in arch["output_modalities"]: continue
            if r.get("supported_parameters") is not None and "response_format" not in r["supported_parameters"]: continue
        if proveedor=="together" and r.get("type") not in (None,"chat","language"): continue
        if proveedor=="mistral" and (r.get("capabilities") or {}).get("completion_chat") is False: continue
        if proveedor=="groq" and r.get("active") is False: continue
        f=fila(id,r.get("display_name") or r.get("displayName") or r.get("name"))
        if f: result.append(f)
    return result

async def listar_api(cred):
    proveedor=cred.proveedor
    headers={"Authorization":"Bearer "+cred.clave}
    if proveedor=="claude": headers={"x-api-key":cred.clave,"anthropic-version":"2023-06-01"}
    if proveedor=="gemini": headers={"x-goog-api-key":cred.clave}
    filas=[]
    vistos=set()
    params={"limit":100} if proveedor=="claude" else {"pageSize":100} if proveedor=="gemini" else {}
    async with httpx.AsyncClient(timeout=12,follow_redirects=False) as client:
        for _ in range(10):
            r=await client.get(URLS[proveedor],headers=headers,params=params)
            if r.status_code==429:
                try: espera=max(30,min(600,int(r.headers.get("Retry-After","60"))))
                except ValueError: espera=60
                raise CatalogoError("limite_consultas",espera)
            if r.status_code in (401,403): raise CatalogoError("sin_permiso")
            if r.status_code!=200 or len(r.content)>8_000_000: raise CatalogoError("respuesta_no_disponible")
            data=r.json()
            filas.extend(normalizar_api(proveedor,data))
            cursor=None
            if proveedor=="gemini" and isinstance(data,dict) and data.get("nextPageToken"):
                cursor=data["nextPageToken"]
                params["pageToken"]=cursor
            elif proveedor=="claude" and isinstance(data,dict) and data.get("has_more"):
                cursor=data.get("last_id")
                if not cursor: raise CatalogoError("catalogo_incompleto")
                params["after_id"]=cursor
            else: return filas
            if not isinstance(cursor,str) or cursor in vistos or len(cursor)>4096:
                raise CatalogoError("catalogo_incompleto")
            vistos.add(cursor)
    raise CatalogoError("catalogo_incompleto")

def _ahora():
    return datetime.now(timezone.utc).isoformat()

def _snapshot(filas,actual,fuente,estado,origen,**extras):
    unique={f["id"]:dict(f,disponibilidad="listado" if estado=="listado" else "no_confirmado") for f in filas if f}
    return {"modelos":list(unique.values()),"actual":actual,"fuente":fuente,"estado":estado,
            "origen":origen,"consultado_en":_ahora(),"completo":estado=="listado",
            "actual_listado":actual in unique if actual and estado=="listado" else None,**extras}

def invalidar(sid,conexion):
    for k in list(_CACHE):
        if k[:2]==(sid,conexion): _CACHE.pop(k,None)
    # Running calls cannot publish after a credential change (revision checked).

async def _consultar_api(sid,conexion,c,k):
    previo=_CACHE.get(k)
    try:
        async with _CUPO_API:
            filas=await asyncio.wait_for(listar_api(c),18)
        if claves.obtener(sid,c.proveedor) is not c or c.revision!=k[2]:
            raise PermissionError("La conexión cambió.")
        # A prior successful inference is not current entitlement. Only annotate
        # the configured model if it is present in the current response.
        for f in filas:
            if f["id"]==c.modelo: f["verificado"]=True
        datos=_snapshot(filas,c.modelo,"API oficial","listado","endpoint_https")
        espera=TTL
    except PermissionError:
        raise
    except Exception as exc:
        if claves.obtener(sid,c.proveedor) is not c or c.revision!=k[2]: raise PermissionError("La conexión cambió.") from None
        codigo=exc.codigo if isinstance(exc,CatalogoError) else "consulta_fallida"
        espera=exc.espera if isinstance(exc,CatalogoError) else 30
        # No stale row may be selected or validated. Do not synthesize defaults.
        filas=[] if codigo=="sin_permiso" or not previo else previo[1]["modelos"]
        filas=[dict(f,bloqueo="Disponibilidad actual sin confirmar.",verificado=False) for f in filas]
        datos=_snapshot(filas,c.modelo,"API oficial","no_disponible","endpoint_https",
                        error=codigo,ultima_respuesta_correcta=previo[1].get("ultima_respuesta_correcta",previo[1].get("consultado_en")) if previo else None)
    if len(_CACHE)>=MAX_CACHE and k not in _CACHE:
        _CACHE.pop(next(iter(_CACHE)),None)
    _CACHE[k]=(time.monotonic()+espera,datos)
    return datos

async def consultar(sid, conexion, forzar=True, revision_esperada=None):
    from . import llm_locales
    if conexion in llm_locales.MOTORES:
        if not claves.habilitado(): raise PermissionError("LLM local no disponible.")
        filas,activo=await llm_locales.catalogo(conexion)
        return _snapshot(filas,None,"Servidor LLM local","listado" if activo else "no_disponible","loopback")
    if conexion.startswith("api-"):
        c=claves.obtener(sid,conexion[4:])
        if not c: raise PermissionError("Conecta primero tu cuenta API.")
        if revision_esperada is not None and c.revision != revision_esperada:
            raise PermissionError("La autorización API cambió.")
        k=(sid,conexion,c.revision)
        cached=_CACHE.get(k)
        if cached and cached[0]>time.monotonic() and (not forzar or cached[1]["estado"]!="listado"):
            return copy.deepcopy(cached[1])
        tarea=_EN_CURSO.get(k)
        if tarea is None:
            tarea=asyncio.create_task(_consultar_api(sid,conexion,c,k))
            _EN_CURSO[k]=tarea
            def finalizar(t):
                if _EN_CURSO.get(k) is t: _EN_CURSO.pop(k,None)
                if not t.cancelled(): t.exception()
            tarea.add_done_callback(finalizar)
        return copy.deepcopy(await asyncio.shield(tarea))
    from .proveedores.catalogo_cli import huella_binario
    firma=huella_binario(conexion)
    p=CLIS.get(conexion)
    if not p or not await p.conectado(sid): raise PermissionError("Conecta primero la CLI.")
    # No reusable CLI cache until the adapter can pin the exact account/workspace.
    # Native consent is checked before and after listing. No raw identity enters
    # the model snapshot. Legacy adapters that expose no identity remain blocked.
    try:
        revision=await asyncio.wait_for(p.revision_conexion(sid),35)
    except Exception:
        revision=None
    if not revision or (revision_esperada is not None and revision!=revision_esperada):
        raise PermissionError("La identidad CLI no se pudo confirmar. Revisa la autorización.")
    actual=None
    try:
        async with _CUPO_CLI:
            try:
                data=await asyncio.wait_for(p.modelos(sid),35)
            except (asyncio.TimeoutError, OSError, RuntimeError):
                await asyncio.sleep(1)
                data=await asyncio.wait_for(p.modelos(sid),35)
        if data is None:
            return _snapshot([],None,"CLI oficial","no_expuesto","no_informado")
        if not isinstance(data,list): raise CatalogoError("formato_no_confirmado")
        filas=[]
        for r in data:
            if not isinstance(r,dict): raise CatalogoError("formato_no_confirmado")
            if r.get("hidden"): continue
            f=fila(r.get("model") or r.get("id"),r.get("displayName") or r.get("nombre"))
            if not f: raise CatalogoError("formato_no_confirmado")
            if r.get("isDefault"): actual=f["id"]
            # Capability metadata is descriptive, not a security authorization.
            for campo in ("inputModalities","supportedReasoningEfforts","defaultReasoningEffort"):
                if isinstance(r.get(campo),(list,str)): f[campo]=r[campo]
            bloqueo=p.bloqueo_modelo(f["id"])
            if bloqueo: f["bloqueo"]=bloqueo
            filas.append(f)
        # A catalogue's recommended default is not necessarily the configured
        # model. Do not silently substitute it for the user's preference.
        recomendado=actual
        configurados=[r["id"] for r in data if isinstance(r,dict) and r.get("isConfigured") and isinstance(r.get("id"),str)]
        if len(configurados)>1: raise CatalogoError("modelo_configurado_ambiguo")
        actual=configurados[0] if configurados else await p.modelo_configurado(sid)
        rev_post = await asyncio.wait_for(p.revision_conexion(sid),35)
        if rev_post is None:
            await asyncio.sleep(1)
            rev_post = await asyncio.wait_for(p.revision_conexion(sid),35)
        if rev_post is None:
            raise ValueError("No se pudo reconfirmar la identidad CLI.")
        if rev_post!=revision or huella_binario(conexion)!=firma:
            raise PermissionError("La autorización CLI cambió durante la consulta.")
        return _snapshot(filas,actual,"CLI oficial","listado","no_informado",recomendado=recomendado)
    except PermissionError:
        raise
    except Exception:
        return _snapshot([],None,"CLI oficial","no_disponible","no_informado",error="consulta_fallida")

async def validar(sid, conexion, modelo, forzar=True, revision_esperada=None):
    from . import llm_locales
    if conexion in llm_locales.MOTORES:
        return await llm_locales.validar(conexion,modelo)
    if not isinstance(modelo,str) or not ID.fullmatch(modelo): raise ValueError("Modelo inválido.")
    datos=await consultar(sid,conexion,forzar=forzar,revision_esperada=revision_esperada)
    if datos["estado"]!="listado": raise ValueError("No se pudo confirmar el catálogo actual. Actualiza la conexión.")
    f=next((f for f in datos["modelos"] if f["id"]==modelo),None)
    if not f: raise ValueError("Ese modelo no está confirmado en el catálogo de esta conexión.")
    if f.get("bloqueo"): raise ValueError(f["bloqueo"])
    return modelo
