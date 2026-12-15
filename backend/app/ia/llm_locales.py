"""Ollama and LM Studio: inspect the PC and use only fixed loopback APIs."""
import asyncio
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import httpx
from . import diagnostico
from .otros import _instruccion, _validar

MOTORES = {
    "local-ollama": ("Ollama", "ollama", "http://127.0.0.1:11434"),
    "local-lmstudio": ("LM Studio", "lms", "http://127.0.0.1:1234"),
}
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}")
_CUPO = asyncio.Semaphore(1)

def _binario(id):
    _, cmd, _ = MOTORES[id]
    exe = shutil.which(cmd)
    if not exe and os.name == "nt":
        base = Path.home()/".lmstudio"/"bin"/"lms.exe" if cmd=="lms" else Path(os.environ.get("LOCALAPPDATA", ""))/"Programs"/"Ollama"/"ollama.exe"
        if base.is_absolute() and base.is_file(): exe = str(base)
    return exe

def _comando(exe, *args):
    if not exe: return None
    if os.name=="nt" and Path(exe).suffix.lower()!=".exe": return None
    env = {k: os.environ[k] for k in ("PATH","PATHEXT","SYSTEMROOT","SYSTEMDRIVE","WINDIR","COMSPEC","HOME","USERPROFILE","APPDATA","LOCALAPPDATA","TEMP","TMP","XDG_DATA_HOME","XDG_CONFIG_HOME") if k in os.environ}
    env.update(OLLAMA_HOST="http://127.0.0.1:11434", NO_COLOR="1")
    try:
        r = subprocess.run([exe,*args],env=env,cwd=str(Path.home()),stdin=subprocess.DEVNULL,capture_output=True,timeout=7)
        if r.returncode==0 and len(r.stdout)<=2*1024*1024:
            return r.stdout.decode("utf-8","replace").strip()
    except (OSError, subprocess.SubprocessError): pass
    return None

def _json_comando(exe,*args):
    try: return json.loads(_comando(exe,*args) or "null")
    except ValueError: return None

async def _get(id,path):
    try:
        async with httpx.AsyncClient(timeout=3,trust_env=False,follow_redirects=False) as c:
            async with c.stream("GET", MOTORES[id][2]+path) as r:
                if r.status_code!=200: return None
                data=bytearray()
                async for chunk in r.aiter_bytes():
                    if len(data)+len(chunk)>2*1024*1024: return None
                    data.extend(chunk)
                return json.loads(data)
    except (httpx.HTTPError,ValueError): return None

def _local_ollama(r):
    # Remote/cloud models may appear in the installed tag list.
    name=r.get("name") or r.get("model")
    return isinstance(name,str) and ID.fullmatch(name) and not (r.get("remote_host") or r.get("remote_model") or name.endswith(("-cloud",":cloud")) or ":cloud-" in name)

def _fila(id,nombre=None,cargado=False,disponible=False):
    if not isinstance(id,str) or not ID.fullmatch(id): return None
    nombre=nombre if isinstance(nombre,str) and nombre.isprintable() else id
    return {"id":id,"nombre":nombre[:200],"cargado":cargado,"disponible":disponible}

async def consultar(id):
    nombre,_,_=MOTORES[id]
    exe=_binario(id)
    version_task=asyncio.to_thread(_comando,exe,"--version")
    if id=="local-ollama":
        version,tags,ps,ver=await asyncio.gather(version_task,_get(id,"/api/tags"),_get(id,"/api/ps"),_get(id,"/api/version"))
        activo=isinstance(tags,dict) and isinstance(tags.get("models"),list)
        cargados={r.get("name") or r.get("model") for r in (ps or {}).get("models",[]) if isinstance(r,dict)} if isinstance(ps,dict) else set()
        filas=[_fila(r.get("name") or r.get("model"),cargado=(r.get("name") or r.get("model")) in cargados,disponible=True) for r in tags["models"] if isinstance(r,dict) and _local_ollama(r)] if activo else []
        if isinstance(ver,dict) and isinstance(ver.get("version"),str):version=ver["version"]
    else:
        version,disco,ps,remoto,status=await asyncio.gather(version_task,asyncio.to_thread(_json_comando,exe,"ls","--llm","--json"),asyncio.to_thread(_json_comando,exe,"ps","--json"),_get(id,"/v1/models"),asyncio.to_thread(_json_comando,exe,"server","status","--json"))
        activo=isinstance(remoto,dict) and isinstance(remoto.get("data"),list)
        disponibles={r.get("id") for r in remoto["data"] if isinstance(r,dict) and isinstance(r.get("id"),str)} if activo else set()
        cargados=set()
        for r in ps if isinstance(ps,list) else []:
            if isinstance(r,dict):
                cargados.update(v for k in ("identifier","modelKey","id") if isinstance(v:=r.get(k),str))
        filas=[]
        for r in disco if isinstance(disco,list) else []:
            if not isinstance(r,dict) or r.get("type")!="llm":continue
            key=r.get("modelKey")
            filas.append(_fila(key,r.get("displayName"),key in cargados,key in disponibles))
        # If lms is unavailable, the native typed REST catalogue confirms
        # local LLMs. Do not trust arbitrary OpenAI-compatible model IDs.
        if not isinstance(disco,list) and activo:
            native=await _get(id,"/api/v0/models")
            if isinstance(native,dict) and isinstance(native.get("data"),list):
                for r in native["data"]:
                    if isinstance(r,dict) and r.get("type") in ("llm","vlm"):
                        key=r.get("id")
                        filas.append(_fila(key,cargado=r.get("state")=="loaded",disponible=key in disponibles))
        # Include custom loaded identifiers only if the CLI reports the
        # underlying model as an LLM on disk, not an embedding or remote ID.
        disk_keys={r["id"] for r in filas if r}
        for r in ps if isinstance(ps,list) else []:
            if isinstance(r,dict) and r.get("modelKey") in disk_keys:
                key=r.get("identifier")
                if key not in disk_keys and key in disponibles:
                    filas.append(_fila(key,cargado=True,disponible=True))
    rows=list({r["id"]:r for r in filas if r}.values())
    estado="activo" if activo else "apagado" if exe else "no_detectado"
    if id=="local-lmstudio" and not activo and isinstance(status,dict) and status.get("running") is True:
        estado="sin_acceso"
    return {"id":id,"nombre":nombre,"instalado":bool(exe or activo),"activo":activo,
            "version":version[:200] if isinstance(version,str) and version.isprintable() else None,
            "modelos":rows,"estado":estado}

