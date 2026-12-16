"""Read-only projection of recorded execution evidence. No inference, scans or writes."""
from . import orquestacion
from .validacion import preflight

def stack_declarado(repo,runtime):
    # Inspect only the already approved, restored construction tree.
    pkg=preflight._json(repo/"package.json")
    lock=preflight._json(repo/"package-lock.json")
    if runtime and runtime.get("perfil")=="docker-general-v1":
        return [{"nombre":s["nombre"],"evidencia":runtime["imagenes"][s["nombre"]]["digest"]+" · imagen fijada; consulta pruebas."} for s in runtime["contrato"]["servicios"]]
    if not pkg:return []
    deps={}
    for k in ("dependencies","devDependencies"):
        if isinstance(pkg.get(k),dict):deps.update(pkg[k])
    paquetes=lock.get("packages")
    if not isinstance(paquetes,dict):paquetes={}
    nombres={"react":"React","react-dom":"React DOM","typescript":"TypeScript","vite":"Vite","next":"Next.js","vue":"Vue","svelte":"Svelte","@sveltejs/kit":"SvelteKit","@angular/core":"Angular","astro":"Astro","react-scripts":"Create React App","tailwindcss":"Tailwind CSS","express":"Express","pg":"PostgreSQL (cliente pg)","@supabase/supabase-js":"Supabase (cliente JS)","sqlite3":"SQLite (librería)","better-sqlite3":"SQLite (librería)"}
    filas=[{"nombre":"Node.js / npm","evidencia":"package.json y lock npm de la copia integrada; versión de Node no inferida."}]
    for dep,nombre in nombres.items():
        if dep not in deps:continue
        paquete=paquetes.get("node_modules/"+dep)
        version=paquete.get("version") if isinstance(paquete,dict) else None
        filas.append({"nombre":nombre,"evidencia":dep+" "+str(version or deps[dep])+" · "+("versión en lock" if version else "declaración del manifiesto")})
    if runtime and runtime.get("perfil")=="node-postgres-v1":
        filas.append({"nombre":"Node + PostgreSQL en Docker Compose","evidencia":"Infraestructura aprobada; consulta las pruebas de ejecución y CRUD."})
    elif runtime:
        filas.append({"nombre":"API local de registros","evidencia":"Contrato "+str(runtime.get("perfil",""))+"; persistencia JSON. No equivale a base de datos relacional ni SSO."})
    return filas

def _texto(v):
    return str(v) if v is not None and v!="" else "No registrado"

def _estado(v):
    return {"ok":"sin hallazgos / correcto","sin_hallazgos":"sin hallazgos","con_avisos":"con avisos de GuardDog","aviso":"advertencia","bloqueado":"bloqueado","pendiente":"requiere revisión","no_analizado":"no analizado","espera":"en espera","analizando":"analizando"}.get(v,_texto(v))

def _metrica(nombre,valor):
    return {"nombre":nombre,"valor":valor}

def _fila(titulo,detalle="",estado=None):
    return {"titulo":str(titulo),"detalle":str(detalle or ""),"estado":estado}

def _seccion(titulo,metricas=(),filas=(),nota=""):
    return {"titulo":titulo,"metricas":list(metricas),"filas":list(filas),"nota":nota}

def disponible(p):
    # Interrupted attempts can be inspected; never present them as finished deliveries.
    return p.get("status") in ("listo","error","pausado","esperando_aprobacion","orquestacion") or (
        p.get("status")=="trabajando" and bool(p.get("requisitos_confirmados")))

