"""Native package managers + immutable Docker volumes, not a package manager.

Only the dependency declarations are exposed during acquisition. Build and
runtime have no egress; shared volumes are verified and mounted read-only.
"""
from __future__ import annotations
import asyncio
import hashlib
import json
import os
import re
import secrets
import shutil
import tempfile
from pathlib import Path
from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator
from . import workspace, runtime_policy, runtime_admission, runtime_dependency_evidence, runtime_archive_evidence
from .runtime_multiservicio import _docker
from .validacion import preflight, fuentes_docker

AUX=Path(__file__).with_name("runtime_deps_aux.py")
MOUNT="/openmeld-deps"
# Egress policy, not a whitelist of languages or package managers. Operators
# may authorize additional public registry hosts through local configuration.
_REGISTROS={
    "registry.npmjs.org","pypi.org","files.pythonhosted.org",
    "proxy.golang.org","sum.golang.org","storage.googleapis.com",
    "crates.io","index.crates.io","static.crates.io",
    "repo.maven.apache.org","repo1.maven.org","plugins.gradle.org",
    "plugins-artifacts.gradle.org","api.nuget.org","globalcdn.nuget.org",
    "rubygems.org","index.rubygems.org","repo.packagist.org",
    "pub.dev","pub.dartlang.org","hex.pm","repo.hex.pm",
    "packages.conan.io","center2.conan.io","registry.yarnpkg.com",
    "services.gradle.org","downloads.gradle.org","download.pytorch.org",
    "deb.debian.org","archive.ubuntu.com",
}
_PROXY_NAMES={"HTTP_PROXY","HTTPS_PROXY","ALL_PROXY","NO_PROXY"}
_HEX=re.compile(r"[a-f0-9]{64}")
_HOST=re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")
_VOL=re.compile(r"openmeld-deps-[a-f0-9]{32}")

def hosts_autorizados():
    return _REGISTROS|{x.strip().lower() for x in os.getenv("OPENMELD_REGISTROS","").split(",") if _HOST.fullmatch(x.strip().lower())}

