"""Bounded lifecycle for the fixed local data gateway, not arbitrary server code.

Only this application's labeled containers are stopped. A runtime has a separate
origin, read-only verified static files and a dedicated data directory. No
project code executes in the container; the gateway is OpenMeld's own script.
"""
import asyncio
import hashlib
import tempfile
import json
import os
import re
import secrets
import shutil
import stat
import subprocess
from pathlib import Path
import httpx
from . import workspace, datos_locales
from .validacion import preflight

_IMAGEN=re.compile(r"sha256:[0-9a-f]{64}")
_VERSION=re.compile(r"[A-Za-z0-9_-]{16}")
_TOKEN=re.compile(r"[a-f0-9]{24}")
_GATEWAY=Path(__file__).with_name("runtime_gateway.cjs").resolve()

def _docker(*args,timeout=35):
    try:r=subprocess.run(["docker",*args],capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=timeout)
    except (OSError,subprocess.TimeoutExpired) as e:raise RuntimeError("Docker no disponible para el entorno local.") from e
    if r.returncode:raise RuntimeError("Docker no completó la operación del entorno local.")
    return r.stdout.strip()

def imagen():
    # Pin the already installed runtime image before plan approval; never pull a
    # mutable tag at execution time. No global Docker configuration changes.
    name=os.getenv("OPENMELD_RUNTIME_NODE_IMAGE","node:22-alpine")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:/@-]{0,199}",name):
        raise ValueError("Imagen de runtime inválida.")
    result=_docker("image","inspect",name,"--format","{{.Id}}")
    if not _IMAGEN.fullmatch(result):raise ValueError("No se pudo fijar la imagen del entorno local.")
    return result

def _raiz(pid,version):
    if not isinstance(version,str) or not _VERSION.fullmatch(version):raise ValueError("Versión de runtime inválida.")
    return workspace.proyecto(pid)/"runtime"/version

def _padres(p):
    for q in [p,*p.parents]:
        if not q.exists() and not q.is_symlink():continue
        st=q.lstat()
        if not stat.S_ISDIR(st.st_mode) or stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:
            raise ValueError("Ruta de runtime no segura.")

def _record(pid):
    return workspace.proyecto(pid)/"runtime.json"

def _leer(pid):
    p=_record(pid)
    _padres(p.parent)
    if not p.exists():return None
    if p.is_symlink() or getattr(p.lstat(),"st_file_attributes",0)&0x400:
        raise ValueError("Registro de runtime no seguro.")
    m=json.loads(p.read_text(encoding="utf-8"))
    if (m.get("pid")!=pid or not _TOKEN.fullmatch(str(m.get("token",""))) or
        m.get("nombre")!="openmeld-local-"+m["token"] or
        not _VERSION.fullmatch(str(m.get("version",""))) or not _IMAGEN.fullmatch(str(m.get("imagen","")))):
        raise ValueError("Registro de runtime inválido.")
    return m

def _guardar(pid,m):
    p=_record(pid)
    _padres(p.parent);p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",prefix=".runtime-",dir=p.parent,delete=False) as f:
        t=Path(f.name)
        json.dump(m,f,ensure_ascii=False)
    try:t.replace(p)
    finally:t.unlink(missing_ok=True)

def _inspeccionar(m):
    # Listing names first distinguishes stopped/absent from a daemon error.
    ids=_docker("ps","-aq","--filter","name=^/"+m["nombre"]+"$")
    if not ids:return None
    if not re.fullmatch(r"[a-f0-9]{12,64}",ids):raise ValueError("Identidad de runtime ambigua.")
    rows=json.loads(_docker("inspect",ids))
    obj=rows[0]
    labels=obj.get("Config",{}).get("Labels") or {}
    if (obj.get("Name")!="/"+m["nombre"] or labels.get("openmeld.project")!=m["pid"]
        or labels.get("openmeld.runtime")!=m["token"] or labels.get("openmeld.managed")!="1"):
        raise ValueError("El contenedor no pertenece a este proyecto.")
    return obj

