"""Chromium UI regression with controlled protection API/SSE, not live provider calls."""
import json
from playwright.sync_api import sync_playwright,expect
BASE="http://localhost:5173"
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
        state["candidatos"][2]["calificacion"]={"estado":"pendiente"}
        state["candidatos"][3]["seguridad"]={"estado":"con_avisos","pruebas":[{"nombre":"GuardDog","estado":"aviso","detalle":"Indicios heurísticos de prueba; no confirman malware."}]}
        state["candidatos"][3]["sugerida"]=True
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
        expect(panel.locator("li").filter(has_text="GuardDog").first).to_be_visible()
        expect(panel.get_by_text("Analizando",exact=True).first).to_be_visible()
        expect(page.get_by_role("group",name="Filtrar repositorios")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        # Reload a mixed completed review; user can now choose, but blocked stays disabled.
        state.update(status="esperando_aprobacion",etapa_orquestacion=None,proteccion_reintento=True,events=base+[event("Protección","listo",{"proteccion":final}),event("Tú","esperando")])
        page.reload()
        expect(page.get_by_role("region",name="Diagnóstico de seguridad")).to_be_visible()
        expect(page.get_by_text("1 sin hallazgos · 1 con advertencias · 1 bloqueados · 1 pendientes · 0 fuera de la revisión inicial",exact=True)).to_be_visible()
        expect(track.locator("li").nth(3)).to_have_class("om-r-paso is-revision")
        page.get_by_role("button",name="Todos (4)").click()
        expect(page.get_by_role("checkbox",name="Seleccionar fixture/blocked")).to_be_disabled()
        expect(page.get_by_role("checkbox",name="Seleccionar fixture/pending")).to_be_enabled()
        expect(page.get_by_role("checkbox",name="Seleccionar fixture/other")).to_be_enabled()
        expect(page.get_by_text("Advertencia de GuardDog",exact=True)).to_be_visible()
        expect(page.get_by_text("Seleccionar con advertencia",exact=True)).to_have_count(0)
        expect(page.get_by_text("Sin calificar",exact=True)).to_be_visible()
        page.get_by_text("Conclusiones del Evaluador",exact=True).click()
        expect(page.get_by_text("Comparación de candidatos según requisitos",exact=True)).to_be_visible()
        page.locator(".om-r-carta").filter(has=page.get_by_role("checkbox",name="Seleccionar fixture/base")).get_by_text("Por qué",exact=True).click()
        expect(page.get_by_text("Cobertura de requisitos: Tablero de tareas",exact=True)).to_be_visible()
        expect(page.get_by_text("Posibles complementos: fixture/other",exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        # Interrupted stage has recovery, and retry re-enters actual working stage.
        state.update(status="error",etapa_orquestacion="proteccion",proteccion_reintento=True,events=base+[event("Protección","trabajando",{"proteccion":active}),event("Protección","error")])
        page.reload()
        expect(page.get_by_text("La revisión se interrumpió.",exact=False)).to_be_visible()
        page.get_by_role("button",name="Reintentar revisión pendiente").click()
        expect(panel).to_be_visible()
        assert calls==["retry"]
        # Historical project with no new events cannot show green security approval.
        state.update(status="esperando_aprobacion",etapa_orquestacion=None,proteccion_reintento=False,events=base+[event("Tú","esperando")])
        page.reload()
        expect(page.get_by_text("Sin registro de esta revisión.",exact=False).first).to_be_visible()
        expect(track.locator("li").nth(3)).to_have_class("om-r-paso is-revision")
        print(f"{w}x{h}: eight steps, real-event scanner states, mixed result, blocked selection, retry, historical state and no overflow")
        page.close()
    b.close()
