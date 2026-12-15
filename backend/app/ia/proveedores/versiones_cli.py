"""Read-only stable release monitor for the entire CLI registry.

Release discovery is not execution qualification. Never install a package,
run an installer, send account metadata, or execute an unreviewed shim here.
"""
import asyncio
import json
import os
import re
import subprocess
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

import httpx

from .catalogo_cli import CATALOGO_CLI, instalado, localizar, ejecutable, path_vigente, huella_binario, resolver

TTL = 30 * 60
REINTENTO = 5 * 60
MAX_BYTES = 2 * 1024 * 1024
_VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})")
# Published official package names, not user-provided URLs or arbitrary npm tags.
NPM = {
    "codex": "@openai/codex",
    "claude": "@anthropic-ai/claude-code",
    "gemini": "@google/gemini-cli",
    "copilot": "@github/copilot",
    "opencode": "@opencode/cli",
    "qwen": "@qwen-code/qwen-code",
    "kimi": "@moonshot-ai/kimi-code",
    "auggie": "@augmentcode/auggie",
}
PYPI = {"aider": "aider-chat"}
# The original OpenCode npm package stays on the v1 channel.
LEGACY_NPM = {"opencode": "opencode-ai"}
# Anthropic explicitly publishes a slower stable channel.
TAGS = {"claude": "stable"}
GUIAS = {
    "antigravity":"https://antigravity.google/docs/cli/reference/",
    "kiro":"https://kiro.dev/docs/cli/reference/cli-commands/",
    "cursor":"https://docs.grok.com/build/whats-new",
    "grok":"https://docs.grok.com/build/overview",
}
_cache = {}
_locks = {id:asyncio.Lock() for id in CATALOGO_CLI}
_cupo = asyncio.Semaphore(3)

def _version(value):
    return value if isinstance(value,str) and _VERSION.fullmatch(value) else None

def _orden(v):
    return tuple(int(x) for x in v.split("."))

def _manifest_npm(paquete):
    # Read package metadata only, never import package code or npmrc.
    if os.name != "nt" or not os.getenv("APPDATA"):
        return None
    root=Path(os.environ["APPDATA"])/"npm"/"node_modules"
    p=root.joinpath(*paquete.split("/"),"package.json")
    try:
        if not p.is_file() or p.stat().st_size>MAX_BYTES: return None
        d=json.loads(p.read_text(encoding="utf-8"))
        if isinstance(d,dict) and d.get("name")==paquete:
            return _version(d.get("version"))
    except (OSError, ValueError, UnicodeError):
        pass
    return None

def version_instalada(id):
    """Reported local package version, not a proof of executable provenance."""
    if not instalado(id):
        return None,None,None
    # Query the executable that PATH actually resolves, not a duplicate or
    # an unrelated npm manifest. Only fixed version arguments, no prompt.
    exe=ejecutable(id)
    if exe:
        try:
            with tempfile.TemporaryDirectory() as d:
                env={k:os.environ[k] for k in ("SYSTEMROOT","SYSTEMDRIVE","WINDIR","COMSPEC","TEMP","TMP","PATH","PATHEXT") if k in os.environ}
                env["PATH"]=path_vigente()
                env.update(HOME=d,USERPROFILE=d,APPDATA=d,LOCALAPPDATA=d,AGY_CLI_DISABLE_AUTO_UPDATE="true",OPENCODE_DISABLE_AUTOUPDATE="true",NO_COLOR="1")
                r=subprocess.run([exe,"--version"],env=env,cwd=d,stdin=subprocess.DEVNULL,capture_output=True,timeout=8)
                texto=r.stdout.decode("utf-8","replace").strip()
                if r.returncode==0 and len(texto)<512:
                    m=re.search(r"(?<![0-9.])([0-9]+\.[0-9]+\.[0-9]+)(?![0-9A-Za-z.-])",texto)
                    if m and _version(m.group(1)):
                        paquete=NPM.get(id)
                        anterior=LEGACY_NPM.get(id)
                        if anterior and _manifest_npm(anterior)==m.group(1):paquete=anterior
                        return m.group(1),paquete,"binario_path" if resolver(id)[1]=="path" else "ubicacion_oficial"
        except (OSError,subprocess.SubprocessError):
            pass
    # No manifest fallback: report unknown when the actual executable fails.
    return None,None,None

async def _json(url):
    # Fixed public endpoints. No inherited proxy credentials, cookies, or account.
    async with httpx.AsyncClient(timeout=8,trust_env=False,follow_redirects=False) as c:
        async with c.stream("GET",url,headers={"Accept":"application/json"}) as r:
            if r.status_code!=200: raise RuntimeError("Registro no disponible")
            data=bytearray()
            async for chunk in r.aiter_bytes():
                if len(data)+len(chunk)>MAX_BYTES: raise ValueError("Respuesta demasiado grande")
                data.extend(chunk)
    return json.loads(data)

