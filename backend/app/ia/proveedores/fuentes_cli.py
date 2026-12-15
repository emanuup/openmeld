"""Fixed official release feeds, independent of account or model discovery."""
import json
import platform
import re
import httpx

AGY_BASE="https://antigravity-cli-auto-updater-974169037036.us-central1.run.app"
KIRO_BASE="https://prod.download.cli.kiro.dev/stable/latest/manifest.json"
GROK_FEED="https://x.ai/cli/unified/latest-windows"
_GROK_FALLBACK="https://storage.googleapis.com/grok-build-public-artifacts/cli/unified/latest-windows"
_VERSION=re.compile(r"(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})\.(?:0|[1-9][0-9]{0,8})")

def _version(v):
    if not isinstance(v,str) or not _VERSION.fullmatch(v): raise ValueError("Versión estable no confirmada.")
    return v

def plataforma():
    a=platform.machine().lower()
    if a in ("amd64","x86_64"): return "windows_amd64","x64"
    if a in ("arm64","aarch64"): return "windows_arm64","arm64"
    raise ValueError("Arquitectura no compatible.")

async def _publico(url,limite=2*1024*1024):
    async with httpx.AsyncClient(timeout=8,trust_env=False,follow_redirects=False) as c:
        async with c.stream("GET",url) as r:
            if r.status_code!=200: raise RuntimeError("Fuente oficial no disponible.")
            raw=bytearray()
            async for chunk in r.aiter_bytes():
                if len(raw)+len(chunk)>limite: raise ValueError("Respuesta demasiado grande.")
                raw.extend(chunk)
    return raw

async def antigravity():
    plat,arch=plataforma()
    data=json.loads(await _publico(AGY_BASE+"/manifests/"+plat+".json"))
    if not isinstance(data,dict): raise ValueError("Manifiesto inválido.")
    version=_version(data.get("version"))
    url=data.get("url")
    pattern=r"https://storage\.googleapis\.com/antigravity-public/antigravity-cli/"+re.escape(version)+r"-[0-9]{1,24}/windows-"+arch+r"/cli_windows_"+arch+r"\.exe"
    digest=data.get("sha512")
    if not isinstance(url,str) or not re.fullmatch(pattern,url) or not isinstance(digest,str) or not re.fullmatch(r"[a-fA-F0-9]{128}",digest):
        raise ValueError("Artefacto Antigravity no confirmado.")
    return version,url,bytes.fromhex(digest)

async def kiro():
    data=json.loads(await _publico(KIRO_BASE))
    if not isinstance(data,dict) or not isinstance(data.get("packages"),list): raise ValueError("Manifiesto Kiro inválido.")
    version=_version(data.get("version"))
    # The official Windows installer is an MSI, not a portable binary.
    if not any(isinstance(p,dict) and p.get("os")=="windows" and p.get("channel")=="stable" and p.get("fileType")=="msi" for p in data["packages"]):
        raise ValueError("No se confirmó una publicación Windows estable.")
    return version

async def grok():
    try: raw=await _publico(GROK_FEED,128)
    except RuntimeError: raw=await _publico(_GROK_FALLBACK,128)
    return _version(raw.decode("ascii").strip())

async def estable(id):
    if id=="antigravity":
        v,_,_=await antigravity();return v,"Manifiesto oficial Google","antigravity-cli"
    if id=="kiro":
        return await kiro(),"Manifiesto estable Kiro","kiro-cli"
    if id in ("grok","cursor"):
        return await grok(),"Canal Windows unificado oficial","grok-unified"
    return None,None,None
