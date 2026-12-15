"""Technical facts, autonomous assessment and mandatory preflight."""
import asyncio
import copy
import hashlib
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
    pkg = pkg if isinstance(pkg, dict) else {}
    deps = {k: v for group in ("dependencies", "devDependencies") if isinstance(pkg.get(group), dict)
            for k, v in pkg[group].items()}
    scripts = pkg.get("scripts") if isinstance(pkg.get("scripts"), dict) else {}
    lic = licencias.revisar({"licencia": cand["licencia"]})
    constructor = next((n for k, n in CONSTRUCTORES.items() if k in deps), "Node/npm" if "build" in scripts else "Docker")
    riesgos = sorted({motivo for dep, motivo in categoria.get("riesgos_dependencias", {}).items() if dep in deps})
    meses = _meses_desde(cand["ultimo_cambio"])

    criterios = [
        {"nombre": "Licencia", "ok": lic["veredicto"] != "excluida", "detalle": lic["razon"]},
        {"nombre": "Manifiesto de construcción", "ok": bool(pkg and "build" in scripts),
         "detalle": "Script npm build declarado; ejecución no verificada" if pkg and "build" in scripts else "La estrategia de construcción se definirá en Docker; no verificada"},
        {"nombre": "Mantenimiento (referencia)", "ok": meses is not None,
         "detalle": f"Último cambio hace {meses} meses" if meses is not None else "Sin fecha comprobada"},
        {"nombre": "Tamaño (referencia)", "ok": True, "detalle": f"{cand['tamano_kb']} KB según GitHub"},
        {"nombre": "Dependencias externas (indicios)", "ok": not riesgos,
         "detalle": "; ".join(riesgos) if riesgos else "Sin indicios en las reglas conocidas; no demuestra independencia"},
    ]
    excluido = not criterios[0]["ok"]
    return {**cand, "licencia_veredicto": lic["veredicto"], "constructor": constructor, "riesgos": riesgos,
            "criterios": criterios, "puntos": 0, "excluido": excluido,
            "razon_exclusion": next((c["detalle"] for c in criterios[:1] if not c["ok"]), None)}


async def evaluar(candidatos: list[dict], requisitos: dict, categoria: dict, progreso=None, usar_modelo=True, estado_calificacion=None, progreso_calificacion=None, *, spari=False, trasplante=False) -> dict:
    # Bound simultaneous requests, not the number of candidates.
    sem = asyncio.Semaphore(3)
    estado = estado_calificacion
    async def ficha(c):
        async with sem:
            return await _ficha(c, categoria)
    fichas = list(await asyncio.gather(*(ficha({**c, "commit": (estado or {}).get("commits", {}).get(c["repo"], c.get("commit"))}) for c in candidatos)))
    if usar_modelo or (estado and estado.get("finalizada")):
        estado = await calificacion.calificar(fichas, requisitos, estado, progreso_calificacion,spari=spari)
    # If the evaluator pinned a previously uninspected candidate, refresh its facts
    # at that exact revision before passing it to the security gate.
    for i, f in enumerate(fichas):
        sha = (estado or {}).get("commits", {}).get(f["repo"])
        if sha and sha != f.get("commit"):
            fichas[i] = await ficha({**f, "commit": sha})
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
    # The model chooses the scope; objective eligibility and evidence remain mandatory.
    # Legacy scanner-only calls have no model rating and inspect all pertinent eligible rows.
    shortlist = [f for f in fichas if not f["excluido"] and f["constructor"]
                 and (f["calificacion"].get("priorizar") and bool(f["calificacion"].get("referencias")) if estado and estado.get("finalizada") else f.get("pertinente"))
                 and (not f.get("investigacion_autonoma") or bool(f.get("evidencia_inspeccion")))]
    resumen={"estado":"analizando","total":len(fichas),"repositorios":[
        {"repo":f["repo"],"estado":"espera","controles":[{"id":id,"nombre":nombre,"estado":"espera","detalle":""}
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
            archivo=await github.descargar(f["repo"],sha)
            report = await preflight.archivo(archivo,progreso=control) if progreso is not None else await preflight.archivo(archivo)
            f["seguridad"] = {"estado":report["estado"], "pruebas":report["pruebas"], "sha256_fuente":hashlib.sha256(archivo).hexdigest()}
            f["autenticacion"] = report["autenticacion"]
            f["stack"] = report.get("stack", [])
            f["stack_compatibilidad"] = preflight.stack_coincide(requisitos.get("stack_requerido"), f["stack"])
            if report["estado"] == "bloqueado":
                controles = ", ".join(p["nombre"] for p in report["pruebas"] if p["estado"]=="bloqueado")
                f.update(excluido=True, razon_exclusion="Instalación bloqueada por la revisión de " + (controles or "seguridad") + ". Consulta los hallazgos; no implican necesariamente malware.")
            f["sugerida"] = preflight.apta(report["estado"]) and f["stack_compatibilidad"]["estado"]=="compatible"
            if trasplante and preflight.apta(report["estado"]):
                from .. import trasplante as tr
                from pathlib import Path
                semillas=list(dict.fromkeys(e["ruta"] for e in f.get("evidencia_inspeccion",[]) if e.get("commit")==sha and tr._safe(e["ruta"]) and Path(e["ruta"]).suffix.lower() in tr.EXT))
                try:
                    mapa=await asyncio.to_thread(tr.desde_zip,archivo,semillas)
                    f["analisis_trasplante"]={**tr.resumen(mapa),"semillas":semillas,"commit":sha,"estado":tr.resumen(mapa)["estado"] if semillas else "pendiente"}
                except (ValueError,OSError):
                    f["analisis_trasplante"]={"estado":"pendiente","commit":sha,"motivo":"No se completo el analisis estatico."}
            fila["estado"]=report["estado"]
        except Exception:
            f["seguridad"] = {"estado":"pendiente","pruebas":[{"nombre":"Revisión de fuente","estado":"pendiente","detalle":"No se pudo completar la inspección del commit."}]}
            f["sugerida"]=False
            fila["estado"]="pendiente"
            fila["detalle"]="No se pudo completar la inspección del commit."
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
    aptos.sort(key=lambda f: (f["seguridad"]["estado"]=="con_avisos", -f["puntos"]))
    recomendado = aptos[0]["repo"] if aptos else None
    if aptos and con_modelo:
        por_que = aptos[0]["calificacion"]["cobertura"] + " " + aptos[0]["calificacion"]["esfuerzo_adaptacion"]
    elif aptos:
        por_que = "Opción con controles previos completados; valoración IA pendiente."
    else:
        por_que = "Ninguna base priorizada completó todos los controles de sugerencia. Consulta Todos; no se omitirá la seguridad al construir."
    for f in fichas:
        f["recomendado"] = f["repo"] == recomendado
    resumen["estado"]="finalizada"
    resumen["sugeridas"]=len(aptos)
    await publicar()
    return {"candidatos": fichas, "recomendado": recomendado, "por_que": por_que, "con_modelo": con_modelo, "motivo_calificacion": (estado or {}).get("motivo","")}
