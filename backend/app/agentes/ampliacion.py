"""Second pass over a verified catalog. Never add a source or authorize an install."""
from copy import deepcopy
from . import evaluador, calificacion, recomendacion
from ..validacion import preflight


def pendientes(p):
    originales = {f["repo"]: f for f in p.get("proteccion_fuentes") or []}
    for c in p.get("candidatos") or []:
        if (c["repo"] in originales
                and (c.get("seguridad") or {}).get("estado") == "pendiente"
                and not preflight.bloqueo_seleccion(c)):
            f = dict(originales[c["repo"]])
            if c.get("commit"):
                f["commit"] = c["commit"]
            yield f


def firma_pieza(p,c):
    from .. import auditoria_evidencias as audit
    conexion=p.get("conexion") or {}
    return audit.huella({
        "version":1, "requisitos":p.get("requisitos"),
        "spari":bool(p.get("spari")), "trasplante":bool(p.get("trasplante")),
        "motor":{"proveedor":conexion.get("proveedor"),"modelo":conexion.get("modelo"),
                 "roles":{r:{"proveedor":x.get("proveedor"),"modelo":x.get("modelo")}
                          for r,x in (conexion.get("roles") or {}).items()}},
        "fuente":{k:c.get(k) for k in ("repo","commit","licencia","seguridad","calificacion",
                                         "evidencia_inspeccion","stack","stack_compatibilidad",
                                         "motivo_coincidencia","capacidades_spari")}})


def por_estudiar(p):
    anteriores=p.get("evaluaciones_piezas") or {}
    return [c for c in p.get("candidatos") or []
            if recomendacion.controles_admitidos(c) and not recomendacion.apta(c)
            and (not recomendacion.calificada(c) or not (
                anteriores.get(c["repo"],{}).get("estado")=="concluida"
                and anteriores[c["repo"]].get("firma")==firma_pieza(p,c)))]


def alcance(p, *, inicial=False):
    if (p.get("status") != ("trabajando" if inicial else "esperando_aprobacion") or not p.get("requisitos_confirmados")
            or (p.get("plan_integracion") or {}).get("aprobado")
            or not (p.get("estado_calificacion") or {}).get("finalizada")
            or (p.get("conexion") or {}).get("proveedor") in (None, "", "prueba")
            or not p["conexion"].get("modelo") or (p.get("uso") or {}).get("agotado")):
        return None
    # La primera pasada acaba de verificar las fuentes. No repetir sus controles.
    verificar = 0 if inicial else len(list(pendientes(p)))
    evaluar = len(por_estudiar(p))
    return {"verificar":verificar,"evaluar":evaluar} if verificar or evaluar else None


async def verificar(p, categoria, avisar, guardar_diagnostico=None):
    fuentes = list(pendientes(p))
    if not fuentes:
        return None
    ultimo = None
    actual = None
    async def progreso(s):
        nonlocal ultimo, actual
        ultimo = s
        activo = next((r["repo"] for r in s["repositorios"] if r["estado"]=="analizando"), None)
        if activo and activo != actual:
            actual = activo
            n = sum(r["estado"] not in ("espera","analizando") for r in s["repositorios"])
            await avisar(f"Revisando pendientes · {n+1} de {len(fuentes)} · {activo}")

    ev = await evaluador.evaluar(fuentes,p["requisitos"],categoria,progreso=progreso,
        usar_modelo=False,estado_calificacion=deepcopy(p["estado_calificacion"]),
        spari=bool(p.get("spari")),trasplante=bool(p.get("trasplante")),
        contexto_investigacion=p.get("estado_investigacion"),
        diagnosticos_previos=p.get("auditoria_fuentes") or {},
        guardar_diagnostico=guardar_diagnostico)
    if not ultimo or ultimo["estado"]!="finalizada":
        raise ValueError("Verificación incompleta")
    nuevos = {c["repo"]:c for c in ev["candidatos"]}
    candidatos = [nuevos.get(c["repo"],deepcopy(c)) for c in p["candidatos"]]
    if p.get("spari"):
        evaluador.actualizar_estados_reuso(candidatos)
    previo = next(((e.get("datos") or {})["proteccion"] for e in reversed(p["events"])
                   if (e.get("datos") or {}).get("proteccion",{}).get("estado")=="finalizada"),{})
    filas = {r["repo"]:r for r in previo.get("repositorios",[])}
    filas.update({r["repo"]:r for r in ultimo["repositorios"]})
    resumen = {"estado":"finalizada","total":len(candidatos),"repositorios":[
        filas[c["repo"]] for c in candidatos if c["repo"] in filas and
        filas[c["repo"]].get("commit")==c.get("commit") and
        filas[c["repo"]]["estado"]==c["seguridad"]["estado"]],
        "sugeridas":sum(bool(c.get("sugerida")) for c in candidatos)}
    permitidos = {c["repo"] for c in candidatos if not preflight.bloqueo_seleccion(c)}
    return resumen, dict(candidatos=candidatos,seleccion=[r for r in p.get("seleccion",[]) if r in permitidos],
                         proteccion_reintento=any(c["seguridad"]["estado"]=="pendiente" for c in candidatos))


async def evaluar_pieza(p,c,estado_guardado=None,progreso=None):
    """An isolated evaluation cannot overwrite another candidate's grades or evidence."""
    estado = deepcopy(estado_guardado) if estado_guardado else calificacion.nuevo_estado()
    estado["explorar_pieza"] = True
    repo = c["repo"]
    estado = await calificacion.calificar([deepcopy(c)],p["requisitos"],estado,progreso,
        spari=bool(p.get("spari")),contexto_investigacion=p.get("estado_investigacion") or {})
    if not estado.get("finalizada") or estado["commits"].get(repo)!=c["commit"]:
        raise ValueError("Evaluación de otra versión")
    v = estado["valoraciones"].get(repo)
    if not v:
        raise ValueError("La IA no devolvió la calificación.")
    refs = [estado["evidencias"][k] for k in v.get("referencias",[])
            if k in estado["referencias_presentadas"] and k in estado["evidencias"]]
    ficha = dict(c,calificacion={"estado":"evaluada",**v},puntos=v["puntos"],
                 sugerida=False,evidencia_inspeccion=refs or c.get("evidencia_inspeccion",[]))
    # Una valoración negativa también cuenta. Nunca convierte una ficha sin código
    # citado en una pieza elegible, ni borra una calificación anterior con más datos.
    if not recomendacion.apta(ficha) and recomendacion.calificada(c):
        return None, "No se obtuvo una referencia nueva de implementación."
    if p.get("spari"):
        ficha["calificacion"]["evidencias_reuso"] = refs
    guardado = {**calificacion.nuevo_estado(), **deepcopy(p["estado_calificacion"])}
    guardado["valoraciones"][repo] = v
    guardado["commits"][repo] = c["commit"]
    for e in refs:
        k=e["id"]
        if k in guardado["evidencias"] and guardado["evidencias"][k]!=e:
            raise ValueError("Referencia de otra fuente")
        guardado["evidencias"][k]=e
        guardado.setdefault("referencias_presentadas",{})[k]=True
        if k in estado["fragmentos_calificacion"]:
            calificacion._guardar_fragmento(guardado,e,estado["fragmentos_calificacion"][k])
    candidatos=[ficha if x["repo"]==repo else deepcopy(x) for x in p["candidatos"]]
    if p.get("spari"):
        evaluador.actualizar_estados_reuso(candidatos)
    return dict(estado_calificacion=guardado,candidatos=candidatos), v["reutilizacion"]
