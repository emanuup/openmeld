"""Orquestador: coordina a los agentes en tres fases, con el usuario decidiendo entre ellas.

1. entrevistar  · Entrevistador hace preguntas            → status «entrevista» (el usuario responde)
2. investigar   · Entrevistador escribe los requisitos,
                  Investigador busca en GitHub, Evaluador compara → «esperando_aprobacion» (el usuario elige la base)
3. construir    · Adaptador modifica una copia del repo, el motor de validación la instala, construye y
                  revisa, y el Tester interpreta → «listo», con vista previa, informe y .zip

Si la construcción falla después de los cambios del modelo, el Tester los revierte y reconstruye con
cambios por reglas (gestión de correcciones). El uso de IA se registra; el presupuesto es opcional.
"""
import io
import copy
import logging
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import categorias, ia, store, workspace, orquestacion, ensamblaje, entrega_local, runtime_local, runtime_policy
from .agentes import adaptador, entrevistador, evaluador, investigador, tester, recomendacion
from .herramientas import github, licencias
from .validacion import motor, sandbox, preflight, navegador

# Keep the existing public helpers; all new artifacts use the private workspace.
ruta_entrega = workspace.entrega
ruta_despliegue = workspace.despliegue
ruta_captura = workspace.captura
ruta_previa = workspace.previa


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _evento(pid: str, agente: str, estado: str, mensaje: str, datos: dict | None = None) -> None:
    await store.add_event(pid, {"t": _ahora(), "agente": agente, "estado": estado, "mensaje": mensaje, "datos": datos})


async def _fallo(pid: str, agente: str, exc: Exception) -> None:
    await _evento(pid, agente, "error", str(exc) or exc.__class__.__name__)
    await store.update(pid, status="error", error=str(exc))


def _prueba(con_modelo: bool) -> str:
    return "" if con_modelo else " (sin modelo: respaldo por reglas)"


async def entrevistar(pid: str) -> None:
    p = store.get_project(pid)
    uso = p["uso"]
    try:
        await store.update(pid,etapa_orquestacion="entrevista",reintento_entrevista=True,categoria="general" if p.get("conexion") else p.get("categoria","general"))
        with ia.conexion(p.get("conexion")), ia.presupuesto(uso):
            await _evento(pid, "Entrevistador", "trabajando", "Leyendo lo que necesitas…")
            cat = categorias.CATEGORIAS["general"] if p.get("conexion") else categorias.elegir(p["descripcion"])
            if cat is None:
                sabe = "; ".join(c["que_arma"] for c in categorias.CATEGORIAS.values())
                raise ValueError(f"Alcance actual de OpenMeld: {sabe}.")
            ent, con_modelo = await entrevistador.entrevistar(p["descripcion"], cat)
            await _evento(pid, "Entrevistador", "pregunta", ent.resumen + _prueba(con_modelo),
                          {"preguntas": [q.model_dump() for q in ent.preguntas]})
        await store.update(pid, status="entrevista", categoria=cat["id"], uso=uso,
                           preguntas=[q.model_dump() for q in ent.preguntas], ronda=1,reintento_entrevista=False,etapa_orquestacion=None)
    except Exception as exc:  # noqa: BLE001 — cualquier fallo se muestra al usuario
        await store.update(pid,uso=uso,reintento_entrevista=True)
        await _fallo(pid, "Entrevistador", exc)


def puede_retomar_entrevista(p: dict) -> bool:
    return p.get("status") == "error" and (
        bool(p.get("reintento_entrevista")) or
        p.get("error") in (
            "Aún falta definir la idea para buscar una base pertinente. Vuelve al inicio y completa la descripción.",
            "No se pudo aclarar el siguiente requisito. Vuelve al inicio y describe mejor tu idea.",
        )
    )


async def proteger(pid,fuentes,req,cat,uso,usar_modelo=False,*,actualizar_recomendacion=True):
    # Resume incomplete evaluation; scanner-only retries reuse completed grades.
    estado=store.get_project(pid).get("estado_calificacion")
    if usar_modelo and estado is None:
        estado=evaluador.calificacion.nuevo_estado()
        await store.update(pid,estado_calificacion=estado)
    async def avance_calificacion(s):
        await store.update(pid,estado_calificacion=s,uso=uso)
        await _evento(pid,"Evaluador","trabajando",f"{len(s['valoraciones'])} candidatos calificados de {len(fuentes)}.")
    ultimo=None
    await _evento(pid,"Evaluador","trabajando","Revisando pertinencia, licencias y calidad.")
    async def progreso(snapshot):
        nonlocal ultimo
        if ultimo is None:
            await _evento(pid,"Evaluador","listo","Evaluación de candidatos completada.")
        ultimo=snapshot
        final=snapshot["estado"]=="finalizada"
        mensaje=("Revisi.n de seguridad finalizada. Las amenazas confirmadas bloquean la selecci.n; los dem.s hallazgos se conservan como advertencias o restricciones de reutilizaci.n."
                 if final else "Analizando repositorios antes de recomendarte opciones.")
        await _evento(pid,"Protección","listo" if final else "trabajando",mensaje,{"proteccion":snapshot})
    p=store.get_project(pid)
    previos=dict(p.get("auditoria_fuentes") or {})
    # The investigation source list is immutable discovery metadata; the
    # candidate cards hold the richer saved diagnostics. Merge those fields
    # only when both snapshots refer to the same pinned commit.
    fichas_guardadas={c.get("repo"):c for c in p.get("candidatos") or [] if c.get("repo")}
    fuentes_con_diagnostico=[]
    for fuente in fuentes:
        actual=copy.deepcopy(fuente)
        guardada=fichas_guardadas.get(actual.get("repo")) or {}
        if guardada and guardada.get("commit") and guardada.get("commit")==actual.get("commit"):
            for campo in ("seguridad","autenticacion","stack","stack_compatibilidad","analisis_trasplante","bloqueo_seleccion","diagnosticos_historicos"):
                if campo in guardada:
                    actual[campo]=copy.deepcopy(guardada[campo])
        fuentes_con_diagnostico.append(actual)
    fuentes=fuentes_con_diagnostico
    async def guardar_diagnostico(registro):
        def guardar(actual):
            actual.setdefault("auditoria_fuentes",{})[registro["repo"]]=registro
            fichas={c["repo"]:c for c in actual.get("candidatos") or []}
            fichas[registro["repo"]]=registro["ficha"]
            actual["candidatos"]=list(fichas.values())
            actual["uso"]=uso
        await store.mutate(pid,guardar)
    ev=await evaluador.evaluar(fuentes,req,cat,progreso=progreso,usar_modelo=usar_modelo,estado_calificacion=estado,progreso_calificacion=avance_calificacion,spari=bool(p.get("spari")),trasplante=bool(p.get("trasplante")),contexto_investigacion=p.get("estado_investigacion"),diagnosticos_previos=previos,guardar_diagnostico=guardar_diagnostico,forzar_diagnostico=bool(p.get("proteccion_forzar")))
    if ultimo is None or ultimo["estado"]!="finalizada":
        raise ValueError("La revisión de seguridad no produjo un resultado final verificable.")
    pendiente=any(r["estado"]=="pendiente" for r in ultimo["repositorios"])
    permitidos={c["repo"] for c in ev["candidatos"] if not preflight.bloqueo_seleccion(c)}
    seleccion=[r for r in store.get_project(pid).get("seleccion",[]) if r in permitidos]
    await store.update(pid,proteccion_reintento=pendiente,proteccion_forzar=False,uso=uso,candidatos=ev["candidatos"],
                       recomendado=ev["recomendado"],por_que=ev["por_que"],seleccion=seleccion,
                       motivo_calificacion=ev.get("motivo_calificacion",""))
    # Initial research includes the advisory decision. Scanner-only repeats
    # never spend IA; changed evidence makes the previous recommendation stale.
    p=store.get_project(pid)
    if actualizar_recomendacion and usar_modelo:
        from .agentes import ampliacion
        if ampliacion.alcance(p,inicial=True):
            await store.update(pid,etapa_orquestacion="recomendacion",resultado_ampliacion=None)
            return await ampliar_ensamblaje(pid,inicial=True)
    if actualizar_recomendacion and not recomendacion.elegibles(p):
        await store.update(pid,recomendacion_ia=recomendacion.vista(p))
    elif actualizar_recomendacion and usar_modelo and recomendacion.puede_generar(p):
        await store.update(pid,etapa_orquestacion="recomendacion")
        await _generar_recomendacion(pid,uso)
    if actualizar_recomendacion:
        await _abrir_eleccion(pid)


