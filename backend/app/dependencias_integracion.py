"""Deterministic npm composition: exact locked versions, no forced resolution.

The original lock trees are data. A collision is a blocker, not an invitation
to run npm install --force. npm ci independently validates the composed lock.
"""
import copy
import json
import re
import stat
from pathlib import Path
from .validacion import preflight

NOMBRE = re.compile(r"(?:@[a-z0-9][a-z0-9._-]*/)?[a-z0-9][a-z0-9._-]*")
VERSION = re.compile(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9A-Za-z.-]+)?(?:\+[0-9A-Za-z.-]+)?")
LICENCIAS = {"MIT","BSD-2-Clause","BSD-3-Clause","ISC","0BSD","Apache-2.0","BlueOak-1.0.0","CC0-1.0","Unlicense"}

def ruta_paquete(ruta):
    if not isinstance(ruta,str):return False
    partes=ruta.split("/")
    i=0
    while i<len(partes):
        if partes[i]!="node_modules" or i+1>=len(partes):return False
        i+=1
        nombre=partes[i];i+=1
        if nombre.startswith("@"):
            if i>=len(partes):return False
            nombre+="/"+partes[i];i+=1
        if not NOMBRE.fullmatch(nombre):return False
    return bool(partes)

def meta_segura(p):
    st=p.lstat()
    if not stat.S_ISREG(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400 or st.st_size>1000000:
        raise ValueError("Metadatos de paquete no verificables.")
    return preflight._json(p)

def leer(raiz):
    pkg=preflight._json(raiz/"package.json")
    lock=preflight._json(raiz/"package-lock.json")
    if preflight.manifiesto(raiz)["estado"]!="ok":
        raise ValueError("Manifiesto o lock npm no compatible.")
    root=lock["packages"].get("")
    if not isinstance(root,dict) or lock["lockfileVersion"]!=3:
        raise ValueError("La composición requiere lockfile npm v3.")
    if any(not ruta_paquete(k) for k in lock["packages"] if k):raise ValueError("Ruta de paquete bloqueado no admitida.")
    return pkg,lock

def contrato(raiz):
    pkg,lock=leer(raiz)
    deps=pkg.get("dependencies",{})
    if not isinstance(deps,dict) or any(pkg.get(k) for k in ("devDependencies","peerDependencies","optionalDependencies","bundledDependencies","bundleDependencies","overrides","workspaces")):
        raise ValueError("El módulo con librerías requiere un lock exclusivo de dependencias de ejecución.")
    directas={}
    for name,req in deps.items():
        item=lock["packages"].get("node_modules/"+name,{})
        v=item.get("version")
        if not isinstance(name,str) or not NOMBRE.fullmatch(name) or not isinstance(v,str) or not VERSION.fullmatch(v) or req!=v:
            raise ValueError("Las librerías del módulo deben declarar versiones exactas y bloqueadas.")
        directas[name]=v
    # Store exact lock evidence (bounded by archive limits); omit arbitrary scripts.
    return {"directas":directas,"paquetes":{k:v for k,v in lock["packages"].items() if k}}

def combinar(paquetes_base, modulos):
    paquetes=copy.deepcopy(paquetes_base)
    for mod in modulos:
        for k,v in mod.get("paquetes",{}).items():
            if k in paquetes and paquetes[k]!=v:
                raise ValueError("Conflicto de dependencias bloqueadas: "+k)
            paquetes[k]=copy.deepcopy(v)
    return paquetes

def aplicar(base,modulos):
    if not modulos:return
    pkg,lock=leer(base)
    if any(pkg.get(k) for k in ("overrides","workspaces","bundledDependencies","bundleDependencies")):
        raise ValueError("La base contiene reglas de resolución no soportadas.")
    deps=copy.deepcopy(pkg.get("dependencies",{}))
    dev=pkg.get("devDependencies",{})
    for mod in modulos:
        for name,v in mod["directas"].items():
            if name in dev or name in pkg.get("optionalDependencies",{}) or name in pkg.get("peerDependencies",{}):
                raise ValueError("Conflicto de ámbito de dependencia: "+name)
            if name in deps and deps[name]!=v:
                raise ValueError("Conflicto de versión declarada: "+name)
            deps[name]=v
    paquetes=combinar(lock["packages"],modulos)
    pkg["dependencies"]=deps
    paquetes[""]["dependencies"]=deps
    lock["packages"]=paquetes
    (base/"package.json").write_text(json.dumps(pkg,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    (base/"package-lock.json").write_text(json.dumps(lock,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    if preflight.manifiesto(base)["estado"]!="ok":
        raise ValueError("La composición no conserva un lock válido.")

def inventariar(base,destino):
    """Inspect actual installed metadata before build, preserve notice texts.
    Only a conservative set of SPDX licenses is automatically accepted.
    """
    _,lock=leer(base)
    filas=[]
    destino.mkdir(parents=True,exist_ok=True)
    for ruta,entry in sorted(lock["packages"].items()):
        if not ruta:continue
        partes=ruta.split("/")
        if any(p in ("",".","..") or "\\" in p or ":" in p for p in partes) or not ruta.startswith("node_modules/"):
            raise ValueError("Ruta de paquete no admitida.")
        carpeta=base.joinpath(*partes)
        if not carpeta.exists():
            if entry.get("optional"):continue
            raise ValueError("Dependencia bloqueada no instalada: "+ruta)
        for p in [carpeta,*carpeta.parents]:
            if p==base:break
            st=p.lstat()
            if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:
                raise ValueError("Enlace en dependencia instalada.")
        meta=meta_segura(carpeta/"package.json")
        lic=meta.get("license")
        if not isinstance(lic,str) or lic not in LICENCIAS or meta.get("version")!=entry.get("version"):
            raise ValueError("Licencia o versión de dependencia requiere revisión: "+ruta)
        avisos=[]
        for p in carpeta.iterdir():
            if not p.name.upper().startswith(("LICENSE","LICENCE","COPYING","NOTICE","COPYRIGHT","AUTHORS")):continue
            st=p.lstat()
            if not stat.S_ISREG(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400 or st.st_size>250000:
                raise ValueError("Aviso de dependencia no verificable.")
            avisos.append(p)
        fuente_aviso=ruta
        if not avisos and re.fullmatch(r"@esbuild/[a-z0-9-]+",str(meta.get("name",""))) and lic=="MIT":
            # esbuild publishes its platform executables as optional dependencies
            # of the exact same release. Preserve the parent project's MIT notice.
            # No general inheritance of license texts across packages.
            padre=base/"node_modules"/"esbuild"
            padre_meta=meta_segura(padre/"package.json")
            repo_oficial={"type":"git","url":"git+https://github.com/evanw/esbuild.git"}
            if (padre_meta.get("repository")==meta.get("repository")==repo_oficial
                and padre_meta.get("version")==meta.get("version")
                and padre_meta.get("license")=="MIT"
                and padre_meta.get("optionalDependencies",{}).get(meta["name"])==meta["version"]
                and lock["packages"].get("node_modules/esbuild",{}).get("version")==meta["version"]):
                for q in (padre,base/"node_modules"):
                    st=q.lstat()
                    if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:
                        raise ValueError("Aviso esbuild en ruta insegura.")
                for q in padre.iterdir():
                    if q.name.upper().startswith(("LICENSE","LICENCE","NOTICE","COPYRIGHT")):
                        st=q.lstat()
                        if not stat.S_ISREG(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400 or st.st_size>250000:
                            raise ValueError("Aviso esbuild no verificable.")
                        avisos.append(q)
                fuente_aviso="node_modules/esbuild (misma versión y proyecto)"
        if not avisos:
            raise ValueError("Falta aviso de licencia de dependencia: "+ruta)
        dir_aviso=destino/f"{len(filas)+1:04}"
        dir_aviso.mkdir(exist_ok=True)
        for p in avisos:(dir_aviso/p.name).write_bytes(p.read_bytes())
        filas.append({"ruta":ruta,"nombre":meta.get("name"),"version":meta["version"],"licencia":lic,
            "integridad":entry.get("integrity"),"fuente_aviso":fuente_aviso,"avisos":[f"{dir_aviso.name}/{p.name}" for p in avisos]})
    (destino/"inventario.json").write_text(json.dumps(filas,ensure_ascii=False,indent=2),encoding="utf-8")
    return filas
