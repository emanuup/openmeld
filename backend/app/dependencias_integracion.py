"""Deterministic npm composition: exact locked versions, no forced resolution.

The original lock trees are data. A collision is a blocker, not an invitation
to run npm install --force. npm ci independently validates the composed lock.
"""
import copy
import hashlib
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

_VITE_HERRAMIENTAS_MPL={"lightningcss","lightningcss-linux-x64-gnu"}
_VITE_MPL_REPO={"type":"git","url":"https://github.com/parcel-bundler/lightningcss.git"}

def validar_herramientas_vite(base):
    """MPL build tools are not application components or shipped binaries.
    Narrowly recognize the inspected release; do not relax general policy.
    """
    pkg,lock=leer(base)
    if pkg.get("scripts",{}).get("build")!="vite build":
        raise ValueError("Perfil de herramientas Vite no verificable.")
    for name in _VITE_HERRAMIENTAS_MPL:
        if any(name in pkg.get(k,{}) for k in ("dependencies","optionalDependencies","peerDependencies")):
            raise ValueError("Herramienta de compilacion declarada como dependencia de ejecucion.")
        entry=lock["packages"].get("node_modules/"+name)
        if entry and (entry.get("dev") is not True or entry.get("version")!="1.33.0" or entry.get("license")!="MPL-2.0"):
            raise ValueError("Herramienta de compilacion fuera de la revision exacta.")
    # Prune generated trees BEFORE stat. Linux npm .bin links on a Windows
    # Docker mount cannot be followed by Windows (WinError 1920).
    # Dependency antivirus and lock inventory remain separate controls.
    omitidos={"node_modules",".git","dist","dist-openforge","build","out"}
    pendientes=[base]
    while pendientes:
        for path in pendientes.pop().iterdir():
            if path.name in omitidos:
                continue
            st=path.lstat()
            if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:
                raise ValueError("Enlace en fuentes de aplicacion.")
            if stat.S_ISDIR(st.st_mode):
                pendientes.append(path)
                continue
            if not stat.S_ISREG(st.st_mode):
                raise ValueError("Archivo especial en fuentes de aplicacion.")
            if path.name in ("package.json","package-lock.json") or path.suffix.lower() not in (".js",".jsx",".ts",".tsx",".mjs",".cjs",".html",".css",".vue",".svelte"):
                continue
            if "lightningcss" in path.read_text(encoding="utf-8",errors="replace").lower():
                raise ValueError("Uso explicito de herramienta MPL requiere revision.")
    return True

def _herramienta_mpl(ruta,entry,meta,habilitado):
    return bool(habilitado and meta.get("name") in _VITE_HERRAMIENTAS_MPL
        and ruta=="node_modules/"+meta["name"] and entry.get("dev") is True
        and entry.get("version")==meta.get("version")=="1.33.0"
        and entry.get("license")==meta.get("license")=="MPL-2.0"
        and meta.get("repository")==_VITE_MPL_REPO
        and entry.get("resolved")=="https://registry.npmjs.org/"+meta["name"]+"/-/"+meta["name"]+"-1.33.0.tgz")

