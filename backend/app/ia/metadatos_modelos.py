"""Optional public Models.dev enrichment. Never authorizes or adds a model.

The only outbound destination is a fixed public HTTPS URL, without headers
containing credentials, cookies, session IDs or requested model identifiers.
The v1 schema is used deliberately; unknown fields are ignored.
"""
import asyncio
import json
import re
import time

import httpx

URL = "https://models.dev/api.json"
TTL = 12 * 3600
MAX_BYTES = 16 * 1024 * 1024
PROVEEDORES = {
    "openai": "openai", "claude": "anthropic", "gemini": "google",
    "openrouter": "openrouter", "deepseek": "deepseek", "groq": "groq",
    "mistral": "mistral", "xai": "xai", "together": "togetherai",
}
_cache = {}
_hasta = 0.0
_actualizado = None
_lock = asyncio.Lock()
_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}")
_FECHA = re.compile(r"[0-9]{4}(?:-[0-9]{2}){1,2}")
_MODALIDADES = {"text", "image", "audio", "video", "pdf"}

def normalizar(datos):
    if not isinstance(datos,dict):
        raise ValueError("Formato publico desconocido")
    resultado={}
    for proveedor, public_id in PROVEEDORES.items():
        p=datos.get(public_id)
        if not isinstance(p,dict) or not isinstance(p.get("models"),dict):
            continue
        rows={}
        for id, r in p["models"].items():
            if len(rows)>=3000: break
            if not isinstance(id,str) or not _ID.fullmatch(id) or not isinstance(r,dict) or r.get("id",id)!=id:
                continue
            f={}
            for k in ("reasoning","tool_call","structured_output","attachment"):
                if type(r.get(k)) is bool: f[k]=r[k]
            for k in ("release_date","last_updated"):
                if isinstance(r.get(k),str) and _FECHA.fullmatch(r[k]): f[k]=r[k]
            modalidades=r.get("modalities")
            if isinstance(modalidades,dict):
                for k in ("input","output"):
                    if isinstance(modalidades.get(k),list):
                        f[k]=[m for m in modalidades[k] if isinstance(m,str) and m in _MODALIDADES]
            limites=r.get("limit")
            if isinstance(limites,dict):
                for k in ("context","output"):
                    n=limites.get(k)
                    if type(n) is int and 0<n<=100_000_000: f[k+"_tokens"]=n
            if f: rows[id]=f
        resultado[proveedor]=rows
    if not resultado: raise ValueError("Catalogo publico no reconocido")
    return resultado

async def _descargar():
    # Stream decoded bytes with a hard cap; do not follow redirects or inherit
    # ambient proxy/auth configuration. No cookies or headers from caller.
    async with httpx.AsyncClient(timeout=8,follow_redirects=False,trust_env=False) as client:
        async with client.stream("GET",URL,headers={"Accept":"application/json"}) as r:
            if r.status_code!=200: raise RuntimeError("Metadatos no disponibles")
            data=bytearray()
            async for chunk in r.aiter_bytes():
                if len(data)+len(chunk)>MAX_BYTES: raise ValueError("Limite de metadatos")
                data.extend(chunk)
    return normalizar(json.loads(data))

async def consultar(proveedor, ids):
    global _cache,_hasta,_actualizado
    if proveedor not in PROVEEDORES or not ids:
        return {"fuente":"Models.dev","estado":"sin_coincidencias","modelos":{}}
    async with _lock:
        if time.monotonic()>=_hasta:
            try:
                _cache=await asyncio.wait_for(_descargar(),10)
                _actualizado=time.time()
                _hasta=time.monotonic()+TTL
            except Exception:
                _hasta=time.monotonic()+300
        rows=_cache.get(proveedor,{})
        # Join only exact IDs already listed by the authorized source.
        metadatos={id:dict(rows[id]) for id in ids if id in rows}
        vigente=bool(_actualizado and time.time()-_actualizado<TTL)
        return {"fuente":"Models.dev","estado":"publico" if vigente else "no_actualizado" if _cache else "no_disponible",
                "actualizado_en":_actualizado,"modelos":metadatos}