async def _abrir_eleccion(pid, **campos):
    from .auditoria_evidencias import cierre_verificador
    def cerrar(p):
        p.update(campos)
        p.update(status="esperando_aprobacion",etapa_orquestacion=None,
                 revision_evidencias=cierre_verificador(p),proteccion_reintento=True)
    await store.mutate(pid,cerrar)
    await _evento(pid,"Tú","esperando","Elige la base y los complementos que quieras usar.")


async def _generar_recomendacion(pid,uso,forzar=False):
    p=store.get_project(pid)
    firma=recomendacion.huella(p)
    await _evento(pid,"Tú","trabajando","La IA está preparando una recomendación con los diagnósticos y requisitos confirmados.",{"recomendacion_progreso":{"fase":"preparacion","pagina":0,"total":0,"completados":0,"pct":None,"detalle":f"Comparando {len(p['candidatos'])} repositorios con los requisitos…"}})
    async def progreso_rec(datos):
        await _evento(pid,"Tú","trabajando",datos.get("detalle") or "Analizando fuentes…",{"recomendacion_progreso":datos})
    try:
        resultado=await recomendacion.generar(p,forzar=forzar,progreso=progreso_rec)
    except Exception as exc:
        # An unsuccessful advisory decision does not undo the source audit.
        motivo=(str(exc) if isinstance(exc,ia.IAConexionInterrumpida) else
                "La IA no devolvió una recomendación compatible con las evidencias. Puedes reintentar sin repetir la verificación.")
        resultado={"estado":"error","huella":firma,"motivo":motivo}
    await store.update(pid,recomendacion_ia=resultado,uso=uso)


async def ampliar_ensamblaje(pid, *, inicial=False, solo_calificar=False):
    """Completa las fichas antes de pedir una única propuesta para el conjunto."""
    from .agentes import ampliacion
    p=store.get_project(pid)
    uso=p["uso"]
    resultados=[]
    async def avisar(detalle):
        await _evento(pid,"Tú","trabajando",detalle,{"recomendacion_progreso":{
            "fase":"exploracion","pagina":0,"total":0,"pct":None,"detalle":detalle}})
    mensaje="La revisión terminó. Comprueba los aportes y las fuentes pendientes."
    try:
        with ia.conexion(p.get("conexion")),ia.presupuesto(uso):
            revision=None if inicial or solo_calificar else await ampliacion.verificar(p,categorias.CATEGORIAS[p["categoria"]],avisar)
            if revision:
                resumen,campos=revision
                p=await store.update(pid,**campos)
                await _evento(pid,"Protección","listo","Se actualizaron las verificaciones pendientes.",{"proteccion":resumen})
            candidatas=recomendacion.sin_calificar(p) if solo_calificar else ampliacion.por_estudiar(p)
            for i,c in enumerate(candidatas,1):
                if uso.get("agotado"):
                    raise ValueError("Presupuesto agotado")
                await avisar(f"Calificando repositorios · {i} de {len(candidatas)} · {c['repo']}")
                from copy import deepcopy
                repo=c["repo"]
                firma_pieza=ampliacion.firma_pieza(p,c)
                previo=(p.get("evaluaciones_piezas") or {}).get(repo) or {}
                estado_guardado=previo.get("checkpoint") if previo.get("firma")==firma_pieza else None
                async def guardar_pieza(s):
                    def guardar(actual):
                        actual.setdefault("evaluaciones_piezas",{})[repo]={"firma":firma_pieza,
                            "estado":"en_curso","checkpoint":deepcopy(s)}
                        actual["uso"]=uso
                    await store.mutate(pid,guardar)
                concluida=True
                try:
                    cambio,motivo=await ampliacion.evaluar_pieza(p,c,estado_guardado,guardar_pieza)
                except evaluador.calificacion.gh.Interrumpida:
                    concluida=False
                    cambio,motivo=None,"No se pudo leer la implementación en GitHub."
                except ValueError:
                    if uso.get("agotado"):
                        raise
                    concluida=False
                    cambio,motivo=None,"No se pudo validar la ficha técnica de esta versión."
                ficha=next((x for x in (cambio or {}).get("candidatos",[]) if x["repo"]==repo),c)
                resultado={"repo":repo,"aporte":recomendacion.apta(ficha),"motivo":motivo}
                if cambio:
                    firma_pieza=ampliacion.firma_pieza(p,ficha)
                resultados.append(resultado)
                def guardar_resultado(actual):
                    registro=actual.setdefault("evaluaciones_piezas",{}).get(repo) or {}
                    checkpoint=registro.get("checkpoint") if registro.get("firma")==firma_pieza else None
                    actual["evaluaciones_piezas"][repo]={"firma":firma_pieza,
                        "estado":"concluida" if concluida else "fallida",
                        "resultado":resultado,"checkpoint":None if concluida else checkpoint}
                    actual.update(cambio or {})
                    actual["uso"]=uso
                    actual["resultado_ampliacion"]={"mensaje":"Evaluación de piezas en curso.","revisados":deepcopy(resultados)}
                await store.mutate(pid,guardar_resultado)
                p=store.get_project(pid)
            if uso.get("agotado"):
                raise ValueError("Presupuesto agotado")
            if recomendacion.sin_calificar(p):
                mensaje="Faltan calificaciones. Reintenta las pendientes antes de continuar."
            elif recomendacion.elegibles(p):
                if recomendacion.puede_generar(p):
                    await _generar_recomendacion(pid,uso)
                if (store.get_project(pid).get("recomendacion_ia") or {}).get("estado")=="error":
                    mensaje="Se revisaron las piezas, pero la IA no pudo completar la propuesta."
            else:
                await store.update(pid,recomendacion_ia=recomendacion.vista(p))
    except Exception:
        logging.getLogger(__name__).exception("No se completó la búsqueda de piezas.")
        mensaje="La búsqueda de piezas se interrumpió. Se conservaron los resultados completados. Revisa la conexión y el presupuesto antes de reintentar."
    finally:
        resultado={"mensaje":mensaje,"revisados":resultados}
        if inicial:
            await _abrir_eleccion(pid,uso=uso,resultado_ampliacion=resultado)
        else:
            await _evento(pid,"Tú","esperando",mensaje)
            await store.update(pid,status="esperando_aprobacion",etapa_orquestacion=None,uso=uso,
                               resultado_ampliacion=resultado)


async def actualizar_recomendacion(pid, forzar=False):
    p=store.get_project(pid)
    uso=p["uso"]
    try:
        with ia.conexion(p.get("conexion")),ia.presupuesto(uso):
            await _generar_recomendacion(pid,uso,forzar=forzar)
    finally:
        await _evento(pid,"Tú","esperando","Revisa la recomendación y decide qué reutilizar.")
        await store.update(pid,status="esperando_aprobacion",etapa_orquestacion=None,uso=uso)


