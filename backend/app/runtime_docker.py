"""Stack-neutral local runtime. Agents choose service images and argv; the engine owns isolation.
No arbitrary Compose keys, host shell, host paths, Docker socket, privileges or runtime egress.
"""
import asyncio
import hashlib
import json
import re
import secrets
import shutil
import tempfile
from pathlib import Path
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
import httpx
from . import workspace, entrega_local
from .runtime_multiservicio import Crud, _docker
from .validacion import preflight

PROFILE="docker-general-v1"
_NAME=re.compile(r"[a-z][a-z0-9_-]{0,40}")
_IMAGE=re.compile(r"(?:docker\.io/)?(?:library/)?[a-z][a-z0-9_-]*(?::[A-Za-z0-9_.-]+|@sha256:[a-f0-9]{64})")
_ID=re.compile(r"sha256:[a-f0-9]{64}")
_ENV=re.compile(r"[A-Z_][A-Z0-9_]{0,79}")
_PATH=re.compile(r"/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+")
_VERSION=re.compile(r"[A-Za-z0-9_-]{16}")
_PROXY=Path(__file__).with_name("runtime_proxy.cjs")

def _image(s):
    if not _IMAGE.fullmatch(s):raise ValueError("Imagen pública oficial con etiqueta o digest requerido.")
    return s.removeprefix("docker.io/").removeprefix("library/")

def _path(s):
    if not _PATH.fullmatch(s) or any(x in (".","..") for x in s.split("/")):
        raise ValueError("Ruta interna inválida.")
    if any(s==x or s.startswith(x+"/") for x in ("/proc","/sys","/dev","/run/docker.sock","/var/run/docker.sock","/etc","/bin","/usr","/lib","/workspace")):
        raise ValueError("Montaje interno reservado.")
    return s

def _argv(v):
    if not v or any(not isinstance(x,str) or not x or len(x)>4000 or "\x00" in x for x in v):
        raise ValueError("Comando interno inválido.")
    return v

def _text(s):
    from .herramientas.github_investigacion import _ocultar_secretos
    if len(s)>4000 or "\x00" in s or any(b for _,b in _ocultar_secretos(s)):
        raise ValueError("Valor de configuración no verificable; usa secretos generados.")
    return s

class Servicio(BaseModel):
    model_config=ConfigDict(extra="forbid")
    nombre:str
    imagen:str
    comando:list[str]|None=None
    usuario:str="1000:1000"
    codigo:bool=True
    entorno:dict[str,str]=Field(default_factory=dict)
    secretos:dict[str,str]=Field(default_factory=dict)
    volumenes:dict[str,str]=Field(default_factory=dict)
    temporales:list[str]=Field(default_factory=list)
    depende:list[str]=Field(default_factory=list)
    salud:list[str]|None=None

    @model_validator(mode="after")
    def validar(self):
        if not _NAME.fullmatch(self.nombre) or self.nombre=="proxy":raise ValueError("Nombre de servicio reservado o inválido.")
        self.imagen=_image(self.imagen)
        if not re.fullmatch(r"[1-9][0-9]{0,5}:[1-9][0-9]{0,5}",self.usuario):
            raise ValueError("El servicio requiere UID/GID no root.")
        for c in (self.comando,self.salud):
            if c is not None:
                _argv(c)
                for x in c:_text(x)
        for k,v in self.entorno.items():
            if not _ENV.fullmatch(k) or re.search(r"(?i)(password|secret|token|api_key|private_key|credential)",k):raise ValueError("Variable sensible: usa secretos generados.")
            _text(v)
        for k,v in self.secretos.items():
            if not _ENV.fullmatch(k) or not _NAME.fullmatch(v) or k in self.entorno:raise ValueError("Referencia de secreto local inválida.")
        paths=[]
        for k,v in self.volumenes.items():
            if not _NAME.fullmatch(k):raise ValueError("Nombre de volumen inválido.")
            paths.append(_path(v))
        paths.extend(_path(x) for x in self.temporales)
        if len(paths)!=len(set(paths)) or any(a!=b and b.startswith(a+"/") for a in paths for b in paths):
            raise ValueError("Montajes solapados.")
        return self

class PasoBuild(BaseModel):
    model_config=ConfigDict(extra="forbid")
    servicio:str
    comando:list[str]
    @field_validator("comando")
    @classmethod
    def cmd(cls,v):
        for x in _argv(v):_text(x)
        return v

