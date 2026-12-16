"""Additional fail-closed supply-chain checks for locked npm projects.

GuardDog static local scans are offline and do not execute the target.
OpenSSF MAL advisories are queried through OSV with package/version only.
"""
import asyncio
import json
import re
import secrets
from urllib.parse import unquote, urlsplit
import httpx

IMAGEN = "ghcr.io/datadog/guarddog@sha256:3dbc783f65f508b95222101cb2cd84d1d5f3e3675e42d6f1329bb9b8a99c8998"
OSV = "https://api.osv.dev/v1/querybatch"
_NOMBRE = re.compile(r"(?:@[a-z0-9][a-z0-9._~-]*/)?[a-z0-9][a-z0-9._~-]*")
_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?")
_MAL = re.compile(r"MAL-\d{4}-\d+")

def prueba(nombre, estado, detalle):
    return {"nombre":nombre,"estado":estado,"detalle":detalle}

def paquetes(lock):
    """Identify real registry packages, including alias and nested lock entries."""
    if lock.get("lockfileVersion") not in (2,3) or not isinstance(lock.get("packages"),dict) or "" not in lock["packages"]:
        raise ValueError("Lock inválido")
    resultado=set()
    for ruta,entry in lock["packages"].items():
        if not ruta:continue
        if not isinstance(entry,dict) or entry.get("link") or not ruta.startswith("node_modules/"):
            raise ValueError("Entrada no admitida")
        name=ruta.rsplit("node_modules/",1)[-1]
        name=entry.get("name",name)
        version=entry.get("version")
        if not isinstance(name,str) or not _NOMBRE.fullmatch(name) or not isinstance(version,str) or not _VERSION.fullmatch(version):
            raise ValueError("Identidad no verificable")
        u=urlsplit(entry.get("resolved",""))
        expected=f"/{name}/-/{name.split('/')[-1]}-{version}.tgz"
        if u.scheme!="https" or u.netloc!="registry.npmjs.org" or unquote(u.path)!=expected or u.query or u.fragment:
            raise ValueError("Origen no coincide con identidad")
        resultado.add((name,version))
    if len(resultado)>5000:raise ValueError("Inventario demasiado grande")
    return sorted(resultado)

async def consultar(items, client):
    ids=set()
    for i in range(0,len(items),100):
        q=[{"package":{"ecosystem":"npm","name":n},"version":v} for n,v in items[i:i+100]]
        for _ in range(5):
            if not q:break
            r=await client.post(OSV,json={"queries":q})
            r.raise_for_status()
            rows=r.json()["results"]
            if not isinstance(rows,list) or len(rows)!=len(q):raise ValueError("Respuesta incompleta")
            siguientes=[]
            for query,row in zip(q,rows):
                if not isinstance(row,dict) or set(row)-{"vulns","next_page_token"}:raise ValueError("Respuesta inválida")
                vs=row.get("vulns",[])
                if not isinstance(vs,list):raise ValueError("Respuesta inválida")
                for v in vs:
                    ident=v["id"]
                    if not isinstance(ident,str) or not ident:raise ValueError("Identificador inválido")
                    if _MAL.fullmatch(ident):ids.add(ident)
                if token:=row.get("next_page_token"):
                    if not isinstance(token,str):raise ValueError("Paginación inválida")
                    siguientes.append({**query,"page_token":token})
            q=siguientes
        if q:raise ValueError("Paginación incompleta")
    return ids

async def openssf(repo):
    try:
        items=paquetes(json.loads((repo/"package-lock.json").read_text(encoding="utf-8")))
        async with httpx.AsyncClient(timeout=15,trust_env=False,follow_redirects=False) as client:
            ids=await asyncio.wait_for(consultar(items,client),timeout=90)
        resultado = prueba("OpenSSF Malicious Packages","bloqueado" if ids else "ok",
            f"{len(items)} versiones npm contrastadas con OSV; {len(ids)} avisos MAL (paquetes reportados como maliciosos)."+
            (" IDs: "+", ".join(sorted(ids)[:12]) if ids else ""))
        if ids:
            resultado["malware_confirmado"] = True
        return resultado
    except (OSError,ValueError,TypeError,KeyError,AttributeError,httpx.HTTPError,asyncio.TimeoutError):
        return prueba("OpenSSF Malicious Packages","pendiente","No se pudo contrastar todo el lockfile con OSV.")

def interpretar_guarddog(code,out):
    try:
        d=json.loads(out)
        issues=d["issues"]
        results=d["results"]
        if type(issues) is not int or issues<0 or not isinstance(results,dict) or not results or d["errors"]!={}:
            raise ValueError
        if code not in (0,1):raise ValueError
        if issues:
            reglas=sorted(k for k,v in results.items() if v and isinstance(k,str) and re.fullmatch(r"(?:threat|capability)-[a-z0-9-]{1,100}",k))
            # Only rule identifiers, never the matched code or raw analyzer output.
            detalle=f"{issues} indicios heurísticos en el análisis estático local; requieren revisión y no confirman malware."
            if reglas:detalle+=" Reglas: "+", ".join(reglas[:12])+"."
            return prueba("GuardDog","aviso",detalle+" Se recomienda revisar o evitar esta fuente; GuardDog no decide el bloqueo.")
        if code!=0 or any(results.values()):raise ValueError
        return prueba("GuardDog","ok","Análisis estático local sin hallazgos en las reglas ejecutadas (no certifica ausencia de malware).")
    except (ValueError,KeyError,TypeError,AttributeError):
        return prueba("GuardDog","pendiente","Análisis local incompleto, imagen no disponible o salida no verificable.")

async def guarddog(repo,cwd):
    from . import preflight
    nombre="openmeld-guarddog-"+secrets.token_hex(12)
    try:
        # A dedicated mount, not the user's home, credentials or Docker socket.
        # Default upstream kernel sandbox stays enabled.
        code,out=await preflight._run("docker",["run","--rm","--pull","never","--name",nombre,
            "--network","none","--read-only","--cap-drop","ALL","--security-opt","no-new-privileges",
            "--cpus","2","--memory","1g","--pids-limit","128","--tmpfs","/tmp:rw,noexec,nosuid,size=128m",
            "--mount",f"type=bind,source={repo.resolve()},target=/scan,readonly",
            IMAGEN,"npm" if any(repo.rglob("package.json")) else "pypi","scan","/scan","--output-format","json","--exit-non-zero-on-finding"],cwd,120)
        return interpretar_guarddog(code,out)
    finally:
        # Only remove the unique container created by this scan, including on timeout.
        await preflight._run("docker",["rm","-f",nombre],cwd,10)
