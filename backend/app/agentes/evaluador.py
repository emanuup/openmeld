"""Technical facts, autonomous assessment and mandatory preflight."""
import asyncio
import copy
import hashlib
import json
import logging
import re
from datetime import date

from ..herramientas import github, licencias
from ..validacion import preflight
from . import calificacion

CONSTRUCTORES = {"vite": "Vite", "react-scripts": "Create React App", "next": "Next.js", "@angular/cli": "Angular",
                 "@sveltejs/kit": "SvelteKit", "astro": "Astro"}


def _meses_desde(fecha: str) -> int | None:
    try:
        y, m, _ = map(int, fecha.split("-"))
        hoy = date.today()
        return (hoy.year - y) * 12 + hoy.month - m
    except (ValueError, AttributeError):
        return None


async def _ficha(cand: dict, categoria: dict) -> dict:
    pkg = await github.archivo_json(cand["repo"], "package.json", ref=cand["commit"]) if cand.get("commit") else await github.archivo_json(cand["repo"], "package.json")
    return _ficha_datos(cand,categoria,pkg,inspeccionar=True)


def _ficha_datos(cand, categoria, pkg=None, *, inspeccionar=False):
    pkg = pkg if isinstance(pkg, dict) else {}
    deps = {k: v for group in ("dependencies", "devDependencies") if isinstance(pkg.get(group), dict)
            for k, v in pkg[group].items()}
    scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
    lic = licencias.revisar({"licencia": cand.get("licencia")})
    constructor = next((n for k, n in CONSTRUCTORES.items() if k in deps), "Node/npm" if "build" in scripts else "Docker")
    riesgos = sorted({motivo for dep, motivo in categoria.get("riesgos_dependencias", {}).items() if dep in deps})
    meses = _meses_desde(cand.get("ultimo_cambio"))

    criterios = [
        {"nombre": "Licencia", "ok": lic["veredicto"] != "excluida", "detalle": lic["razon"]},
        {"nombre": "Manifiesto de construcción", "ok": bool(pkg and "build" in scripts),
         "detalle": "Script npm build declarado; ejecución no verificada" if pkg and "build" in scripts else "La estrategia de construcción se definirá en Docker; no verificada"},
        {"nombre": "Mantenimiento (referencia)", "ok": meses is not None,
         "detalle": f"Último cambio hace {meses} meses" if meses is not None else "Sin fecha comprobada"},
        {"nombre": "Tamaño (referencia)", "ok": cand.get("tamano_kb") is not None, "detalle": f"{cand.get('tamano_kb', 'Sin dato')} KB según GitHub"},
        {"nombre": "Dependencias externas (indicios)", "ok": not riesgos,
         "detalle": "; ".join(riesgos) if riesgos else "Sin indicios en las reglas conocidas; no demuestra independencia"},
    ]
    if not pkg:
        for criterio in (criterios[1], criterios[4]):
            criterio.update(ok=None, detalle="Pendiente de inspeccion del manifiesto en commit fijado.")
    excluido = not criterios[0]["ok"]
    return {**cand, "licencia_veredicto": lic["veredicto"], "constructor": constructor, "riesgos": riesgos, "manifiesto_inspeccionado": bool(inspeccionar and pkg),
            "criterios": criterios, "puntos": 0, "excluido": excluido,
            "razon_exclusion": next((c["detalle"] for c in criterios[:1] if not c["ok"]), None)}


def _objetivo_diagnostico(f, modelo_finalizado):
    """Technical scope, independent of the license and priority flags."""
    v=f.get("calificacion") or {}
    return bool((v.get("estado")=="evaluada" and (f.get("pertinente") or v.get("priorizar"))) if modelo_finalizado else f.get("pertinente"))


def diagnostico_repetible(proyecto):
    """Allow a fresh scan of assessed sources before the user approves a plan.
    A completed assessment is required so this action never invokes the model.
    """
    if (proyecto.get("status")!="esperando_aprobacion"
            or (proyecto.get("plan_integracion") or {}).get("aprobado")
            or not proyecto.get("proteccion_fuentes")
            or not (proyecto.get("estado_calificacion") or {}).get("finalizada")):
        return False
    return any(_objetivo_diagnostico(f,True) for f in proyecto.get("candidatos",[]))


def diagnostico_pendiente(proyecto):
    """Also expose a retry for old completed assessments that skipped the scan."""
    if (proyecto.get("status")!="esperando_aprobacion"
            or (proyecto.get("plan_integracion") or {}).get("aprobado")
            or not proyecto.get("proteccion_fuentes")):
        return False
    finalizada=bool((proyecto.get("estado_calificacion") or {}).get("finalizada"))
    return any(_objetivo_diagnostico(f,finalizada)
               and (f.get("seguridad") or {}).get("estado")=="pendiente"
               and not (f.get("seguridad") or {}).get("pruebas")
               for f in proyecto.get("candidatos",[]))


