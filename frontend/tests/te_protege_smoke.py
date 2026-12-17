"""Chromium UI regression with controlled protection API/SSE, not live provider calls."""
import json,os
from playwright.sync_api import sync_playwright,expect
BASE=os.getenv("OPENMELD_FRONTEND_URL","http://localhost:5173")
pid="fixture-protege"
names=[("manifiesto","Manifiesto npm"),("antivirus","Antivirus"),("semgrep","Semgrep"),("trivy","Trivy"),("guarddog","GuardDog"),("openssf","OpenSSF Malicious Packages")]
def row(name,state,checks):
    return {"repo":"fixture/"+name,"estado":state,"commit":"a"*40,"controles":[{"id":id,"nombre":n,"estado":checks.get(id,"ok"),"detalle":"Resultado de prueba"} for id,n in names]}
def snap(state,rows):return {"estado":state,"total":4,"repositorios":rows,"sugeridas":1 if state=="finalizada" else 0}
def event(agent,status,data=None):
    return {"t":"2026-12-13T17:00:00Z","agente":agent,"estado":status,"mensaje":"Fixture de revisión","datos":data}
def candidate(name,suggest=False,blocked=False):
    return {"repo":"fixture/"+name,"url":"https://github.com/fixture/"+name,"descripcion":name,"estrellas":10,"licencia":"MIT","licencia_veredicto":"aprobada","ultimo_cambio":"2026-12-01","constructor":"Vite","riesgos":[],"criterios":[],"puntos":90,"excluido":blocked,"razon_exclusion":"Bloqueado" if blocked else None,"verificada":False,"recomendado":suggest,"sugerida":suggest,"pertinente":True,"seguridad":{"estado":"bloqueado" if blocked else "sin_hallazgos" if suggest else "pendiente","pruebas":[]}}
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for w,h in [(1440,900),(390,844)]:
        page=b.new_page(viewport={"width":w,"height":h})
        base=[event("Entrevistador","listo"),event("Investigador","listo"),event("Evaluador","listo")]
        active=snap("analizando",[row("base","analizando",{"guarddog":"analizando","openssf":"espera"}),row("other","espera",{id:"espera" for id,_ in names})])
        final=snap("finalizada",[row("base","sin_hallazgos",{}),row("blocked","bloqueado",{"openssf":"bloqueado"}),row("pending","pendiente",{"openssf":"pendiente"}),row("other","con_avisos",{"guarddog":"aviso"})])
        state={"id":pid,"status":"trabajando","descripcion":"Panel integrado","events":base+[event("Protección","trabajando",{"proteccion":active})],"uso":{"entrada":0,"salida":0,"llamadas":0,"tope":80000,"agotado":False},"etapa_orquestacion":"proteccion","entrega":False,"candidatos":[candidate("base",True),candidate("blocked",False,True),candidate("pending"),candidate("other")],"seleccion":[],"proteccion_reintento":False}
        state["candidatos"][0]["calificacion"]={"estado":"evaluada","puntos":90,"cobertura":"Tablero de tareas", "calidad_arquitectura":"Indicios de arquitectura","reutilizacion":"Interfaz reutilizable","esfuerzo_adaptacion":"Por verificar","compatibilidad":"Hipótesis","licencias":"MIT","priorizar":True,"complementos":["fixture/other"]}
        state["candidatos"][1]["bloqueo_seleccion"]="OpenSSF identifica un paquete malicioso en esta fuente."
        state["candidatos"][2]["calificacion"]={"estado":"pendiente"}
        state["candidatos"][3]["seguridad"]={"estado":"con_avisos","pruebas":[{"nombre":"GuardDog","estado":"aviso","detalle":"Indicios heurísticos de prueba; no confirman malware."}]}
        state["candidatos"][3]["sugerida"]=True
        state["candidatos"][3]["calificacion"]={"estado":"evaluada","puntos":35}
        state["fuentes_admisibles_recomendacion"]=["fixture/base","fixture/other"]
        state["motivo_calificacion"]="Comparación de candidatos según requisitos"
        calls=[]
        page.route("**/api/projects/"+pid,lambda r:r.fulfill(json=state))
        def stream(r):
            body="".join("data: "+json.dumps(e,ensure_ascii=False)+"\n\n" for e in state["events"])
            if state["status"]!="trabajando":body+="event: fin\ndata: {}\n\n"
            r.fulfill(status=200,content_type="text/event-stream",body=body)
        page.route("**/api/projects/"+pid+"/events",stream)
        def retry(r):
            calls.append("retry")
            state.update(status="trabajando",proteccion_reintento=False,events=base+[event("Protección","trabajando",{"proteccion":active})])
            r.fulfill(json={"ok":True})
        page.route("**/api/projects/"+pid+"/protection/retry",retry)
        page.goto(BASE+"/proyecto/"+pid)
        track=page.get_by_role("group",name="Pasos de tu proyecto")
        expect(track.locator("li")).to_have_count(8)
        expect(track.locator("li").nth(3)).to_contain_text("Verificador")
        expect(track.locator("li").nth(3)).to_contain_text("Diagnóstico de seguridad")
        expect(track.locator("li").nth(3)).to_have_attribute("aria-current","step")
        panel=page.get_by_role("region",name="Diagnóstico de seguridad")
        expect(panel).to_be_visible()
        cobertura=page.get_by_role("region",name="Cobertura del catálogo")
        barra=cobertura.get_by_role("progressbar",name="Verificación")
        expect(barra).to_have_attribute("aria-valuenow","0")
        avance=event("Evaluador","trabajando")
        avance["mensaje"]="9 candidatos calificados de 42."
        state["events"].insert(2,avance)
        active.update(total=42,repositorios=[row("blocked","bloqueado",{}),row("base","analizando",{"openssf":"analizando"})]+[row(str(i),"espera",{}) for i in range(3)])
        page.reload()
        expect(cobertura).to_contain_text("42 de 42 · 100%")
        expect(cobertura).to_contain_text("9 de 42 · 21%")
        expect(barra).to_have_attribute("aria-valuenow","2")
        expect(cobertura).to_contain_text("1 de 42 · 2%")
        expect(cobertura).to_contain_text("1 de 5 procesados en esta ronda")
        expect(cobertura).to_contain_text("En análisis · fixture/base")
        expect(panel).to_contain_text("1 en análisis · 3 en espera")
        expect(panel.locator("details[open] li").filter(has_text="GuardDog").first).to_be_visible()
        expect(panel.get_by_text("Analizando",exact=True).first).to_be_visible()
        expect(page.get_by_role("group",name="Filtrar repositorios")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        for c in state["candidatos"]:c["commit"]="a"*40
        # Reload a mixed completed review; user can now choose, but blocked stays disabled.
        state.update(status="esperando_aprobacion",etapa_orquestacion=None,proteccion_reintento=True,events=base+[event("Protección","listo",{"proteccion":final}),event("Evaluador","trabajando"),event("Evaluador","error"),event("Tú","esperando")])
        page.reload()
        expect(page.get_by_role("region",name="Diagnóstico de seguridad")).to_be_visible()
        expect(page.get_by_text("1 sin hallazgos · 1 con advertencias · 1 bloqueado · 1 pendiente",exact=True)).to_be_visible()
        expect(cobertura).to_contain_text("3 concluyentes · 1 pendiente")
        expect(cobertura).to_contain_text("3 de 4 · 75%")
        expect(barra).to_have_attribute("aria-valuenow","75")
        expect(barra).to_have_attribute("data-pendiente","true")
        panel.get_by_role("button",name="Ver diagnósticos (4)").click()
        expect(panel.locator("details")).to_have_count(4)
        panel.get_by_role("button",name="Ocultar diagnósticos").click()
        expect(track.locator("li").nth(3)).to_have_class("om-r-paso is-revision")

        # Eliges exposes one first-run action, then keeps the saved report on
        # subsequent visits without restoring the retry button.
        state.update(proteccion_repetible=True,proteccion_reintento=True,
            dictamen_evidencias={"estado":"pendiente","origen":"controles","mensaje":"Quedan evidencias por contrastar.","total":4,"calificados":3,"sin_calificar":1,"concluyentes":3,"pendientes":1,"bloqueados":0,"vigentes":0,"por_contrastar":4},
            revision_evidencias=None)
        page.reload()
        expect(page.get_by_role("button",name="Validar informe con IA")).to_be_visible()
        report={"version":1,"estado":"completada","veredicto":"Revisión completada con pendientes",
            "conclusion":"La revisión terminó. Se recuperaron tres diagnósticos y se revisó una fuente. Sigue una calificación pendiente.",
            "fecha":"2026-12-15T12:00:00+00:00",
            "cobertura":{"total":4,"calificados":3,"sin_calificar":1,"concluyentes":3,"pendientes":1,"bloqueados":0,"vigentes":3,"por_contrastar":1},
            "cobertura_por_control":{"manifiesto":{"total":4,"vigente":3,"pendiente":1,"vencido":0,"bloqueado":0,"no_ejecutado":0}},
            "fuentes_reutilizadas":3,"fuentes_revisadas":1,"fuentes_sin_checkpoint":0,
            "consumo":{"entrada":0,"salida":0,"llamadas":0,"tokens":0,"por_tarea":{}},
            "contraste":"Una fuente conserva una calificación pendiente.",
            "motivo_interrupcion":None,"nota":"La revisión inicial no certifica la aplicación.","validacion_ia":{"estado":"completada","decision":"revisar","motivo":"La IA terminó el contraste y dejó pendientes explícitos.","fuentes":["fixture/pending"],"fecha":"2026-12-15T12:01:00+00:00"}}
        state.update(proteccion_reintento=False,revision_evidencias={"id":"review-fixture","estado":"completada","tipo":"reanudacion_selectiva","iniciada_en":"2026-12-15T12:00:00+00:00","completada_en":"2026-12-15T12:01:00+00:00","vigente":True,"informe":report})
        page.reload()
        saved=page.get_by_role("region",name="Informe de revisión de evidencias")
        expect(saved).to_be_visible()
        saved.get_by_text("Informe del Verificador",exact=True).click()
        expect(saved).to_contain_text("Revisión completada con pendientes")
        expect(saved).to_contain_text("Se recuperaron tres diagnósticos")
        expect(saved).to_contain_text("0 tokens")
        expect(page.get_by_role("button",name="Validar informe con IA")).to_have_count(0)
        expect(track.locator("li").nth(1)).to_have_class("om-r-paso is-listo")
        expect(track.locator("li").nth(2)).to_have_class("om-r-paso is-revision")
        expect(track.locator("li").nth(3)).to_have_class("om-r-paso is-revision")

        cobertura=page.locator(".om-cobertura")
        expect(cobertura.locator(".om-r-progreso-wrap")).to_have_count(3)
        expect(cobertura).to_contain_text("Segunda validación IA actual completada.")
        expect(cobertura).to_contain_text("Cobertura por control")
        expect(cobertura).to_contain_text("manifiesto: 3 vigentes · 1 pendientes")
        expect(cobertura).to_contain_text("Revalidación técnica finalizada")
        for idx, esperado, pct in ((0,"COMPLETADA · 4 de 4 · 100%","100"),(1,"COMPLETADA · 3 de 4 · 75%","75"),(2,"COMPLETADA · 3 de 4 · 75%","75")):
            fila=cobertura.locator(".om-r-progreso-wrap").nth(idx)
            expect(fila).to_contain_text(esperado)
            expect(fila.locator("[role=progressbar]")).to_have_attribute("aria-valuenow",pct)
        expect(cobertura).to_contain_text("1 sin calificar")
        expect(cobertura).to_contain_text("3 concluyentes · 1 pendiente")

        # Scanner-only refresh closes the process but preserves IA decision as historical.
        state["revision_evidencias"]["tipo"]="reanudacion_selectiva_sin_ia"
        state["revision_evidencias"]["informe"]["validacion_ia"]["estado"]="historica"
        page.reload()
        expect(saved).to_contain_text("contraste hist")
        expect(cobertura).to_contain_text("Contraste IA histórico: revisar")
        expect(cobertura).not_to_contain_text("Segunda validación IA actual completada.")
        expect(saved).to_contain_text("no constituye una aprobaci")
        expect(track.locator("li").nth(1)).to_have_class("om-r-paso is-listo")
        expect(track.locator("li").nth(2)).to_have_class("om-r-paso is-revision")
        expect(track.locator("li").nth(3)).to_have_class("om-r-paso is-revision")
        expect(page.get_by_role("button",name="Validar informe con IA")).to_have_count(0)

        # A completed IA marker on a stale report must NOT force 100%, and offers scanner-only refresh.
        state["revision_evidencias"]["estado"]="desactualizada"
        state["revision_evidencias"]["vigente"]=False
        state["revalidacion_selectiva_disponible"]=True
        state["uso"]["agotado"]=True
        page.reload()
        cobertura=page.locator(".om-cobertura")
        expect(cobertura).not_to_contain_text("COMPLETADA · 4 de 4 · 100%")
        expect(cobertura).to_contain_text("3 de 4 · 75%")
        expect(cobertura.get_by_role("progressbar",name="Calificación")).to_have_attribute("aria-valuenow","75")
        expect(cobertura.get_by_role("progressbar",name="Verificación")).to_have_attribute("aria-valuenow","75")
        actualizar_btn=saved.get_by_role("button",name="Actualizar revisión técnica")
        expect(actualizar_btn).to_be_visible()
        expect(actualizar_btn).to_be_enabled()
        state["uso"]["agotado"]=False
        state["revalidacion_selectiva_disponible"]=False

        # Policy migration reconciling a blocked symlink repo to pending aligns left & right counters.
        state["candidatos"][1]["seguridad"]={"estado":"pendiente","pruebas":[{"nombre":"Manifiesto npm","estado":"aviso","detalle":"Enlaces simbólicos internos omitidos."}]}
        state["dictamen_evidencias"].update(concluyentes=2,pendientes=2,bloqueados=0)
        state["puede_generar_recomendacion"]=True
        state["calificaciones_pendientes"]=[]
        state["recomendacion_ia"]={"estado":"desactualizada","origen":"controles","motivo":"Los diagnósticos cambiaron."}
        page.reload()
        expect(page.get_by_text("1 sin hallazgos · 1 con advertencias · 0 bloqueados · 2 pendientes",exact=True)).to_be_visible()
        expect(cobertura).to_contain_text("2 concluyentes · 2 pendientes")
        comparar_btn=page.get_by_role("button",name="Volver a comparar con IA")
        expect(comparar_btn).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        state["candidatos"][1]["seguridad"]={"estado":"bloqueado","pruebas":[]}
        state["dictamen_evidencias"].update(concluyentes=3,pendientes=1,bloqueados=0)
        state["puede_generar_recomendacion"]=False
        state.pop("recomendacion_ia",None)
        page.reload()

        expect(track.locator("li").nth(1)).to_have_class("om-r-paso is-listo")
        expect(track.locator("li").nth(2)).to_have_class("om-r-paso is-revision")
        expect(track.locator("li").nth(3)).to_have_class("om-r-paso is-revision")

        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        expect(page.get_by_role("list",name="Repositorios").locator(".om-r-carta")).to_have_count(4)
        expect(page.get_by_role("group",name="Filtrar repositorios")).to_have_count(0)
        expect(page.get_by_role("checkbox",name="Seleccionar fixture/blocked")).to_be_disabled()
        expect(page.get_by_role("checkbox",name="Seleccionar fixture/pending")).to_be_enabled()
        expect(page.get_by_role("checkbox",name="Seleccionar fixture/other")).to_be_enabled()
        expect(page.get_by_text("Seguridad con advertencias",exact=True)).to_be_visible()
        expect(page.get_by_text("Seleccionar con advertencia",exact=True)).to_have_count(0)
        expect(page.get_by_text("Falta un diagnóstico de seguridad concluyente.",exact=True)).to_be_visible()
        page.locator(".om-r-carta").filter(has=page.get_by_role("checkbox",name="Seleccionar fixture/base")).get_by_text("Ver evaluación técnica",exact=True).click()
        expect(page.get_by_role("dialog").get_by_text("Tablero de tareas",exact=True)).to_be_visible()
        expect(page.get_by_role("dialog").get_by_text("fixture/other",exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        page.keyboard.press("Escape")
        state["candidatos"][0]["commit"]="b"*40
        page.reload()
        expect(panel).to_contain_text("Sin registro de esta revisión")
        # A new recommendation must not expose the previous result or synthetic percentages.
        state["candidatos"][0]["commit"]="a"*40
        state.update(status="trabajando",etapa_orquestacion="recomendacion",recomendacion_ia={"estado":"alternativas","motivo":"Anterior"})
        state["resultado_ampliacion"]={"revisados":[{"repo":"fixture/base","aporte":True}]}
        state["events"].append(event("Tú","trabajando",{"recomendacion_progreso":{
            "fase":"exploracion","detalle":"Calificando repositorios · 2 de 3 · fixture/other"}}))
        page.reload()
        actual=page.get_by_role("region",name="Recomendación en curso")
        expect(actual).to_contain_text("Calificando el repositorio 2 de 3")
        expect(actual).to_contain_text("fixture/other")
        expect(actual).to_contain_text("1 de 3 revisados en esta ronda")
        expect(actual.get_by_role("progressbar",name="Revisión actual")).to_have_attribute("aria-valuenow","33")
        expect(actual.get_by_role("progressbar")).to_have_count(1)
        expect(actual.get_by_text("Por ahora, solo espera")).to_be_visible()
        expect(page.get_by_role("list",name="Repositorios")).to_have_count(0)
        expect(cobertura).not_to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        actual.locator("summary").first.click()
        expect(cobertura).to_be_visible()
        expect(panel).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        state["events"].append(event("Tú","trabajando",{"recomendacion_progreso":{"pagina":4,"total":4,"pct":73,"detalle":"Analizando bloque 4"}}))
        page.reload()
        expect(page.get_by_role("list",name="Repositorios")).to_have_count(0)
        barras=page.get_by_role("progressbar",name="Lectura del catálogo")
        expect(barras).to_have_count(1)
        for i in range(1):
            expect(barras.nth(i)).to_have_attribute("aria-valuenow","75")
        expect(actual.get_by_text("3 de 4 partes leídas",exact=True)).to_be_visible()
        expect(actual).to_contain_text("La IA terminó de calificar.")
        expect(page.get_by_text("Anterior",exact=True)).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        state["events"].append(event("Tú","trabajando",{"recomendacion_progreso":{"fase":"validacion","completados":4,"pagina":4,"total":4,"detalle":"Validando evidencias"}}))
        page.reload()
        expect(actual.get_by_text("Comprobando la recomendación",exact=True)).to_be_visible()
        expect(actual.get_by_text("Validando evidencias",exact=True)).to_be_visible()
        expect(barras).to_have_count(0)
        state.pop("recomendacion_ia")
        # Interrupted stage has recovery, and retry re-enters actual working stage.
        state.update(status="error",etapa_orquestacion="proteccion",proteccion_reintento=True,events=base+[event("Protección","trabajando",{"proteccion":active}),event("Protección","error")])
        page.reload()
        expect(page.get_by_text("La revisión se interrumpió.",exact=False)).to_be_visible()
        page.get_by_role("button",name="Reintentar revisión pendiente").click()
        expect(panel).to_be_visible()
        assert calls==["retry"]
        # Historical project with no new events cannot show green security approval.
        state.update(status="esperando_aprobacion",etapa_orquestacion=None,proteccion_reintento=False,revision_evidencias=None,events=base+[event("Tú","esperando")])
        page.reload()
        expect(page.get_by_text("Sin registro de esta revisión.",exact=False).first).to_be_visible()
        expect(track.locator("li").nth(3)).to_have_class("om-r-paso is-revision")
        print(f"{w}x{h}: eight steps, real-event scanner states, mixed result, blocked selection, retry, historical state and no overflow")
        page.close()
    b.close()