def inventariar(base,destino,*,herramientas_vite=False):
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
        herramienta=_herramienta_mpl(ruta,entry,meta,herramientas_vite)
        if not isinstance(lic,str) or (lic not in LICENCIAS and not herramienta) or meta.get("version")!=entry.get("version"):
            raise ValueError("Licencia o versión de dependencia requiere revisión: "+ruta)
        avisos=[]
        for p in carpeta.iterdir():
            if not p.name.upper().startswith(("LICENSE","LICENCE","UNLICENSE","COPYING","NOTICE","COPYRIGHT","AUTHORS")):continue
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
        if not avisos and ruta=="node_modules/"+str(meta.get("name")) and re.fullmatch(r"@rolldown/binding-[a-z0-9-]+",str(meta.get("name",""))) and lic=="MIT" and meta.get("version")=="1.3.4":
            # Reviewed release: https://github.com/rolldown/rolldown/blob/v1.3.4/LICENSE
            # The native optional binding ships without a separate notice.
            # Preserve the parent notice only for this exact audited release,
            # public repository identity, installed version and locked relation.
            padre=base/"node_modules"/"rolldown"
            oficial={"type":"git","url":"git+https://github.com/rolldown/rolldown.git","directory":"packages/rolldown"}
            lp=lock["packages"].get("node_modules/rolldown",{})
            if padre.is_dir() and not padre.is_symlink():
                pm=meta_segura(padre/"package.json")
                if (pm.get("name")=="rolldown" and pm.get("repository")==meta.get("repository")==oficial
                    and pm.get("version")==meta["version"]==lp.get("version") and pm.get("license")=="MIT"
                    and entry.get("optional") is True
                    and pm.get("optionalDependencies",{}).get(meta["name"])==meta["version"]
                    and lp.get("optionalDependencies",{}).get(meta["name"])==meta["version"]):
                    for q in (padre,base/"node_modules"):
                        st=q.lstat()
                        if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400:
                            raise ValueError("Aviso Rolldown en ruta insegura.")
                    for q in padre.iterdir():
                        if q.name.upper().startswith(("LICENSE","LICENCE","UNLICENSE","COPYING","NOTICE","COPYRIGHT","AUTHORS")):
                            st=q.lstat()
                            if not stat.S_ISREG(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400 or st.st_size>250000:
                                raise ValueError("Aviso Rolldown no verificable.")
                            avisos.append(q)
                    fuente_aviso="node_modules/rolldown (release MIT 1.3.4; binding opcional exacto)"
        if not avisos and meta.get("name")=="postgres" and meta.get("version")=="3.4.7":
            # Exact published release, verified registry integrity and upstream gitHead/tag.
            # The npm tarball omits UNLICENSE. Preserve the real upstream notice
            # in the delivery inventory, never manufacture an installed package file.
            repo=meta.get("repository")
            if (lic=="Unlicense" and repo in ("porsager/postgres",{"type":"git","url":"git+https://github.com/porsager/postgres.git"})
                and entry.get("version")=="3.4.7"
                and entry.get("resolved")=="https://registry.npmjs.org/postgres/-/postgres-3.4.7.tgz"
                and entry.get("integrity")=="sha512-Jtc2612XINuBjIl/QTWsV5UvE8UHuNblcO3vVADSrKsrc6RqGX6lOW1cEo3CM2v0XG4Nat8nI+YM7/f26VxXLw=="):
                aviso=Path(__file__).with_name("validacion")/"avisos_upstream"/"postgres-3.4.7"/"UNLICENSE"
                st=aviso.lstat()
                if not stat.S_ISREG(st.st_mode) or getattr(st,"st_file_attributes",0)&0x400 or st.st_size>250000 or hashlib.sha256(aviso.read_bytes()).hexdigest()!="b5065838cbac452dfc855ba6e6e031481ad2c68406f70d21ead9321374653e6c":
                    raise ValueError("Aviso upstream de postgres no verificable.")
                avisos.append(aviso)
                fuente_aviso="https://github.com/porsager/postgres/blob/9b92b65da6a5121545581a6dd5de859c2a70177f/UNLICENSE (release 3.4.7, integridad npm verificada)"
        if not avisos:
            raise ValueError("Falta aviso de licencia de dependencia: "+ruta)
        dir_aviso=destino/f"{len(filas)+1:04}"
        dir_aviso.mkdir(exist_ok=True)
        for p in avisos:(dir_aviso/p.name).write_bytes(p.read_bytes())
        filas.append({"ruta":ruta,"nombre":meta.get("name"),"version":meta["version"],"licencia":lic,
            "integridad":entry.get("integrity"),"alcance":"herramienta_dev_no_distribuida" if herramienta else "dependencia_revisada","fuente_aviso":fuente_aviso,"avisos":[f"{dir_aviso.name}/{p.name}" for p in avisos]})
    (destino/"inventario.json").write_text(json.dumps(filas,ensure_ascii=False,indent=2),encoding="utf-8")
    return filas
