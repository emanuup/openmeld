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
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_serializer, model_validator
import httpx
from . import workspace, entrega_local, runtime_deps, runtime_policy, runtime_admission, runtime_scratch
from .runtime_multiservicio import Crud, _docker
from .validacion import preflight

PROFILE="docker-general-v1"
_NAME=re.compile(r"[a-z][a-z0-9_-]{0,40}")
_ID=re.compile(r"sha256:[a-f0-9]{64}")
_ENV=re.compile(r"[A-Z_][A-Z0-9_]{0,79}")
_PATH=re.compile(r"/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+")
_VERSION=re.compile(r"[A-Za-z0-9_-]{16}")
_PROXY=Path(__file__).with_name("runtime_proxy.cjs")

def _image(s):
    return runtime_policy.normalize_image(s)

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
    recursos_build:runtime_policy.Limites|None=None
    recursos_runtime:runtime_policy.Limites|None=None

    @model_serializer(mode="wrap")
    def serializar(self,handler):
        d=handler(self)
        for campo in ("recursos_build","recursos_runtime"):
            if d[campo] is None:d.pop(campo)
        return d

    @model_validator(mode="after")
    def validar(self):
        if not _NAME.fullmatch(self.nombre) or self.nombre=="proxy":raise ValueError("Nombre de servicio reservado o inválido.")
        self.imagen=_image(self.imagen)
        for recursos in (self.recursos_build,self.recursos_runtime):
            if recursos is not None:runtime_policy.validate_limits(recursos)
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
    servicios:list[Servicio]=Field(min_length=1)
    entrada:str
    modo:Literal["http","comando"]="http"
    puerto:int|None=Field(default=None,ge=1024,le=65535)
    salud_http:str="/"
    build:list[PasoBuild]=Field(default_factory=list)
    aprovisionamiento:list[runtime_deps.Aprovisionamiento]=Field(default_factory=list)
    recursos_aux:runtime_policy.Limites|None=None
    crud:Crud|None=None

    @model_serializer(mode="wrap")
    def serializar(self,handler):
        d=handler(self)
        if self.recursos_aux is None:d.pop("recursos_aux",None)
        return d

    @model_validator(mode="after")
    def validar(self):
        names={s.nombre for s in self.servicios}
        if len(names)!=len(self.servicios) or self.entrada not in names:raise ValueError("Servicio de entrada inexistente o duplicado.")
        entrada=next(s for s in self.servicios if s.nombre==self.entrada)
        if self.modo=="http" and self.puerto is None:raise ValueError("El servicio HTTP requiere puerto.")
        if self.modo=="comando" and (self.puerto is not None or self.crud is not None or not entrada.codigo or not entrada.comando):
            raise ValueError("El modo comando requiere entrada de codigo con argv fijo, sin puerto ni CRUD HTTP.")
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
        if self.recursos_aux is not None:
            if not self.aprovisionamiento:raise ValueError("Recursos auxiliares sin aprovisionamiento.")
            runtime_policy.validate_limits(self.recursos_aux)
        provisionados={p.servicio for p in self.aprovisionamiento}
        if len(provisionados)!=len(self.aprovisionamiento) or not provisionados<={s.nombre for s in self.servicios if s.codigo}:
            raise ValueError("Aprovisionamiento requiere un servicio de codigo unico.")
        for s in self.servicios:
            if s.nombre in provisionados:
                runtime_deps.entorno(s)
                if any(p==runtime_deps.MOUNT or p.startswith(runtime_deps.MOUNT+"/") or runtime_deps.MOUNT.startswith(p+"/") for p in [*s.volumenes.values(),*s.temporales]):
                    raise ValueError("Ruta de cache Docker reservada.")
        return self

def _pin(ref):
    ref=_image(ref)
    try:ident=_docker("image","inspect",ref,"--format","{{.Id}}",timeout=15)
    except RuntimeError:
        # Public repositories approved by the operator; never arbitrary registry URLs.
        _docker("pull",runtime_policy.pull_ref(ref),timeout=240)
        ident=_docker("image","inspect",ref,"--format","{{.Id}}",timeout=15)
    if not _ID.fullmatch(ident):raise ValueError("Imagen sin identidad verificable.")
    raw=json.loads(_docker("image","inspect",ref,"--format","{{json .RepoDigests}}",timeout=15))
    if not isinstance(raw,list):raise ValueError("Identidades de imagen no verificables.")
    digest=runtime_policy.matching_digest(ref,raw)
    if _docker("image","inspect",digest,"--format","{{.Id}}",timeout=15)!=ident:
        raise ValueError("El digest no corresponde a la imagen inspeccionada.")
    return {"id":ident,"digest":digest}

