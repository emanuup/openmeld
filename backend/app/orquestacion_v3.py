"""Provider-neutral orchestration phases, adapted from the pinned local references.

A plan checkpoint is content, not a credential. Callers must enforce ownership,
current connection authorization, source security and explicit plan approval.
"""
import copy
import hashlib
import json
from .agentes import planificador
from . import trasplante

VERSION="orquestacion-v3"
REFERENCIAS={
    "orchestration-workflow":"a1450acfb6ea0ed575ca80083a85507e599b6479",
    "subagent-orchestrator-skill":"96eaeb16f19b789fd004b588858fb846cc674147",
    "opencode-ralph":"948a2b1617916c01e82f2b2ff51d538f83f306b3",
}
ROLES=("orquestador","planificador","ejecutores","validador")

def huella(data):
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()).hexdigest()

def modelos(config):
    return {r:{k:config.get("roles",{}).get(r,config).get(k) for k in ("proveedor","modelo")} for r in ROLES}

def identidad(p,componentes,ajuste,config,ciclos):
    return huella({"version":VERSION,"req":p["requisitos"],"fuentes":[[c["repo"],c["commit"],c["sha256"],c.get("licencia"),c.get("estrategia")] for c in componentes],
        "ajuste":ajuste,"modelos":modelos(config),"ciclos":ciclos,"metodologia":planificador.metodologias.VERSION,
        "spari":bool(p.get("spari")),"spari_revision":planificador.reuse.REVISION if p.get("spari") else None,
        "trasplante":bool(p.get("trasplante")),"avance":planificador.VERSION_AVANCE,
        "trasplante_revision":trasplante.REVISION if p.get("trasplante") else None})

def identidad_avance(p,componentes,ajuste):
    return trasplante.huella({"version":planificador.VERSION_AVANCE,"requisitos":p["requisitos"],"ajuste":ajuste,
                "fuentes":[[c["repo"],c["commit"],c["sha256"]] for c in componentes]})

def recuperar(p,componentes,ajuste,config,ciclos,clave_legacy=None):
    """Older final proposals can be revalidated as drafts, never as approvals."""
    clave=identidad(p,componentes,ajuste,config,ciclos)
    old=p.get("estado_planificacion") or {}
    if old.get("version")==VERSION and old.get("clave")==clave:
        return copy.deepcopy(old), "v3"
    if old.get("version") is None and old.get("clave") and old.get("estado"):
        s=old["estado"]
        if clave_legacy and old["clave"]==clave_legacy:
            return {"version":VERSION,"clave":clave,"fase":"propuesta","estado":copy.deepcopy(s)}, "legacy_exacta"
        # Legacy checkpoints did not record public role identities separately.
        # Adopt only a completed, unapproved Transplant draft, with the same
        # confirmed content, default roles and selected principal model.
        # Planner revalidates its references against immutable archives below.
        if (p.get("trasplante") and p.get("spari") and s.get("final")
                and (s.get("avance") or {}).get("identidad")==identidad_avance(p,componentes,ajuste)
                and not config.get("roles") and p.get("modelo_ia")==config.get("modelo")
                and not (p.get("plan_integracion") or {}).get("aprobado")):
            return {"version":VERSION,"clave":clave,"fase":"propuesta","estado":copy.deepcopy(s)}, "legacy_borrador"
    return {"version":VERSION,"clave":clave,"fase":"propuesta","estado":None},"nueva"

def vista_coordinacion(propuesta,tareas,bloqueos):
    """No repeated source maps or code. Full proposal remains in private state."""
    fields=("requisito","repos","enfoque","archivos","nuevos","delta_propio","referencias_reuso","comprobacion")
    cov=[]
    for c in propuesta["cobertura"]:
        row={k:c.get(k) for k in fields}
        row["subtareas"]=[{"enfoque":t["enfoque"],"referencias":t.get("referencias",[]),
            "archivos":list(dict.fromkeys(f["archivo"] for f in t.get("fragmentos",[])))} for t in c.get("subtareas",[])]
        cov.append(row)
    return {"propuesta":{"resumen":propuesta["resumen"],"pendientes":propuesta.get("pendientes",[]),
            "infraestructura":propuesta.get("infraestructura"),"preparacion":propuesta.get("preparacion"),
            "cobertura":cov},"tareas":tareas,"bloqueos":bloqueos}