def detener(pid):
    from . import runtime_multiservicio,runtime_docker
    runtime_multiservicio.detener(pid)
    runtime_docker.detener(pid)
    m=_leer(pid)
    if not m:return
    obj=_inspeccionar(m)
    if obj:
        _docker("rm","-f",obj["Id"])
    # Keep the data, contract and built artifacts. Only the runtime is removed.
    _record(pid).unlink(missing_ok=True)

def preparar(pid,version,dist,contrato):
    datos_locales.validar(contrato)
    raiz=_raiz(pid,version)
    _padres(raiz);raiz.mkdir(parents=True,exist_ok=True)
    public=raiz/"public";config=raiz/"config"
    if public.exists():
        _padres(public)
        shutil.rmtree(public)
    preflight.arbol_seguro(dist)
    if not (dist/"index.html").is_file():raise ValueError("No hay aplicación construida.")
    shutil.copytree(dist,public)
    _padres(config);config.mkdir(exist_ok=True)
    f=config/"contract.json"
    if f.is_symlink() or f.exists() and getattr(f.lstat(),"st_file_attributes",0)&0x400:raise ValueError("Contrato de runtime inseguro.")
    f.write_text(json.dumps(contrato,ensure_ascii=False),encoding="utf-8")
    return raiz

def huella(pid,version):
    raiz=_raiz(pid,version)
    _padres(raiz)
    return _huella_artefactos(raiz)