async def evaluar(candidatos: list[dict], requisitos: dict, categoria: dict, progreso=None, usar_modelo=True, estado_calificacion=None, progreso_calificacion=None, *, spari=False, trasplante=False, contexto_investigacion=None) -> dict:
    estado = estado_calificacion
    # Do not spend GitHub requests on candidates that the model may not assess.
    # Metadata is a preliminary fact sheet, never a manifest/stack verification.
    fichas = [_ficha_datos({**c, "commit": (estado or {}).get("commits", {}).get(c["repo"], c.get("commit"))}, categoria) for c in candidatos]
    if usar_modelo or (estado and estado.get("finalizada")):
        estado = await calificacion.calificar(fichas, requisitos, estado, progreso_calificacion,
                                             spari=spari, contexto_investigacion=contexto_investigacion)
    con_modelo = bool(estado and estado.get("finalizada") and estado.get("valoraciones"))
    for f in fichas:
        v = (estado or {}).get("valoraciones", {}).get(f["repo"])
        f["calificacion"] = {"estado": "evaluada", **v} if v else {"estado": "pendiente"}
        f["puntos"] = v["puntos"] if v else 0
        if estado and f["repo"] in estado.get("commits", {}):
            f["commit"] = estado["commits"][f["repo"]]
        if v:
            if spari:
                decisiones=f["calificacion"].get("decisiones_reuso",[])
                f["calificacion"]["evidencias_reuso"]=[estado["evidencias"][ref] for ref in dict.fromkeys(ref for d in decisiones for ref in d["referencias"])]
            refs = {e["id"]: e for e in f.get("evidencia_inspeccion", [])}
            refs.update({e["id"]: e for e in estado["evidencias"].values() if e["repo"] == f["repo"] and e["id"] in v["referencias"]})
            f["evidencia_inspeccion"] = list(refs.values())
        f.update(sugerida=False, stack=[], stack_compatibilidad={"estado":"pendiente","faltantes":[]}, seguridad={"estado":"pendiente","pruebas":[]},
                 autenticacion={"sso":"pendiente","api":"pendiente","evidencia_sso":[],"evidencia_api":[]})
    fichas.sort(key=lambda f: -f["puntos"])
    # Diagnosis is read-only in quarantine, not permission to reuse. The
    # model's priority and the preliminary license verdict cannot hide a
    # relevant assessed candidate from security inspection. Ungraded and
    # unrelated discoveries remain visible without being auto-recommended.
    modelo_finalizado=bool(estado and estado.get("finalizada"))
    shortlist = [f for f in fichas if _objetivo_diagnostico(f,modelo_finalizado)]
    resumen={"estado":"analizando","total":len(fichas),"repositorios":[
        {"repo":f["repo"],"estado":"espera",
         "detalle":("Licencia no admitida para reutilización; el diagnóstico no cambia esa restricción." if f["excluido"] else
                    "Diagnóstico de una fuente pertinente, aunque el Evaluador no la priorizó." if modelo_finalizado and not f["calificacion"].get("priorizar") else ""),
         "controles":[{"id":id,"nombre":nombre,"estado":"espera","detalle":""}
        for id,nombre in preflight.CONTROLES]} for f in shortlist]}
    async def publicar():
        if progreso is not None:await progreso(copy.deepcopy(resumen))
    await publicar()
    async def verificar(f):
        fila=next(r for r in resumen["repositorios"] if r["repo"]==f["repo"])
        fila["estado"]="analizando"
        await publicar()
        async def control(id,estado,r):
            item=next(c for c in fila["controles"] if c["id"]==id)
            item.update(estado=estado,detalle=(r or {}).get("detalle",""))
            if r:item["nombre"]=r["nombre"]
            await publicar()
        try:
            sha = f.get("commit") or await github.commit(f["repo"], f["rama"])
            if not re.fullmatch(r"[a-f0-9]{40}",sha):raise ValueError("Commit no verificable")
            f["commit"] = sha
            fila["commit"]=sha
            await publicar()
            # Only inspect manifests for sources actually entering protection,
            # at the same immutable commit as the archive. Never treat an
            # unavailable manifest as proof of compatibility.
            cached=calificacion._fragmentos_cache(estado or {},contexto_investigacion,f["repo"],sha,"package.json")
            pkg=None
            if cached:
                lines,total,possible=cached
                if total is not None and len(lines)==total and all(n in lines and not lines[n][1] for n in range(1,total+1)):
                    try:pkg=json.loads("\n".join(lines[n][0] for n in range(1,total+1)))
                    except (ValueError,TypeError):pass
            tecnico=_ficha_datos(f,categoria,pkg,inspeccionar=True) if isinstance(pkg,dict) else await _ficha(f,categoria)
            for k in ("constructor","riesgos","criterios","manifiesto_inspeccionado"):
                if k in tecnico:f[k]=tecnico[k]
            archivo=await github.descargar(f["repo"],sha)
            report = await preflight.archivo(archivo,progreso=control) if progreso is not None else await preflight.archivo(archivo)
            f["seguridad"] = {"estado":report["estado"], "pruebas":report["pruebas"], "sha256_fuente":hashlib.sha256(archivo).hexdigest()}
            f["autenticacion"] = report["autenticacion"]
            f["stack"] = report.get("stack", [])
            f["stack_compatibilidad"] = preflight.stack_coincide(requisitos.get("stack_requerido"), f["stack"])
            if report["estado"] == "bloqueado":
                controles = ", ".join(p["nombre"] for p in report["pruebas"] if p["estado"]=="bloqueado")
                f.update(excluido=True, razon_exclusion="Instalación bloqueada por la revisión de " + (controles or "seguridad") + ". Consulta los hallazgos; no implican necesariamente malware.")
            # A suggestion needs an admissible license, actual security
            # results, compatible stack and pinned code evidence. The
            # Evaluator's priority is a ranking preference, not authorization.
            evidencia_ok=(not f.get("investigacion_autonoma") or any(
                calificacion._valida_evidencia(e,f["repo"],sha)
                for e in f.get("evidencia_inspeccion",[])))
            f["sugerida"] = bool(not f["excluido"] and evidencia_ok and preflight.apta(report["estado"]) and f["stack_compatibilidad"]["estado"]=="compatible")
            if not evidencia_ok:
                fila["detalle"]=(fila.get("detalle","")+" Sin evidencia de código fijada: no se sugiere para reutilización.").strip()
            if trasplante and not f["excluido"] and preflight.apta(report["estado"]):
                from .. import trasplante as tr
                from pathlib import Path
                semillas=list(dict.fromkeys(e["ruta"] for e in f.get("evidencia_inspeccion",[]) if e.get("commit")==sha and tr._safe(e["ruta"]) ))
                try:
                    mapa=await asyncio.to_thread(tr.desde_zip,archivo,semillas)
                    f["analisis_trasplante"]={**tr.resumen(mapa),"semillas":semillas,"commit":sha,"estado":tr.resumen(mapa)["estado"] if semillas else "pendiente"}
                except (ValueError,OSError):
                    f["analisis_trasplante"]={"estado":"pendiente","commit":sha,"motivo":"No se completo el analisis estatico."}
            fila["estado"]=report["estado"]
        except Exception as exc:
            # Fail closed, but never hide the cause: the type goes to the UI, the traceback to the log.
            logging.getLogger(__name__).warning("Revisión de %s sin completar.", f.get("repo"), exc_info=True)
            motivo=f"No se pudo completar la inspección del commit ({type(exc).__name__})."
            f["seguridad"] = {"estado":"pendiente","pruebas":[{"nombre":"Revisión de fuente","estado":"pendiente","detalle":motivo}]}
            f["sugerida"]=False
            fila["estado"]="pendiente"
            fila["detalle"]=(fila.get("detalle","")+" "+motivo).strip()
        for item in fila["controles"]:
            if item["estado"] in ("espera","analizando"):
                item["estado"]="no_analizado"
        await publicar()
    # Sequential to avoid competing for scanner DB locks.
    for f in shortlist:
        await verificar(f)
    if spari:
        por_repo={f["repo"]:f for f in fichas}
        for f in fichas:
            for d in f.get("calificacion",{}).get("decisiones_reuso",[]):
                d["estado_fuentes"]=[{"repo":repo,"estado":"bloqueado" if por_repo[repo]["excluido"] else por_repo[repo]["seguridad"]["estado"]} for repo in d["repos"]]
    aptos = [f for f in fichas if f["sugerida"] and not f["excluido"]]
    aptos.sort(key=lambda f: (f["seguridad"]["estado"]=="con_avisos", not f["calificacion"].get("priorizar",False), -f["puntos"]))
    recomendado = aptos[0]["repo"] if aptos else None
    if aptos and con_modelo:
        por_que = aptos[0]["calificacion"]["cobertura"] + " " + aptos[0]["calificacion"]["esfuerzo_adaptacion"]
        if not aptos[0]["calificacion"].get("priorizar"):
            por_que = "Alternativa pertinente con controles previos completados; el Evaluador no la priorizó. " + por_que
    elif aptos:
        por_que = "Opción con controles previos completados; valoración IA pendiente."
    else:
        por_que = ("Se diagnosticaron fuentes, pero ninguna reúne todavía licencia admitida, evidencia y controles obligatorios completos. Consulta sus resultados o busca alternativas."
                   if shortlist else "No hay fuentes pertinentes evaluadas para diagnosticar. Consulta Todos o busca alternativas; no se inventarán sugerencias.")
    for f in fichas:
        f["recomendado"] = f["repo"] == recomendado
    resumen["estado"]="finalizada"
    resumen["sugeridas"]=len(aptos)
    await publicar()
    return {"candidatos": fichas, "recomendado": recomendado, "por_que": por_que, "con_modelo": con_modelo, "motivo_calificacion": (estado or {}).get("motivo","")}
