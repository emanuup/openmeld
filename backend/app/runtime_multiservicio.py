"""Declarative, project-owned Docker Compose runtime. No model-provided Compose or shell."""
import asyncio
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Literal
import httpx
from pydantic import BaseModel, Field, field_validator
from . import workspace, entrega_local
from .validacion import preflight, sandbox

PROFILE = "node-postgres-v1"
NODE = "node:22-alpine"
POSTGRES = "postgres:15-alpine"
_ID = re.compile(r"sha256:[a-f0-9]{64}")
_ENTRY = re.compile(r"(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.(?:js|mjs|cjs)")
_PACKAGE = re.compile(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*")
_VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?")
_API = re.compile(r"/api/(?:[a-zA-Z0-9_-]+/)*[a-zA-Z0-9_-]+")

class Crud(BaseModel):
    ruta: str
    crear: dict
    actualizar: dict
    id_campo: str = "id"

    @field_validator("ruta")
    @classmethod
    def ruta_valida(cls, v):
        if not _API.fullmatch(v): raise ValueError("Ruta API local inválida.")
        return v

    @field_validator("crear", "actualizar")
    @classmethod
    def datos(cls, v):
        from .herramientas.github_investigacion import _ocultar_secretos
        s=json.dumps(v,ensure_ascii=False)
        if not v or len(s)>8000 or any(oculta for _,oculta in _ocultar_secretos(s)):
            raise ValueError("Datos de QA deben ser ficticios y acotados.")
        if any(not isinstance(x,(str,int,float,bool,type(None))) for x in v.values()):
            raise ValueError("La prueba CRUD inicial admite campos escalares.")
        return v

    @field_validator("id_campo")
    @classmethod
    def id_valido(cls, v):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",v):raise ValueError("Campo identificador inválido.")
        return v

class Contrato(BaseModel):
    perfil: Literal["node-postgres-v1"] = PROFILE
    entrada: str
    dependencias: dict[str,str] = Field(default_factory=dict)
    crud: Crud | None = None

    @field_validator("entrada")
    @classmethod
    def entrada_valida(cls, v):
        from .orquestacion_v2 import ruta_valida
        if not _ENTRY.fullmatch(v) or not ruta_valida(v): raise ValueError("Entrada Node fuera del código de servidor autorizado.")
        return v

    @field_validator("dependencias")
    @classmethod
    def dependencias_validas(cls, v):
        if any(not _PACKAGE.fullmatch(k) or not _VERSION.fullmatch(x) for k,x in v.items()):
            raise ValueError("Dependencias nuevas necesitan nombre npm y versión exacta.")
        return v

def _docker(*args, timeout=100, cwd=None, capturar=False):
    # Never invoke a shell or inherit Docker/Compose configuration from the model.
    if capturar:
        import threading
        datos=bytearray()
        truncado=False
        try:
            with subprocess.Popen(["docker",*args],cwd=cwd,env=sandbox._entorno(),
                    stdout=subprocess.PIPE,stderr=subprocess.DEVNULL) as proc:
                def recoger():
                    nonlocal truncado
                    while chunk:=proc.stdout.read(8192):
                        libre=max(0,65536-len(datos))
                        datos.extend(chunk[:libre])
                        truncado=truncado or len(chunk)>libre
                lector=threading.Thread(target=recoger,daemon=True)
                lector.start()
                try:proc.wait(timeout=timeout)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                    raise RuntimeError("Docker no completo la ejecucion de comando.") from None
                finally:lector.join()
                try:salida=datos.decode("utf-8").replace("\r\n","\n").rstrip("\n")
                except UnicodeError:salida="";truncado=True
                return {"codigo":proc.returncode,"salida":salida,"truncado":truncado}
        except OSError as exc:raise RuntimeError("Docker no disponible para comando.") from exc
    try:
        r=subprocess.run(["docker",*args],cwd=cwd,env=sandbox._entorno(),capture_output=True,
                         encoding="utf-8",errors="replace",timeout=timeout)
    except (OSError,subprocess.TimeoutExpired) as e:raise RuntimeError("Docker no completó la operación multiservicio.") from e
    if r.returncode:raise RuntimeError("Docker no completó la operación multiservicio: "+str(args[-1])[:80])
    return r.stdout.strip()

def imagenes():
    imgs={}
    for name,tag in (("imagen",NODE),("imagen_db",POSTGRES)):
        ident=_docker("image","inspect",tag,"--format","{{.Id}}",timeout=15)
        if not _ID.fullmatch(ident):raise ValueError("Imagen no verificable.")
        imgs[name]=ident
        digests=json.loads(_docker("image","inspect",tag,"--format","{{json .RepoDigests}}",timeout=15))
        official="node" if name=="imagen" else "postgres"
        digest=next((x for x in digests or [] if re.fullmatch(official+r"@sha256:[a-f0-9]{64}",x)),None)
        if not digest:raise ValueError("Imagen oficial sin digest reproducible.")
        imgs["node_digest" if name=="imagen" else "db_digest"]=digest
    return imgs

def planificar(contrato):
    c=Contrato.model_validate(contrato).model_dump()
    return {"perfil":PROFILE,"contrato":c,**imagenes()}

async def resolver_dependencias(repo,runtime):
    """Only approved exact registry dependencies; lock generation never runs scripts."""
    c=Contrato.model_validate(runtime["contrato"])
    if not c.dependencias:return
    if preflight.manifiesto(repo)["estado"]!="ok":
        raise ValueError("Se requiere un manifiesto reproducible antes de añadir dependencias.")
    path=repo/"package.json";pkg=json.loads(path.read_text(encoding="utf-8"))
    if any(pkg.get(k) for k in ("overrides","workspaces","bundleDependencies","bundledDependencies")):
        raise ValueError("Resolución especial de paquetes no admitida automáticamente.")
    for group in ("dependencies","devDependencies","optionalDependencies","peerDependencies"):
        for k,v in (pkg.get(group) or {}).items():
            if not isinstance(v,str) or not _PACKAGE.fullmatch(k) or not re.fullmatch(r"[0-9A-Za-z*.^~<>=| +\-]+",v):
                raise ValueError("Dependencia original no verificable en el registro npm.")
    deps=pkg.setdefault("dependencies",{})
    for name,version in c.dependencias.items():
        deps[name]=version
    path.write_text(json.dumps(pkg,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    with sandbox.imagen_fijada(runtime["imagen"]):
        r=await sandbox.ejecutar(["npm","install","--package-lock-only","--ignore-scripts","--no-audit","--no-fund","--fetch-retries=0"],repo,timeout=180,red=True)
    if r["codigo"]!=0 or preflight.manifiesto(repo)["estado"]!="ok":
        raise ValueError("No se obtuvo un lock reproducible para las dependencias aprobadas.")
    lock=preflight._json(repo/"package-lock.json")
    for n,v in c.dependencias.items():
        if lock["packages"].get("node_modules/"+n,{}).get("version")!=v:
            raise ValueError("La versión resuelta no coincide con la aprobada.")
    seguridad=await preflight.revisar(repo,incluir_guarddog=False)
    if seguridad["estado"]!="sin_hallazgos":
        raise ValueError("Las nuevas dependencias no completaron los controles obligatorios.")

def es_multi(runtime):
    return bool(runtime and runtime.get("perfil")==PROFILE)

def _raiz(pid,version):
    if not re.fullmatch(r"[A-Za-z0-9_-]{16}",version):raise ValueError("Versión inválida.")
    return workspace.proyecto(pid)/"multiservicio"/version

def _seguro(p):
    from .runtime_local import _padres
    _padres(p)

def _config(pid,version):
    raiz=_raiz(pid,version);_seguro(raiz)
    f=raiz/"estado.json"
    if not f.is_file():return None
    if f.is_symlink() or getattr(f.lstat(),"st_file_attributes",0)&0x400:raise ValueError("Registro no seguro.")
    d=json.loads(f.read_text(encoding="utf-8"))
    if d.get("pid")!=pid or d.get("version")!=version or not re.fullmatch(r"[a-f0-9]{24}",d.get("token","")):
        raise ValueError("Registro multiservicio inválido.")
    for k in ("imagen","imagen_db"):
        if not _ID.fullmatch(d.get(k,"")):raise ValueError("Imagen no fijada.")
    for k in ("password_test","password_user"):
        if not re.fullmatch(r"[a-f0-9]{48}",d.get(k,"")):raise ValueError("Credencial local no válida.")
    Contrato.model_validate(d["contrato"])
    return d

def existe(pid,version):
    return _config(pid,version) is not None

def _nombre(d,prueba):
    return "openmeld-ms-"+d["token"]+("-test" if prueba else "-user")

def _compose(d,prueba,portable=False):
    c=Contrato.model_validate(d["contrato"])
    password="${OPENMELD_DB_PASSWORD:?Configura .env}" if portable else d["password_test" if prueba else "password_user"]
    app={"image":d["imagen"],"command":["node",c.entrada],"working_dir":"/app",
         "user":"1000:1000","read_only":True,"cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],
         "tmpfs":["/tmp:rw,noexec,nosuid,size=64m"],"mem_limit":"512m","cpus":1.0,"pids_limit":128,
         "environment":{"PORT":"8080","PGHOST":"db","PGPORT":"5432","PGDATABASE":"openmeld","PGUSER":"openmeld","PGPASSWORD":password,
                        "DATABASE_URL":"postgresql://openmeld:"+password+"@db:5432/openmeld"},
         "depends_on":{"db":{"condition":"service_healthy"}},
         "networks":["private"],"volumes":["./app:/app:ro"]}
    db={"image":d["imagen_db"],"user":"70:70","read_only":True,"cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],
        "tmpfs":["/tmp:rw,noexec,nosuid,size=64m","/var/run/postgresql:rw,nosuid,size=16m,uid=70,gid=70"],
        "mem_limit":"512m","cpus":1.0,"pids_limit":128,
        "environment":{"POSTGRES_USER":"openmeld","POSTGRES_PASSWORD":password,"POSTGRES_DB":"openmeld","PGDATA":"/var/lib/postgresql/data"},
        "healthcheck":{"test":["CMD","pg_isready","-h","127.0.0.1","-U","openmeld","-d","openmeld"],"interval":"1s","timeout":"3s","retries":45},
        "networks":["private"],"volumes":["database:/var/lib/postgresql/data"]}
    proxy={"image":d["imagen"],"command":["node","/proxy.cjs"],"user":"1000:1000",
           "read_only":True,"cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],
           "mem_limit":"128m","cpus":0.5,"pids_limit":64,"networks":["private","ingress"],
           "volumes":["./proxy.cjs:/proxy.cjs:ro"],"ports":["127.0.0.1::8080"],
           "depends_on":{"app":{"condition":"service_started"}}}
    if portable:
        # Reproducible source export; no local data or generated password.
        app.pop("image");app.pop("volumes")
        app["build"]={"context":".","dockerfile":"Dockerfile.openmeld"}
        proxy["ports"]=["127.0.0.1:8080:8080"]
        proxy["image"]=d.get("node_digest") or NODE
        proxy["volumes"]=["./openmeld-proxy.cjs:/proxy.cjs:ro"]
        db["image"]=d.get("db_digest") or POSTGRES
    else:
        labels={"openmeld.managed":"1","openmeld.project":d["pid"],"openmeld.runtime":d["token"]}
        app["labels"]=labels;db["labels"]=labels;proxy["labels"]=labels
    return {"services":{"app":app,"db":db,"proxy":proxy},"networks":{"private":{"internal":True},"ingress":{}},"volumes":{"database":{}}}

def exportar(destino,runtime):
    c=Contrato.model_validate(runtime["contrato"])
    for nombre in ("node_digest","db_digest"):
        imagen="node" if nombre=="node_digest" else "postgres"
        if not re.fullmatch(imagen+r"@sha256:[a-f0-9]{64}",runtime.get(nombre,"")):
            raise ValueError("Falta imagen reproducible para la entrega.")
    reservados=("compose.openmeld.yaml","Dockerfile.openmeld","Dockerfile.openmeld.dockerignore",
                "openmeld-proxy.cjs",".env.openmeld.example")
    if any((destino/n).exists() for n in reservados):
        raise ValueError("La fuente ocupa un nombre reservado de la entrega multiservicio.")
    (destino/"compose.openmeld.yaml").write_text(json.dumps(_compose(runtime,False,portable=True),indent=2),encoding="utf-8")
    shutil.copyfile(Path(__file__).with_name("runtime_proxy.cjs"),destino/"openmeld-proxy.cjs")
    pkg=preflight._json(destino/"package.json")
    vite="vite" in {**(pkg.get("dependencies") or {}),**(pkg.get("devDependencies") or {})}
    dockerfile=("FROM "+runtime["node_digest"]+"\nWORKDIR /app\nCOPY package.json package-lock.json ./\n"
        +"RUN npm ci --ignore-scripts --no-audit --no-fund\nCOPY . .\n"
        +"RUN --network=none npm --ignore-scripts run build"+(" -- --base=/" if vite else "")+"\n"
        +"USER node\nCMD "+json.dumps(["node",c.entrada])+"\n")
    (destino/"Dockerfile.openmeld").write_text(dockerfile,encoding="utf-8")
    (destino/"Dockerfile.openmeld.dockerignore").write_text(
        ".git\nnode_modules\ndist\nbuild\nout\n.env*\n**/.env*\n**/*.pem\n**/*.key\n**/credentials.json\n**/secrets.json\n",encoding="utf-8")
    (destino/".env.openmeld.example").write_text("OPENMELD_DB_PASSWORD=REEMPLAZAR_POR_HEX_ALEATORIO\n",encoding="utf-8")
    if not (destino/"README.md").exists():
        (destino/"README.md").write_text("# Aplicación\n\nConsulta openmeld-docs/inicio.md para instalar y ejecutar el entorno Docker.\n",encoding="utf-8")

def _archivo(raiz,d,prueba):
    f=raiz/("compose-test.json" if prueba else "compose-user.json")
    if f.is_symlink() or f.exists() and getattr(f.lstat(),"st_file_attributes",0)&0x400:raise ValueError("Compose no seguro.")
    f.write_text(json.dumps(_compose(d,prueba)),encoding="utf-8")
    return f

def _cmd(raiz,d,prueba,*args,timeout=100):
    f=_archivo(raiz,d,prueba)
    env=raiz/"empty.env"
    if env.is_symlink() or env.exists() and getattr(env.lstat(),"st_file_attributes",0)&0x400:raise ValueError("Entorno no seguro.")
    env.write_text("",encoding="utf-8")
    return _docker("compose","--project-name",_nombre(d,prueba),"--project-directory",str(raiz),
                   "--env-file",str(env),"-f",str(f),*args,timeout=timeout,cwd=raiz)

def _registros(pid):
    base=workspace.proyecto(pid)/"multiservicio"
    if not base.exists():return []
    _seguro(base)
    return [(p,_config(pid,p.name)) for p in base.iterdir() if p.is_dir() and re.fullmatch(r"[A-Za-z0-9_-]{16}",p.name)]

def detener(pid, *, eliminar=False):
    for raiz,d in _registros(pid):
        if not d:continue
        for prueba in (True,False):
            # Compose owns only resources of its random project name; never remove
            # shared/external networks or volumes. Test data always disposable.
            _cmd(raiz,d,prueba,"down",*(["--volumes"] if prueba or eliminar else []),timeout=65)

def detener_prueba(pid,version):
    d=_config(pid,version)
    if d:_cmd(_raiz(pid,version),d,True,"down","--volumes",timeout=65)

def preparar(pid,version,runtime,fuente,construido):
    c=Contrato.model_validate(runtime["contrato"])
    raiz=_raiz(pid,version);_seguro(raiz)
    raiz.mkdir(parents=True,exist_ok=True)
    anterior=_config(pid,version)
    if anterior:
        detener(pid)
        if any(anterior[k]!=runtime[k] for k in ("imagen","imagen_db","contrato")):raise ValueError("El contrato aprobado cambió.")
        d=anterior
    else:
        d={"pid":pid,"version":version,"token":secrets.token_hex(12),"password_test":secrets.token_hex(24),
           "password_user":secrets.token_hex(24),**runtime}
    app=raiz/"app"
    if app.exists():
        _seguro(app);shutil.rmtree(app)
    entrega_local._copiar(fuente,app)
    if not (app/c.entrada).is_file():raise ValueError("Falta la entrada de servidor aprobada.")
    for name in ("dist","build","out","node_modules"):
        src=construido/name
        if not src.is_dir():continue
        # npm .bin contains platform-specific links, not needed by node entry.
        preflight.arbol_seguro(src,{".bin"} if name=="node_modules" else ())
        shutil.copytree(src,app/name,ignore=shutil.ignore_patterns(".bin") if name=="node_modules" else None)
    if not any((app/n/"index.html").is_file() for n in ("dist","build","out")):raise ValueError("Falta el frontend construido.")
    proxy=raiz/"proxy.cjs"
    if proxy.is_symlink() or proxy.exists() and getattr(proxy.lstat(),"st_file_attributes",0)&0x400:raise ValueError("Proxy no seguro.")
    shutil.copyfile(Path(__file__).with_name("runtime_proxy.cjs"),proxy)
    f=raiz/"estado.json"
    if f.is_symlink():raise ValueError("Registro no seguro.")
    f.write_text(json.dumps(d),encoding="utf-8")
    return huella(pid,version)

async def validar_artefactos(pid,version):
    app=_raiz(pid,version)/"app"
    preflight.arbol_seguro(app)
    with tempfile.TemporaryDirectory(prefix="openmeld-runtime-scan-") as tmp:
        informe=await preflight.antivirus(app,Path(tmp))
    if informe["estado"]!="ok":
        raise ValueError("Antivirus del entorno multiservicio incompleto o con hallazgos; no se ejecutará.")
    return informe

def huella(pid,version):
    raiz=_raiz(pid,version);d=_config(pid,version)
    if not d:raise ValueError("Runtime no preparado.")
    app=raiz/"app";_seguro(app)
    preflight.arbol_seguro(app)
    h=hashlib.sha256(json.dumps({k:d[k] for k in ("contrato","imagen","imagen_db")},sort_keys=True).encode())
    proxy=raiz/"proxy.cjs"
    if proxy.is_symlink() or getattr(proxy.lstat(),"st_file_attributes",0)&0x400:raise ValueError("Proxy no seguro.")
    h.update(hashlib.sha256(proxy.read_bytes()).digest())
    for p in sorted(app.rglob("*")):
        if p.is_file():h.update(p.relative_to(app).as_posix().encode()+b"\0"+hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()

def _url(raiz,d,prueba):
    try:port=_cmd(raiz,d,prueba,"port","proxy","8080",timeout=15)
    except RuntimeError:return None
    m=re.fullmatch(r"127\.0\.0\.1:([0-9]{1,5})",port)
    if not m or not 1<=int(m[1])<=65535:return None
    return "http://127.0.0.1:"+m[1]

async def iniciar(pid,version,prueba=False,huella_esperada=None):
    from . import runtime_admission
    d=_config(pid,version)
    if not d:raise ValueError("Runtime multiservicio no preparado.")
    # Existing app, database and HTTP proxy have fixed limits.
    async with runtime_admission.reserve(_docker,(2.5,1152),replace_project=_nombre(d,prueba),wait_seconds=runtime_admission.runtime_policy.contention_wait()):
        return await _iniciar(pid,version,prueba,huella_esperada)


async def _iniciar(pid,version,prueba=False,huella_esperada=None):
    from . import runtime_admission
    raiz=_raiz(pid,version);d=_config(pid,version)
    if not d or not huella_esperada or await asyncio.to_thread(huella,pid,version)!=huella_esperada:
        raise ValueError("Artefactos multiservicio no verificados.")
    try:
        await runtime_admission.blocking(_cmd,raiz,d,prueba,"up","-d","--pull","never","--no-build",timeout=100)
        async with httpx.AsyncClient(timeout=3,trust_env=False,follow_redirects=False) as client:
            for _ in range(45):
                url=await asyncio.to_thread(_url,raiz,d,prueba)
                if url:
                    try:
                        if (await client.get(url+"/api/health")).status_code==200:return url
                    except httpx.HTTPError:pass
                await asyncio.sleep(.5)
        from .herramientas.github_investigacion import _ocultar_secretos
        logs=await asyncio.to_thread(_cmd,raiz,d,prueba,"logs","--tail","12","app","db","proxy",timeout=15)
        logs=logs.replace(d["password_test"],"[oculto]").replace(d["password_user"],"[oculto]")
        detalle=" · ".join(linea for linea,_ in _ocultar_secretos(logs))[-1200:]
        raise RuntimeError("La aplicación no completó su healthcheck. "+detalle)
    except BaseException:
        await asyncio.to_thread(_cmd,raiz,d,prueba,"down",*(["--volumes"] if prueba else []),timeout=65)
        raise

async def estado(pid,version):
    d=_config(pid,version)
    if not d:return {"estado":"detenido"}
    url=await asyncio.to_thread(_url,_raiz(pid,version),d,False)
    if not url:return {"estado":"detenido"}
    try:
        async with httpx.AsyncClient(timeout=3,trust_env=False,follow_redirects=False) as client:
            if (await client.get(url+"/api/health")).status_code==200:return {"estado":"activo","url":url}
    except httpx.HTTPError:pass
    return {"estado":"no_disponible"}

async def verificar_crud(pid,version,huella_esperada):
    d=_config(pid,version);c=Contrato.model_validate(d["contrato"])
    if not c.crud:return None
    q=c.crud;raiz=_raiz(pid,version)
    await asyncio.to_thread(_cmd,raiz,d,True,"down","--volumes",timeout=65)
    try:
        url=await iniciar(pid,version,True,huella_esperada)
        async with httpx.AsyncClient(timeout=8,trust_env=False,follow_redirects=False) as client:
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
            await asyncio.to_thread(_cmd,raiz,d,True,"down",timeout=65)
            url=await iniciar(pid,version,True,huella_esperada)
            if not coincide(await client.get(url+ruta),q.actualizar):raise ValueError("CRUD: dato no persistió tras reiniciar.")
            if (await client.delete(url+ruta)).status_code not in (200,204):raise ValueError("CRUD: eliminación fallida.")
            if (await client.get(url+ruta)).status_code!=404:raise ValueError("CRUD: el registro sigue disponible.")
        return {"ruta":q.ruta,"operaciones":["crear","leer","actualizar","reiniciar","leer","eliminar","404"]}
    finally:
        await asyncio.to_thread(_cmd,raiz,d,True,"down","--volumes",timeout=65)
