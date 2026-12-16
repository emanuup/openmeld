"""Technical facts, autonomous assessment and mandatory preflight."""
import asyncio
import copy
import hashlib
import json
import logging
import httpx
import re
from datetime import datetime, timezone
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
    # A finished qualification does not make every discovery a scan target.
    # Revalidate assessed candidates and explicitly relevant discoveries only.
    if not modelo_finalizado:
        return bool(f.get("pertinente"))
    return (f.get("calificacion") or {}).get("estado")=="evaluada" or bool(f.get("pertinente"))


def _candidata_reutilizacion(f, modelo_finalizado):
    if not modelo_finalizado:
        return bool(f.get("pertinente"))
    v = f.get("calificacion") or {}
    return v.get("estado") == "evaluada" and bool(f.get("pertinente") or v.get("priorizar"))


def reconciliar_proyecto_politica(proyecto):
    """Migrate saved candidate states to the global selection policy without IA calls.

    Keeps license restrictions as reuse metadata, treats internal symlinks as an
    omitted/pending diagnostic, and preserves every other project artifact.
    """
    version = preflight.VERSION_POLITICA_SELECCION
    if proyecto.get("politica_seleccion_version", 0) >= version:
        return False
    estado_calificacion = proyecto.get("estado_calificacion") or {}
    modelo_finalizado = bool(estado_calificacion.get("finalizada"))
    cambio_symlink = False

    def migrar(f):
        nonlocal cambio_symlink
        if not isinstance(f, dict) or not f.get("repo"):
            return f
        seguridad = f.get("seguridad") or {}
        pruebas = seguridad.get("pruebas") or []
        if (seguridad.get("estado") == "bloqueado" and len(pruebas) == 1
                and preflight.es_control_admision(pruebas[0].get("nombre"))
                and "enlaces simbolicos" in preflight.normalizar_texto(pruebas[0].get("detalle"))
                and not pruebas[0].get("enlace_externo")
                and "ruta fuera del destino" not in preflight.normalizar_texto(pruebas[0].get("detalle"))):
            pruebas[0]["estado"] = "aviso"
            pruebas[0]["detalle"] = (str(pruebas[0].get("detalle") or "") +
                " Los enlaces simb\u00f3licos internos se omiten durante la extracci\u00f3n y nunca se siguen; "
                "el resto del diagn?stico queda pendiente.")
            seguridad["estado"] = "pendiente"
            f["seguridad"] = seguridad
            cambio_symlink = True

        licencia = licencias.revisar(f)
        f["licencia_veredicto"] = licencia["veredicto"]
        f["excluido"] = licencia["veredicto"] == "excluida"
        if f["excluido"]:
            f["razon_exclusion"] = licencia["razon"]
        elif preflight.normalizar_texto(f.get("razon_exclusion")).startswith("instalacion bloqueada"):
            f.pop("razon_exclusion", None)

        bloqueo = preflight.bloqueo_seleccion(f)
        evidencia_ok = (not f.get("investigacion_autonoma") or any(
            calificacion._valida_evidencia(e, f["repo"], f.get("commit"))
            for e in f.get("evidencia_inspeccion", [])
        ))
        f["sugerida"] = bool(_candidata_reutilizacion(f, modelo_finalizado)
                              and evidencia_ok and not bloqueo)
        f["bloqueo_seleccion"] = bloqueo
        return f

    proyecto["candidatos"] = [migrar(f) for f in proyecto.get("candidatos") or []]
    proyecto["proteccion_fuentes"] = [migrar(f) for f in proyecto.get("proteccion_fuentes") or []]
    bloqueos = {f["repo"] for f in proyecto["candidatos"] if f.get("bloqueo_seleccion")}
    proyecto["seleccion"] = [r for r in proyecto.get("seleccion", []) if r not in bloqueos]
    proyecto["politica_seleccion_version"] = version
    if cambio_symlink:
        proyecto["proteccion_reintento"] = True
    proyecto.setdefault("events", []).append({
        "t": datetime.now(timezone.utc).isoformat(),
        "agente": "Sistema",
        "estado": "listo",
        "mensaje": "Pol?tica global de selecci?n actualizada. Se conservan requisitos, evidencias e investigaciones; las advertencias no impiden elegir. No se consumieron tokens de IA.",
        "datos": {"politica_seleccion_version": version, "diagnostico_symlink_pendiente": cambio_symlink},
    })
    return True