class ContratoGeneral(BaseModel):
    model_config=ConfigDict(extra="forbid")
    perfil:Literal["docker-general-v1"]=PROFILE
    servicios:list[Servicio]=Field(min_length=1,max_length=12)
    entrada:str
    puerto:int=Field(ge=1024,le=65535)
    salud_http:str="/"
    build:list[PasoBuild]=Field(default_factory=list)
    crud:Crud|None=None

    @model_validator(mode="after")
    def validar(self):
        names={s.nombre for s in self.servicios}
        if len(names)!=len(self.servicios) or self.entrada not in names:raise ValueError("Servicio HTTP inexistente o duplicado.")
        if not re.fullmatch(r"/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]*",self.salud_http):raise ValueError("Ruta de salud local inválida.")
        deps={s.nombre:set(s.depende) for s in self.servicios}
        done=set()
        if any(not d<=names for d in deps.values()):raise ValueError("Dependencia inexistente.")
        while len(done)<len(names):
            ready={n for n,d in deps.items() if n not in done and d<=done}
            if not ready:raise ValueError("Dependencias cíclicas.")
            done|=ready
        volume_names=[s.nombre+"-"+n for s in self.servicios for n in s.volumenes]
        if len(volume_names)!=len(set(volume_names)):raise ValueError("Nombres de volumen solapados.")
        secret_names={n for s in self.servicios for n in s.secretos.values()}
        if len({n.upper().replace("-","_") for n in secret_names})!=len(secret_names):raise ValueError("Alias de secretos solapados.")
        if any(p.servicio not in names or not next(s for s in self.servicios if s.nombre==p.servicio).codigo for p in self.build):
            raise ValueError("Build fuera del servicio de código autorizado.")
        return self

def _pin(ref):
    ref=_image(ref)
    try:ident=_docker("image","inspect",ref,"--format","{{.Id}}",timeout=15)
    except RuntimeError:
        # Only public official registry images, not arbitrary registries or local builds.
        _docker("pull","docker.io/library/"+ref,timeout=240)
        ident=_docker("image","inspect",ref,"--format","{{.Id}}",timeout=15)
    if not _ID.fullmatch(ident):raise ValueError("Imagen sin identidad verificable.")
    raw=json.loads(_docker("image","inspect",ref,"--format","{{json .RepoDigests}}",timeout=15))
    name=ref.split("@")[0].split(":")[0]
    digest=next((x for x in raw or [] if re.fullmatch(r"(?:docker\.io/)?(?:library/)?"+re.escape(name)+r"@sha256:[a-f0-9]{64}",x)),None)
    if not digest:raise ValueError("Imagen sin procedencia oficial reproducible.")
    return {"id":ident,"digest":digest}

def planificar(c):
    c=ContratoGeneral.model_validate(c)
    images={s.nombre:_pin(s.imagen) for s in c.servicios}
    proxy=_pin("node:22-alpine")
    return {"perfil":PROFILE,"contrato":c.model_dump(),"imagenes":images,"proxy":proxy,"imagen":proxy["id"]}

def es_general(runtime):
    return bool(runtime and runtime.get("perfil")==PROFILE)

def _raiz(pid,version):
    if not _VERSION.fullmatch(version):raise ValueError("Versión inválida.")
    return workspace.proyecto(pid)/"docker-general"/version

def _guard(p):
    from .runtime_local import _padres
    _padres(p)

def _file(p):
    if p.is_symlink() or p.exists() and getattr(p.lstat(),"st_file_attributes",0)&0x400:
        raise ValueError("Archivo de runtime inseguro.")
    return p

def _config(pid,version):
    root=_raiz(pid,version);_guard(root)
    p=_file(root/"state.json")
    if not p.exists():return None
    d=json.loads(p.read_text(encoding="utf-8"))
    if d["pid"]!=pid or d["version"]!=version or not re.fullmatch(r"[a-f0-9]{24}",d["token"]):raise ValueError("Registro de Docker inválido.")
    c=ContratoGeneral.model_validate(d["contrato"])
    if set(d["imagenes"])!={s.nombre for s in c.servicios} or any(not _ID.fullmatch(i["id"]) for i in [*d["imagenes"].values(),d["proxy"]]):raise ValueError("Imágenes no fijadas.")
    if any(not _NAME.fullmatch(k) or not re.fullmatch(r"[a-f0-9]{48}",v) for group in ("test","user") for k,v in d["secretos"][group].items()):raise ValueError("Secretos inválidos.")
    return d

