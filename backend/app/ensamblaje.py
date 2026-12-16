"""First deliberately narrow integration contract: standalone web components.

A component must explicitly declare its entry and custom element. No generated
shell commands, dependency merging or implicit SSO/API connections.
"""
import json
import re
import shutil
import tempfile
from pathlib import Path
from . import workspace, dependencias_integracion as deps_integracion, datos_locales
from .validacion import preflight
from .herramientas import licencias

_TAG = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)+")
_ENTRY = re.compile(r"src/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+\.js")
# Conservative first combination; other licenses still eligible as single bases.
_LIC = {"MIT","BSD-2-Clause","BSD-3-Clause","ISC","0BSD"}

def inspeccionar(raiz: Path):
    from .validacion import fuentes_docker
    pkg = preflight._json(raiz/"package.json")
    deps = pkg.get("dependencies") or {}
    dev = pkg.get("devDependencies") or {}
    aviso = [p.name for p in raiz.iterdir() if p.is_file() and
             p.name.upper().startswith(("LICENSE","LICENCE","COPYING","NOTICE","AUTHORS","COPYRIGHT"))]
    index = raiz/"index.html"
    host = "vite" in {**deps,**dev} and index.is_file() and bool(re.search(
        r"</body\s*>",index.read_text(encoding="utf-8",errors="replace"),re.I))
    manifest = preflight._json(raiz/"openmeld-component.json")
    entry,tag = manifest.get("entry"),manifest.get("tag")
    componente = None
    if (isinstance(entry,str) and _ENTRY.fullmatch(entry) and isinstance(tag,str)
        and _TAG.fullmatch(tag) and not deps and not pkg.get("peerDependencies")
        and not pkg.get("optionalDependencies") and (raiz/entry).is_file()
        and (raiz/entry).stat().st_size <= 100000):
        source = (raiz/entry).read_text(encoding="utf-8")
        # A single browser module with no module dependencies. The scanners still
        # inspect its code; this is interface screening, not a malware detector.
        if not re.search(r"\bimport\b|\brequire\s*\(",source) and re.search(
            r"customElements\.define\s*\(\s*['\"]"+re.escape(tag)+r"['\"]",source):
            componente = {"entry":entry,"tag":tag}
    # Extended profile: a single declared module, exact locked dependencies,
    # and an explicit mounting slot in the host. No arbitrary project merging.
    if manifest.get("perfil")=="modulo-nativo-v1" and (
        isinstance(entry,str) and _ENTRY.fullmatch(entry) and isinstance(tag,str)
        and _TAG.fullmatch(tag) and (raiz/entry).is_file() and (raiz/entry).stat().st_size<=100000):
        source=(raiz/entry).read_text(encoding="utf-8")
        try:
            d=deps_integracion.contrato(raiz)
            if re.search(r"customElements\.define\s*\(\s*['\"]"+re.escape(tag)+r"['\"]",source):
                componente={"entry":entry,"tag":tag,"perfil":"modulo-nativo-v1","dependencias":d}
        except ValueError:
            componente=None
    from .orquestacion_v2 import rutas_editables
    html=index.read_text(encoding="utf-8",errors="replace") if host else ""
    slots=re.findall(r"<!-- openmeld:([a-z][a-z0-9]*(?:-[a-z0-9]+)+) -->",html)
    lock=preflight._json(raiz/"package-lock.json")
    try:
        datos=datos_locales.inspeccionar(raiz);datos_error=False
    except ValueError:
        datos=None;datos_error=True
    return {"datos":datos,"datos_error":datos_error,"host_vite":host,"componente":componente,"avisos":sorted(aviso),"editables":rutas_editables(raiz),
            "declaraciones":[r for r in fuentes_docker.declaraciones(raiz) if preflight.texto_inspeccionable(raiz/r)],
        "slots":slots,"lock_huellas":{k:__import__("hashlib").sha256(json.dumps(v,sort_keys=True).encode()).hexdigest() for k,v in lock.get("packages",{}).items() if k} if isinstance(lock.get("packages"),dict) else {},
        "dependencias_base":deps,"dev_base":dev,"lock_v":lock.get("lockfileVersion"),
        "resolucion_especial":bool(any(pkg.get(k) for k in ("overrides","workspaces","optionalDependencies","peerDependencies","bundleDependencies","bundledDependencies")))}