def planificar(c):
    c=ContratoGeneral.model_validate(c)
    c=runtime_policy.adapt_contract(c,*runtime_policy.host_capacity(_docker))
    images={s.nombre:_pin(s.imagen) for s in c.servicios}
    proxy=_pin("node:22-alpine") if c.modo=="http" else None
    contrato=c.model_dump()
    if c.modo=="http":contrato.pop("modo",None)
    extra={}
    if c.aprovisionamiento:
        extra={"deps_helper":_pin("python:3.12-alpine"),"deps_aux_sha256":runtime_deps.auxiliar_sha()}
    else:contrato.pop("aprovisionamiento",None)
    return {"perfil":PROFILE,"contrato":contrato,"imagenes":images,"proxy":proxy,"imagen":proxy["id"] if proxy else images[c.entrada]["id"],**extra}

def es_general(runtime):
    return bool(runtime and runtime.get("perfil")==PROFILE)

def es_comando(runtime):
    return es_general(runtime) and runtime["contrato"].get("modo")=="comando"

def imagenes_fijadas(runtime):
    return [*runtime["imagenes"].values(), *([runtime["proxy"]] if runtime.get("proxy") else []), *([runtime["deps_helper"]] if runtime.get("deps_helper") else [])]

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
    if set(d["imagenes"])!={s.nombre for s in c.servicios} or any(not _ID.fullmatch(i["id"]) for i in imagenes_fijadas(d)) or (c.modo=="http") != bool(d.get("proxy")):raise ValueError("Imágenes no fijadas.")
    if c.aprovisionamiento:
        runtime_deps._helper(d)
        if set(d.get("cache_dependencias",{}))!={p.servicio for p in c.aprovisionamiento}:raise ValueError("Registro de dependencias incompleto.")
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
           "cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],
           "networks":["private"],"environment":env,
           **runtime_policy.compose_limits(runtime_policy.limits(s,"runtime"),s.temporales)}
        if s.comando:v["command"]=[x.replace("$","$$") for x in s.comando]
        if s.codigo:
            v["working_dir"]="/workspace";v["volumes"]=["./app:/workspace:ro"]
        if any(p.servicio==s.nombre and p.runtime for p in c.aprovisionamiento):
            key="deps-"+s.nombre
            if portable:
                volumes[key]={"external":True,"name":"${COMPOSE_PROJECT_NAME}_"+key}
            else:
                volumes[key]={"external":True,"name":runtime_deps._volumen(d["cache_dependencias"][s.nombre])}
            v.setdefault("volumes",[]).append(key+":"+runtime_deps.MOUNT+":ro")
        for name,p in s.volumenes.items():
            # Volumes are per service; no accidental sharing between containers.
            key=s.nombre+"-"+name
            volumes[key]={};v.setdefault("volumes",[]).append(key+":"+p)
        if s.salud:v["healthcheck"]={"test":["CMD",*[x.replace("$","$$") for x in s.salud]],"interval":"2s","timeout":"3s","retries":30}
        if s.depende:v["depends_on"]={n:{"condition":"service_healthy" if next(x for x in c.servicios if x.nombre==n).salud else "service_started"} for n in s.depende}
        services[s.nombre]=v
    if c.modo=="http":
        services["proxy"]={"image":d["proxy"]["digest" if portable else "id"],"command":["node","/proxy.cjs"],"user":"1000:1000",
            "read_only":True,"cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],"pids_limit":64,"mem_limit":"128m","cpus":0.5,
            "networks":["private","ingress"],"volumes":["./proxy.cjs:/proxy.cjs:ro"],"ports":["127.0.0.1::8080"],
            "environment":{"OPENMELD_UPSTREAM":c.entrada,"OPENMELD_PORT":str(c.puerto)}}
    if not portable:
        for v in services.values():v["labels"]={"openmeld.managed":"1","openmeld.project":d["pid"],"openmeld.runtime":d["token"]}
    return {"services":services,"networks":{"private":{"internal":True},**({"ingress":{}} if c.modo=="http" else {})},"volumes":volumes}