def existe(pid,version):return _config(pid,version) is not None

def _compose(d,prueba,portable=False):
    c=ContratoGeneral.model_validate(d["contrato"])
    services={};volumes={}
    for s in c.servicios:
        env={k:v.replace("$","$$") for k,v in s.entorno.items()}
        for k,name in s.secretos.items():
            env[k]=("${OPENMELD_"+name.upper().replace("-","_")+":?Configura credencial local}" if portable else d["secretos"]["test" if prueba else "user"][name])
        v={"image":d["imagenes"][s.nombre]["digest" if portable else "id"],"user":s.usuario,"read_only":True,
           "cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],"pids_limit":128,
           "mem_limit":"1g","cpus":1.0,"networks":["private"],"environment":env,
           "tmpfs":[p+":rw,nosuid,nodev,size=64m" for p in dict.fromkeys(["/tmp",*s.temporales])]}
        if s.comando:v["command"]=[x.replace("$","$$") for x in s.comando]
        if s.codigo:
            v["working_dir"]="/workspace";v["volumes"]=["./app:/workspace:ro"]
        for name,p in s.volumenes.items():
            # Volumes are per service; no accidental sharing between containers.
            key=s.nombre+"-"+name
            volumes[key]={};v.setdefault("volumes",[]).append(key+":"+p)
        if s.salud:v["healthcheck"]={"test":["CMD",*[x.replace("$","$$") for x in s.salud]],"interval":"2s","timeout":"3s","retries":30}
        if s.depende:v["depends_on"]={n:{"condition":"service_healthy" if next(x for x in c.servicios if x.nombre==n).salud else "service_started"} for n in s.depende}
        services[s.nombre]=v
    services["proxy"]={"image":d["proxy"]["digest" if portable else "id"],"command":["node","/proxy.cjs"],"user":"1000:1000",
        "read_only":True,"cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],"pids_limit":64,"mem_limit":"128m","cpus":0.5,
        "networks":["private","ingress"],"volumes":["./proxy.cjs:/proxy.cjs:ro"],"ports":["127.0.0.1::8080"],
        "environment":{"OPENMELD_UPSTREAM":c.entrada,"OPENMELD_PORT":str(c.puerto)}}
    if not portable:
        for v in services.values():v["labels"]={"openmeld.managed":"1","openmeld.project":d["pid"],"openmeld.runtime":d["token"]}
    return {"services":services,"networks":{"private":{"internal":True},"ingress":{}},"volumes":volumes}

def _cmd(root,d,prueba,*args,timeout=90):
    p=_file(root/("compose-test.json" if prueba else "compose-user.json"))
    p.write_text(json.dumps(_compose(d,prueba)),encoding="utf-8")
    env=_file(root/"empty.env");env.write_text("",encoding="utf-8")
    name="openmeld-general-"+d["token"]+("-test" if prueba else "-user")
    return _docker("compose","--project-name",name,"--project-directory",str(root),"--env-file",str(env),"-f",str(p),*args,timeout=timeout,cwd=root)

def detener(pid,eliminar=False):
    base=workspace.proyecto(pid)/"docker-general"
    if not base.exists():return
    _guard(base)
    for p in base.iterdir():
        if not p.is_dir() or not _VERSION.fullmatch(p.name):continue
        d=_config(pid,p.name)
        if d:
            for prueba in (True,False):_cmd(p,d,prueba,"down",*(["--volumes"] if prueba or eliminar else []),timeout=65)

def detener_prueba(pid,version):
    d=_config(pid,version)
    if d:_cmd(_raiz(pid,version),d,True,"down","--volumes",timeout=65)