def validar_coordinacion(coord,propuesta):
    criterios=[c["requisito"] for c in propuesta["cobertura"]]
    d=coord.dependencias
    if d is None or len(criterios)!=len(set(criterios)) or set(d)!=set(criterios):
        raise ValueError("Coordinacion incompleta: debe incluir cada criterio literal.")
    if any(len(set(v))!=len(v) or set(v)-set(criterios) for v in d.values()):
        raise ValueError("Coordinacion con dependencias fuera de alcance.")
    vistos=set()
    while len(vistos)<len(d):
        ready={c for c,v in d.items() if c not in vistos and set(v)<=vistos}
        if not ready:raise ValueError("Coordinacion con dependencias ciclicas.")
        vistos|=ready
    return coord

def _equivalente_vite(propuesta,componentes):
    """Only normalize a documented, static Vite preview, not arbitrary stacks."""
    infra=propuesta.get("infraestructura")
    if not infra or infra.get("perfil")!="docker-general-v1" or infra.get("modo","http")!="http":return False
    ss=infra.get("servicios",[])
    if len(ss)!=1 or not componentes:return False
    # Ordinary donors are read-only archives, never installed or mounted.
    # Only the base contributes the build manifest/lock. Do not extend this
    # equivalence to native mounts or components with another runtime.
    if any(c.get("estrategia")!="fuente" or c.get("evidencia",{}).get("componente")
           for c in componentes[1:]):return False
    s=ss[0];base=componentes[0];ev=base["evidencia"]
    puerto=infra.get("puerto")
    return bool(ev.get("host_vite") and not ev.get("datos") and not ev.get("datos_error")
        and not infra.get("crud") and infra.get("entrada")==s["nombre"]
        and s.get("codigo") and not any(s.get(k) for k in ("entorno","secretos","volumenes","depende"))
        and s.get("comando")==["node","node_modules/vite/bin/vite.js","preview","--host","0.0.0.0","--port",str(puerto)]
        and infra.get("build")==[{"servicio":s["nombre"],"comando":["npm","ci","--offline"]},
                                {"servicio":s["nombre"],"comando":["npm","run","build"]}])

def elegible_workspace(componentes,runtime):
    if not componentes or runtime:return False
    base=componentes[0];ev=base.get("evidencia",{})
    return bool(base.get("constructor")=="Vite" and ev.get("host_vite") and not ev.get("datos") and not ev.get("datos_error") and all(c.get("estrategia")=="fuente" and not c.get("evidencia",{}).get("componente") for c in componentes[1:]))