async def _estable(id):
    if id in NPM:
        name=NPM[id]
        tag=TAGS.get(id,"latest")
        data=await _json("https://registry.npmjs.org/"+quote(name,safe="")+"/"+tag)
        if not isinstance(data,dict) or data.get("name")!=name or data.get("deprecated"):
            raise ValueError("Paquete no confirmado")
        v=_version(data.get("version"))
        if not v: raise ValueError("Canal no estable")
        return v,"npm "+tag,name
    if id in PYPI:
        name=PYPI[id]
        data=await _json("https://pypi.org/pypi/"+name+"/json")
        info=data.get("info",{}) if isinstance(data,dict) else {}
        v=_version(info.get("version"))
        if info.get("name")!=name or not v: raise ValueError("Publicación no confirmada")
        files=data.get("urls")
        if not isinstance(files,list) or not any(isinstance(x,dict) and x.get("yanked") is False for x in files):
            raise ValueError("Publicación retirada")
        return v,"PyPI",name
    from . import fuentes_cli
    return await fuentes_cli.estable(id)

async def _publicacion(id,forzar=False):
    # At most one fetch per provider and interval even across browser tabs.
    # A forced check cannot bypass a failed registry's retry interval.
    async with _locks[id]:
        prev=_cache.get(id)
        now=time.monotonic()
        if prev and prev[0]>now and (not forzar or prev[1]["estado"]=="error" or now-prev[2]<60):
            return dict(prev[1])
        try:
            async with _cupo:
                v,fuente,paquete=await asyncio.wait_for(_estable(id),10)
            row={"estable":v,"fuente":fuente,"paquete_estable":paquete,
                 "estado":"consultado" if v else "fuente_no_integrada",
                 "consultado_en":datetime.now(timezone.utc).isoformat()}
            espera=TTL
        except Exception:
            row={"estable":None,"fuente":None,"paquete_estable":NPM.get(id) or PYPI.get(id),
                 "estado":"error","consultado_en":datetime.now(timezone.utc).isoformat()}
            espera=REINTENTO
        _cache[id]=(time.monotonic()+espera,row,time.monotonic())
        return dict(row)

async def consultar(id,forzar=False):
    if id not in CATALOGO_CLI: raise ValueError("CLI desconocida")
    presente=instalado(id)
    firma=huella_binario(id) if presente else None
    version,paquete,fuente_local=await asyncio.to_thread(version_instalada,id) if presente else (None,None,None)
    if presente and huella_binario(id)!=firma:
        presente=instalado(id); firma=huella_binario(id) if presente else None
        version,paquete,fuente_local=await asyncio.to_thread(version_instalada,id) if presente else (None,None,None)
        if presente and huella_binario(id)!=firma: version,paquete,fuente_local=None,None,None
    pub=await _publicacion(id,forzar)
    latest=pub["estable"]
    if not presente:
        estado="no_instalada"
    elif not latest:
        estado="fuente_no_integrada" if pub["estado"]=="fuente_no_integrada" else "error"
    elif id=="cursor":
        # Cursor legacy and Grok unified are distinct distributions.
        estado="migracion"
    elif not version:
        estado="version_local_no_confirmada"
    elif paquete and paquete!=pub["paquete_estable"]:
        estado="migracion"
    elif _orden(version)<_orden(latest):
        estado="actualizacion_disponible"
    elif version==latest:
        estado="al_dia"
    else:
        estado="version_posterior"
    # The user's installed executable is the sole active version.
    return {"id":id,"instalada":presente,"version_instalada":version,"paquete_instalado":paquete,
            "fuente_local":fuente_local,"huella_binario":firma,"version_estable":latest,"paquete_estable":pub["paquete_estable"],
            "fuente":pub["fuente"],"estado":estado,"estado_publicacion":pub["estado"],"consultado_en":pub["consultado_en"],
            "guia":GUIAS.get(id,CATALOGO_CLI[id]["url_instalacion"]),"modo":"path"}

async def consultar_catalogo(forzar=False):
    # The UI can display stable versions before installation. Shared cache and
    # concurrency limit keep this read-only query bounded.
    return await asyncio.gather(*(consultar(id,forzar) for id in CATALOGO_CLI))

async def consultar_instaladas(forzar=False):
    # Uninstalled CLIs remain listed, but no repeated network traffic for them.
    async def item(id):
        if instalado(id): return await consultar(id,forzar)
        return {"id":id,"instalada":False,"estado":"no_instalada","version_instalada":None,
                "version_estable":None,
                "guia":GUIAS.get(id,CATALOGO_CLI[id]["url_instalacion"])}
    return await asyncio.gather(*(item(id) for id in CATALOGO_CLI))