def _cmd(root,d,prueba,*args,timeout=90,capturar=False):
    p=_file(root/("compose-test.json" if prueba else "compose-user.json"))
    p.write_text(json.dumps(_compose(d,prueba)),encoding="utf-8")
    env=_file(root/"empty.env");env.write_text("",encoding="utf-8")
    name="openmeld-general-"+d["token"]+("-test" if prueba else "-user")
    return _docker("compose","--project-name",name,"--project-directory",str(root),"--env-file",str(env),"-f",str(p),*args,timeout=timeout,cwd=root,**({"capturar":True} if capturar else {}))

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

async def auditar_imagen(image,segundos=180):
    if not _ID.fullmatch(image):raise ValueError("Imagen no fijada.")
    exe=shutil.which("trivy")
    if not exe:raise ValueError("Trivy no disponible para revisar imágenes.")
    with tempfile.TemporaryDirectory(prefix="openmeld-image-scan-") as tmp:
        code,out=await preflight._run(exe,["image","--config","","--ignorefile","","--secret-config","","--scanners","vuln,secret","--format","json","--quiet","--skip-version-check","--timeout",str(segundos)+"s",image],Path(tmp),segundos+30)
        try:
            data=json.loads(out);rows=data.get("Results")
            if code!=0 or not isinstance(rows,list) or not rows:raise ValueError("Análisis de imagen incompleto.")
            if any(x.get("Severity") in ("HIGH","CRITICAL") for r in rows for x in r.get("Vulnerabilities") or []) or any(r.get("Secrets") for r in rows):
                raise ValueError("Imagen con vulnerabilidades altas/críticas o secretos.")
        except (TypeError,KeyError,json.JSONDecodeError):raise ValueError("Análisis de imagen incompleto.") from None


async def auditar_imagenes(runtime):
    """Use a trusted scanner for every pinned image. Missing results are not passes."""
    contrato=ContratoGeneral.model_validate(runtime["contrato"])
    tiempos={}
    for s in contrato.servicios:
        image=runtime["imagenes"][s.nombre]["id"]
        if s.recursos_build:
            tiempos[image]=max(tiempos.get(image,180),runtime_policy.limits(s,"build").timeout_seg)
    for image in {v["id"] for v in imagenes_fijadas(runtime)}:
        await auditar_imagen(image,tiempos.get(image,180))

async def preparar(pid,version,runtime,source,*,preflight_verificado=False):
    c=ContratoGeneral.model_validate(runtime["contrato"])
    # Stop only this project's prior runtime before reserving its build.
    # The stored contract is checked again in the implementation.
    if _config(pid,version):
        await asyncio.to_thread(detener,pid)
    async with runtime_admission.reserve(_docker,runtime_admission.general_demand(c,"build"),wait_seconds=runtime_admission.runtime_policy.contention_wait()):
        return await _preparar(pid,version,runtime,source,preflight_verificado=preflight_verificado)