def diagnostico_repetible(proyecto):
    """Allow a fresh scan of assessed sources before the user approves a plan.
    A completed assessment is required so this action never invokes the model.
    """
    if (proyecto.get("status")!="esperando_aprobacion"
            or (proyecto.get("plan_integracion") or {}).get("aprobado")
            or not proyecto.get("proteccion_fuentes")
            or not (proyecto.get("estado_calificacion") or {}).get("finalizada")):
        return False
    return True


def diagnostico_pendiente(proyecto):
    """Also expose a retry for old completed assessments that skipped the scan."""
    if (proyecto.get("status")!="esperando_aprobacion"
            or (proyecto.get("plan_integracion") or {}).get("aprobado")
            or not proyecto.get("proteccion_fuentes")):
        return False
    finalizada=bool((proyecto.get("estado_calificacion") or {}).get("finalizada"))
    cands = proyecto.get("candidatos",[])
    return any(_objetivo_diagnostico(f,finalizada)
               and (f.get("seguridad") or {}).get("estado")=="pendiente"
               for f in cands)


def actualizar_estados_reuso(fichas):
    por_repo={f["repo"]:f for f in fichas}
    for f in fichas:
        for d in (f.get("calificacion") or {}).get("decisiones_reuso",[]):
            d["estado_fuentes"]=[
                {"repo":nombre,"estado":"bloqueado" if por_repo.get(nombre,{}).get("excluido")
                 else (por_repo.get(nombre,{}).get("seguridad") or {}).get("estado","pendiente")}
                for nombre in d["repos"]]