def contrato(candidatos, permitir_fuentes=False):
    if not candidatos:
        return ["No hay repositorios seleccionados."]
    bloqueos=[]
    for c in candidatos:
        if not preflight.apta(c["seguridad"]["estado"]):
            bloqueos.append(f"{c['repo']}: revisión de seguridad no superada.")
        if not any(n.upper().startswith(("LICENSE","LICENCE","COPYING")) for n in c["evidencia"]["avisos"]):
            bloqueos.append(f"{c['repo']}: falta archivo de licencia.")
        if licencias.revisar(c)["veredicto"]=="excluida":
            bloqueos.append(f"{c['repo']}: licencia no admitida.")
    base=candidatos[0]
    if base["evidencia"].get("datos_error"):
        bloqueos.append("El contrato de datos locales es inválido.")
    if base["evidencia"].get("datos") and not base["evidencia"].get("host_vite"):
        bloqueos.append("El contrato de datos locales necesita una base Vite.")
    if any(c["evidencia"].get("datos") or c["evidencia"].get("datos_error") for c in candidatos[1:]):
        bloqueos.append("El contrato de datos debe ser único y pertenecer a la base principal.")
    if not base.get("constructor"):
        bloqueos.append("La base principal no tiene constructor compatible.")
    if len(candidatos)>1:
        if not base["evidencia"]["host_vite"] and any(c.get("estrategia")!="fuente" for c in candidatos[1:]):
            bloqueos.append("La integración inicial requiere una base Vite con index.html.")
        if any(c["licencia"] not in _LIC for c in candidatos):
            bloqueos.append("La combinación de licencias requiere revisión adicional; no se aprobará automáticamente.")
        tags=[]
        huellas=dict(base["evidencia"].get("lock_huellas",{}))
        directas=dict(base["evidencia"].get("dependencias_base",{}))
        for c in candidatos[1:] :
            mod=c["evidencia"]["componente"]
            if not mod:
                if not (permitir_fuentes and c.get("estrategia")=="fuente"):
                    bloqueos.append(f"{c['repo']}: no expone el contrato de componente web soportado; API/SSO requieren un integrador adicional.")
            elif mod["tag"] in tags:
                bloqueos.append(f"{c['repo']}: etiqueta de componente duplicada.")
            else:
                tags.append(mod["tag"])
                if mod.get("perfil")=="modulo-nativo-v1":
                    if base["evidencia"].get("lock_v")!=3 or base["evidencia"].get("resolucion_especial"):
                        bloqueos.append("La base necesita un lock npm v3 sin reglas de resolución especiales.")
                    if base["evidencia"].get("slots",[]).count(mod["tag"])!=1:
                        bloqueos.append(f"{c['repo']}: falta un punto de montaje nativo único en la base.")
                    for name,v in mod["dependencias"]["directas"].items():
                        if name in base["evidencia"].get("dev_base",{}) or name in directas and directas[name]!=v:
                            bloqueos.append(f"Conflicto de dependencia: {name}.")
                        directas[name]=v
                    for name,v in mod["dependencias"]["paquetes"].items():
                        h=__import__("hashlib").sha256(json.dumps(v,sort_keys=True).encode()).hexdigest()
                        if name in huellas and huellas[name]!=h:
                            bloqueos.append(f"Conflicto de lock: {name}.")
                        huellas[name]=h
    return list(dict.fromkeys(bloqueos))

async def evidencia(archivo:bytes, guarddog_previo=None, progreso=None):
    workspace.inicializar()
    with tempfile.TemporaryDirectory(prefix="plan-",dir=workspace.CUARENTENA) as d:
        raiz=Path(d)/"source"
        preflight.extraer(archivo,raiz)
        if guarddog_previo is None:
            # New or changed sources must first pass the protection audit.
            seguridad=await preflight.revisar(raiz,progreso=progreso) if progreso is not None else await preflight.revisar(raiz)
        else:
            if guarddog_previo.get("nombre")!="GuardDog" or guarddog_previo.get("estado") not in ("ok","aviso"):
                raise ValueError("Diagnóstico GuardDog de la fuente no aprobado.")
            seguridad=await preflight.revisar(raiz,incluir_guarddog=False)
            pruebas=[*seguridad["pruebas"],{**guarddog_previo,"reutilizado":True}]
            seguridad={**seguridad,"pruebas":pruebas,"estado":preflight.estado_controles(pruebas)}
        destino=preflight.destino_ui(raiz)
        if destino:
            seguridad={**seguridad,"destino_ui":destino}
        return seguridad,inspeccionar(raiz)