def _hash(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def auxiliar_sha():
    return hashlib.sha256(AUX.read_bytes()).hexdigest()

def _ruta(s):
    if not isinstance(s,str) or not s or any(not x or x in (".","..") or x.endswith((" ",".")) or
            not re.fullmatch(r"[A-Za-z0-9_@!+%.~-]+",x) or
            re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?",x)
            for x in s.split("/")):
        raise ValueError("Ruta de dependencia no portable.")
    return s

def declaracion_valida(r):
    from .entrega_local import _privado,_OMITIR
    _ruta(r)
    parts=r.split("/")
    if any(x.startswith(".") or _privado(x) or x.casefold() in _OMITIR or x.casefold() in ("tests","test","vendor","openmeld-docs","openmeld-runtime") for x in parts):
        raise ValueError("Declaracion reservada o privada.")
    n=parts[-1].casefold()
    if n.startswith(("license","licence","unlicense","copying","notice","copyright","authors","credentials","secrets","dockerfile","containerfile","openmeld-")) or n in ("compose.yaml","compose.yml","docker-compose.yaml","docker-compose.yml") or re.search(r"(^test_|[._](test|spec)\.)",n):
        raise ValueError("Declaracion reservada.")
    if Path(r).suffix.casefold() in fuentes_docker._ARCHIVOS:
        raise ValueError("La declaracion debe ser textual.")
    return r

class Aviso(BaseModel):
    model_config=ConfigDict(extra="forbid")
    purl:str
    ruta:str
    licencia:str
    miembro:str|None=None

    @model_serializer(mode="wrap")
    def serializar(self,handler):
        d=handler(self)
        if d["miembro"] is None:d.pop("miembro",None)
        return d

    @model_validator(mode="after")
    def validar(self):
        from .dependencias_integracion import LICENCIAS
        _ruta(self.ruta)
        if not re.fullmatch(r"pkg:[a-z][a-z0-9.-]*/[^@?#\s]+@[^?#\s]+(?:\?[a-z0-9._-]+=[^&#\s]+(?:&[a-z0-9._-]+=[^&#\s]+)*)?",self.purl) or len(self.purl)>1000 or self.licencia not in LICENCIAS:
            raise ValueError("Se requiere PURL exacto y licencia admitida.")
        if self.miembro is not None:
            _ruta(self.miembro)
            runtime_archive_evidence.identidad_maven(self.purl)
            if Path(self.ruta).suffix.casefold()!=".jar" or not self.miembro.startswith("META-INF/"):
                raise ValueError("Aviso empaquetado requiere identidad y metadatos JAR verificables.")
        if not Path(self.miembro or self.ruta).name.upper().startswith(("LICENSE","LICENCE","UNLICENSE","COPYING","NOTICE","COPYRIGHT")):
            raise ValueError("Ruta de aviso de licencia no identificable.")
        return self

class Aprovisionamiento(BaseModel):
    model_config=ConfigDict(extra="forbid")
    servicio:str
    declaraciones:list[str]=Field(min_length=1)
    registros:list[str]=Field(min_length=1)
    comando:list[str]=Field(min_length=1)
    verificar:list[str]=Field(min_length=1)
    resolver:list[str]|None=None
    avisos:list[Aviso]=Field(default_factory=list)
    licencias_dinamicas:list[str]|None=None
    lock_artefactos:str|None=None
    runtime:bool=False

    @model_serializer(mode="wrap")
    def serializar(self,handler):
        d=handler(self)
        if self.licencias_dinamicas is None:d.pop("licencias_dinamicas",None)
        if self.lock_artefactos is None:d.pop("lock_artefactos",None)
        return d

    @model_validator(mode="after")
    def validar(self):
        from .runtime_docker import _argv,_text
        from .dependencias_integracion import LICENCIAS
        if self.licencias_dinamicas is None:
            if not self.avisos:raise ValueError("Se requieren avisos exactos o una politica dinamica expresa.")
        elif (self.avisos or not self.licencias_dinamicas or len(set(self.licencias_dinamicas))!=len(self.licencias_dinamicas)
              or not set(self.licencias_dinamicas)<=LICENCIAS):
            raise ValueError("Politica dinamica de licencias no admitida; no mezclar con avisos fijos.")
        for r in self.declaraciones:declaracion_valida(r)
        if self.lock_artefactos is not None and (self.licencias_dinamicas is None or self.lock_artefactos not in self.declaraciones):
            raise ValueError("Lock de artefactos requiere declaracion aprobada y politica dinamica.")
        if len({r.casefold() for r in self.declaraciones})!=len(self.declaraciones):
            raise ValueError("Declaraciones duplicadas.")
        if any(h not in hosts_autorizados() for h in self.registros) or len(set(self.registros))!=len(self.registros):
            raise ValueError("Registro HTTPS no autorizado; solicita autorizacion de su dominio, no de cada paquete.")
        for argv in (self.comando,self.verificar,*([self.resolver] if self.resolver is not None else [])):
            for x in _argv(argv):_text(x)
        if len({a.purl for a in self.avisos})!=len(self.avisos):
            raise ValueError("Identidades de dependencia duplicadas.")
        return self

def declaradas(contrato):
    return {r for paso in (contrato or {}).get("aprovisionamiento",[]) for r in paso["declaraciones"]}

def _guard(p):
    from .runtime_local import _padres
    _padres(p)

def _volumen(record):
    vol=record.get("volumen")
    key=record.get("clave")
    if not isinstance(vol,str) or not _VOL.fullmatch(vol) or not isinstance(key,str) or not _HEX.fullmatch(key):
        raise ValueError("Identidad de cache invalida.")
    info=json.loads(_docker("volume","inspect",vol,timeout=15))
    if len(info)!=1 or info[0].get("Name")!=vol or info[0].get("Driver")!="local" or info[0].get("Options") not in (None,{}) or (info[0].get("Labels") or {}).get("openmeld.dependency-key")!=key:
        raise ValueError("Volumen de dependencias no reconocido.")
    return vol

def _helper(runtime):
    h=runtime.get("deps_helper") or {}
    if not re.fullmatch(r"sha256:[a-f0-9]{64}",h.get("id","")) or runtime.get("deps_aux_sha256")!=auxiliar_sha():
        raise ValueError("Auxiliar Docker no fijado o modificado.")
    return h["id"]

def _base(nombre,usuario,network,lim=None):
    return ["run","--rm","--name",nombre,"--pull","never","--network",network,
        "--user",usuario,"--cap-drop","ALL","--security-opt","no-new-privileges",
        "--read-only",*(runtime_policy.docker_flags(lim) if lim is not None else
        ["--cpus","2","--memory","2g","--pids-limit","256","--tmpfs","/tmp:rw,nosuid,nodev,size=512m"])]

def _montaje(record,readonly=True):
    return ["--mount","type=volume,source="+_volumen(record)+",target="+MOUNT+(",readonly" if readonly else "")+",volume-nocopy"]

def montajes(records,servicio):
    return _montaje(records[servicio]) if servicio in records else []

def entorno(servicio):
    out={"HOME":"/tmp","CI":"true",**servicio.entorno}
    if any(k.upper() in _PROXY_NAMES for k in out):
        raise ValueError("Variables proxy reservadas por OpenMeld.")
    return [v for k,x in out.items() for v in ("-e",k+"="+x)]

def _remove(tipo,nombre):
    try:_docker(tipo,"rm",*(["-f"] if tipo=="container" else []),nombre,timeout=20)
    except RuntimeError:pass

def _aux_mount():
    return ["--mount",f"type=bind,source={AUX.resolve()},target=/openmeld-helper.py,readonly"]

def inventario(runtime,record):
    name="openmeld-deps-read-"+secrets.token_hex(10)
    try:
        raw=_docker(*_base(name,"0:0","none",runtime_policy.helper_limits(runtime["contrato"])),*_montaje(record),*_aux_mount(),
            "--entrypoint","python",_helper(runtime),"/openmeld-helper.py","inventario",MOUNT,timeout=300)
        d=json.loads(raw)
        if not _HEX.fullmatch(d.get("sha256","")) or type(d.get("bytes")) is not int or type(d.get("archivos")) is not int or d["bytes"]<0 or d["archivos"]<0:
            raise ValueError("Inventario Docker incompleto.")
        return d
    finally:_remove("container",name)

def verificar_registros(runtime,records):
    pasos={p["servicio"] for p in runtime["contrato"].get("aprovisionamiento",[])}
    if set(records)!=pasos:raise ValueError("Cache de servicios incompleta.")
    for record in records.values():
        if inventario(runtime,record)!=record["inventario"]:
            raise ValueError("La cache Docker cambio tras su verificacion.")

def _declaraciones(paso,source,dest,ausentes=()):
    preflight.arbol_seguro(source)
    datos={}
    for r in paso.declaraciones:
        p=source/r
        if not p.exists() and r in ausentes:continue
        if not p.is_file() or not preflight.texto_inspeccionable(p):
            raise ValueError("Declaracion ausente, no textual o privada: "+r)
        b=p.read_bytes()
        datos[r]=hashlib.sha256(b).hexdigest()
        q=dest/r;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
    return datos

def _native(runtime,servicio,paso,record,source,*,descarga=False,network="none",proxy=None,resolver=False):
    nombre="openmeld-deps-native-"+secrets.token_hex(10)
    argv=paso.resolver if resolver else paso.comando if descarga else paso.verificar
    lim=runtime_policy.limits(servicio,"deps")
    args=_base(nombre,servicio.usuario,network,lim)+entorno(servicio)+_montaje(record,readonly=not descarga)
    # No credentials or project code, and no network outside the private
    # acquisition network. The relay resolves registry DNS on its own.
    if descarga:
        args+=["--dns","127.0.0.1"]
        for k in ("HTTPS_PROXY","HTTP_PROXY","https_proxy","http_proxy"):args+=["-e",k+"="+proxy]
        args+=["-e","NO_PROXY=","-e","no_proxy="]
    try:
        _docker(*args,"--mount",f"type=bind,source={source.resolve()},target=/workspace"+(",readonly" if not resolver else ""),
            "-w","/workspace","--entrypoint",argv[0],runtime["imagenes"][servicio.nombre]["id"],*argv[1:],timeout=lim.timeout_seg)
    finally:_remove("container",nombre)

def _descargar(runtime,servicio,paso,record,source,*,resolver=False):
    token=secrets.token_hex(10)
    net="openmeld-deps-private-"+token
    egress="openmeld-deps-egress-"+token
    relay="openmeld-deps-relay-"+token
    # The native package manager has no public/default route. The relay has
    # only registry CONNECT; it is not exposed on a host port.
    try:
        _docker("network","create","--internal","--opt","com.docker.network.bridge.gateway_mode_ipv4=isolated",net,timeout=20)
        _docker("network","create",egress,timeout=20)
        _docker("run","-d","--rm","--name",relay,"--pull","never","--network",net,
            "--user","1000:1000","--read-only","--cap-drop","ALL","--security-opt","no-new-privileges",
            "--memory","128m","--cpus","0.5","--pids-limit","128",*_aux_mount(),
            "--entrypoint","python",_helper(runtime),"/openmeld-helper.py","proxy",*paso.registros,timeout=30)
        _docker("network","connect","--gw-priority","1",egress,relay,timeout=20)
        nets=json.loads(_docker("inspect",relay,"--format","{{json .NetworkSettings.Networks}}",timeout=15))
        import ipaddress
        ip=str(ipaddress.IPv4Address(nets[net]["IPAddress"]))
        _native(runtime,servicio,paso,record,source,descarga=True,network=net,proxy="http://"+ip+":8080",resolver=resolver)
    finally:
        _remove("container",relay)
        _remove("network",net)
        _remove("network",egress)

def _crear(runtime,servicio,key):
    vol="openmeld-deps-"+secrets.token_hex(16)
    _docker("volume","create","--label","openmeld.managed=1","--label","openmeld.dependency-key="+key,vol,timeout=20)
    record={"volumen":vol,"clave":key}
    name="openmeld-deps-init-"+secrets.token_hex(10)
    try:
        uid,gid=map(int,servicio.usuario.split(":"))
        _docker(*_base(name,"0:0","none",runtime_policy.helper_limits(runtime["contrato"])),"--cap-add","CHOWN",*_montaje(record,False),
            "--entrypoint","python",_helper(runtime),"-c",
            "import os,sys;os.chown(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))",MOUNT,str(uid),str(gid),timeout=40)
        return record
    except BaseException:
        _remove("volume",vol);raise
    finally:_remove("container",name)

def _snapshot(runtime,record,dest):
    # Temporary scanner input only, not a second persistent cache. The trusted
    # helper has already rejected links/special/nonportable paths.
    name="openmeld-deps-audit-"+secrets.token_hex(10)
    try:
        _docker("run","-d","--rm","--name",name,"--pull","never","--network","none","--user","0:0",
            "--cap-drop","ALL","--security-opt","no-new-privileges","--read-only",
            *runtime_policy.docker_flags(runtime_policy.helper_limits(runtime["contrato"])),
            *_montaje(record),"--entrypoint","python",_helper(runtime),"-c","import time;time.sleep(600)",timeout=30)
        dest.mkdir()
        _docker("cp",name+":"+MOUNT+"/.",str(dest.resolve()),timeout=300)
    finally:_remove("container",name)

async def _auditar(runtime,paso,record,source,tmp):
    actual=await runtime_admission.blocking(inventario,runtime,record)
    if not actual["archivos"]:raise ValueError("El gestor no produjo dependencias persistentes.")
    # Use the existing installed scanners, not a new package resolver.
    src,ids=await fuentes_docker.inventario(source,tmp)
    dinamica=paso.licencias_dinamicas is not None
    esperados=set(ids) if dinamica else {a.purl for a in paso.avisos}
    if src["estado"]!="ok" or not esperados or set(ids)!=esperados:
        raise ValueError("El inventario independiente no coincide con todas las dependencias declaradas.")
    snapshot=tmp/"scan-cache"
    runtime_policy.ensure_disk(tmp,actual["bytes"])
    await runtime_admission.blocking(_snapshot,runtime,record,snapshot)
    av=await preflight.antivirus(snapshot,tmp)
    if av["estado"]!="ok":raise ValueError("Antivirus de la cache no superado.")
    scan,cache_ids=await fuentes_docker.inventario(snapshot,tmp,exigir_paquetes=False,instalado=True)
    if scan["estado"]!="ok" or await fuentes_docker.osv_purls(sorted(set(ids)|set(cache_ids))):
        raise ValueError("Dependencias con hallazgos o auditoria incompleta.")
    if dinamica:
        if not set(cache_ids)<=esperados:
            raise ValueError("Cache contiene identidades fuera de las declaraciones resueltas.")
        lock=runtime_dependency_evidence.leer_lock(source/paso.lock_artefactos,esperados) if paso.lock_artefactos else None
        candidatos=runtime_dependency_evidence.descubrir(snapshot,esperados,lock=lock,instalados=cache_ids)
    else:
        candidatos=[a.model_dump() for a in paso.avisos]
    avisos=[]
    exe=shutil.which("trivy")
    if not exe:raise ValueError("Trivy no disponible para licencias.")
    for i,candidato in enumerate(candidatos):
        p=snapshot/candidato["ruta"]
        if candidato.get("miembro") is not None:
            if candidato["purl"] not in cache_ids:
                raise ValueError("El inventario independiente no confirma el JAR instalado.")
            raw=runtime_archive_evidence.leer(snapshot,candidato["ruta"],candidato["miembro"],candidato["purl"])
        else:
            if not p.is_file() or p.is_symlink() or p.stat().st_size>250000:
                raise ValueError("Aviso exacto de dependencia ausente.")
            raw=p.read_bytes()
        texto=raw.decode("utf8")
        if not texto.strip() or "\x00" in texto:raise ValueError("Aviso de licencia no textual.")
        nd=tmp/("license-"+str(i));nd.mkdir();(nd/"LICENSE").write_bytes(raw)
        code,out=await preflight._run(exe,["fs","--config","","--ignorefile","","--scanners","license","--license-full",
            "--license-confidence-level","0.9","--format","json","--quiet","--skip-version-check",str(nd)],tmp,90)
        licenses=[x for row in json.loads(out).get("Results",[]) for x in row.get("Licenses",[])]
        nombres={x.get("Name") for x in licenses}
        permitidas=set(paso.licencias_dinamicas) if dinamica else {candidato["licencia"]}
        if code or len(nombres)!=1 or not nombres<=permitidas or any(x.get("Confidence",0)<0.9 for x in licenses):
            raise ValueError("Licencia real no confirmada para "+candidato["purl"])
        a=Aviso.model_validate({**candidato,"licencia":next(iter(nombres))})
        avisos.append({**a.model_dump(),"sha256":hashlib.sha256(raw).hexdigest(),"texto":texto})
    if await runtime_admission.blocking(inventario,runtime,record)!=actual:
        raise ValueError("Cache modificada durante auditoria.")
    return {"inventario":actual,"avisos":avisos,"purls":sorted(esperados),"cache_purls":sorted(set(cache_ids)),"estado":"ok"}

async def preparar(runtime,source,*,preflight_verificado=False):
    from .runtime_docker import ContratoGeneral
    c=ContratoGeneral.model_validate(runtime["contrato"])
    if not c.aprovisionamiento:return {}
    async with runtime_admission.reserve(_docker,runtime_admission.general_demand(c,"build"),wait_seconds=runtime_admission.runtime_policy.contention_wait()):
        return await _preparar(runtime,source,preflight_verificado=preflight_verificado)


async def _preparar(runtime,source,*,preflight_verificado=False):
    from .runtime_docker import ContratoGeneral,auditar_imagenes
    c=ContratoGeneral.model_validate(runtime["contrato"])
    if not c.aprovisionamiento:return {}
    _helper(runtime)
    if not preflight_verificado:
        seg=await preflight.revisar(source,incluir_guarddog=False)
        if seg["estado"]!="sin_hallazgos":raise ValueError("Fuente de aprovisionamiento no supero controles obligatorios.")
        await auditar_imagenes(runtime)
    cache=workspace.RAIZ/"docker-dependencies"
    _guard(cache);cache.mkdir(parents=True,exist_ok=True)
    records={}
    for paso in c.aprovisionamiento:
        s=next(x for x in c.servicios if x.nombre==paso.servicio)
        with tempfile.TemporaryDirectory(prefix="openmeld-deps-") as td:
            tmp=Path(td);decl=tmp/"declarations";decl.mkdir()
            hashes=_declaraciones(paso,source,decl)
            dinamica=paso.licencias_dinamicas is not None
            key=_hash([runtime["deps_aux_sha256"],runtime["deps_helper"],runtime["imagenes"][s.nombre],
                s.usuario,s.entorno,paso.model_dump(),hashes,*([runtime_dependency_evidence.VERSION] if dinamica else []),"trivy-fs-rootfs-v1"])
            index=cache/(key+".json")
            if index.is_symlink() or index.exists() and getattr(index.lstat(),"st_file_attributes",0)&0x400:
                raise ValueError("Indice de cache no seguro.")
            if index.is_file():
                record=json.loads(index.read_text(encoding="utf8"))
                if record.get("clave")!=key or record.get("declaraciones")!=hashes or record.get("estado")!="ok" or await runtime_admission.blocking(inventario,runtime,record)!=record.get("inventario"):
                    raise ValueError("Cache alterada: no se reutiliza ni se sobreescribe.")
                src,ids=await fuentes_docker.inventario(decl,tmp)
                esperados=set(record.get("purls",[])) if dinamica else {a.purl for a in paso.avisos}
                if dinamica and (not esperados or {a["purl"] for a in record.get("avisos",[])}!=esperados
                    or any(a.get("licencia") not in paso.licencias_dinamicas for a in record.get("avisos",[]))):
                    raise ValueError("Politica de avisos de cache no coincide.")
                if src["estado"]!="ok" or set(ids)!=esperados or await fuentes_docker.osv_purls(sorted(set(ids)|set(record.get("cache_purls",[])))):
                    raise ValueError("Auditoria actual de las dependencias reutilizadas no superada.")
                await runtime_admission.blocking(_native,runtime,s,paso,record,decl)
                records[s.nombre]={**record,"reutilizada":True}
                continue
            record=await runtime_admission.blocking(_crear,runtime,s,key,on_cancel=lambda r:_remove("volume",r["volumen"]))
            try:
                await runtime_admission.blocking(_descargar,runtime,s,paso,record,decl)
                record.update(await _auditar(runtime,paso,record,decl,tmp),declaraciones=hashes)
                await runtime_admission.blocking(_native,runtime,s,paso,record,decl)
                # Publish only after the last writer exits and the audit passes.
                # A concurrent identical acquisition can create a second volume,
                # never share a writable candidate or overwrite its contents.
                temp=cache/(key+"-"+secrets.token_hex(8)+".tmp")
                temp.write_text(json.dumps(record,ensure_ascii=False),encoding="utf8")
                os.replace(temp,index)
                records[s.nombre]={**record,"reutilizada":False}
            except BaseException:
                await asyncio.to_thread(_remove,"volume",record["volumen"])
                raise
    return records

async def resolver(runtime,source,servicio,permitidos):
    from .runtime_docker import ContratoGeneral
    c=ContratoGeneral.model_validate(runtime["contrato"])
    async with runtime_admission.reserve(_docker,runtime_admission.general_demand(c,"build"),wait_seconds=runtime_admission.runtime_policy.contention_wait()):
        return await _resolver(runtime,source,servicio,permitidos)


async def _resolver(runtime,source,servicio,permitidos):
    """Generate native declarations on a disposable copy; never adopt writes.
    The caller must independently review the exact output against sealed scope.
    A resolution volume is private and not published as a verified cache.
    """
    from .runtime_docker import ContratoGeneral,auditar_imagenes
    c=ContratoGeneral.model_validate(runtime["contrato"])
    steps=[p for p in c.aprovisionamiento if p.resolver and (not servicio or p.servicio==servicio)]
    if len(steps)!=1:raise ValueError("Selecciona un servicio con resolucion nativa aprobada.")
    paso=steps[0];s=next(x for x in c.servicios if x.nombre==paso.servicio)
    permitidos=set(permitidos)&set(paso.declaraciones)
    if not permitidos:raise ValueError("La historia no autoriza cambios de declaraciones.")
    await auditar_imagenes(runtime)
    with tempfile.TemporaryDirectory(prefix="openmeld-deps-resolution-") as td:
        tmp=Path(td);decl=tmp/"declarations";decl.mkdir()
        antes=_declaraciones(paso,source,decl,permitidos)
        av=await preflight.antivirus(decl,tmp)
        if av["estado"]!="ok":raise ValueError("Antivirus de declaraciones no superado.")
        record=await runtime_admission.blocking(_crear,runtime,s,_hash(["resolution",secrets.token_hex(16)]),on_cancel=lambda r:_remove("volume",r["volumen"]))
        try:
            await runtime_admission.blocking(_descargar,runtime,s,paso,record,decl,resolver=True)
            preflight.arbol_seguro(decl)
            paths={p.relative_to(decl).as_posix():p for p in decl.rglob("*") if p.is_file()}
            if set(paths)!=set(paso.declaraciones):
                raise ValueError("El gestor no genero exactamente las declaraciones aprobadas.")
            cambios={}
            for r,p in paths.items():
                if not preflight.texto_inspeccionable(p):raise ValueError("Declaracion generada no verificable.")
                if hashlib.sha256(p.read_bytes()).hexdigest()!=antes.get(r):
                    if r not in permitidos:raise ValueError("Resolucion cambio un archivo fuera del alcance.")
                    cambios[r]=p.read_text(encoding="utf8")
            src,ids=await fuentes_docker.inventario(decl,tmp)
            if src["estado"]!="ok" or not ids or (paso.licencias_dinamicas is None and set(ids)!={a.purl for a in paso.avisos}) or await fuentes_docker.osv_purls(ids):
                raise ValueError("La resolucion requiere una revision del conjunto de dependencias; no cambia el plan automaticamente.")
            if paso.lock_artefactos:
                runtime_dependency_evidence.leer_lock(decl/paso.lock_artefactos,set(ids))
            return cambios
        finally:await asyncio.to_thread(_remove,"volume",record["volumen"])

def exportar(destino,runtime,records):
    if not records:return
    verificar_registros(runtime,records)
    out=destino/"dependencias-docker";out.mkdir()
    evidencia={}
    for name,r in records.items():
        evid={k:v for k,v in r.items() if k not in ("volumen","reutilizada","avisos")}
        evid["avisos"]=[]
        for i,a in enumerate(r["avisos"],1):
            folder=out/name/str(i);folder.mkdir(parents=True)
            p=folder/"LICENSE";p.write_text(a["texto"],encoding="utf8",newline="")
            if hashlib.sha256(p.read_bytes()).hexdigest()!=a["sha256"]:
                raise ValueError("Aviso exportado no coincide.")
            evid["avisos"].append({k:v for k,v in a.items() if k!="texto"}|{"archivo":p.relative_to(out).as_posix()})
        evidencia[name]=evid
    (out/"inventario.json").write_text(json.dumps(evidencia,indent=2,ensure_ascii=False),encoding="utf8")
    shutil.copyfile(AUX,out/"runtime_deps_aux.py")
    receta_portable(destino,runtime,records)


def receta_portable(destino,runtime,records):
    """Compose recipe for an empty project-private Docker volume, no host cache."""
    from .runtime_docker import ContratoGeneral
    c=ContratoGeneral.model_validate(runtime["contrato"])
    if not c.aprovisionamiento:return
    services={};volumes={};networks={};commands=[]
    helper=runtime["deps_helper"]["digest"]
    helper_mount="./dependencias-docker/runtime_deps_aux.py:/openmeld-helper.py:ro"
    def base(image,usuario,lim=None):
        return {"image":image,"pull_policy":"never","user":usuario,"read_only":True,
            "cap_drop":["ALL"],"security_opt":["no-new-privileges:true"],"pids_limit":256,
            "mem_limit":"2g","cpus":2.0,"tmpfs":["/tmp:rw,nosuid,nodev,size=512m"],"profiles":["preparar"],
            **(runtime_policy.compose_limits(lim) if lim is not None else {})}
    def command(v,argv):
        v.update(entrypoint=[x.replace("$","$$") for x in argv],command=[])
        return v
    def env(s):
        return {k:x.replace("$","$$") for k,x in {"HOME":"/tmp","CI":"true",**s.entorno}.items()}
    def vol(n,readonly):
        return {"type":"volume","source":"deps-"+n,"target":MOUNT,"read_only":readonly,"volume":{"nocopy":True}}
    for p in c.aprovisionamiento:
        n=p.servicio;s=next(x for x in c.servicios if x.nombre==n)
        image=runtime["imagenes"][n]["digest"];r=records[n]
        decl=destino/"dependencias-docker"/"declaraciones"/n;decl.mkdir(parents=True)
        for path,sha in r["declaraciones"].items():
            b=(destino/"app"/path).read_bytes()
            if hashlib.sha256(b).hexdigest()!=sha:raise ValueError("Declaraciones de reconstruccion cambiaron.")
            q=decl/path;q.parent.mkdir(parents=True,exist_ok=True);q.write_bytes(b)
        dm="./dependencias-docker/declaraciones/"+n+":/workspace:ro"
        volumes["deps-"+n]={}
        private="private-"+n;egress="egress-"+n;relay="relay-"+n
        networks[private]={"internal":True,"driver_opts":{"com.docker.network.bridge.gateway_mode_ipv4":"isolated"}}
        networks[egress]={}
        uid,gid=s.usuario.split(":")
        init=base(helper,"0:0",runtime_policy.helper_limits(c));init.update(network_mode="none",volumes=[vol(n,False)],cap_add=["CHOWN"])
        services["init-"+n]=command(init,["python","-c","import os,sys;os.chown(sys.argv[1],int(sys.argv[2]),int(sys.argv[3]))",MOUNT,uid,gid])
        rv=base(helper,"1000:1000");rv.update(networks={private:{},egress:{"gw_priority":1}},volumes=[helper_mount],mem_limit="128m",cpus=0.5,
            healthcheck={"test":["CMD","python","-c","import socket;socket.create_connection(('127.0.0.1',8080),2).close()"],"interval":"2s","timeout":"3s","retries":15})
        services[relay]=command(rv,["python","/openmeld-helper.py","proxy",*p.registros])
        proxy="http://"+relay+":8080"
        dv=base(image,s.usuario,runtime_policy.limits(s,"deps"));dv.update(networks=[private],dns=["127.0.0.1"],working_dir="/workspace",
            environment={**env(s),"HTTPS_PROXY":proxy,"HTTP_PROXY":proxy,"https_proxy":proxy,"http_proxy":proxy,"NO_PROXY":"","no_proxy":""},
            volumes=[vol(n,False),dm],depends_on={relay:{"condition":"service_healthy"}})
        services["download-"+n]=command(dv,p.comando)
        vv=base(image,s.usuario,runtime_policy.limits(s,"deps"));vv.update(network_mode="none",working_dir="/workspace",environment=env(s),volumes=[vol(n,True),dm])
        services["verify-"+n]=command(vv,p.verificar)
        commands.extend(["run --rm init-"+n,"run --rm download-"+n,"stop "+relay,"run --rm verify-"+n])
    for i,p in enumerate(c.build,1):
        s=next(x for x in c.servicios if x.nombre==p.servicio)
        bv=base(runtime["imagenes"][s.nombre]["digest"],s.usuario,runtime_policy.limits(s,"build"))
        bv.update(network_mode="none",working_dir="/workspace",environment=env(s),volumes=["./app:/workspace"]+([vol(s.nombre,True)] if s.nombre in records else []))
        services["build-"+str(i)]=command(bv,p.comando)
        commands.append("run --rm build-"+str(i))
    # Release acquisition networks and stopped relays; keep the verified cache volume.
    commands.append("--profile preparar down")
    data={"services":services,"volumes":volumes,"networks":networks}
    (destino/"aprovisionamiento.yaml").write_text(json.dumps(data,indent=2),encoding="utf8")
    prefix="docker compose -p TU_PROYECTO -f aprovisionamiento.yaml "
    lines=["# Reconstruccion con Docker", "", "Usa un nombre TU_PROYECTO exclusivo para esta copia (sin espacios) en todos los comandos.",
        "Ejecuta desde openmeld-runtime. Deten la aplicacion de esta copia antes de reconstruir. Las imagenes estan fijadas por digest.",
        "La entrega contiene el artefacto probado, no la cache pesada. Para reconstruir con un volumen privado nuevo, ejecuta:", "", "```",
        prefix+"--profile preparar pull",*[prefix+x for x in commands],"```","",
        "Para ejecutar usa el mismo -p TU_PROYECTO con compose.yaml y las instrucciones de README.md.",
        "Los servicios que necesitan dependencias usan el volumen TU_PROYECTO_deps-<servicio> de solo lectura; no comparten escrituras con otras copias. El down con perfil preparar libera las redes de adquisicion y conserva los volumenes; no agregues --volumes en ese paso.",
        "Esta receta repite los comandos nativos fijados, no sustituye una auditoria nueva de antivirus/Trivy/OSV en OpenMeld.",
        "Los avisos originales e inventario estan en dependencias-docker. Para eliminar SOLO los recursos de esta reconstruccion, verifica el nombre elegido antes de usar down --volumes."]
    (destino/"RECONSTRUIR.md").write_text("\n".join(lines)+"\n",encoding="utf8")
