"""Two result views, honest labels, and blocked actions. No real repository execution."""
from playwright.sync_api import sync_playwright, expect
BASE="http://localhost:5173"
def c(name, suggested=False, status="pendiente", excluded=False):
    return {"repo":"fixture/"+name,"url":"https://github.com/fixture/"+name,
        "descripcion":"Fixture "+name,"estrellas":10,"licencia":"MIT","licencia_veredicto":"aprobada",
        "ultimo_cambio":"2026-12-01","constructor":"Vite","riesgos":[],
        "criterios":[{"nombre":"Licencia","ok":True,"detalle":"Conservar avisos"}],"puntos":90,
        "excluido":excluded,"razon_exclusion":"Hallazgo detectado" if excluded else None,
        "verificada":False,"recomendado":suggested,"sugerida":suggested,"pertinente":suggested,
        "seguridad":{"estado":status,"pruebas":[]},"autenticacion":{"sso":"indicios" if suggested else "pendiente",
          "api":"indicios" if suggested else "pendiente","evidencia_sso":[],"evidencia_api":[]}}
with sync_playwright() as p:
    try: browser=p.chromium.launch()
    except Exception: browser=p.chromium.launch(channel="chrome")
    for w,h in [(1440,900),(390,844)]:
        page=browser.new_page(viewport={"width":w,"height":h})
        state={"id":"fixture-repos","descripcion":"Tablero web","status":"esperando_aprobacion","events":[],
               "uso":{"entrada":0,"salida":0,"llamadas":0,"tope":80000,"agotado":False},"entrega":False,
               "candidatos":[c("recomendado",True,"sin_hallazgos"),c("manual"),c("bloqueado",False,"bloqueado",True)],
               "recomendado":"fixture/recomendado"}
        page.route("**/api/projects/fixture-repos/events",lambda r:r.fulfill(content_type="text/event-stream",body='event: fin\ndata: {}\n\n'))
        page.route("**/api/projects/fixture-repos",lambda r:r.fulfill(json=state))
        page.goto(BASE+"/proyecto/fixture-repos")
        expect(page.get_by_role("button",name="Sugerencias (1)")).to_have_attribute("aria-pressed","true")
        expect(page.get_by_text("Fixture manual",exact=True)).to_have_count(0)
        expect(page.get_by_text("SSO: Indicios",exact=True)).to_be_visible()
        expect(page.get_by_text("API auth: Indicios",exact=True)).to_be_visible()
        page.get_by_role("button",name="Todos (3)").click()
        expect(page.get_by_text("Fixture manual",exact=True)).to_be_visible()
        expect(page.get_by_role("checkbox",name="Seleccionar fixture/bloqueado")).to_be_disabled()
        expect(page.get_by_role("checkbox",name="Seleccionar fixture/manual")).to_be_enabled()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        state.update(candidatos=[c("manual")],recomendado=None)
        page.reload()
        expect(page.get_by_text("No hay sugerencias con revisión completa.",exact=False)).to_be_visible()
        page.get_by_role("button",name="Todos (1)").click()
        expect(page.get_by_role("checkbox",name="Seleccionar fixture/manual")).to_be_enabled()
        print(f"{w}x{h}: filtered results, empty suggestions, pending and blocked states OK")
        page.close()
    browser.close()
