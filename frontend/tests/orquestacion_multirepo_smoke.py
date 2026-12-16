"""Multi-select and orchestration UI with backend fixtures, no provider calls."""
from playwright.sync_api import sync_playwright,expect
BASE="http://localhost:5173"
def cand(name,suggested=True,excluded=False):
    return {"repo":"fixture/"+name,"url":"https://github.com/fixture/"+name,"descripcion":name,
        "estrellas":10,"licencia":"MIT","licencia_veredicto":"aprobada","ultimo_cambio":"2026-12-01",
        "constructor":"Vite","riesgos":[],"criterios":[],"puntos":90,"excluido":excluded,
        "razon_exclusion":"Bloqueado" if excluded else None,"verificada":False,
        "calificacion":{"estado":"evaluada","puntos":75},"recomendado":suggested,"sugerida":suggested,"pertinente":suggested,
        "seguridad":{"estado":"bloqueado" if excluded else "sin_hallazgos","pruebas":[]}}
with sync_playwright() as pw:
    try:b=pw.chromium.launch()
    except Exception:b=pw.chromium.launch(channel="chrome")
    for w,h in [(1440,900),(390,844)]:
        page=b.new_page(viewport={"width":w,"height":h})
        candidates=[cand("base"),cand("widget",False),cand("blocked",False,True)]
        state={"id":"fixture-orq","descripcion":"Una web integrada","status":"esperando_aprobacion",
               "events":[],"uso":{"entrada":100,"salida":20,"llamadas":2,"tope":80000,"agotado":False},
               "entrega":False,"proveedor_ia":"codex","modelo_ia":"fixture","candidatos":candidates,
               "seleccion":[],"fuentes_admisibles_recomendacion":["fixture/base","fixture/widget"],"recomendado":"fixture/base"}
        calls=[]
        def action(r):
            url=r.request.url
            body=r.request.post_data_json if r.request.method in ("PUT","POST") else None
            if url.endswith("/selection"):
                state.update(seleccion=body["repos"],status="esperando_aprobacion",plan_integracion=None)
            elif url.endswith("/orchestration"):state.update(status="orquestacion")
            elif url.endswith("/plan"):
                calls.append(body)
                assert body["ciclos"] is None and body["roles"]=={}
                state.update(status="orquestacion",plan_integracion={"version":"a"*16,"aprobado":False,
                    "esquema":2,"ciclos":None,"alcance":"Componente web autónomo; SSO/API no verificados",
                    "historias":[{"id":"H001","criterio":"Componente visible","repos":["fixture/base"],"enfoque":"Mostrar el componente",
                      "archivos":["src/main.js"],"depende":[],"comprobacion":{"tipo":"recorrido","texto":"","boton":"","pasos":[{"accion":"ausente","rol":"texto","nombre":"Bienvenido","valor":""},{"accion":"pulsar","rol":"button","nombre":"Abrir","valor":""},{"accion":"visible","rol":"texto","nombre":"Bienvenido","valor":""}]},
                      "tipo":"ajustar","modelo":{"proveedor":"codex","modelo":"fixture"},"estado":"pendiente","intentos":0},
                      {"id":"H002","criterio":"Persistencia de datos","repos":[],"enfoque":"Revisión específica necesaria","archivos":[],
                      "depende":["H001"],"comprobacion":None,"tipo":"comprobar","modelo":{"proveedor":"codex","modelo":"fixture"},"estado":"pendiente","intentos":0}],
                    "bloqueos":[],"criterios":["Componente visible"],
                    "componentes":[{"repo":repo,"commit":"a"*40,"licencia":"MIT","seguridad":{"estado":"sin_hallazgos"}} for repo in state["seleccion"]],
                    "tareas":[{"id":"adaptar","titulo":"Adaptar la base","depende":[],"rol":"ejecutores","prueba":"Verificar","estado":"pendiente"}],
                    "propuesta":{"resumen":"Plan de prueba","cobertura":[],"pendientes":[]},"roles":{}})
            elif url.endswith("/confirm-plan"):
                assert body["version"]=="a"*16
                calls.append(body)
                state.update(status="pausado",etapa_orquestacion="construccion")
                state["plan_integracion"]["aprobado"]=True
            else: raise AssertionError(url)
            r.fulfill(json={"ok":True})
        page.route("**/api/projects/fixture-orq/events",lambda r:r.fulfill(content_type="text/event-stream",body='event: fin\ndata: {}\n\n'))
        page.route("**/api/projects/fixture-orq",lambda r:r.fulfill(json=state))
        for route in ("selection","orchestration","plan","confirm-plan"):
            page.route("**/api/projects/fixture-orq/"+route,action)
        page.goto(BASE+"/proyecto/fixture-orq")
        first=page.get_by_role("checkbox",name="Seleccionar fixture/base")
        expect(first).to_be_enabled()
        first.click();expect(first).to_be_checked()
        blocked=page.get_by_role("checkbox",name="Seleccionar fixture/blocked")
        expect(blocked).to_be_enabled()
        blocked.click();expect(blocked).to_be_checked()
        second=page.get_by_role("checkbox",name="Seleccionar fixture/widget")
        second.click();expect(second).to_be_checked()
        expect(blocked).to_be_checked()
        page.reload();expect(first).to_be_checked()
        expect(second).to_be_checked()
        expect(blocked).to_be_checked()
        selected=page.get_by_role("region",name="Tu selección")
        if w<900:selected.get_by_role("button",name="Tu selecci\u00f3n (3)").click()
        expect(selected.get_by_role("listitem")).to_have_count(3)
        selected.get_by_role("listitem").filter(has_text="fixture/widget").get_by_role("button",name="Hacer base").click()
        expect(selected.get_by_role("listitem").first).to_contain_text("fixture/widget")
        selected.get_by_role("listitem").filter(has_text="fixture/base").get_by_role("button",name="Hacer base").click()
        expect(selected.get_by_role("listitem").first).to_contain_text("fixture/base")
        page.get_by_role("button",name="Continuar a Orquestación").click()
        expect(page.get_by_role("heading",name="Orquestación",exact=True)).to_be_visible()
        expect(page.get_by_role("button",name="Automática")).to_have_attribute("aria-pressed","true")
        page.get_by_role("button",name="Personalizada").click()
        expect(page.get_by_text("Planificador",exact=True).first).to_be_visible()
        page.get_by_role("button",name="Automática").click()
        page.get_by_role("button",name="Preparar plan").click()
        expect(page.get_by_role("heading",name="Plan de integración")).to_be_visible()
        expect(page.get_by_role("heading",name="Lo que vamos a comprobar")).to_be_visible()
        expect(page.get_by_text("Revisión necesaria",exact=True)).to_be_visible()
        page.locator("summary").filter(has_text="Componente visible").first.click()
        expect(page.get_by_text("Archivos autorizados: src/main.js")).to_be_visible()
        expect(page.get_by_text("pulsar · Abrir",exact=True)).to_be_visible()
        confirm=page.get_by_role("button",name="Confirmar plan y construir")
        expect(confirm).to_be_enabled()
        page.get_by_role("textbox",name="¿Quieres ajustar el plan?").fill("Ajustar")
        expect(confirm).to_be_disabled()
        page.reload();expect(confirm).to_be_enabled()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        confirm.click()
        expect(page.get_by_role("button",name="Retomar construcción")).to_be_visible()
        assert len(calls)==2
        state.update(status="listo",resultado_funcional="revision",entrega=False,
                     aceptacion=[{"criterio":"Componente visible","estado":"verificada","pasos":[{"paso":1,"accion":"visible","nombre":"Bienvenido","estado":"ok"}],"e2e":{"suite":"fixture-suite","casos":[{"escenario":"abrir componente","estado":"ok","pasos":[{"paso":1,"accion":"visible","nombre":"Bienvenido","estado":"ok"}]}]},"exploracion":{"estado":"explorada","detalle":"Prueba adicional","pasos":[{"accion":"pulsar","nombre":"Abrir","estado":"ok"}]}},{"criterio":"Persistencia de datos","estado":"pendiente_revision"}])
        state["plan_integracion"]["historias"][0]["estado"]="verificada"
        state["plan_integracion"]["historias"][1]["estado"]="pendiente_revision"
        page.reload()
        expect(page.get_by_text("Vista previa para revisión",exact=True)).to_be_visible()
        expect(page.get_by_text("1 de 2 comprobados")).to_be_visible()
        page.locator("summary").filter(has_text="Componente visible").first.click()
        expect(page.get_by_text("Recorrido de aceptación",exact=True)).to_be_visible()
        expect(page.get_by_text("Pruebas funcionales E2E",exact=True)).to_be_visible()
        expect(page.get_by_text("abrir componente — Superada (1 pasos ejecutados)",exact=True)).to_be_visible()
        expect(page.get_by_text("Exploración del Tester",exact=True)).to_be_visible()
        expect(page.get_by_role("button",name="Descargar código fuente")).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("button",name="Revisar plan",exact=True).click()
        expect(first).to_be_checked()
        print(f"{w}x{h}: selection, V2 criteria and scope, approval, pause, partial preview and replan OK")
        page.close()
    b.close()