def crear(p):
    eventos=p.get("events") or []
    req=p.get("requisitos") or {}
    plan=p.get("plan_integracion") or {}
    registro=p.get("ejecucion_informe") or {}
    vigente=bool(registro and registro.get("version_plan")==plan.get("version"))
    status=p.get("status")
    final=status=="listo"
    # Historical records are useful but do not establish provenance of a failed/replanned build.
    historico=final and not registro
    evidencia=registro if vigente else {}
    validacion=evidencia.get("validacion",[]) if not historico else p.get("validacion") or []
    aceptacion=evidencia.get("aceptacion",[]) if not historico else p.get("aceptacion") or []
    esperado=list(dict.fromkeys(req.get("criterios_aceptacion") or req.get("funcionalidades") or []))
    # Check each exact criterion, never use unrelated successful tests to approve it.
    por_criterio={r.get("criterio"):r for r in aceptacion}
    comprobados=sum(por_criterio.get(c,{}).get("estado")=="verificada" for c in esperado)
    confirmados=p.get("requisitos_confirmados") is True or any(e.get("agente")=="Entrevistador" and e.get("estado")=="listo" and (e.get("datos") or {}).get("requisitos")==req for e in eventos)
    suficientes=bool(esperado) and comprobados==len(esperado)
    pruebas_ok={r.get("id") for r in validacion if r.get("estado")=="ok"}
    verificado=final and p.get("resultado_funcional")=="verificado" and confirmados and suficientes and {"instalacion","build","humo","licencia"}<=pruebas_ok and not any(r.get("estado")=="fallo" for r in validacion)
    if verificado:
        titulo="Entrega verificada dentro del alcance comprobado"
        estado="verificado"
    elif final:
        titulo="Construcción disponible; revisión pendiente"
        estado="revision"
    elif status=="pausado":
        titulo="Ejecución pausada; no es una entrega definitiva"
        estado="pausado"
    elif status=="error":
        titulo="Ejecución interrumpida; entrega no aprobada"
        estado="error"
    else:
        titulo="Ejecución en curso; entrega aún no comprobada"
        estado="en_curso"
    secciones=[]
    preguntas={}
    for e in eventos:
        if e.get("agente")=="Entrevistador" and e.get("estado")=="pregunta":
            for q in (e.get("datos") or {}).get("preguntas") or []:
                if q.get("id") and q.get("pregunta"):preguntas[q["id"]]=q["pregunta"]
    for q in [*(p.get("preguntas_previas") or []),*(p.get("preguntas") or [])]:
        if q.get("id") and q.get("pregunta"):preguntas.setdefault(q["id"],q["pregunta"])
    respuestas=p.get("respuestas_previas") or p.get("respuestas") or {}
    hay_historia=bool(preguntas or respuestas or any(e.get("agente")=="Entrevistador" for e in eventos))
    secciones.append(_seccion("1. Comprensión del proyecto · Grill Me",[
        _metrica("Preguntas registradas",len(preguntas) if hay_historia else None),
        _metrica("Respuestas guardadas",len(respuestas) if hay_historia else None),
        _metrica("Criterios confirmados",len(esperado) if confirmados else None)],
        [_fila("Objetivo",req.get("objetivo") or req.get("tipo") or p.get("descripcion","")),
         _fila("Requisitos","Confirmados por el usuario" if confirmados else "No consta confirmación")],
        "Cuenta preguntas e identificadores realmente registrados, incluidas aclaraciones; no usa el número de rondas como sustituto."))
    busqueda=p.get("busqueda_informe")
    candidatos=p.get("candidatos")
    if not isinstance(candidatos,list):candidatos=None
    filas=[]
    if busqueda is not None:
        encontrados=busqueda.get("total")
        consultas=busqueda.get("consultas")
        fallidas=busqueda.get("fallidas")
    else:
        encontrados=None;consultas=None;fallidas=None
        ev=next((e for e in reversed(eventos) if e.get("agente")=="Investigador" and e.get("estado")=="listo"),None)
        if ev:
            q=(ev.get("datos") or {}).get("consultas")
            if isinstance(q,list):consultas=len(q)
        # Do not parse old prose or substitute GitHub total_count.
    secciones.append(_seccion("2. Búsqueda en GitHub",[
        _metrica("Intentos de búsqueda" if (busqueda or {}).get("consultas_distintas") is not None else "Búsquedas realizadas",consultas),_metrica("Búsquedas fallidas",fallidas),
        _metrica("Resultados recibidos por OpenMeld",encontrados),
        _metrica("Consultas distintas",(busqueda or {}).get("consultas_distintas")),
        _metrica("Archivos inspeccionados",(busqueda or {}).get("archivos_inspeccionados")),
        _metrica("Turnos de IA del investigador",(busqueda or {}).get("turnos_ia")),
        _metrica("Decisiones agrupadas",(busqueda or {}).get("lotes_ia")),
        _metrica("Reutilizaciones de caché",(busqueda or {}).get("cache_aciertos")),
        _metrica("Operaciones de herramientas GitHub",(busqueda or {}).get("operaciones_github")),
        _metrica("Peticiones HTTP reales",(busqueda or {}).get("peticiones_http")),
        _metrica("Reutilizaciones de datos locales",(busqueda or {}).get("cache_local_aciertos")),
        _metrica("Mapas estructurales",(busqueda or {}).get("mapas")),
        _metrica("Segundos de IA (incluye adaptador)",(busqueda or {}).get("segundos_ia")),
        _metrica("Segundos de herramientas (tiempo por grupo)",(busqueda or {}).get("segundos_herramientas"))],
        [_fila(c["capacidad"],f"{len(c['candidatos'])} candidatos; {len(c['con_indicios'])} con indicios de inspeccion (no funcionalidad probada)") for c in (p.get("cobertura_spari") or [])],"Resultados devueltos al flujo, no todos los repositorios existentes en GitHub. En proyectos antiguos el total puede no estar registrado."))
    secciones.append(_seccion("3. Calificación",[
        _metrica("Candidatos registrados",len(candidatos) if candidatos is not None else None),
        _metrica("Pertinentes según evaluación",sum(c.get("pertinente") is True for c in candidatos) if candidatos is not None and all("pertinente" in c for c in candidatos) else None),
        _metrica("Excluidos por evaluación o protección",sum(bool(c.get("excluido")) for c in candidatos) if candidatos is not None else None)],
        [_fila(c["repo"]+" / "+d["capacidad"],d["decision"]+": "+d["motivo"]+(" | Delta: "+d["delta_propio"] if d.get("delta_propio") else "")) for c in (candidatos or []) for d in (c.get("calificacion") or {}).get("decisiones_reuso",[])],"Los metadatos, licencia y stack no certifican las funcionalidades de un repositorio."))
    prot=next(((e.get("datos") or {}).get("proteccion") for e in reversed(eventos) if e.get("agente")=="Protección" and (e.get("datos") or {}).get("proteccion")),None)
    prot_rows=(prot.get("repositorios") or []) if prot else []
    from . import auditoria_evidencias as audit
    # Keep current-round rows and overlay completed local checkpoints.
    filas_actuales={r["repo"]:r for r in prot_rows if r.get("repo")}
    for c in candidatos or []:
        r=(p.get("auditoria_fuentes") or {}).get(c["repo"]) or {}
        if r.get("commit")==c.get("commit") and r.get("fila") and r.get("requisitos")==audit.huella(req):
            filas_actuales[c["repo"]]=r["fila"]
    prot_rows=list(filas_actuales.values())
    if prot_rows and not prot:
        prot={"estado":"parcial","total":audit.cobertura(p)["total"],"repositorios":prot_rows}
    cierre=audit.dictamen(p)
    filas_cierre=[_fila("Contraste por reglas",cierre["mensaje"],cierre["estado"])]
    if p.get("recomendacion_ia"):
        from .agentes import recomendacion
        propuesta=recomendacion.vista(p)
        revision=propuesta.get("revision_informe")
        if revision:
            detalle=revision["motivo"]+" | Decisión orientativa: "+revision["decision"]
            if revision["fuentes"]:detalle+=" | Fuentes señaladas: "+", ".join(revision["fuentes"])
            filas_cierre.append(_fila("Revisión IA del informe",detalle+" | Fecha: "+_texto(propuesta.get("fecha"))))
    secciones.append(_seccion("Cobertura y contraste de evidencias",[
        _metrica("Fuentes del catálogo",cierre["total"]),
        _metrica("Calificaciones registradas",cierre["calificados"]),
        _metrica("Fuentes sin calificar",cierre["sin_calificar"]),
        _metrica("Diagnósticos concluyentes registrados",cierre["concluyentes"]),
        _metrica("Fuentes con diagnóstico pendiente",cierre["pendientes"]),
        _metrica("Diagnósticos con vigencia y procedencia registradas",cierre["vigentes"]),
        _metrica("Diagnósticos por contrastar",cierre["por_contrastar"]),
        _metrica("Fuentes con diagnóstico reutilizado en la última ronda",sum(bool(r.get("reutilizado")) for r in prot_rows))],
        filas_cierre,
        "El contraste lee evidencia guardada sin ejecutar IA ni escáneres. No certifica funcionalidad ni autoriza instalación."))
    revision_evidencias=p.get("revision_evidencias") or {}
    informe_revision=revision_evidencias.get("informe") or {}
    if informe_revision:
        consumo=informe_revision.get("consumo") or {}
        secciones.append(_seccion("Revisión de evidencias en Eliges",[
            _metrica("Fuentes recuperadas",informe_revision.get("fuentes_reutilizadas")),
            _metrica("Fuentes revisadas",informe_revision.get("fuentes_revisadas")),
            _metrica("Fuentes sin checkpoint completo",informe_revision.get("fuentes_sin_checkpoint")),
            _metrica("Tokens de esta revisión",consumo.get("tokens")),
            _metrica("Llamadas IA de esta revisión",consumo.get("llamadas")),
        ],[
            _fila("Veredicto",informe_revision.get("veredicto","")),
            _fila("Conclusión",informe_revision.get("conclusion","")),
            _fila("Estado de revisión",revision_evidencias.get("estado","")),
        ],informe_revision.get("nota","Informe persistido de auditoría inicial; no certifica la aplicación final.")))
    def guard(r):
        c=next((c for c in r.get("controles",[]) if c.get("id")=="guarddog"),{})
        return c.get("estado","no_analizado")
    filas=[_fila(r.get("repo","Repositorio"),"GuardDog: "+_estado(guard(r))+" · Todos los controles: "+_estado(r.get("estado"))+" · "+", ".join(str(c.get("nombre",c.get("id","Control")))+": "+_estado(c.get("estado")) for c in r.get("controles",[]) if c.get("id")!="guarddog")+(" · Commit: "+r["commit"] if r.get("commit") else ""),r.get("estado")) for r in prot_rows]
    secciones.append(_seccion("4. Te protege · revisión inicial",[
        _metrica("Repositorios en revisión inicial",len(prot_rows) if prot else None),
        _metrica("GuardDog sin hallazgos",sum(guard(r)=="ok" for r in prot_rows) if prot else None),
        _metrica("Todos los controles sin hallazgos",sum(r.get("estado")=="sin_hallazgos" for r in prot_rows) if prot else None),
        _metrica("Repositorios con advertencias de GuardDog",sum(r.get("estado")=="con_avisos" for r in prot_rows) if prot else None),
        _metrica("Bloqueados por seguridad",sum(r.get("estado")=="bloqueado" for r in prot_rows) if prot else None),
        _metrica("Pendientes o en curso",sum(r.get("estado") not in ("sin_hallazgos","con_avisos","bloqueado") for r in prot_rows) if prot else None),
        _metrica("Fuera de revisión inicial",max(0,prot["total"]-len(prot_rows)) if prot and isinstance(prot.get("total"),int) else None)],
        filas,("Última revisión registrada: "+_texto(prot.get("estado"))+". " if prot else "Sin evidencia de revisión inicial guardada. ")+"Sin hallazgos no garantiza ausencia de malware. GuardDog se limita a la auditoría de fuentes de la etapa 4; el plan reutiliza el diagnóstico de la revisión exacta. En construcción se mantienen los demás controles de seguridad."))
    seleccion=p.get("seleccion")
    elegidos=set(seleccion or [])
    disponibles=[];sugerencias=[];filas=[]
    if candidatos is not None:
        for c in candidatos:
            repo=c.get("repo")
            if not repo:continue
            seguridad=(c.get("seguridad") or {}).get("estado","pendiente")
            try:
                orquestacion.seleccionar(p,[repo])
                disponible_repo=True
            except (ValueError,KeyError,TypeError):disponible_repo=False
            if disponible_repo:disponibles.append(repo)
            sugerida=disponible_repo and seguridad in ("sin_hallazgos","con_avisos") and c.get("sugerida") is True
            if sugerida:sugerencias.append(repo)
            etiquetas=["Seleccionado por el usuario" if repo in elegidos else "No seleccionado",
                "Sugerencia" if sugerida else "Seleccionable para revisión" if disponible_repo and seguridad not in ("sin_hallazgos","con_avisos") else "Seleccionable" if disponible_repo else "No elegible",
                "Seguridad: "+seguridad]
            if c.get("razon_exclusion"):etiquetas.append(c["razon_exclusion"])
            filas.append(_fila(repo," · ".join(etiquetas),"bloqueado" if seguridad=="bloqueado" else "seleccionado" if repo in elegidos else None))
    for repo in seleccion or []:
        if not any(r["titulo"]==repo for r in filas):filas.append(_fila(repo,"Selección registrada; ficha histórica no disponible.","seleccionado"))
    secciones.append(_seccion("5. Eliges · decisión del usuario",[
        _metrica("Opciones elegibles",len(disponibles) if candidatos is not None else None),
        _metrica("Sugerencias",len(sugerencias) if candidatos is not None else None),
        _metrica("Seleccionados",len(elegidos) if seleccion is not None else None)],filas,
        "Seleccionable para revisión no autoriza instalar. Las opciones se calculan con las reglas actuales sobre las fichas guardadas; la selección es la última registrada."))
    componentes=plan.get("componentes") or []
    tareas=plan.get("tareas") or []
    filas=[_fila(c.get("repo","Fuente")," · ".join([_texto(c.get("commit")),"Licencia: "+_texto(c.get("licencia")),"Revisión del plan: "+_texto((c.get("seguridad") or {}).get("estado"))])) for c in componentes]
    filas.extend(_fila(t.get("titulo",t.get("id","Tarea")),"Rol: "+_texto(t.get("rol")),t.get("estado")) for t in tareas)
    secciones.append(_seccion("6. Orquestación",[
        _metrica("Fuentes del plan",len(componentes) if plan else None),
        _metrica("Tareas comprobadas",sum(t.get("estado")=="listo" for t in tareas) if plan else None)],
        filas,("Plan aprobado por el usuario. " if plan.get("aprobado") else "No consta plan aprobado. ")+str(plan.get("alcance") or "")+(" Los roles realizan llamadas por tarea; no son subagentes nativos." if (plan.get("capacidades") or {}).get("subagentes_nativos") is False else "")))
    stack=evidencia.get("stack")
    if stack:
        stack_filas=[_fila(t["nombre"],t["evidencia"]) for t in stack]
    else:
        stack_filas=[]
        for c in componentes:
            if c.get("constructor"):stack_filas.append(_fila(c["constructor"],"Constructor declarado en la fuente del plan; ejecución no demostrada por este dato."))
    if evidencia.get("fuentes_revisadas"):
        stack_filas.extend(_fila(r["repo"],"Commit revisado antes de construir: "+r["commit"]) for r in evidencia["fuentes_revisadas"])
    if vigente:
        for h in plan.get("historias",[]):
            for r in h.get("fuentes_reutilizadas",[]):
                stack_filas.append(_fila(r.get("repo","Fuente"),"Referencia asociada a cambio revisado: "+str(r.get("ruta",""))+" · "+str(r.get("commit",""))+" · Destino: "+str(r.get("archivo_destino",""))))
        for repo in evidencia.get("fuentes_sin_evidencia",[]):
            stack_filas.append(_fila(repo,"Sin evidencia de reutilización asociada a un cambio revisado. Entrega definitiva pendiente.","pendiente_revision"))
    adapt=evidencia.get("adaptacion") if vigente else p.get("adaptacion") if historico else None
    if adapt:
        stack_filas.append(_fila("Resumen de adaptación",adapt.get("resumen") or "Sin resumen registrado"))
    if "build" in pruebas_ok:stack_filas.append(_fila("Construcción","Build registrado como correcto.","ok"))
    if evidencia.get("aislamiento") or (historico and p.get("aislamiento")):stack_filas.append(_fila("Aislamiento",evidencia.get("aislamiento") or p.get("aislamiento")))
    secciones.append(_seccion("7. Construye e integra",[
        _metrica("Cambios aplicados",sum(bool(c.get("aplicado")) for c in adapt.get("cambios",[])) if adapt is not None else None),
        _metrica("Fuentes revisadas antes del build",len(evidencia["fuentes_revisadas"]) if "fuentes_revisadas" in evidencia else None)],
        stack_filas,"Tecnologías declaradas en los manifiestos de la copia integrada. No se infieren bases de datos, lenguajes o servicios ausentes ni se certifica que cada librería se use en ejecución."))
    filas=[_fila(r.get("nombre",r.get("id","Prueba")),str(r.get("herramienta") or "")+" · "+str(r.get("detalle") or ""),r.get("estado")) for r in validacion]
    filas.extend(_fila(c,por_criterio.get(c,{}).get("evidencia") or "Sin evidencia específica registrada",por_criterio.get(c,{}).get("estado","pendiente_revision")) for c in esperado)
    for a in aceptacion:
        for paso in a.get("pasos",[]):
            filas.append(_fila("Recorrido · "+str(a.get("criterio","")),str(paso.get("accion",""))+" · "+str(paso.get("nombre","")),paso.get("estado")))
        for caso in (a.get("e2e") or {}).get("casos",[]):
            filas.append(_fila("Escenario E2E · "+str(a.get("criterio","")),str(caso.get("escenario",""))+" · "+str(len(caso.get("pasos",[])))+" pasos ejecutados",caso.get("estado")))
            for paso in caso.get("pasos",[]):
                filas.append(_fila("Paso E2E",str(paso.get("accion",""))+" · "+str(paso.get("nombre","")),paso.get("estado")))
        for regresion in a.get("regresiones",[]):
            filas.append(_fila("Recomprobación de defecto · "+str(a.get("criterio","")),regresion.get("caso",{}).get("motivo",""),regresion.get("estado")))
        exploracion=a.get("exploracion")
        if exploracion:
            filas.append(_fila("Exploración · "+str(a.get("criterio","")),exploracion.get("detalle",""),exploracion.get("estado")))
            for paso in exploracion.get("pasos",[]):
                filas.append(_fila("Acción exploratoria",str(paso.get("accion",""))+" · "+str(paso.get("nombre","")),paso.get("estado")))
    secciones.append(_seccion("8. Lo prueba como cliente",[
        _metrica("Pruebas correctas",sum(r.get("estado")=="ok" for r in validacion) if validacion else None),
        _metrica("Pruebas fallidas",sum(r.get("estado")=="fallo" for r in validacion) if validacion else None),
        _metrica("Pruebas omitidas",sum(r.get("estado")=="omitida" for r in validacion) if validacion else None),
        _metrica("Criterios comprobados",comprobados if esperado else None),
        _metrica("Criterios sin verificar",len(esperado)-comprobados if esperado else None)],filas,
        "Las pruebas omitidas y los criterios sin evidencia no cuentan como aprobados."))
    uso=p.get("uso") or {}
    motores=uso.get("por_motor") or []
    agentes=list(dict.fromkeys(e.get("agente") for e in eventos if e.get("agente") and e.get("agente")!="Tú"))
    filas=[]
    for a in agentes:
        ee=[e for e in eventos if e.get("agente")==a]
        filas.append(_fila(a,"Último estado registrado: "+_texto(ee[-1].get("estado"))))
    for m in motores:
        filas.append(_fila(str(m.get("tarea"))+" · "+str(m.get("proveedor"))+" / "+_texto(m.get("modelo")),
            f"{m.get('llamadas',0)} llamadas con respuesta utilizable · {m.get('entrada',0)+m.get('salida',0)} tokens registrados"))
    secciones.append(_seccion("Agentes y motores utilizados",[],filas,"Los eventos muestran actividad de etapas; los motores solo se atribuyen si existe registro de una llamada completada. No se presentan roles configurados como ejecutados."))
    atribuidas=sum(m.get("llamadas",0) for m in motores)
    secciones.append(_seccion("Consumo de IA",[
        _metrica("Tokens de entrada",uso.get("entrada")),_metrica("Tokens de salida",uso.get("salida")),
        _metrica("Total registrado",uso["entrada"]+uso["salida"] if isinstance(uso.get("entrada"),int) and isinstance(uso.get("salida"),int) else None),
        _metrica("Llamadas registradas",uso.get("llamadas")),_metrica("Llamadas sin atribución histórica",max(0,uso["llamadas"]-atribuidas) if isinstance(uso.get("llamadas"),int) else None)],
        [],"Consumo acumulado del proyecto, incluidas revisiones y reintentos anteriores; puede diferir de la facturación real."))
    comentario=evidencia.get("informe") if vigente else p.get("informe") if historico else None
    fuente=evidencia.get("informe_con_modelo") if vigente else None
    filas=[]
    tecnico=evidencia.get("veredicto_tecnico") if vigente else p.get("veredicto") if historico else None
    if tecnico:filas.append(_fila("Veredicto técnico registrado",{"funciona":"Funciona","funciona_con_avisos":"Funciona con avisos","no_funciona":"No funciona"}.get(tecnico,tecnico)+" · No sustituye la verificación de requisitos."))
    if comentario:
        filas.append(_fila("Interpretación del Tester",comentario.get("resumen","")))
        filas.extend(_fila(r.get("problema","Recomendación"),r.get("correccion",""),r.get("gravedad")) for r in comentario.get("problemas") or [])
    if not verificado:
        filas.append(_fila("Siguiente paso","Revisar los controles y criterios pendientes o el motivo de interrupción antes de considerar la entrega aprobada."))
    if status=="error" and p.get("error"):filas.append(_fila("Motivo registrado de interrupción",p["error"],"error"))
    secciones.append(_seccion("Veredicto y recomendaciones",[],filas,
        "Comentario del modelo autorizado guardado durante la validación. Orientativo; no modifica el veredicto basado en evidencias." if fuente is True else "Comentario por reglas, sin llamada al modelo." if fuente is False else "No consta la procedencia de un comentario IA." if comentario else "No se registró una interpretación del Tester. No se generó una llamada adicional."))
    return {"titulo":"Informe final de ejecución y entrega" if final else "Informe de ejecución parcial",
        "proyecto":req.get("nombre_negocio") or "Tu proyecto","estado":estado,"veredicto":titulo,
        "nota":"Informe de evidencias registradas; no es una certificación de seguridad, producción ni funcionalidades no comprobadas.",
        "secciones":secciones}

def markdown(informe):
    lines=["# "+informe["titulo"],"",informe["proyecto"],"", "**"+informe["veredicto"]+"**",informe["nota"],""]
    for sec in informe["secciones"]:
        lines.extend(["## "+sec["titulo"],""])
        if sec["nota"]:lines.extend([sec["nota"],""])
        for m in sec["metricas"]:
            lines.append(f"- {m['nombre']}: {_texto(m['valor'])}")
        for r in sec["filas"]:
            lines.append("- "+r["titulo"]+(f" [{r['estado']}]" if r["estado"] else "")+(": "+r["detalle"] if r["detalle"] else ""))
        lines.append("")
    return "\n".join(lines)