async def auditar_imagenes(runtime):
    """Use a trusted scanner for every pinned image. Missing results are not passes."""
    import shutil as sh
    exe=sh.which("trivy")
    if not exe:raise ValueError("Trivy no disponible para revisar imágenes.")
    with tempfile.TemporaryDirectory(prefix="openmeld-image-scan-") as tmp:
        for image in {v["id"] for v in [*runtime["imagenes"].values(),runtime["proxy"]]}:
            code,out=await preflight._run(exe,["image","--config","","--ignorefile","","--secret-config","","--scanners","vuln,secret","--format","json","--quiet","--skip-version-check","--timeout","3m",image],Path(tmp),210)
            try:
                data=json.loads(out);rows=data.get("Results")
                if code!=0 or not isinstance(rows,list) or not rows:raise ValueError
                if any(x.get("Severity") in ("HIGH","CRITICAL") for r in rows for x in r.get("Vulnerabilities") or []) or any(r.get("Secrets") for r in rows):
                    raise ValueError("Imagen con vulnerabilidades altas/críticas o secretos.")
            except (TypeError,KeyError,json.JSONDecodeError):raise ValueError("Análisis de imagen incompleto.") from None

async def preparar(pid,version,runtime,source):
    c=ContratoGeneral.model_validate(runtime["contrato"])
    root=_raiz(pid,version);_guard(root);root.mkdir(parents=True,exist_ok=True)
    old=_config(pid,version)
    if old:
        await asyncio.to_thread(detener,pid)
        if any(old[k]!=runtime[k] for k in ("contrato","imagenes","proxy")):raise ValueError("Contrato de Docker cambió.")
        d=old
    else:
        names={n for s in c.servicios for n in s.secretos.values()}
        d={**runtime,"pid":pid,"version":version,"token":secrets.token_hex(12),
           "secretos":{g:{n:secrets.token_hex(24) for n in names} for g in ("test","user")}}
    app=root/"app"
    if app.exists():_guard(app);shutil.rmtree(app)
    entrega_local._copiar(source,app)
    shutil.copyfile(_PROXY,_file(root/"proxy.cjs"))
    _file(root/"state.json").write_text(json.dumps(d),encoding="utf-8")
    # Commands execute only in disposable offline containers, with a dedicated writable copy.
    for p in c.build:
        s=next(x for x in c.servicios if x.nombre==p.servicio)
        name="openmeld-build-"+secrets.token_hex(12)
        try:
            await asyncio.to_thread(_docker,"run","--rm","--name",name,"--pull","never","--network","none",
                "--cap-drop","ALL","--security-opt","no-new-privileges","--read-only","--user",s.usuario,
                "--cpus","2","--memory","2g","--pids-limit","256","--tmpfs","/tmp:rw,nosuid,nodev,size=128m",
                "--mount",f"type=bind,source={app.resolve()},target=/workspace","-w","/workspace",
                "--entrypoint",p.comando[0],runtime["imagenes"][s.nombre]["id"],*p.comando[1:],timeout=300)
        finally:
            try:await asyncio.to_thread(_docker,"rm","-f",name,timeout=15)
            except RuntimeError:pass
        preflight.arbol_seguro(app)
    return huella(pid,version)

async def validar_artefactos(pid,version):
    app=_raiz(pid,version)/"app";preflight.arbol_seguro(app)
    if any(entrega_local._privado(p.name) or p.name.casefold()==".git" for p in app.rglob("*")):
        raise ValueError("El artefacto contiene datos privados o rutas reservadas que no pueden entregarse.")
    with tempfile.TemporaryDirectory(prefix="openmeld-general-scan-") as tmp:
        r=await preflight.antivirus(app,Path(tmp))
        if r["estado"]!="ok":raise ValueError("Antivirus de artefactos incompleto o con hallazgos.")
    return r