async def validar_informe_guardado(pid, revision_id=None):
    """Run exactly one compact IA comparison against a persisted report; no source work."""
    from . import auditoria_evidencias as audit

    actual=store.get_project(pid)
    revision=actual.get("revision_evidencias") or {}
    if revision_id and revision.get("id")!=revision_id:
        return
    informe=revision.get("informe") or {}
    marcador=informe.get("validacion_ia") or {}
    if marcador.get("estado")!="en_curso":
        return
    try:
        with ia.conexion(actual.get("conexion")),ia.presupuesto(actual["uso"]):
            validacion=await recomendacion.validar_informe(actual,informe)
    except Exception as exc:
        validacion={
            "estado":"error","decision":"revisar","fuentes":[],
            "motivo":"No se pudo completar el contraste de IA en esta ejecución ("+
                    type(exc).__name__+"). El informe se conserva y no se repetirá automáticamente.",
            "fecha":datetime.now(timezone.utc).isoformat(),
        }
    uso=actual["uso"]
    actual=store.get_project(pid)
    if (actual.get("revision_evidencias") or {}).get("id")!=revision.get("id"):
        return
    informe_final=dict(revision.get("informe") or informe)
    inicial=revision.get("consumo_inicial") or {}
    if inicial:
        informe_final["consumo"]=audit._delta_uso(inicial,uso)
    informe_final["validacion_ia"]=validacion
    await store.update(pid,revision_evidencias={**revision,"informe":informe_final},
                       status="esperando_aprobacion",etapa_orquestacion=None,
                       proteccion_reintento=False,uso=uso)
    await _evento(pid,"Evaluador","listo",
                  "Contraste de IA guardado junto al informe. No se repetirá automáticamente.",
                  {"validacion_informe":validacion})

async def _persistir_cierre_tecnico(pid, revision_id, informe, validacion_ia):
    """Persist the completed technical review and project transition atomically."""
    from . import auditoria_evidencias as audit

    def cerrar(actual):
        revision_actual=actual.get("revision_evidencias") or {}
        if not revision_id or revision_actual.get("id")!=revision_id:
            raise ValueError("La revisión cambió mientras se completaba el reintento técnico.")
        informe_final=dict(informe)
        informe_final["estado"]="completada"
        informe_final.setdefault("fecha",_ahora())
        informe_final["validacion_ia"]=validacion_ia
        revision_final={**revision_actual,"estado":"completada",
            "huella":audit.huella_revision(actual),
            "completada_en":_ahora(),"informe":informe_final,"error":None}
        candidato={**actual,"revision_evidencias":revision_final}
        vigente=audit.estado_revision(candidato)=="completada"
        revision_final["vigente"]=vigente
        if not vigente or informe_final.get("estado")!="completada" or not informe_final.get("fecha"):
            raise ValueError("La revisión técnica no superó la comprobación de vigencia; no se cerrará Eliges.")
        actual.update(status="esperando_aprobacion",etapa_orquestacion=None,
            revision_evidencias=revision_final,proteccion_reintento=False,
            uso=actual.get("uso"),error=None)
        return revision_final

    return await store.mutate(pid,cerrar)


async def reintentar_proteccion(pid):
    from . import auditoria_evidencias as audit
    p=store.get_project(pid)
    revision_inicio=p.get("revision_evidencias") or {}
    revision_id=revision_inicio.get("id")
    try:
        # This route is exclusively a security-scanner refresh. Qualification
        # has its own explicit action and must never run as a side effect.
        with ia.conexion(p.get("conexion")),ia.presupuesto(p["uso"]):
            await proteger(pid,p["proteccion_fuentes"],p["requisitos"],categorias.CATEGORIAS[p["categoria"]],p["uso"],
                           usar_modelo=False,actualizar_recomendacion=False)
        actual=store.get_project(pid)
        revision_actual=actual.get("revision_evidencias") or {}
        if revision_id and revision_actual.get("id")==revision_id:
            validacion_historica=revision_inicio.get("validacion_ia_historica")
            if validacion_historica:
                # Preserve the original AI result verbatim in revision history.
                # The refreshed report labels it historical; no second AI call.
                informe=audit.informe_revision(actual,revision_inicio)
                informe["validacion_ia"]={**validacion_historica,"estado":"historica",
                    "fecha_original":validacion_historica.get("fecha"),
                    "motivo":(validacion_historica.get("motivo") or "")+
                        " El contraste pertenece al informe anterior y no se repitio; esta decision no aprueba la revision actual."}
                informe["nota"]=(informe.get("nota","")+" La decision IA mostrada es historica (revisar); no se genero una nueva llamada ni se presenta como aprobacion actual.").strip()
                await _persistir_cierre_tecnico(pid,revision_id,informe,informe["validacion_ia"])
                await _evento(pid,"Evaluador","listo",
                    "Revalidacion selectiva terminada. Se conserva la decision IA historica: revisar; no se repitio el contraste.",
                    {"validacion_informe_historica":informe["validacion_ia"]})
            else:
                # No historical result exists: record that AI was not run.
                # A separate, explicitly authorized action may request it later.
                informe=audit.informe_revision(actual,revision_inicio)
                informe["validacion_ia"]={"estado":"no_ejecutada","decision":None,
                    "motivo":"La revalidacion solicitada fue exclusivamente tecnica; no se invoco IA.","fuentes":[]}
                await _persistir_cierre_tecnico(pid,revision_id,informe,informe["validacion_ia"])
                await _evento(pid,"Evaluador","listo",
                    "Revalidacion tecnica terminada. No se ejecuto una segunda validacion IA.",
                    {"validacion_ia":{"estado":"no_ejecutada","decision":None}})
    except Exception as exc:
        actual=store.get_project(pid)
        revision_actual=actual.get("revision_evidencias") or {}
        if revision_id and revision_actual.get("id")==revision_id:
            informe=audit.informe_revision(actual,revision_inicio,error="La revisión se interrumpió; los checkpoints completados se conservaron.")
            revision_final={**revision_actual,"estado":"interrumpida","huella":audit.huella_revision(actual),"completada_en":None,
                            "informe":informe,"error":type(exc).__name__}
            await store.update(pid,revision_evidencias=revision_final,proteccion_reintento=True)
        else:
            await store.update(pid,proteccion_reintento=True)
        estado=store.get_project(pid).get("estado_calificacion")
        await _fallo(pid,"Evaluador" if estado and not estado.get("finalizada") else "Protección",exc)

async def buscar_y_proteger(pid,req,cat,uso):
    p=store.get_project(pid)
    estado=p.get("estado_investigacion") or investigador.nuevo_estado()
    await store.update(pid,etapa_orquestacion="investigacion",investigacion_reintento=False,estado_investigacion=estado,investigacion_detener=False)
    await _evento(pid,"Investigador","trabajando","La IA decide cómo investigar GitHub según los requisitos confirmados.")
    async def progreso(s):
        stats=investigador.estadisticas(s)
        await store.update(pid,estado_investigacion=s,busqueda_informe=stats,uso=uso)
        await _evento(pid,"Investigador","trabajando",
            f"{stats['total']} proyectos encontrados · {stats['consultas']} intentos de búsqueda en GitHub · {stats['archivos_inspeccionados']} archivos inspeccionados",
            {"investigacion":stats})
        if store.get_project(pid).get("investigacion_detener"):
            raise ValueError("Investigación detenida por el usuario. Puedes retomarla desde la evidencia guardada.")
    inv=await investigador.investigar(req,cat,estado=estado,progreso=progreso,spari=bool(p.get("spari")))
    await store.update(pid,busqueda_informe=inv["estadisticas"],uso=uso,cobertura_spari=inv.get("cobertura_spari"))
    await _evento(pid,"Investigador","listo",
        f"{len(inv['repos'])} proyectos encontrados · {len(inv['consultas'])} intentos de búsqueda en GitHub. Investigación concluida por la IA.",
        {"investigacion":inv["estadisticas"],"motivo":inv["motivo"]})
    # An empty research result is honest, not an invented candidate.
    await store.update(pid,etapa_orquestacion="proteccion",proteccion_fuentes=inv["repos"],estado_calificacion=evaluador.calificacion.nuevo_estado(),proteccion_reintento=False,proteccion_forzar=False,investigacion_reintento=False)
    await proteger(pid,inv["repos"],req,cat,uso,usar_modelo=True)

async def reintentar_investigacion(pid):
    p=store.get_project(pid)
    uso=p["uso"]
    try:
        with ia.conexion(p.get("conexion")),ia.presupuesto(uso):
            await buscar_y_proteger(pid,p["requisitos"],categorias.CATEGORIAS[p["categoria"]],uso)
    except Exception as exc:
        proteccion=store.get_project(pid).get("etapa_orquestacion")=="proteccion"
        await store.update(pid,uso=uso,**({"proteccion_reintento":True} if proteccion else {"investigacion_reintento":True}))
        estado=store.get_project(pid).get("estado_calificacion")
        await _fallo(pid,("Evaluador" if estado and not estado.get("finalizada") else "Protección") if proteccion else "Investigador",exc)

