"""Read the installed CLI itself. No public catalogue substitution.

Only documented read-only list commands or ACP initialize/session/new.
No prompt, login, permission grant, installer or credential extraction.
"""
import asyncio
import json
import os
import re
import tempfile
from .catalogo_cli import ejecutable,path_vigente,huella_binario
from .subprocesos import ejecutar
from .acp_catalogo import sesion,normalizar

ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/~@+#-]{0,199}")
ACP={
    "opencode":("acp","--pure"),
    "gemini":("--acp",),
    "qwen":("--acp","--safe-mode"),
    "kimi":("acp",),
    "copilot":("--acp","--stdio"),
    "grok":("agent","stdio"),
}
LISTAR={
    "opencode":("models","--pure"),
    "cursor":("models",),
    "kiro":("chat","--list-models","--format","json"),
    "auggie":("model","list","--json"),
    "aider":("--list-models","","--no-check-update","--no-git"),
}

def entorno():
    # Allow native CLI config paths, not arbitrary inherited API secrets.
    env={k:os.environ[k] for k in ("SYSTEMROOT","SYSTEMDRIVE","WINDIR","COMSPEC","TEMP","TMP","PATH","PATHEXT","HOME","USERPROFILE","APPDATA","LOCALAPPDATA","XDG_CONFIG_HOME","XDG_DATA_HOME","XDG_CACHE_HOME") if k in os.environ}
    env["PATH"]=path_vigente()
    env.update(OPENCODE_DISABLE_AUTOUPDATE="true",AUGMENT_DISABLE_AUTO_UPDATE="true",NO_COLOR="1",CI="1")
    return env

def _filas(rows):
    if not isinstance(rows,list) or not rows or len(rows)>6000:
        raise ValueError("Formato de modelos no reconocido.")
    out={}
    for row in rows:
        if isinstance(row,str):id=nombre=row
        elif isinstance(row,dict):
            id=row.get("id") or row.get("modelId") or row.get("model") or row.get("value")
            nombre=row.get("displayName") or row.get("name") or id
        else:raise ValueError("Fila de modelos inválida.")
        if not isinstance(id,str) or not ID.fullmatch(id):raise ValueError("ID de modelo inválido.")
        if not isinstance(nombre,str) or not nombre.isprintable() or len(nombre)>200:nombre=id
        out[id]={"id":id,"nombre":nombre}
    return list(out.values())

def _parse(id,raw):
    texto=raw.decode("utf-8").strip()
    if id in ("kiro","auggie"):
        d=json.loads(texto)
        if isinstance(d,dict):d=d.get("models") or d.get("data") or d.get("items")
        return _filas(d)
    if id=="opencode":
        ids=[line.strip() for line in texto.splitlines() if line.strip()]
        if any("/" not in x for x in ids):raise ValueError("Formato de modelos no reconocido.")
        return _filas(ids)
    if id=="aider":
        # Aider prints a heading followed by "- model-id" entries.
        if "models which match" not in texto.lower():raise ValueError("Listado Aider no reconocido.")
        return _filas(re.findall(r"(?m)^\s*-\s+([A-Za-z0-9][A-Za-z0-9._:/~@+#-]{0,199})\s*$",texto))
    if id=="cursor":
        # Accept only an explicit list heading and model IDs, not help text.
        if not re.search(r"(?im)^\s*(?:available|supported) models\s*:",texto):raise ValueError("Listado Cursor no reconocido.")
        rows=re.findall(r"(?m)^\s*[-*]\s+([A-Za-z0-9][A-Za-z0-9._:/~@+#-]{0,199})(?:\s+-\s+[^\r\n]+)?\s*$",texto)
        return _filas(rows)
    raise ValueError("Comando no integrado.")

async def _listar(id,exe,env,cwd):
    # All arguments are constants; no user-supplied command strings.
    p=await asyncio.create_subprocess_exec(exe,*LISTAR[id],env=env,cwd=cwd,stdin=asyncio.subprocess.DEVNULL,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
    try:
        out,_=await asyncio.wait_for(p.communicate(),25)
        if p.returncode or len(out)>2*1024*1024:raise RuntimeError("La CLI no respondió.")
        return _parse(id,out)
    finally:
        if p.returncode is None:p.kill();await p.wait()

async def _consultar(id,exe):
    env=entorno()
    if id=="opencode":env["OPENCODE_CONFIG_CONTENT"]='{"permission":"deny"}'
    with tempfile.TemporaryDirectory(prefix="openmeld-modelos-",ignore_cleanup_errors=True) as d:
        if id in ACP:
            try:
                datos=await sesion([exe,*ACP[id]],env,d)
                rows=normalizar(datos,permitir_alias=True)
                if rows:
                    return [{"id":r["id"],"nombre":r["nombre"]} for r in rows],"ACP"
            except (OSError,ValueError,RuntimeError,asyncio.TimeoutError):
                pass
        if id in LISTAR:return await _listar(id,exe,env,d),"comando"
    raise RuntimeError("La CLI no expuso un selector.")

async def consultar(id):
    exe=ejecutable(id)
    firma=huella_binario(id)
    base={"modelos":[],"seleccionable":False,"fuente":"CLI local (PATH)"}
    if not exe:return dict(base,estado="no_instalada")
    if id in ("codex","antigravity"):return dict(base,estado="conectar")
    if id not in ACP and id not in LISTAR:return dict(base,estado="no_expuesto")
    try:
        rows,origen=await ejecutar(lambda:_consultar(id,exe))
        if ejecutable(id)!=exe or huella_binario(id)!=firma:return dict(base,estado="no_disponible")
        return dict(base,estado="listado",modelos=rows,origen=origen)
    except (OSError,ValueError,RuntimeError,asyncio.TimeoutError):
        return dict(base,estado="no_disponible")