async def listar():
    async def motor(id):
        try:
            return await asyncio.wait_for(consultar(id), timeout=15)
        except Exception:
            return {"id": id, "nombre": MOTORES[id][0], "instalado": False,
                    "activo": False, "version": None, "modelos": [], "estado": "no_verificado"}
    return await asyncio.gather(*(motor(id) for id in MOTORES))

async def catalogo(id):
    d=await consultar(id)
    return [dict(r,**({} if r["disponible"] else {"bloqueo":"Inicia el servidor y habilita el modelo en la aplicación local."})) for r in d["modelos"]], d["activo"]

async def validar(id,modelo):
    if id not in MOTORES or not isinstance(modelo,str) or not ID.fullmatch(modelo):
        raise ValueError("Modelo local inválido.")
    if os.getenv("OPENFORGE_LOCAL")!="1":raise PermissionError("LLM local solo está disponible en este PC.")
    filas,activo=await catalogo(id)
    if not activo or not any(r["id"]==modelo and not r.get("bloqueo") for r in filas):
        raise ValueError("El modelo local no está disponible. Comprueba el servidor y actualiza el catálogo.")
    return modelo

async def estructurado(id,modelo,system,prompt,schema,max_tokens):
    async with _CUPO:
        try:
            await validar(id,modelo)
        except (ValueError, PermissionError) as exc:
            raise diagnostico.ErrorConexion(("modelo",) if isinstance(exc, ValueError) else ("autenticacion",)) from None
        mensajes=[{"role":"system","content":system},{"role":"user","content":prompt+_instruccion(schema)}]
        cuerpo={"model":modelo,"messages":mensajes,"stream":False}
        base=MOTORES[id][2]
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(180,connect=3),trust_env=False,follow_redirects=False) as c:
                if id=="local-ollama":
                    # /show verifies the selected tag is local and text-generating.
                    show=await c.post(base+"/api/show",json={"model":modelo})
                    show.raise_for_status()
                    info=show.json()
                    if info.get("remote_host") or info.get("remote_model") or (isinstance(info.get("capabilities"),list) and "completion" not in info["capabilities"]):
                        raise diagnostico.ErrorConexion(("modelo",))
                    cuerpo.update(format=schema.model_json_schema(),options={"num_predict":max_tokens})
                    r=await c.post(base+"/api/chat",json=cuerpo)
                else:
                    cuerpo.update(max_tokens=max_tokens,response_format={"type":"json_schema","json_schema":{"name":"respuesta","schema":schema.model_json_schema(),"strict":True}})
                    r=await c.post(base+"/v1/chat/completions",json=cuerpo)
                r.raise_for_status()
                d=r.json()
            if id=="local-ollama":
                if d.get("model")!=modelo: raise diagnostico.ErrorConexion(("modelo",))
                return _validar(schema,d["message"]["content"]),int(d.get("prompt_eval_count") or 0),int(d.get("eval_count") or 0)
            if d.get("model")!=modelo: raise RuntimeError("El motor devolvió otro modelo.")
            uso=d.get("usage") or {}
            return _validar(schema,d["choices"][0]["message"]["content"]),int(uso.get("prompt_tokens") or 0),int(uso.get("completion_tokens") or 0)
        except (httpx.HTTPError,KeyError,IndexError,TypeError,ValueError):
            raise RuntimeError("El LLM local no devolvió una respuesta válida.") from None