async def investigar(pid: str, respuestas: dict[str, str], ajuste: str = "", reanudar: bool = False) -> None:
    p = store.get_project(pid)
    cat, uso = categorias.CATEGORIAS[p.get("categoria","general")], p["uso"]
    agente = "Entrevistador"
    ajuste=ajuste or p.get("ajuste_pendiente","")
    if reanudar and not p.get("ronda") and not p.get("respuestas_previas") and not ajuste:
        await entrevistar(pid)
        return
    cache=dict(p.get("contexto_entrevista") or {})
    try:
        with ia.conexion(p.get("conexion")), ia.presupuesto(uso):
            # Persist answers before calling the model, even if it fails.
            respuestas = {**(p.get("respuestas_previas") or {}), **respuestas}
            historial = list({q["id"]: q for q in [*(p.get("preguntas_previas") or []),
                                                     *(p.get("preguntas") or [])] if q["id"] in respuestas}.values())
            tenia_preguntas = bool(p.get("preguntas"))
            confirmar = bool(p.get("revision_requisitos")) and not ajuste and not reanudar
            if confirmar:
                req = p["requisitos"]
                if not req.get("compatible_mvp", True):
                    raise ValueError("Ajusta el alcance antes de confirmar la búsqueda.")
            else:
                if ajuste:
                    q = entrevistador._una_pregunta([entrevistador.Pregunta(
                        id="ajuste", pregunta="¿Qué quieres corregir o añadir a los requisitos?", ejemplo="")], respuestas)[0]
                    historial.append(q.model_dump())
                    respuestas[q.id] = ajuste
                await store.update(pid, preguntas_previas=historial, respuestas_previas=respuestas,
                                   preguntas=[], reintento_entrevista=True, revision_requisitos=False,requisitos_confirmados=False,etapa_orquestacion="entrevista",ajuste_pendiente="", error=None)
                contexto=await entrevistador.preparar_contexto(p["descripcion"],respuestas,historial,cache)
                await store.update(pid,contexto_entrevista=cache,uso=uso)
                if tenia_preguntas or ajuste or (reanudar and historial):
                    await _evento(pid, agente, "trabajando", "Revisando si falta algún dato…")
                    seg, con_modelo = await entrevistador.seguimiento(p["descripcion"], respuestas, historial, cat,contexto_preparado=contexto)
                    nuevas = [q for q in seg.preguntas if q.id not in respuestas][:1]
                    if not seg.suficiente:
                        if not nuevas:
                            raise ValueError("No se obtuvo una pregunta válida. Puedes retomar la entrevista sin perder tus respuestas.")
                        preguntas = [q.model_dump() for q in nuevas]
                        await _evento(pid, agente, "pregunta", seg.resumen + _prueba(con_modelo), {"preguntas": preguntas})
                        await store.update(pid, status="entrevista", ronda=(p.get("ronda") or 1)+1, uso=uso, preguntas=preguntas,
                                           reintento_entrevista=False,etapa_orquestacion=None)
                        return
                await _evento(pid, agente, "trabajando", "Convirtiendo tus respuestas en requisitos…")
                req, con_modelo = await entrevistador.requisitos(p["descripcion"], respuestas, cat, historial,contexto_preparado=contexto)
                req = req.model_dump()
                await _evento(pid, agente, "pregunta", "Revisa los requisitos y confirma si representan lo que quieres construir.",
                              {"requisitos": req})
                await store.update(pid, status="entrevista", preguntas=[], requisitos=req, uso=uso,
                                   revision_requisitos=True, requisitos_confirmados=False,reintento_entrevista=False,etapa_orquestacion=None,
                                   ronda=(p.get("ronda") or 1)+1)
                return

            cat = categorias.CATEGORIAS[req["categoria_base"]]
            await store.update(pid, categoria=cat["id"], requisitos=req, respuestas=respuestas, uso=uso,busqueda_informe=None,estado_investigacion=None,investigacion_reintento=False,cobertura_spari=None,
                               revision_requisitos=False, requisitos_confirmados=True,reintento_entrevista=False,etapa_orquestacion=None)
            await _evento(pid, agente, "listo", f"Requisitos de «{req['nombre_negocio']}» confirmados",
                          {"requisitos": req})

            agente="Investigador"
            await buscar_y_proteger(pid,req,cat,uso)
    except Exception as exc:  # noqa: BLE001
        etapa=store.get_project(pid).get("etapa_orquestacion")
        if etapa=="proteccion":
            estado=store.get_project(pid).get("estado_calificacion")
            agente="Evaluador" if estado and not estado.get("finalizada") else "Protección"
        await store.update(pid,uso=uso,contexto_entrevista=cache,
            **({"proteccion_reintento":True} if etapa=="proteccion" else {"investigacion_reintento":True} if etapa=="investigacion" else {}))
        await _fallo(pid,agente,exc)


def _empaquetar(repo: Path, reporte: str) -> bytes:
    buf = io.BytesIO()
    fuera = {"node_modules", "dist", "build", "out", ".git", "dist-openforge"}
    preflight.arbol_seguro(repo, fuera)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in repo.rglob("*"):
            rel = f.relative_to(repo)
            if f.is_file() and rel.as_posix()!="OPENFORGE_REPORTE.md" and (not (set(rel.parts) & fuera) or rel.parts[:2] in {("openmeld-runtime","app"),("openmeld-runtime","public")}):
                z.write(f, Path(repo.name) / rel)
        z.writestr(f"{repo.name}/OPENFORGE_REPORTE.md", reporte)
    return buf.getvalue()


def _reporte(p: dict, base: dict, adapt: dict, resultados: list[dict], informe: dict, v: str) -> str:
    req = p["requisitos"]
    filas = "\n".join(f"| {r['nombre']} | {r['herramienta']} | {r['estado']} | {r['detalle']} |" for r in resultados)
    cambios = "\n".join(f"- `{c['archivo']}`: {c['motivo']}" + ("" if c["aplicado"] else f" — descartado: {c['razon']}")
                        for c in adapt["cambios"] + adapt["vista_previa"])
    condiciones = licencias.revisar(base)["razon"]
    return f"""# {req['nombre_negocio']} · hecho con OpenForge AI

## Base open source
- Proyecto: [{base['repo']}]({base['url']}) · licencia **{base['licencia']}** (se conserva su archivo de licencia).
- {base['estrellas']} estrellas · último cambio {base['ultimo_cambio']}.
- Commit evaluado: {base.get("commit", "sin confirmar")}
- Condiciones: {condiciones}
- La evaluación de metadatos no certifica el cumplimiento de todas las licencias de código y recursos.

## Cambios del Adaptador
{cambios or '- (sin cambios)'}

## Validación ({sandbox.descripcion()})
| Comprobación | Herramienta | Estado | Detalle |
|---|---|---|---|
{filas}

**Veredicto:** {v}. {informe['resumen']}

Fuera de este MVP: {', '.join(req.get('fuera_de_alcance', [])) or '—'}.
"""


async def _tarea(pid, tid, estado):
    def cambiar(p):
        plan=p.get("plan_integracion")
        if plan:
            for t in plan["tareas"]:
                if t["id"]==tid:
                    t["estado"]=estado
    await store.mutate(pid,cambiar)


async def _pausa(pid):
    if store.get_project(pid).get("pausa_solicitada"):
        await _evento(pid,"Orquestador","esperando","Pausado en un punto seguro. Puedes retomar la construcción.")
        await store.update(pid,status="pausado",pausa_solicitada=False)
        return True
    return False