def huella(pid,version):
    root=_raiz(pid,version);d=_config(pid,version)
    if not d:raise ValueError("Runtime no preparado.")
    app=root/"app";_guard(app);preflight.arbol_seguro(app)
    h=hashlib.sha256(json.dumps({k:d[k] for k in ("contrato","imagenes","proxy")},sort_keys=True).encode())
    h.update(hashlib.sha256(_file(root/"proxy.cjs").read_bytes()).digest())
    for p in sorted(app.rglob("*")):
        if p.is_file():h.update(p.relative_to(app).as_posix().encode()+b"\0"+hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()

def _url(root,d,prueba):
    try:p=_cmd(root,d,prueba,"port","proxy","8080",timeout=15)
    except RuntimeError:return None
    if re.fullmatch(r"127\.0\.0\.1:[0-9]{1,5}",p):return "http://"+p
    return None

async def iniciar(pid,version,prueba=False,huella_esperada=None):
    root=_raiz(pid,version);d=_config(pid,version)
    if not d or not huella_esperada or await asyncio.to_thread(huella,pid,version)!=huella_esperada:raise ValueError("Artefactos Docker no verificados.")
    try:
        await asyncio.to_thread(_cmd,root,d,prueba,"up","-d","--pull","never","--no-build",timeout=100)
        async with httpx.AsyncClient(timeout=2,trust_env=False,follow_redirects=False) as client:
            for _ in range(35):
                u=await asyncio.to_thread(_url,root,d,prueba)
                if u:
                    try:
                        if (await client.get(u+d["contrato"]["salud_http"])).status_code==200:return u
                    except httpx.HTTPError:pass
                await asyncio.sleep(.5)
        raise RuntimeError("El servicio HTTP no completó su healthcheck.")
    except BaseException:
        await asyncio.to_thread(_cmd,root,d,prueba,"down",*(["--volumes"] if prueba else []),timeout=65)
        raise

async def estado(pid,version):
    d=_config(pid,version)
    if not d:return {"estado":"detenido"}
    u=await asyncio.to_thread(_url,_raiz(pid,version),d,False)
    if not u:return {"estado":"detenido"}
    try:
        async with httpx.AsyncClient(timeout=3,trust_env=False,follow_redirects=False) as client:
            if (await client.get(u+d["contrato"]["salud_http"])).status_code==200:return {"estado":"activo","url":u}
    except httpx.HTTPError:pass
    return {"estado":"no_disponible"}

def exportar(destino,runtime,pid=None,version=None):
    """The same tested artifacts, isolated from editable source and local secrets."""
    reserved=destino/"openmeld-runtime"
    if reserved.exists():raise ValueError("Ruta reservada de entrega ocupada.")
    reserved.mkdir()
    root=_raiz(pid,version)
    preflight.arbol_seguro(root/"app")
    shutil.copytree(root/"app",reserved/"app")
    shutil.copyfile(_PROXY,reserved/"proxy.cjs")
    compose=_compose(runtime,False,portable=True)
    (reserved/"compose.yaml").write_text(json.dumps(compose,indent=2),encoding="utf-8")
    (reserved/"contrato.json").write_text(json.dumps(runtime["contrato"],indent=2,ensure_ascii=False),encoding="utf-8")
    c=ContratoGeneral.model_validate(runtime["contrato"])
    names=sorted({n for s in c.servicios for n in s.secretos.values()})
    (reserved/".env.example").write_text("".join("OPENMELD_"+n.upper().replace("-","_")+"=REEMPLAZAR_HEX\n" for n in names),encoding="utf-8")
    (reserved/"README.md").write_text("# Entorno probado\n\nCopia .env.example a .env, asigna valores aleatorios y ejecuta docker compose up -d. Consulta el puerto con docker compose port proxy 8080. Para detener: docker compose down (sin --volumes). Las imágenes están fijadas por digest; los datos y secretos locales no se exportan.\n",encoding="utf-8")

async def verificar_crud(pid,version,huella_esperada):
    d=_config(pid,version);c=ContratoGeneral.model_validate(d["contrato"])
    if not c.crud:return None
    q=c.crud;root=_raiz(pid,version)
    await asyncio.to_thread(detener_prueba,pid,version)
    try:
        url=await iniciar(pid,version,True,huella_esperada)
        async with httpx.AsyncClient(timeout=8,trust_env=False,follow_redirects=False,headers={"Connection":"close"}) as client:
            r=await client.post(url+q.ruta,json=q.crear)
            if r.status_code not in (200,201):raise ValueError("CRUD: creación fallida.")
            ident=r.json().get(q.id_campo)
            if type(ident) not in (str,int) or not re.fullmatch(r"[A-Za-z0-9_-]+",str(ident)):raise ValueError("CRUD: identificador inválido.")
            ruta=q.ruta+"/"+str(ident)
            def coincide(resp,esperado):
                return resp.status_code==200 and isinstance(resp.json(),dict) and all(resp.json().get(k)==v for k,v in esperado.items())
            if not coincide(await client.get(url+ruta),q.crear):raise ValueError("CRUD: lectura fallida.")
            if (await client.put(url+ruta,json=q.actualizar)).status_code not in (200,204):raise ValueError("CRUD: actualización fallida.")
            if not coincide(await client.get(url+ruta),q.actualizar):raise ValueError("CRUD: datos no actualizados.")
            await asyncio.to_thread(_cmd,root,d,True,"down",timeout=65)
            url=await iniciar(pid,version,True,huella_esperada)
            if not coincide(await client.get(url+ruta),q.actualizar):raise ValueError("CRUD: dato no persistió tras reiniciar.")
            if (await client.delete(url+ruta)).status_code not in (200,204):raise ValueError("CRUD: eliminación fallida.")
            if (await client.get(url+ruta)).status_code!=404:raise ValueError("CRUD: el registro sigue disponible.")
        return {"ruta":q.ruta,"operaciones":["crear","leer","actualizar","reiniciar","leer","eliminar","404"]}
    finally:await asyncio.to_thread(detener_prueba,pid,version)

async def validar(pid,version,runtime,source,nombre,captura):
    """Production path: mandatory independent security gates before execution.
    Actual tests, not a model verdict, determine whether delivery is possible.
    """
    from .validacion import motor,navegador,fuentes_docker
    res=[]
    licencia=next((p.name for p in source.iterdir() if p.is_file() and p.name.upper().startswith(("LICENSE","LICENCE","COPYING"))),None)
    if not licencia:raise ValueError("La fuente no conserva el aviso de licencia.")
    res.append(motor._r("licencia","Aviso de licencia conservado","Licencias","OpenMeld","ok",licencia))
    seg=await preflight.revisar(source,incluir_guarddog=False)
    if seg["estado"]!="sin_hallazgos":raise ValueError("Controles obligatorios de la fuente adaptada incompletos o con hallazgos.")
    res.extend(motor._r("preflight_"+str(i),r["nombre"],"Seguridad",r["nombre"],"ok",r["detalle"]) for i,r in enumerate(seg["pruebas"]))
    await auditar_imagenes(runtime)
    res.append(motor._r("instalacion","Imágenes Docker preparadas","Construcción","Docker + Trivy","ok","Imágenes fijadas y comprobadas; no se descargaron paquetes arbitrarios."))
    try:
        h=await preparar(pid,version,runtime,source)
    except (OSError,ValueError,RuntimeError) as exc:
        res.append(motor._r("build","Construcción aislada","Construcción","Docker","fallo",motor._cola(str(exc))))
        return res,None,None,None
    res.append(motor._r("build","Preparación del artefacto","Construcción","Docker","ok",f"{len(runtime['contrato']['build'])} comandos de construcción completados; 0 significa ejecución directa de fuente."))
    av=await validar_artefactos(pid,version)
    res.append(motor._r("av_runtime","Antivirus del artefacto","Seguridad","Antivirus","ok",av["detalle"]))
    with tempfile.TemporaryDirectory(prefix="openmeld-general-artifact-") as tmp:
        trivy,packages=await fuentes_docker.inventario(_raiz(pid,version)/"app",Path(tmp))
        if trivy["estado"]!="ok" or await fuentes_docker.osv_purls(packages):
            raise ValueError("Auditoría de dependencias/secretos del artefacto no superada.")
    res.append(motor._r("artefacto_audit","Auditoría del artefacto","Seguridad","Trivy + OSV","ok",trivy["detalle"]))
    datos=None
    try:
        ev=await verificar_crud(pid,version,h)
        if ev:
            datos={"crud_api":ev}
            res.append(motor._r("crud_multi","CRUD y persistencia","Pruebas","Docker + HTTP","ok",ev["ruta"]+": crear, leer, actualizar, reiniciar, leer, eliminar y 404."))
        url=await iniciar(pid,version,True,h)+"/"
        res.append(motor._r("runtime_multi","Servicios Docker","Pruebas","Docker Compose","ok","Servicio HTTP accesible en entorno de prueba aislado."))
        async with httpx.AsyncClient(timeout=8,trust_env=False,follow_redirects=False) as client:
            page=await client.get(url)
        ok=page.status_code==200 and "text/html" in page.headers.get("content-type","").lower()
        res.append(motor._r("humo","Vista HTTP","Pruebas","HTTP","ok" if ok else "fallo","Respuesta HTML 200." if ok else "La raíz no devolvió una aplicación HTML."))
        if ok and navegador.disponible():res.append(await navegador.probar(url,nombre,captura))
        return res,h,url,datos
    except (OSError,ValueError,RuntimeError,httpx.HTTPError) as exc:
        res.append(motor._r("runtime_multi","Servicios Docker","Pruebas","Docker Compose","fallo",motor._cola(str(exc))))
        return res,h,None,datos