async def _preparar(pid,version,runtime,source,*,preflight_verificado=False):
    c=ContratoGeneral.model_validate(runtime["contrato"])
    root=_raiz(pid,version);_guard(root);root.mkdir(parents=True,exist_ok=True)
    old=_config(pid,version)
    if old:
        await asyncio.to_thread(detener,pid)
        if any(old.get(k)!=runtime.get(k) for k in ("contrato","imagenes","proxy","deps_helper","deps_aux_sha256")):raise ValueError("Contrato de Docker cambió.")
        d=old
    else:
        names={n for s in c.servicios for n in s.secretos.values()}
        d={**runtime,"pid":pid,"version":version,"token":secrets.token_hex(12),
           "secretos":{g:{n:secrets.token_hex(24) for n in names} for g in ("test","user")}}
    app=root/"app"
    runtime_policy.ensure_disk(root,preflight.arbol_seguro(source))
    if app.exists():_guard(app);shutil.rmtree(app)
    entrega_local._copiar(source,app)
    if not es_comando(runtime):shutil.copyfile(_PROXY,_file(root/"proxy.cjs"))
    if c.aprovisionamiento:
        d["cache_dependencias"]=await runtime_deps.preparar(runtime,app,preflight_verificado=preflight_verificado)
    _file(root/"state.json").write_text(json.dumps(d),encoding="utf-8")
    # Commands execute only in disposable offline containers, with a dedicated writable copy.
    for p in c.build:
        s=next(x for x in c.servicios if x.nombre==p.servicio)
        name="openmeld-build-"+secrets.token_hex(12)
        lim=runtime_policy.limits(s,"build")
        try:
            await runtime_admission.blocking(_docker,"run","--rm","--name",name,"--pull","never","--network","none",
                "--cap-drop","ALL","--security-opt","no-new-privileges","--read-only","--user",s.usuario,
                *runtime_policy.docker_flags(lim),
                *(runtime_deps.entorno(s) if c.aprovisionamiento else []),*runtime_deps.montajes(d.get("cache_dependencias",{}),s.nombre),
                "--mount",f"type=bind,source={app.resolve()},target=/workspace","-w","/workspace",
                "--entrypoint",p.comando[0],runtime["imagenes"][s.nombre]["id"],*p.comando[1:],timeout=lim.timeout_seg)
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
    if not es_comando(d):h.update(hashlib.sha256(_file(root/"proxy.cjs").read_bytes()).digest())
    if d["contrato"].get("aprovisionamiento"):
        records=d.get("cache_dependencias",{})
        runtime_deps.verificar_registros(d,records)
        h.update(json.dumps({k:{"clave":v["clave"],"inventario":v["inventario"]} for k,v in records.items()},sort_keys=True).encode())
    for p in sorted(app.rglob("*")):
        if p.is_file():h.update(p.relative_to(app).as_posix().encode()+b"\0"+hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()

def _url(root,d,prueba):
    try:p=_cmd(root,d,prueba,"port","proxy","8080",timeout=15)
    except RuntimeError:return None
    if re.fullmatch(r"127\.0\.0\.1:[0-9]{1,5}",p):return "http://"+p
    return None

async def iniciar(pid,version,prueba=False,huella_esperada=None):
    d=_config(pid,version)
    if not d:raise ValueError("Runtime no preparado.")
    c=ContratoGeneral.model_validate(d["contrato"])
    project="openmeld-general-"+d["token"]+("-test" if prueba else "-user")
    async with runtime_admission.reserve(_docker,runtime_admission.general_demand(c,"runtime"),replace_project=project,wait_seconds=runtime_admission.runtime_policy.contention_wait()):
        return await _iniciar(pid,version,prueba,huella_esperada)


async def _iniciar(pid,version,prueba=False,huella_esperada=None):
    root=_raiz(pid,version);d=_config(pid,version)
    if not d or not huella_esperada or await asyncio.to_thread(huella,pid,version)!=huella_esperada:raise ValueError("Artefactos Docker no verificados.")
    if es_comando(d):raise ValueError("La entrega de consola se ejecuta por su comando, no por una URL.")
    try:
        await runtime_admission.blocking(_cmd,root,d,prueba,"up","-d","--pull","never","--no-build",timeout=100)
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
    if not es_comando(runtime):shutil.copyfile(_PROXY,reserved/"proxy.cjs")
    compose=_compose(runtime,False,portable=True)
    (reserved/"compose.yaml").write_text(json.dumps(compose,indent=2),encoding="utf-8")
    contrato_exportado=json.loads(json.dumps(runtime["contrato"]))
    if contrato_exportado.get("aprovisionamiento"):
        for service in contrato_exportado["servicios"]:
            service["imagen"]=runtime["imagenes"][service["nombre"]]["digest"]
        (reserved/"imagenes-fijadas.json").write_text(json.dumps({"servicios":runtime["imagenes"],"proxy":runtime.get("proxy"),"auxiliar":runtime.get("deps_helper"),"auxiliar_sha256":runtime.get("deps_aux_sha256")},indent=2),encoding="utf8")
    (reserved/"contrato.json").write_text(json.dumps(contrato_exportado,indent=2,ensure_ascii=False),encoding="utf-8")
    c=ContratoGeneral.model_validate(runtime["contrato"])
    if c.aprovisionamiento:
        state=_config(pid,version)
        runtime_deps.exportar(reserved,runtime,state["cache_dependencias"])
    names=sorted({n for s in c.servicios for n in s.secretos.values()})
    (reserved/".env.example").write_text("".join("OPENMELD_"+n.upper().replace("-","_")+"=REEMPLAZAR_HEX\n" for n in names),encoding="utf-8")
    if es_comando(runtime):
        import shlex
        entrada=next(s for s in c.servicios if s.nombre==c.entrada)
        argv=" ".join(shlex.quote(x) for x in entrada.comando)
        (reserved/"README.md").write_text("# Entorno de comando probado\n\nDesde esta carpeta, configura los secretos locales de .env.example si los hay.\n\nEjemplo en shell POSIX: `docker compose run --rm "+c.entrada+" "+argv+"`\n\nAgrega los argumentos de la aplicacion al final. No hay puerto HTTP. Las imagenes estan fijadas por digest. Consulta los criterios y la evidencia de pruebas en openmeld-docs.\n",encoding="utf-8")
        return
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

async def verificar_comandos(pid,version,huella_esperada,historias):
    d=_config(pid,version)
    if not d:raise ValueError("Runtime no preparado.")
    c=ContratoGeneral.model_validate(d["contrato"])
    project="openmeld-general-"+d["token"]+"-test"
    historias=list(historias)
    cpu,mem=runtime_admission.general_demand(c,"runtime")
    if any((h.get("comprobacion") or {}).get("archivos") for h in historias):
        cpu+=runtime_scratch.CPU;mem+=runtime_scratch.MEMORY_MIB
    async with runtime_admission.reserve(_docker,(cpu,mem),replace_project=project,wait_seconds=runtime_admission.runtime_policy.contention_wait()):
        return await _verificar_comandos(pid,version,huella_esperada,historias)


async def _verificar_comandos(pid,version,huella_esperada,historias):
    """Run only the sealed entrypoint plus the sealed criterion arguments."""
    from .herramientas.github_investigacion import _ocultar_secretos
    from .orquestacion_v2 import Comprobacion
    from .validacion import artefactos
    d=_config(pid,version)
    if not d or not es_comando(d) or await asyncio.to_thread(huella,pid,version)!=huella_esperada:
        raise ValueError("Artefacto de consola no verificado.")
    c=ContratoGeneral.model_validate(d["contrato"])
    entrada=next(s for s in c.servicios if s.nombre==c.entrada)
    root=_raiz(pid,version)
    hechos={}
    keeper_image=None
    if any((h.get("comprobacion") or {}).get("archivos") for h in historias):
        # Trusted system helper, not an image chosen by the application.
        keeper_image=(d.get("deps_helper") or await asyncio.to_thread(_pin,"python:3.12-alpine"))["id"]
        await auditar_imagen(keeper_image)
    for h in historias:
        p=h.get("comprobacion") or {}
        if p.get("tipo")!="comando":
            hechos[h["id"]]={"ok":False,"motivo":"El criterio no tiene una prueba de comando aprobada."}
            continue
        prueba=Comprobacion.model_validate(p)
        await asyncio.to_thread(detener_prueba,pid,version)
        try:
            opciones=["run","--rm","-T","--pull","never"]
            timeout=runtime_policy.limits(entrada,"runtime").timeout_seg
            archivos=[]
            if prueba.archivos:
                artefactos.validar_montajes(entrada)
                # Hard tmpfs quota; the application never receives a host path.
                lim=runtime_policy.limits(entrada,"runtime")
                size=min(lim.tmpfs_mib,preflight.MAX_UNPACKED//(1024*1024))
                with tempfile.TemporaryDirectory(prefix="qa-output-",dir=root) as td:
                    salida_dir=Path(td)
                    nombre="openmeld-qa-output-run-"+secrets.token_hex(12)
                    async with runtime_scratch.output_volume(_docker,keeper_image,entrada.usuario,size,timeout) as (vol,keeper):
                        try:
                            r=await runtime_scratch._thread(_cmd,root,d,True,*opciones,"--name",nombre,
                                "--volume",vol+":"+artefactos.MOUNT,
                                c.entrada,*entrada.comando,*prueba.argumentos,timeout=timeout,capturar=True)
                        finally:
                            await runtime_scratch._thread(runtime_scratch._remove,_docker,"container",nombre)
                        await runtime_scratch.collect(_docker,keeper,salida_dir,[a.ruta for a in prueba.archivos],
                            preflight.MAX_FILE,preflight.MAX_UNPACKED,preflight.MAX_FILES)
                    preflight.arbol_seguro(salida_dir)
                    with tempfile.TemporaryDirectory(prefix="openmeld-qa-scan-") as scan_dir:
                        av=await preflight.antivirus(salida_dir,Path(scan_dir))
                    if av["estado"]!="ok":raise ValueError("Antivirus de resultados incompleto.")
                    archivos=artefactos.observar(salida_dir,prueba.archivos)
            else:
                r=await runtime_admission.blocking(_cmd,root,d,True,*opciones,
                    c.entrada,*entrada.comando,*prueba.argumentos,timeout=timeout,capturar=True)
            salida=r["salida"]
            segura=not any(x for _,x in _ocultar_secretos(salida))
            ok=(segura and not r["truncado"] and r["codigo"]==0 and salida==prueba.texto
                and artefactos.coincide(prueba.archivos,archivos))
            hechos[h["id"]]={"argumentos":prueba.argumentos,"codigo":r["codigo"],"salida":salida if segura else "[ocultada]",
                "ok":ok,"truncado":r["truncado"],"entrada":c.entrada,"argv":entrada.comando,
                **({"archivos":archivos} if prueba.archivos else {})}
        except (RuntimeError,OSError,ValueError):
            hechos[h["id"]]={"ok":False,"motivo":"No se completo la ejecucion aislada."}
        finally:
            await asyncio.to_thread(detener_prueba,pid,version)
        if await asyncio.to_thread(huella,pid,version)!=huella_esperada:
            raise ValueError("El artefacto cambio durante la ejecucion.")
    return {"comandos":hechos}

async def validar(pid,version,runtime,source,nombre,captura,*,historias=()):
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
        h=await preparar(pid,version,runtime,source,**({"preflight_verificado":True} if runtime["contrato"].get("aprovisionamiento") else {}))
    except runtime_policy.CapacityError:raise
    except (OSError,ValueError,RuntimeError) as exc:
        res.append(motor._r("build","Construcción aislada","Construcción","Docker","fallo",motor._cola(str(exc))))
        return res,None,None,None
    res.append(motor._r("build","Preparación del artefacto","Construcción","Docker","ok",f"{len(runtime['contrato']['build'])} comandos de construcción completados; 0 significa ejecución directa de fuente."))
    if runtime["contrato"].get("aprovisionamiento"):
        records=_config(pid,version)["cache_dependencias"]
        res.append(motor._r("dependencias_docker","Dependencias persistentes","Construccion","Docker + gestores nativos","ok",str(sum(len(x["purls"]) for x in records.values()))+" identidades auditadas; cache inmutable, build offline."))
    av=await validar_artefactos(pid,version)
    res.append(motor._r("av_runtime","Antivirus del artefacto","Seguridad","Antivirus","ok",av["detalle"]))
    with tempfile.TemporaryDirectory(prefix="openmeld-general-artifact-") as tmp:
        trivy,packages=await fuentes_docker.inventario(_raiz(pid,version)/"app",Path(tmp))
        if trivy["estado"]!="ok" or await fuentes_docker.osv_purls(packages):
            raise ValueError("Auditoría de dependencias/secretos del artefacto no superada.")
    res.append(motor._r("artefacto_audit","Auditoría del artefacto","Seguridad","Trivy + OSV","ok",trivy["detalle"]))
    datos=None
    if es_comando(runtime):
        datos=await verificar_comandos(pid,version,h,historias)
        hechos=list(datos["comandos"].values())
        ok=bool(hechos) and all(x["ok"] for x in hechos)
        res.append(motor._r("runtime_multi","Ejecucion de comandos","Pruebas","Docker Compose","ok" if ok else "fallo",
                            "Comandos de entrada ejecutados en contenedores aislados." if ok else "Falta una ejecucion de comando conforme a los criterios."))
        res.append(motor._r("humo","Resultado de consola","Pruebas","Docker","ok" if ok else "fallo",
                            str(sum(x["ok"] for x in hechos))+"/"+str(len(hechos))+" casos exactos de consola."))
        return res,h,None,datos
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
    except runtime_policy.CapacityError:raise
    except (OSError,ValueError,RuntimeError,httpx.HTTPError) as exc:
        res.append(motor._r("runtime_multi","Servicios Docker","Pruebas","Docker Compose","fallo",motor._cola(str(exc))))
        return res,h,None,datos