def _restaurar(carpeta, checkpoint):
    # A failed copy must not destroy either the last checkpoint or the
    # current working tree. Stage a verified complete copy before swapping.
    import secrets
    from . import runtime_policy
    runtime_policy.ensure_disk(carpeta.parent,preflight.arbol_seguro(checkpoint))
    token=secrets.token_hex(12)
    temporal=carpeta.with_name("staging-restore-"+token)
    anterior=carpeta.with_name("staging-old-"+token)
    movido=False
    publicado=False
    try:
        shutil.copytree(checkpoint,temporal)
        preflight.arbol_seguro(temporal)
        if carpeta.exists():
            carpeta.rename(anterior)
            movido=True
        try:
            temporal.rename(carpeta)
            publicado=True
        except OSError:
            if movido and not carpeta.exists():anterior.rename(carpeta)
            raise
    finally:
        shutil.rmtree(temporal,ignore_errors=True)
        if publicado and movido:shutil.rmtree(anterior)


async def construir(pid: str, repo: str, api_url: str) -> None:
    import asyncio
    p = store.get_project(pid)
    cat, uso, req = categorias.CATEGORIAS[p["categoria"]], p["uso"], p["requisitos"]
    base = next(c for c in p["candidatos"] if c["repo"] == repo)
    carpeta = workspace.proyecto(pid) / "repo"
    agente = "Adaptador"
    tarea = None
    runtime=None
    runtime_entregado=False
    huella_runtime=None
    acceso_validacion=None
    from .validacion import acceso_previa
    try:
        with ia.conexion(p.get("conexion")), ia.presupuesto(uso):
            plan=p.get("plan_integracion")
            if not plan or not plan["aprobado"] or plan["bloqueos"] or plan["componentes"][0]["repo"]!=repo:
                raise ValueError("La construcción necesita un plan aprobado y compatible.")
            from . import trasplante as tr
            if p.get("trasplante") and not plan.get("trasplante_version"):raise ValueError("Falta contrato de trasplante; prepara un nuevo plan.")
            tr.verificar_plan(plan)
            # Upgrade active modern plans without changing their approved scope or criteria.
            if plan.get("metodologia_pruebas") in ("tester-v1","tester-v2"):
                plan["metodologia_pruebas"]="tester-v3"
                await store.update(pid,plan_integracion=plan)
            if plan.get("metodologia_pruebas")=="tester-v3":
                await store.update(pid,politica_entrega="e2e")
            ejecucion={"version_plan":plan["version"],"inicio":_ahora(),"fuentes_revisadas":[]}
            await store.update(pid,ejecucion_informe=ejecucion)
            if sandbox.modo() != "docker":
                raise ValueError("Para ejecutar repositorios de terceros necesitas Docker; no se ejecutan directamente en tu PC.")
            # Fail before model work or source modification if the daemon is down.

            from .runtime_multiservicio import _docker
            await asyncio.to_thread(runtime_policy.host_capacity,_docker)
            from . import orquestacion_v2 as v2
            es_v2=plan.get("esquema")==2
            runtime=plan.get("runtime") if es_v2 else None
            from . import runtime_multiservicio as multi
            multiservicio=multi.es_multi(runtime)
            from . import runtime_docker as general
            docker_general=general.es_general(runtime)
            comando_general=general.es_comando(runtime)
            inventario=(workspace.proyecto(pid)/"documentacion"/"dependencias") if (plan.get("propuesta",{}).get("preparacion") or {}).get("perfil")=="vite-npm-verificado" or (runtime and not docker_general) or any((c["evidencia"].get("componente") or {}).get("perfil")=="modulo-nativo-v1" for c in plan["componentes"][1:]) else None
            fuentes=[]
            archivos=await v2.lecturas_independientes(plan["componentes"],lambda c:orquestacion.fuente(pid,c)) if es_v2 else None
            for i,c in enumerate(plan["componentes"]):
                tarea=f"fuente-{i}"
                await _tarea(pid,tarea,"trabajando")
                await _evento(pid,"Orquestador","trabajando",f"Revisando la fuente exacta de {c['repo']} antes de construir.")
                archivo=archivos[i] if archivos is not None else orquestacion.fuente(pid,c)
                informe_previo=await preflight.archivo(archivo,incluir_guarddog=False)
                if informe_previo["estado"]!="sin_hallazgos":
                    await store.update(pid,seguridad_previa=informe_previo)
                    raise ValueError("La revisión previa no se completó o detectó riesgos; no se instalará el repositorio.")
                fuentes.append((c,archivo))
                ejecucion["fuentes_revisadas"].append({"repo":c["repo"],"commit":c["commit"]})
                await store.update(pid,ejecucion_informe=ejecucion)
                await _tarea(pid,tarea,"listo")
            base={**base,"commit":fuentes[0][0]["commit"]}
            zip_original=fuentes[0][1]
            await store.update(pid,commit_base=base["commit"])
            raiz_proyecto=workspace.proyecto(pid)
            checkpoint=v2.ruta_checkpoint(raiz_proyecto,p.get("checkpoint"))
            if await _pausa(pid): return
            origen=workspace.proyecto(pid)/"documentacion"
            destino=carpeta/"openmeld-docs"
            guardado=p.get("checkpoint")
            if es_v2 and guardado and guardado.get("version")==plan["version"] and not checkpoint.is_dir():
                raise ValueError("La copia de recuperación no está disponible. Revisa el plan; no se repetirán tareas aprobadas sobre otra base.")
            if es_v2 and any(h["estado"] in ("revisada","verificada","pendiente_revision") for h in plan["historias"]) and not (guardado and guardado.get("version")==plan["version"] and checkpoint.is_dir()):
                raise ValueError("No se puede verificar la copia de las tareas revisadas.")
            if guardado and guardado.get("version")==plan["version"] and checkpoint.is_dir():
                _restaurar(carpeta,checkpoint)
                adapt=guardado["adaptacion"]
                tags=guardado["tags"]
                await _evento(pid,"Orquestador","trabajando","Retomando desde la copia anterior a la ejecución.")
            else:
                tarea="adaptar"
                await _tarea(pid,tarea,"trabajando")
                await _evento(pid,agente,"trabajando",f"Adaptando {repo} a los requisitos confirmados…")
                if es_v2:
                    adaptador.extraer(zip_original,carpeta)
                    archivos_editables=adaptador.editables(carpeta)
                    vista=adaptador._preparar_vista_previa(carpeta,archivos_editables) if base["constructor"]=="Vite" else []
                    adapt={"resumen":"Base preparada; cambios por historias aprobadas.","cambios":[],"vista_previa":vista,
                           "archivos_editables":len(archivos_editables),"archivos_leidos":0,"con_modelo":True,
                           "revision":{"pendientes":[]},"imagenes":[],"inventario":[],"tipo_sitio":"sitio"}
                else:
                    adapt=await adaptador.adaptar(zip_original,req,cat,carpeta,base["constructor"])
                await _tarea(pid,tarea,"listo")
                tags=[]
                if len(fuentes)>1:
                    tarea="integrar"
                    await _tarea(pid,tarea,"trabajando")
                    await _evento(pid,"Integrador","trabajando","Conectando los componentes declarados en el plan…")
                    montajes=[(c,a) for c,a in fuentes[1:] if c.get("estrategia")!="fuente"]
                    tags,cambios=ensamblaje.integrar(carpeta,montajes) if montajes else ([],[])
                    adapt["cambios"].extend(cambios)
                    await _tarea(pid,tarea,"listo")
                    await _evento(pid,"Integrador","listo",f"{len(tags)} componentes montados; las fuentes de consulta se adaptarán en las historias. Falta verificar su funcionamiento.")
                if multiservicio:
                    await _evento(pid,"Integrador","trabajando","Resolviendo las dependencias exactas aprobadas para el servidor.")
                    await multi.resolver_dependencias(carpeta,runtime)
                orquestacion.documentar(pid,req,plan)
                if destino.exists():
                    raise ValueError("La base utiliza una ruta de documentación reservada.")
                shutil.copytree(origen,destino)
                ensamblaje.atribuir_fuentes(destino,[(c,a) for c,a in fuentes[1:] if c.get("estrategia")=="fuente"])
                from . import trasplante_activos
                if trasplante_activos.plan_activos(plan):
                    adapt["cambios"].extend(await trasplante_activos.materializar(carpeta,plan,fuentes))
                for salida in ("dist","build","out","dist-openforge"):
                    if (carpeta/salida).is_dir(): shutil.rmtree(carpeta/salida)
                # All plans publish a fresh immutable checkpoint pointer only
                # after its entire copy is complete, including legacy plans.
                nombre=v2.checkpoint_nuevo(carpeta,raiz_proyecto)
                checkpoint=raiz_proyecto/nombre
                await store.update(pid,checkpoint={"version":plan["version"],"directorio":nombre,"adaptacion":adapt,"tags":tags},uso=uso)
            if await _pausa(pid): return
            from . import trasplante_activos
            if trasplante_activos.plan_activos(plan):
                trasplante_activos.verificar(carpeta,plan)
            if es_v2:
                tarea=None
                agente="Orquestador"
                await _evento(pid,agente,"trabajando","Revisando requisitos uno por uno con el ejecutor y el validador.")
                if not await v2.ejecutar_historias(pid,plan,carpeta,adapt,
                    lambda origen:v2.checkpoint_nuevo(origen,raiz_proyecto),_pausa,fuentes): return
                checkpoint=v2.ruta_checkpoint(raiz_proyecto,p["checkpoint"])
            agente="Validación"
            tarea="validar"
            await _tarea(pid,tarea,"trabajando")
            base_url=f"/preview/{pid}/"
            url=api_url.rstrip("/")+base_url
            if acceso_previa.estricto(p) and not runtime:
                acceso_validacion=acceso_previa.abrir(pid,url)
            dist_runtime=raiz_proyecto/"runtime-build"
            if runtime and not multiservicio and not docker_general:
                from . import datos_locales
                if datos_locales.inspeccionar(carpeta)!=runtime["contrato"]:
                    raise ValueError("El contrato de datos aprobado cambió.")
            await _evento(pid,agente,"trabajando","Construyendo y verificando la solución en aislamiento…")
            import hashlib, json
            vistos=set()
            aceptacion=[]
            while True:
                for salida in (ruta_previa(pid,escribir=True),ruta_despliegue(pid,escribir=True)):
                    if salida.is_dir(): shutil.rmtree(salida)
                if inventario and inventario.is_dir():
                    shutil.rmtree(inventario)
                if runtime:
                    import asyncio
                    await asyncio.to_thread(runtime_local.detener,pid)
                    if dist_runtime.is_dir():shutil.rmtree(dist_runtime)
                from .informe_ejecucion import stack_declarado
                ejecucion.update(stack=stack_declarado(carpeta,runtime),adaptacion={"resumen":adapt.get("resumen",""),"cambios":[{"aplicado":bool(c.get("aplicado"))} for c in adapt.get("cambios",[])]},validacion=[],aceptacion=[])
                await store.update(pid,ejecucion_informe=ejecucion,uso=uso)
                verificado_fuente=await asyncio.to_thread(tr.inventario,checkpoint) if plan.get("trasplante_version") else None
                datos_verificados=None
                if docker_general:
                    await _evento(pid,"Validación","trabajando","Preparando los servicios Docker elegidos y comprobando sus imágenes y artefactos.")
                    resultados,huella_runtime,url,datos_verificados=await general.validar(pid,plan["version"],runtime,checkpoint,
                        req["nombre_negocio"],ruta_captura(pid,escribir=True),
                        **({"historias":plan["historias"]} if comando_general else {}))
                else:
                    with sandbox.imagen_fijada(plan.get("imagen_build") or (runtime["imagen"] if runtime else None)):
                        resultados=await motor.validar(carpeta,"/" if runtime else base_url,dist_runtime if runtime else ruta_previa(pid,escribir=True),url,
                            req["nombre_negocio"],ruta_captura(pid,escribir=True),None if runtime else ruta_despliegue(pid,escribir=True),
                            **({"inventario_destino":inventario} if inventario else {}),
                            **({"herramientas_vite":True} if (plan.get("propuesta",{}).get("preparacion") or {}).get("perfil")=="vite-npm-verificado" else {}),
                            **({"runtime_datos":True} if runtime else {}))
                if multiservicio and {"instalacion","build","licencia","licencias_dependencias"}<={r["id"] for r in resultados if r["estado"]=="ok"} and not any(r["estado"]=="fallo" for r in resultados):
                    await _evento(pid,"Validación","trabajando","Aprovisionando el servidor y PostgreSQL en Docker Compose; comprobando el entorno de prueba.")
                    huella_runtime=await asyncio.to_thread(multi.preparar,pid,plan["version"],runtime,checkpoint,carpeta)
                    av=await multi.validar_artefactos(pid,plan["version"])
                    resultados.append(motor._r("av_runtime","Antivirus del entorno multiservicio","Seguridad","Antivirus","ok",av["detalle"]))
                    try:
                        evidencia=await multi.verificar_crud(pid,plan["version"],huella_runtime)
                        if evidencia:
                            datos_verificados={"crud_api":evidencia}
                            resultados.append(motor._r("crud_multi","CRUD y persistencia de API","Pruebas","Docker Compose + HTTP","ok",evidencia["ruta"]+": crear, leer, actualizar, reiniciar, leer, eliminar y 404."))
                        url=await multi.iniciar(pid,plan["version"],True,huella_runtime)+"/"
                        resultados.append(motor._r("runtime_multi","Backend y PostgreSQL","Pruebas","Docker Compose","ok","Healthcheck del servidor completado con la base de datos aislada."))
                        resultados.append(await motor._humo(url))
                        if navegador.disponible():resultados.append(await navegador.probar(url,req["nombre_negocio"],ruta_captura(pid,escribir=True)))
                    except runtime_policy.CapacityError:raise
                    except (OSError,ValueError,RuntimeError) as exc:
                        resultados.append(motor._r("runtime_multi","Backend y PostgreSQL","Pruebas","Docker Compose","fallo",motor._cola(str(exc))))
                if runtime and not multiservicio and not docker_general and {"instalacion","build","licencia","licencias_dependencias"}<={r["id"] for r in resultados if r["estado"]=="ok"} and not any(r["estado"]=="fallo" for r in resultados):
                    await _evento(pid,"Validación","trabajando","Iniciando la aplicación y probando la API y la persistencia en datos aislados.")
                    await asyncio.to_thread(runtime_local.preparar,pid,plan["version"],dist_runtime,runtime["contrato"])
                    huella_runtime=await asyncio.to_thread(runtime_local.huella,pid,plan["version"])
                    datos_verificados=await runtime_local.verificar_datos(pid,plan["version"],runtime["imagen"],runtime["contrato"])
                    url=await runtime_local.iniciar(pid,plan["version"],runtime["imagen"],True,huella_runtime)+"/"
                    resultados.append(await motor._humo(url))
                    resultados.append(motor._r("datos_locales","API y datos persistentes","Pruebas","Docker + HTTP","ok",f"{len(datos_verificados)} registros comprobados, incluido reinicio y rechazo de datos inválidos."))
                if tags and (not runtime or datos_verificados or (multiservicio or docker_general) and any(r["id"]=="runtime_multi" and r["estado"]=="ok" for r in resultados)) and any(r["id"]=="build" and r["estado"]=="ok" for r in resultados):
                    resultados.append(await navegador.probar_componentes(url,tags))
                ejecucion["validacion"]=resultados
                ejecucion["aislamiento"]="Docker (entorno de construcción registrado)"
                await store.update(pid,validacion=resultados,uso=uso,ejecucion_informe=ejecucion)
                # Never export or reuse source mutated by untrusted build scripts.
                _restaurar(carpeta,checkpoint)
                if await _pausa(pid): return
                fallos=[r for r in resultados if r["estado"]=="fallo"]
                if es_v2:
                    comprobadas={r["id"] for r in resultados if r["estado"]=="ok"}
                    if fallos:
                        from .agentes import construccion_autonoma
                        corregible=await construccion_autonoma.diagnosticar(plan,resultados) if plan.get("metodologia")=="skills-v1" else None
                    else:
                        if not {"instalacion","build","humo","licencia"}<=comprobadas or tags and "integracion" not in comprobadas:
                            break
                        if plan.get("metodologia_pruebas") in ("tester-v1","tester-v2","tester-v3"):
                            from .agentes import tester_autonomo
                            await _evento(pid,"Tester","trabajando","Explorando la aplicación según tus requisitos confirmados.")
                            async def progreso_pruebas(rs):
                                # Save confirmed new regression cases before pause/rebuild.
                                for historia,resultado in zip(plan["historias"],rs):
                                    caso=resultado.get("nuevo_caso")
                                    if caso and not any(x["id"]==caso["id"] for x in historia.get("regresiones_exploratorias",[])):
                                        await v2.guardar_historia(pid,historia,regresiones_exploratorias=[*historia.get("regresiones_exploratorias",[]),caso])
                                ejecucion["aceptacion"]=rs
                                await store.update(pid,ejecucion_informe=ejecucion,aceptacion=rs,uso=uso)
                            if comando_general:
                                from .agentes import tester_e2e
                                aceptacion=await tester_e2e.probar_comandos(plan["historias"],datos_verificados,lambda:_pausa(pid),progreso_pruebas)
                            elif plan.get("metodologia_pruebas")=="tester-v3":
                                from .agentes import tester_e2e
                                async def guardar_suite(h,suite):
                                    anterior=h.get("suite_e2e")
                                    if anterior and anterior!=suite:
                                        raise ValueError("No se permite sustituir una suite E2E protegida.")
                                    await v2.guardar_historia(pid,h,suite_e2e=suite,borrador_e2e_v4=None,
                                        historial_e2e_v4=h.get("borrador_e2e_v4"))
                                opciones_tester={}
                                if (plan.get("propuesta",{}).get("constructor_workspace") in ("workspace-miniswe-v1","workspace-miniswe-v2")
                                        and verificado_fuente is not None):
                                    identidad_tester=tr.huella([plan["version"],plan.get("trasplante_hash"),verificado_fuente])
                                    async def guardar_borrador_tester(h,borrador):
                                        def persistir(p_actual):
                                            real_plan=p_actual["plan_integracion"]
                                            if real_plan["version"]!=plan["version"] or real_plan.get("trasplante_hash")!=plan.get("trasplante_hash"):
                                                raise ValueError("Plan cambiado durante el Tester.")
                                            historia=next(x for x in real_plan["historias"] if x["id"]==h["id"])
                                            if historia.get("suite_e2e"):
                                                raise ValueError("No se modifica una suite protegida.")
                                            historia["borrador_e2e_v4"]=borrador
                                            p_actual["uso"]=uso
                                        await store.mutate(pid,persistir)
                                    opciones_tester={"guardar_borrador":guardar_borrador_tester,"identidad_borrador":identidad_tester}
                                from contextlib import nullcontext
                                from .validacion import interacciones
                                ruta_crud=(runtime["contrato"].get("crud") or {}).get("ruta") if multiservicio or docker_general else None
                                with interacciones.api_prueba(url,ruta_crud) if ruta_crud else nullcontext():
                                    if not runtime and (plan.get("propuesta",{}).get("preparacion") or {}).get("perfil")=="vite-npm-verificado":
                                        from .validacion import preview_reiniciable
                                        async with preview_reiniciable.servir(pid,ruta_previa(pid,escribir=True),url) as prueba_url:
                                            aceptacion=await tester_e2e.probar(prueba_url,plan["historias"],datos_verificados,
                                                lambda:_pausa(pid),progreso_pruebas,guardar_suite,raiz_proyecto/"trazas-e2e",**opciones_tester)
                                    else:
                                        aceptacion=await tester_e2e.probar(url,plan["historias"],datos_verificados,
                                            lambda:_pausa(pid),progreso_pruebas,guardar_suite,raiz_proyecto/"trazas-e2e",**opciones_tester)
                            else:
                                aceptacion=await tester_autonomo.probar(url,plan["historias"],datos_verificados,
                                    lambda:_pausa(pid),progreso_pruebas)
                            if aceptacion is None:return
                        else:
                            aceptacion=await navegador.probar_historias(url,plan["historias"],datos_verificados) if runtime else await navegador.probar_historias(url,plan["historias"])
                        if plan.get("metodologia_pruebas") in ("tester-v1","tester-v2","tester-v3"):
                            await progreso_pruebas(aceptacion)
                        ejecucion["aceptacion"]=aceptacion
                        await store.update(pid,ejecucion_informe=ejecucion)
                        corregible=next(((h,r) for h,r in zip(plan["historias"],aceptacion)
                            if r["estado"]=="fallida" and (h["archivos"] or h.get("nuevos")) and v2.puede_intentar(h,plan)),None)
                    if corregible is None: break
                    h,r=corregible
                    firma_actual=v2.huella(v2.entrada_historia(carpeta,h))
                    await v2.guardar_historia(pid,h,estado="en_revision",
                        firmas=list(dict.fromkeys([*h["firmas"],firma_actual])),
                        revision={"decision":"solicitar_cambios","evidencia":r["evidencia"]},
                        evidencia=r["evidencia"])
                    await _evento(pid,"Orquestador","trabajando","Detectamos un problema y los agentes lo corregirán antes de volver a probar tu aplicación.")
                    if not await v2.ejecutar_historias(pid,plan,carpeta,adapt,
                        lambda origen:v2.checkpoint_nuevo(origen,raiz_proyecto),_pausa,fuentes): return
                    checkpoint=v2.ruta_checkpoint(raiz_proyecto,p["checkpoint"])
                    continue
                if not fallos: break
                firma=hashlib.sha256(json.dumps([(r["id"],r["detalle"]) for r in fallos],sort_keys=True).encode()).hexdigest()
                if firma in vistos or p.get("correcciones",0)>=(plan.get("ciclos") if plan.get("ciclos") is not None else 3):
                    break
                vistos.add(firma)
                await _evento(pid,"Orquestador","trabajando","Una prueba falló. Se propone una corrección acotada a archivos permitidos.")
                cambios=await adaptador.corregir(carpeta,req,resultados)
                if not any(c["aplicado"] for c in cambios):
                    break
                adapt["cambios"].extend(cambios)
                nombre=v2.checkpoint_nuevo(carpeta,raiz_proyecto)
                checkpoint=raiz_proyecto/nombre
                await store.update(pid,checkpoint={"version":plan["version"],"directorio":nombre,"adaptacion":adapt,"tags":tags},
                                   correcciones=p.get("correcciones",0)+1,uso=uso)
                if await _pausa(pid): return
            agente="Tester"
            await _evento(pid,agente,"trabajando","Interpretando resultados y criterios pendientes…")
            informe,v,con_modelo=await tester.interpretar(resultados,adapt)
            informe=informe.model_dump()
            ejecucion.update(informe=informe,informe_con_modelo=con_modelo,veredicto_tecnico=v)
            await store.update(pid,validacion=resultados,adaptacion=adapt,informe=informe,veredicto=v,uso=uso,ejecucion_informe=ejecucion)
            comprobadas={r["id"] for r in resultados if r["estado"]=="ok"}
            if not {"instalacion","build","humo","licencia"}<=comprobadas or v=="no_funciona" or any(r["estado"]=="fallo" for r in resultados):
                raise ValueError("La construcción tiene pruebas fallidas. Consulta la evidencia antes de reintentar.")
            if inventario and not any(r["id"]=="licencias_dependencias" and r["estado"]=="ok" for r in resultados):
                raise ValueError("No se completó el inventario de dependencias instaladas.")
            if tags and not any(r["id"]=="integracion" and r["estado"]=="ok" for r in resultados):
                raise ValueError("No se verificó la conexión de todos los componentes.")
            await _tarea(pid,tarea,"listo")
            if await _pausa(pid): return
            if multiservicio and ("runtime_multi" not in comprobadas or runtime["contrato"].get("crud") and "crud_multi" not in comprobadas):
                raise ValueError("No se completaron las pruebas de infraestructura y API aprobadas.")
            if docker_general and ("runtime_multi" not in comprobadas or runtime["contrato"].get("crud") and "crud_multi" not in comprobadas):
                raise ValueError("No se completaron las pruebas del entorno Docker general.")
            if runtime and not multiservicio and not docker_general and "datos_locales" not in comprobadas:
                raise ValueError("No se completaron las pruebas de datos.")
            # Never display a claimed verification without the trusted acceptance evidence.
            if plan.get("metodologia_pruebas")=="tester-v3":
                from .agentes import tester_e2e
                for h,r in zip(plan["historias"],aceptacion):
                    if r.get("estado")=="verificada" and not tester_e2e.resultado_completo(h,r):
                        r.update(estado="pendiente_revision",evidencia="Falta evidencia completa de la suite protegida.")
            # Smoke tests do not certify arbitrary business requirements or SSO.
            if es_v2:
                for h,resultado in zip(plan["historias"],aceptacion):
                    await v2.guardar_historia(pid,h,estado="verificada" if resultado["estado"]=="verificada" else "pendiente_revision",
                                              evidencia=resultado.get("evidencia"))
            else:
                aceptacion=[{"criterio":c,"estado":"pendiente_revision"} for c in plan["criterios"]]
            consultadas={r["repo"] for h in plan.get("historias",[]) for r in h.get("fuentes_reutilizadas",[])}
            if trasplante_activos.plan_activos(plan):
                consultadas|=trasplante_activos.verificar(carpeta,plan)
            faltan_fuentes=[c["repo"] for c in plan["componentes"] if c.get("estrategia")=="fuente" and c["repo"] not in consultadas]
            ejecucion["fuentes_sin_evidencia"]=faltan_fuentes
            revision=es_v2 and (not aceptacion or any(c["estado"]!="verificada" for c in aceptacion) or bool(faltan_fuentes))
            if plan.get("metodologia_pruebas")=="tester-v3":
                from .agentes import tester_e2e
                esperados=list(dict.fromkeys(req.get("criterios_aceptacion") or req.get("funcionalidades") or []))
                historias=plan["historias"]
                revision=revision or (not esperados or len(historias)!=len(esperados)
                    or {h["criterio"] for h in historias}!=set(esperados)
                    or len(aceptacion)!=len(historias)
                    or not all(tester_e2e.resultado_completo(h,r) for h,r in zip(historias,aceptacion)))
            if plan.get("trasplante_version"):
                tr.verificar_plan(plan)
                if verificado_fuente!=await asyncio.to_thread(tr.inventario,carpeta):raise ValueError("La fuente verificada cambio durante las pruebas.")
                ejecucion["trasplante"]={"contrato":plan["trasplante_hash"],"huella_fuente":tr.huella(verificado_fuente),"huella_runtime":huella_runtime,"aceptacion":aceptacion,"controles":resultados,"estado":"pendiente" if revision else "verificado"}
            ejecucion["aceptacion"]=aceptacion
            await store.update(pid,ejecucion_informe=ejecucion,aceptacion=aceptacion,resultado_funcional="revision" if revision else "verificado" if es_v2 else None)
            if revision and plan.get("metodologia_pruebas") in ("tester-v2","tester-v3"):
                pendientes=[r["criterio"] for r in aceptacion if r["estado"]!="verificada"]
                ejecucion["fin"]=_ahora()
                await store.update(pid,ejecucion_informe=ejecucion,vista_previa=None,version_entrega=None,
                    entrega_sha256=None,runtime_version=None,captura=False)
                causa=("No se pudo comprobar todo lo solicitado. " if pendientes or not aceptacion else
                       "No se completó la reutilización comprobable de todas las fuentes seleccionadas. ")
                raise ValueError(causa+"La entrega no está lista. Conservamos el avance y la evidencia del bloqueo; no necesitas corregir código.")
            await _evento(pid,agente,"listo","Construcción comprobada; quedan criterios por revisar." if revision or not es_v2 else "Construcción y comprobaciones aprobadas.",{"veredicto":v})
        # Persist the actual task states and provide the plan and attribution in the ZIP.
        orquestacion.documentar(pid,req,plan)
        shutil.copytree(origen,destino,dirs_exist_ok=True)
        if plan.get("trasplante_version"):
            tr.documentar_entrega(destino,plan,ejecucion.get("trasplante",{}),verificado_fuente)
        version_entrega=None
        entrega_sha256=None
        if runtime and not comando_general:
            # User data is separate from the fixture used in the acceptance checks.
            await runtime_local.iniciar(pid,plan["version"],runtime["imagen"],huella_esperada=huella_runtime)
        if not revision:
            reporte=_reporte(p,base,adapt,resultados,informe,v)+ "\n## Integración y criterios\n"+ "\n".join(f"- {c['repo']} @ {c['commit']} ({c['licencia']})" for c in plan["componentes"])+ "\n\n"+(("Comprobaciones de historias y servicios Docker general ejecutadas; solo criterios con evidencia." if docker_general else "Comprobaciones de historias y entorno Node/PostgreSQL ejecutadas; solo se certifican los criterios con evidencia." if multiservicio else "Comprobaciones de historias y API local de registros ejecutadas; no se certificó autenticación ni SSO." if runtime else "Comprobaciones de historias ejecutadas. No se certificó SSO/API.") if es_v2 else "Los criterios funcionales personalizados están pendientes de revisión; no se certificó SSO/API.")+"\n"
            # V2 delivers a clean copy separate from the working tree. Keep old
            # plans' export behavior for compatibility with existing clients.
            if es_v2:
                import secrets
                version_entrega=secrets.token_urlsafe(12)
                snapshot=entrega_local.crear(pid,version_entrega,carpeta,reporte,runtime,runtime_version=plan["version"],**({"fuente_verificada":tr.inventario_publicable(verificado_fuente),"runtime_verificado":huella_runtime} if plan.get("trasplante_version") else {}))
                contenido=_empaquetar(snapshot,reporte)
            else:
                contenido=_empaquetar(carpeta,reporte)
            archivo=ruta_entrega(pid,escribir=True)
            temporal=archivo.with_suffix(".zip.tmp")
            temporal.write_bytes(contenido)
            temporal.replace(archivo)
            entrega_sha256=hashlib.sha256(contenido).hexdigest()
        shutil.rmtree(carpeta/"node_modules",ignore_errors=True)
        ejecucion["fin"]=_ahora()
        await store.update(pid,status="listo",ejecucion_informe=ejecucion,base=repo,adaptacion=adapt,validacion=resultados,informe=informe,version_entrega=version_entrega,entrega_sha256=entrega_sha256,
            veredicto=v,uso=uso,aislamiento=("Docker, imagen fijada "+str(plan.get("imagen_build") or runtime["imagen"]) if (plan.get("imagen_build") or runtime) else sandbox.descripcion()),aceptacion=aceptacion,
            runtime_version=plan["version"] if runtime and not comando_general else None,runtime_huella=huella_runtime,
            vista_previa=base_url if not runtime and (ruta_previa(pid,escribir=True)/"index.html").exists() else None,
            captura=ruta_captura(pid,escribir=True).exists())
        runtime_entregado=bool(runtime and not comando_general)
    except runtime_policy.CapacityError as exc:
        if tarea:await _tarea(pid,tarea,"error")
        await store.update(pid,status="pausado",pausa_solicitada=False,uso=uso,error=str(exc))
        await _evento(pid,"Orquestador","esperando",str(exc),{"tipo":"capacidad_local","solicitado":list(exc.requested),"disponible":list(exc.available),"temporal":exc.temporary})
    except Exception as exc:
        if tarea:
            await _tarea(pid,tarea,"error")
        await store.update(pid,uso=uso)
        await _fallo(pid,agente,exc)
    finally:
        acceso_previa.cerrar(acceso_validacion)
        if runtime and not runtime_entregado:
            import asyncio
            try:await asyncio.to_thread(runtime_local.detener,pid)
            except Exception:
                await store.update(pid,recuperacion_pendiente=True)
                await _evento(pid,"Validación","error","No se pudo detener el entorno local. Revisa Docker antes de eliminar o reintentar.")