def _huella_artefactos(raiz):
    h=hashlib.sha256()
    for area in ("public","config"):
        base=raiz/area
        preflight.arbol_seguro(base)
        for p in sorted(base.rglob("*")):
            if not p.is_file():continue
            rel=area+"/"+p.relative_to(base).as_posix()
            h.update(rel.encode()+b"\0"+hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()

def _arrancar(pid,version,image,prueba=False,huella_esperada=None):
    if not _IMAGEN.fullmatch(image):raise ValueError("Imagen sin fijar.")
    if _leer(pid):detener(pid)
    raiz=_raiz(pid,version)
    _padres(raiz)
    public=raiz/"public";config=raiz/"config";datos=raiz/("prueba" if prueba else "datos")
    for p in (public,config,datos):_padres(p)
    preflight.arbol_seguro(public)
    preflight.arbol_seguro(config)
    if huella_esperada is not None and huella(pid,version)!=huella_esperada:
        raise ValueError("Los artefactos de runtime cambiaron; vuelve a verificar el proyecto.")
    datos_locales.validar(json.loads((config/"contract.json").read_text(encoding="utf-8")))
    datos.mkdir(exist_ok=True)
    preflight.arbol_seguro(datos)
    token=secrets.token_hex(12)
    m={"pid":pid,"version":version,"imagen":image,"token":token,"nombre":"openmeld-local-"+token,"prueba":prueba}
    _guardar(pid,m) # recoverable identity exists before Docker starts
    try:
        _docker("run","-d","--pull","never","--name",m["nombre"],
            "--label","openmeld.managed=1","--label","openmeld.project="+pid,
            "--label","openmeld.runtime="+token,"--publish","127.0.0.1::8080",
            "--cpus","1","--memory","256m","--pids-limit","64","--cap-drop","ALL",
            "--security-opt","no-new-privileges","--read-only","--user","1000:1000",
            "--tmpfs","/tmp:rw,noexec,nosuid,size=16m",
            "--mount",f"type=bind,source={_GATEWAY},target=/gateway.cjs,readonly",
            "--mount",f"type=bind,source={public.resolve()},target=/public,readonly",
            "--mount",f"type=bind,source={config.resolve()},target=/config,readonly",
            "--mount",f"type=bind,source={datos.resolve()},target=/data",
            "--entrypoint","node",image,"/gateway.cjs",timeout=55)
        return m
    except BaseException:
        detener(pid)
        raise

def _url(m):
    obj=_inspeccionar(m)
    if not obj or not obj.get("State",{}).get("Running"):return None
    ports=(obj.get("NetworkSettings",{}).get("Ports") or {}).get("8080/tcp")
    if not isinstance(ports,list) or len(ports)!=1 or ports[0].get("HostIp")!="127.0.0.1":
        raise ValueError("El runtime no tiene un enlace exclusivamente local.")
    p=int(ports[0]["HostPort"])
    if not 1<=p<=65535:raise ValueError("Puerto de runtime inválido.")
    return f"http://127.0.0.1:{p}"

async def iniciar(pid,version,image,prueba=False,huella_esperada=None):
    from . import runtime_multiservicio,runtime_docker
    if runtime_docker.existe(pid,version):
        if not prueba:await asyncio.to_thread(runtime_docker.detener_prueba,pid,version)
        return await runtime_docker.iniciar(pid,version,prueba,huella_esperada)
    if runtime_multiservicio.existe(pid,version):
        if not prueba:await asyncio.to_thread(runtime_multiservicio.detener_prueba,pid,version)
        return await runtime_multiservicio.iniciar(pid,version,prueba,huella_esperada)
    from . import runtime_admission
    old=await asyncio.to_thread(_leer,pid)
    async with runtime_admission.reserve(_docker,(1.0,256),replace_token=old["token"] if old else None,wait_seconds=runtime_admission.runtime_policy.contention_wait()):
        return await _iniciar_local(pid,version,image,prueba,huella_esperada)


async def _iniciar_local(pid,version,image,prueba,huella_esperada):
    from . import runtime_admission
    m=await runtime_admission.blocking(_arrancar,pid,version,image,prueba,huella_esperada,
        on_cancel=lambda _:detener(pid))
    try:
        async with httpx.AsyncClient(timeout=3,trust_env=False,follow_redirects=False) as c:
            for _ in range(30):
                url=await asyncio.to_thread(_url,m)
                if url:
                    try:
                        r=await c.get(url+"/api/health")
                        if r.status_code==200 and r.json()=={"ok":True,"perfil":"registro-local-v1"}:return url
                    except (httpx.HTTPError,ValueError):pass
                await asyncio.sleep(.4)
        raise RuntimeError("La aplicación local no completó su comprobación de salud.")
    except BaseException:
        await asyncio.to_thread(detener,pid)
        raise

async def estado(pid,version):
    from . import runtime_multiservicio,runtime_docker
    if runtime_docker.existe(pid,version):return await runtime_docker.estado(pid,version)
    if runtime_multiservicio.existe(pid,version):return await runtime_multiservicio.estado(pid,version)
    m=await asyncio.to_thread(_leer,pid)
    if not m or m["version"]!=version or m["prueba"]:return {"estado":"detenido"}
    url=await asyncio.to_thread(_url,m)
    if not url:return {"estado":"detenido"}
    try:
        async with httpx.AsyncClient(timeout=3,trust_env=False,follow_redirects=False) as c:
            r=await c.get(url+"/api/health")
            if r.status_code==200 and r.json()=={"ok":True,"perfil":"registro-local-v1"}:
                return {"estado":"activo","url":url}
    except (httpx.HTTPError,ValueError):pass
    return {"estado":"no_disponible"}

async def verificar_datos(pid,version,image,contrato):
    """Independent real HTTP/schema/persistence probes on isolated test data."""
    raiz=_raiz(pid,version);prueba=raiz/"prueba"
    await asyncio.to_thread(detener,pid)
    if prueba.exists():
        _padres(prueba);shutil.rmtree(prueba)
    esperados={}
    try:
        url=await iniciar(pid,version,image,True)
        async with httpx.AsyncClient(timeout=6,trust_env=False,follow_redirects=False) as c:
            for name,col in contrato["colecciones"].items():
                endpoint=url+"/api/openmeld/"+name
                inicial=await c.get(endpoint)
                if inicial.status_code!=200 or inicial.json()!=col["inicial"]:raise ValueError("La lectura inicial falló.")
                nuevo=datos_locales.ejemplo(col)
                r=await c.put(endpoint,json=nuevo,headers={"Origin":url})
                if r.status_code!=200 or r.json()!=nuevo:raise ValueError("La escritura validada falló.")
                if (await c.put(endpoint,json={},headers={"Origin":url})).status_code!=400:raise ValueError("El esquema inválido fue admitido.")
                if (await c.put(endpoint,json=nuevo,headers={"Origin":"http://example.invalid"})).status_code!=403:raise ValueError("El origen ajeno fue admitido.")
                if (await c.get(endpoint)).json()!=nuevo:raise ValueError("El dato no se conservó.")
                esperados[name]=nuevo
        await asyncio.to_thread(detener,pid)
        url=await iniciar(pid,version,image,True)
        async with httpx.AsyncClient(timeout=6,trust_env=False,follow_redirects=False) as c:
            for name,v in esperados.items():
                r=await c.get(url+"/api/openmeld/"+name)
                if r.status_code!=200 or r.json()!=v:raise ValueError("El dato no persistió tras reiniciar.")
        return list(esperados)
    finally:
        await asyncio.to_thread(detener,pid)
        if prueba.exists():
            _padres(prueba);shutil.rmtree(prueba)

def exportar_portable(destino,pid,version,runtime,huella_esperada):
    """Copy exactly the tested public artifacts; no donor build or host state."""
    if not huella_esperada or huella(pid,version)!=huella_esperada:
        raise ValueError("El artefacto de datos cambio desde la prueba.")
    digests=json.loads(_docker("image","inspect",runtime["imagen"],"--format","{{json .RepoDigests}}"))
    digest=next((d for d in (digests or []) if re.fullmatch(r"(?:docker.io/library/)?node@sha256:[a-f0-9]{64}",d)),None)
    if not digest:
        raise ValueError("La imagen de datos no tiene digest publico Node para entrega independiente.")
    reserved=destino/"openmeld-runtime"
    if reserved.exists():
        raise ValueError("La fuente utiliza una ruta reservada de entrega.")
    reserved.mkdir()
    raiz=_raiz(pid,version)
    for area in ("public","config"):
        preflight.arbol_seguro(raiz/area)
        shutil.copytree(raiz/area,reserved/area)
    if _huella_artefactos(reserved)!=huella_esperada:
        raise ValueError("La copia de los artefactos no coincide con la prueba.")
    shutil.copyfile(_GATEWAY,reserved/"gateway.cjs")
    dockerfile="FROM "+digest+"\nCOPY public /public\nCOPY config /config\nCOPY gateway.cjs /gateway.cjs\nRUN mkdir -p /data && chown 1000:1000 /data\nUSER 1000:1000\nENTRYPOINT [\"node\",\"/gateway.cjs\"]\n"
    (reserved/"Dockerfile").write_text(dockerfile,encoding="utf-8")
    compose={"services":{"app":{"build":{"context":".","network":"none"},"user":"1000:1000",
        "read_only":True,"cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],
        "tmpfs":["/tmp:rw,noexec,nosuid,size=16m"],"pids_limit":64,"mem_limit":"256m","cpus":1,
        "ports":["127.0.0.1::8080"],"volumes":["datos:/data"]}},"volumes":{"datos":{}}}
    (reserved/"compose.yaml").write_text(json.dumps(compose,indent=2),encoding="utf-8")
    (reserved/"README.md").write_text(
        "# Ejecucion independiente\n\n"
        "Con Docker disponible, abre una terminal en esta carpeta y ejecuta `docker compose up -d --build`. "
        "Consulta el puerto local con `docker compose port app 8080` y abre la direccion 127.0.0.1 indicada. "
        "Para detener sin eliminar datos: `docker compose down`. El volumen de datos empieza vacio. "
        "No requiere OpenMeld. La imagen Node esta fijada por digest y puede requerir descarga en otro equipo. "
        "La aplicacion contiene los artefactos comprobados; no incluye los datos del usuario ni secretos. "
        "Sin autenticacion: solo uso local y datos no sensibles.\n",encoding="utf-8")