def atribuir_fuentes(destino:Path, fuentes):
    """Preserve root license notices for selected read-only reuse sources."""
    if not fuentes:return
    carpeta=destino/"fuentes-consultadas"
    if carpeta.exists():raise ValueError("Ruta reservada de atribucion ocupada.")
    carpeta.mkdir(parents=True)
    for i,(c,archivo) in enumerate(fuentes,1):
        if c.get("estrategia")!="fuente" or c["licencia"] not in _LIC or not preflight.apta(c["seguridad"]["estado"]):
            raise ValueError("Fuente de reutilizacion no autorizada.")
        with tempfile.TemporaryDirectory(prefix="fuente-atribucion-",dir=workspace.CUARENTENA) as d:
            raiz=Path(d)/"source"
            preflight.extraer(archivo,raiz)
            avisos=inspeccionar(raiz)["avisos"]
            if not any(n.upper().startswith(("LICENSE","LICENCE","COPYING")) for n in avisos):
                raise ValueError("Falta licencia de la fuente consultada.")
            salida=carpeta/str(i)
            salida.mkdir()
            for n in avisos:shutil.copyfile(raiz/n,salida/n)
            (salida/"PROVENANCE.md").write_text(
                f"Repositorio: {c['repo']}\nCommit: {c['commit']}\nLicencia: {c['licencia']}\nSHA-256: {c['sha256']}\nFuente de consulta; no instalada ni certificada como integrada.\n",encoding="utf-8")


def integrar(base:Path, fuentes:list[tuple[dict,bytes]]):
    """Copy declared components and attribution, mount through a known HTML interface."""
    index=base/"index.html"
    texto=index.read_text(encoding="utf-8")
    if len(re.findall(r"</body\s*>",texto,re.I))!=1:
        raise ValueError("No se encontró un único punto de integración HTML.")
    fragmentos=[]
    cambios=[]
    tags=[]
    dependencias=[]
    destino=base/"src"/"openmeld-components"
    if destino.exists():
        raise ValueError("La base ya utiliza la ruta reservada de integración.")
    for i,(c,archivo) in enumerate(fuentes,1):
        with tempfile.TemporaryDirectory(prefix="componente-",dir=workspace.CUARENTENA) as d:
            raiz=Path(d)/"source"
            preflight.extraer(archivo,raiz)
            info=inspeccionar(raiz)
            if info["componente"]!=c["evidencia"]["componente"] or not info["componente"]:
                raise ValueError("El contrato del componente cambió.")
            mod=info["componente"]
            tag=mod["tag"]
            if tag in tags or re.search(r"<"+re.escape(tag)+r"\b",texto,re.I):
                raise ValueError("Etiqueta de componente en conflicto.")
            carpeta=destino/str(i)
            carpeta.mkdir(parents=True)
            shutil.copyfile(raiz/mod["entry"],carpeta/"component.js")
            for aviso in info["avisos"]:
                shutil.copyfile(raiz/aviso,carpeta/aviso)
            (carpeta/"PROVENANCE.md").write_text(
                f"Repositorio: {c['repo']}\nCommit: {c['commit']}\nLicencia: {c['licencia']}\n",encoding="utf-8")
            script=f'<script type="module" src="/src/openmeld-components/{i}/component.js"></script>'
            if mod.get("perfil")=="modulo-nativo-v1":
                slot=f"<!-- openmeld:{tag} -->"
                if texto.count(slot)!=1:
                    raise ValueError("El punto de montaje nativo cambió.")
                texto=texto.replace(slot,f"<{tag}></{tag}>",1)
                fragmentos.append(script)
                dependencias.append(mod["dependencias"])
            else:
                fragmentos.append(f'<section aria-label="Componente {i}"><{tag}></{tag}></section>\n'+script)
            tags.append(tag)
            cambios.append({"archivo":f"src/openmeld-components/{i}/component.js","motivo":f"Integrar {c['repo']} mediante {tag}",
                            "aplicado":True,"origen":"integrador"})
    deps_integracion.aplicar(base,dependencias)
    texto=re.sub(r"</body\s*>",lambda _: "\n"+"\n".join(fragmentos)+"\n</body>",texto,count=1,flags=re.I)
    index.write_text(texto,encoding="utf-8")
    return tags,cambios