async def evaluar(candidatos: list[dict], requisitos: dict, categoria: dict, progreso=None, usar_modelo=True, estado_calificacion=None, progreso_calificacion=None, *, spari=False, trasplante=False, contexto_investigacion=None, diagnosticos_previos=None, guardar_diagnostico=None, forzar_diagnostico=False) -> dict:
    from .. import auditoria_evidencias as audit
    firma = audit.politica() if diagnosticos_previos is not None or guardar_diagnostico else None
    estado = estado_calificacion
    # Build metadata before inspecting the pinned source archives.
    # Metadata is a preliminary fact sheet, never a manifest/stack verification.
    fichas = [_ficha_datos({**c, "commit": (estado or {}).get("commits", {}).get(c["repo"], c.get("commit"))}, categoria) for c in candidatos]
    if usar_modelo:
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
        # Preserve historical diagnostics and authentication evidence for every
        # discovery. Only the selected shortlist is refreshed below; unselected
        # candidates remain visible with their original results and blockers.
        f["sugerida"]=False
        f.setdefault("stack",[])
        f.setdefault("stack_compatibilidad",{"estado":"pendiente","faltantes":[]})
        f.setdefault("seguridad",{"estado":"pendiente","pruebas":[]})
        f.setdefault("autenticacion",{"sso":"pendiente","api":"pendiente","evidencia_sso":[],"evidencia_api":[]})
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
                    "Sin calificación de la IA. El diagnóstico por sí solo no autoriza una sugerencia." if modelo_finalizado and f["calificacion"]["estado"]!="evaluada" else
                    "Sin pertinencia ni prioridad confirmada para esta propuesta." if not _candidata_reutilizacion(f,modelo_finalizado) else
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
            if not modelo_finalizado or f["calificacion"]["estado"]=="evaluada":
                cached=calificacion._fragmentos_cache(estado or {},contexto_investigacion,f["repo"],sha,"package.json")
                pkg=None
                if cached:
                    lines,total,possible=cached
                    if total is not None and len(lines)==total and all(n in lines and not lines[n][1] for n in range(1,total+1)):
                        try:pkg=json.loads("\n".join(lines[n][0] for n in range(1,total+1)))
                        except (ValueError,TypeError):pass
                # La inspección del archivo ya incluye el manifiesto. Solo las
                # fuentes calificadas necesitan además la ficha técnica para la IA.
                tecnico=_ficha_datos(f,categoria,pkg,inspeccionar=True) if isinstance(pkg,dict) else await _ficha(f,categoria)
                for k in ("constructor","riesgos","criterios","manifiesto_inspeccionado"):
                    if k in tecnico:f[k]=tecnico[k]
            archivo=await github.descargar(f["repo"],sha)
            digest=hashlib.sha256(archivo).hexdigest()
            previo=(diagnosticos_previos or {}).get(f["repo"])
            decision=audit.analizar_reutilizacion(previo,f["repo"],sha,digest,firma,requisitos)
            reutilizadas=decision["reutilizables"] if not forzar_diagnostico else {}
            invalidaciones=decision["invalidaciones"] if not forzar_diagnostico else {k:"revalidacion solicitada" for k in audit.DOMINIOS_CONTROL}
            controles_ejecutar=set(audit.DOMINIOS_CONTROL)-set(reutilizadas)
            controles_escaneo=controles_ejecutar-{"licencias"}
            if controles_ejecutar and (f.get("seguridad") or {}).get("pruebas"):
                seguridad_previa=copy.deepcopy(f.get("seguridad") or {})
                historico={"origen":"resultado_previo_a_revalidacion","commit":f.get("commit"),
                    "sha256_evidencia":seguridad_previa.get("sha256_fuente"),
                    "fecha_ejecucion":(previo or {}).get("fecha"),
                    "politica":(previo or {}).get("politica"),
                    "politicas_dominio":copy.deepcopy((previo or {}).get("politicas_dominio") or {}),
                    "seguridad":seguridad_previa,
                    "autenticacion":copy.deepcopy(f.get("autenticacion") or {}),
                    "stack":copy.deepcopy(f.get("stack") or []),
                    "stack_compatibilidad":copy.deepcopy(f.get("stack_compatibilidad") or {})}
                historicos=f.setdefault("diagnosticos_historicos",[])
                if not any(x.get("commit")==historico["commit"] and
                           x.get("sha256_evidencia")==historico["sha256_evidencia"] and
                           x.get("seguridad")==historico["seguridad"] for x in historicos):
                    historicos.append(historico)
            if not controles_escaneo and previo:
                anterior=previo["ficha"]
                report={**copy.deepcopy(anterior["seguridad"]), "autenticacion":copy.deepcopy(anterior["autenticacion"]), "stack":copy.deepcopy(anterior["stack"])}
                fila["controles"]=copy.deepcopy(previo["fila"]["controles"])
                fila["detalle"]=(fila["detalle"]+" Diagnostico vigente recuperado, sin ejecutar nuevamente los escaneres.").strip()
                fila["reutilizado"]=not controles_ejecutar
            else:
                report=await preflight.archivo(archivo,progreso=control if progreso is not None else None,
                    controles_a_ejecutar=controles_escaneo,pruebas_previas=reutilizadas)
                fila["reutilizado"]=False
                fila["controles_reutilizados"]=sorted(reutilizadas)
                fila["controles_revalidados"]=sorted(controles_escaneo)
                fila["motivos_invalidacion"]=invalidaciones
                if reutilizadas:
                    fila["detalle"]=(fila["detalle"]+" Se conservaron controles vigentes y solo se reejecutaron los afectados.").strip()
                por_id={nombre:id for id,nombre in preflight.CONTROLES}
                for prueba in report.get("pruebas",[]):
                    control_id=por_id.get(prueba.get("nombre"))
                    if control_id:
                        item=next((x for x in fila["controles"] if x["id"]==control_id),None)
                        if item:item.update(estado=prueba.get("estado","pendiente"),detalle=prueba.get("detalle",""))
            f["seguridad"] = {"estado":report["estado"], "pruebas":report["pruebas"], "sha256_fuente":digest}
            if report.get("destino_ui"):
                f["seguridad"]["destino_ui"]=report["destino_ui"]
            f["autenticacion"] = report["autenticacion"]
            f["stack"] = report.get("stack", [])
            f["stack_compatibilidad"] = preflight.stack_coincide(requisitos.get("stack_requerido"), f["stack"])
            bloqueo = preflight.bloqueo_seleccion({**f, "seguridad": f["seguridad"]})
            f["bloqueo_seleccion"] = bloqueo
            # License and scanner findings remain independent reuse constraints;
            # neither is rewritten into a generic candidate exclusion.
            evidencia_ok=(not f.get("investigacion_autonoma") or any(
                calificacion._valida_evidencia(e,f["repo"],sha)
                for e in f.get("evidencia_inspeccion",[])))
            f["sugerida"] = bool(_candidata_reutilizacion(f,modelo_finalizado) and evidencia_ok and report["estado"] != "pendiente" and not bloqueo)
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
            if isinstance(exc,httpx.HTTPStatusError):
                status=exc.response.status_code
                motivo=(f"GitHub respondió HTTP {status}. " +
                        ("La revisión se puede retomar cuando vuelva a haber acceso o cuota." if status in (403,429) else
                         "Comprueba si la fuente y la versión siguen disponibles." if status==404 else
                         "La fuente no se pudo revisar. Puedes reintentar más tarde."))
            seguridad_anterior=copy.deepcopy(f.get("seguridad") or {"pruebas":[]})
            pruebas=seguridad_anterior.get("pruebas") or []
            pruebas.append({"nombre":"Revalidacion de fuente","estado":"pendiente","detalle":motivo})
            seguridad_anterior.update(estado="pendiente",pruebas=pruebas,
                estado_vigencia="pendiente",motivo_invalidacion=motivo)
            f["seguridad"]=seguridad_anterior
            f["sugerida"]=False
            fila["estado"]="pendiente"
            fila["detalle"]=(fila.get("detalle","")+" "+motivo).strip()
        for item in fila["controles"]:
            if item["estado"] in ("espera","analizando"):
                item["estado"]="no_analizado"
        if guardar_diagnostico is not None:
            registro=audit.registrar(f,fila,firma,requisitos,
                procedencia="reutilizacion" if fila.get("reutilizado") else "revalidacion_selectiva" if fila.get("controles_reutilizados") else "ejecucion",
                controles_reutilizados=fila.get("controles_reutilizados",[]),
                motivos_invalidacion=fila.get("motivos_invalidacion"),previo=previo)
            if fila.get("reutilizado"):
                registro["fecha"]=diagnosticos_previos[f["repo"]]["fecha"]
            await guardar_diagnostico(registro)
        await publicar()
    # Sequential to avoid competing for scanner DB locks.
    for f in shortlist:
        await verificar(f)
    if spari:
        actualizar_estados_reuso(fichas)
    aptos = [f for f in fichas if f["sugerida"] and not preflight.bloqueo_seleccion(f)]
    aptos.sort(key=lambda f: (f["seguridad"]["estado"]=="con_avisos", not f["calificacion"].get("priorizar",False), -f["puntos"]))
    recomendado = aptos[0]["repo"] if aptos else None
    if aptos and con_modelo:
        por_que = aptos[0]["calificacion"]["cobertura"] + " " + aptos[0]["calificacion"]["esfuerzo_adaptacion"]
        if not aptos[0]["calificacion"].get("priorizar"):
            por_que = "Alternativa pertinente con controles previos completados; el Evaluador no la priorizó. " + por_que
    elif aptos:
        por_que = "Opción con controles previos completados; valoración IA pendiente."
    else:
        por_que = ("No hay todavía una recomendación con evidencia suficiente. Las fuentes con advertencias o licencias por resolver siguen disponibles para selección y análisis."
                   if shortlist else "No hay fuentes pertinentes evaluadas para diagnosticar. Consulta Todos o busca alternativas; no se inventarán sugerencias.")
    for f in fichas:
        f["recomendado"] = f["repo"] == recomendado
    resumen["estado"]="finalizada"
    resumen["sugeridas"]=len(aptos)
    await publicar()
    return {"candidatos": fichas, "recomendado": recomendado, "por_que": por_que, "con_modelo": con_modelo, "motivo_calificacion": (estado or {}).get("motivo","")}