async def preparar_dependencias(propuesta,componentes,fuente,runtime,imagen_build,guardado,*,estatico=False,workspace_v2=False):
    import asyncio,tempfile
    from pathlib import Path
    from . import runtime_docker,dependencias_integracion
    from .validacion import preflight,sandbox
    original=copy.deepcopy(propuesta)
    r={"propuesta":original,"bloqueos":[],"imagen_build":imagen_build,"preparacion":None}
    infra=propuesta.get("infraestructura")
    if estatico and (infra is not None or not elegible_workspace(componentes,runtime)):
        r["bloqueos"].append("El workspace estatico no admite esta infraestructura.")
        return r
    estatico_v2=bool(workspace_v2 and infra is None and elegible_workspace(componentes,runtime))
    if not estatico and not estatico_v2 and not _equivalente_vite(propuesta,componentes):
        # A general build is offline. Do not approve an npm acquisition whose
        # cache has not been provisioned. Other existing profiles are unchanged.
        if infra and infra.get("perfil")=="docker-general-v1" and any(
            x.get("comando",[])[:2] in (["npm","ci"],["npm","install"]) for x in infra.get("build",[])):
            r["bloqueos"].append("Docker general: adquisicion npm offline sin cache verificada. Requiere un plan de dependencias viable.")
        return r
    # The prior proposal asked for the very same static Vite build. Use the
    # existing supported npm route, record the change before explicit approval.
    # No runtime backend, network, volumes, or secrets are silently removed.
    base=componentes[0]
    try:
        with tempfile.TemporaryDirectory(prefix="openmeld-v3-deps-") as tmp:
            raiz=Path(tmp)/"source"
            blob=fuente(base)
            if hashlib.sha256(blob).hexdigest()!=base["sha256"]:raise ValueError("Fuente modificada.")
            preflight.extraer(blob,raiz)
            if preflight.manifiesto(raiz)["estado"]!="ok" or sandbox.modo()!="docker":
                raise ValueError("Manifiesto npm o Docker no verificable.")
            pkg,lock=dependencias_integracion.leer(raiz)
            if pkg.get("scripts",{}).get("build")!="vite build":
                raise ValueError("El build no es el perfil Vite equivalente.")
            dependencias_integracion.validar_herramientas_vite(raiz)
            image=await asyncio.to_thread(runtime_docker._pin,"node:22-slim" if estatico or estatico_v2 else infra["servicios"][0]["imagen"])
            firma=huella({"fuente":base["sha256"],"imagen":image,"lock":hashlib.sha256((raiz/"package-lock.json").read_bytes()).hexdigest(),"version":VERSION})
            previo=guardado.get("preparacion") or {}
            if previo.get("clave")==firma and previo.get("estado")=="ok":
                prueba=previo
            else:
                # Metadata-only acquisition. The lock restricts the registry and
                # integrity; no project scripts, npm config or application files
                # are present in this disposable directory.
                probe=Path(tmp)/"probe";probe.mkdir()
                for n in ("package.json","package-lock.json"):
                    (probe/n).write_bytes((raiz/n).read_bytes())
                with sandbox.imagen_fijada(image["id"]):
                    inst=await sandbox.ejecutar(["npm","ci","--ignore-scripts","--no-audit","--no-fund","--loglevel=error"],probe,timeout=180,red=True)
                    if inst["codigo"]!=0:raise ValueError("No se pudo preparar el lock npm sin scripts.")
                    avdir=Path(tmp)/"antivirus";avdir.mkdir()
                    av=await preflight.antivirus(probe/"node_modules",avdir)
                    if av["estado"]!="ok":raise ValueError("Antivirus de dependencias incompleto o con hallazgos.")
                    audit=await sandbox.ejecutar(["npm","audit","--json","--audit-level=high"],probe,timeout=120,red=True)
                    v=json.loads(audit["salida"])["metadata"]["vulnerabilities"]
                    if audit["codigo"] not in (0,1) or not all(type(v.get(k)) is int for k in ("high","critical","total")) or v["high"] or v["critical"]:
                        raise ValueError("Auditoria npm de dependencias no superada.")
                    filas=dependencias_integracion.inventariar(probe,Path(tmp)/"avisos",herramientas_vite=True)
                prueba={"clave":firma,"estado":"ok","perfil":"vite-npm-verificado","imagen":image,
                        "commit":base["commit"],"sha256_fuente":base["sha256"],
                        "lock_sha256":hashlib.sha256((raiz/"package-lock.json").read_bytes()).hexdigest(),
                        "paquetes_revisados":len(filas),"vulnerabilidades":v["total"],
                        "scripts_instalacion":False,"build_offline":True,
                        "nota":"Viabilidad de instalacion comprobada. Se revalida en la construccion; no certifica build ni funcionalidad."}
            r["imagen_build"]=image["id"]
            r["preparacion"]=prueba
            if estatico:original["constructor_workspace"]="workspace-miniswe-v1"
            elif workspace_v2:original["constructor_workspace"]="workspace-miniswe-v2"
            if infra is not None:original["infraestructura_propuesta"]=infra
            original["infraestructura"]=None
            original["resumen"]+=" | Ruta operativa Vite/npm: misma aplicacion web estatica, instalacion segura verificada antes de aprobar y build offline. No se necesita servidor Docker general."
    except (ValueError,RuntimeError,OSError,KeyError,TypeError) as exc:
        # Never surface package scripts, scanner output or raw source text.
        r["bloqueos"].append("Preparacion Vite/npm no superada ("+type(exc).__name__+"). No se autoriza construir.")
        r["preparacion"]={"estado":"pendiente","perfil":"vite-npm-verificado","diagnostico":str(exc)[:160] if isinstance(exc,ValueError) and str(exc).startswith(("Fuente modificada","Manifiesto npm","El build","No se pudo preparar","Antivirus de dependencias","Auditoria npm")) else type(exc).__name__}
    return r
