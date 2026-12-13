"""History UI and actual resume navigation without model calls."""
from playwright.sync_api import sync_playwright, expect
BASE="http://localhost:5173"
with sync_playwright() as p:
    try:b=p.chromium.launch()
    except Exception:b=p.chromium.launch(channel="chrome")
    for w,h in [(1440,900),(390,844)]:
        page=b.new_page(viewport={"width":w,"height":h})
        rows=[{"id":"fixture-travel","descripcion":"Web para agencia de viajes","status":"error","puede_retomar_entrevista":True,"actualizado":"2026-12-13T12:00:00Z"},
              {"id":"fixture-tasks","nombre":"Tablero","descripcion":"Organizar tareas","status":"listo","actualizado":"2026-12-12T12:00:00Z"}]
        state={"fail":False,"rows":rows}
        def history(r):
            assert r.request.headers.get("x-sesion")
            if state["fail"]:r.fulfill(status=503,json={"detail":"fixture"})
            else:r.fulfill(json=state["rows"])
        page.route("**/api/projects",history)
        page.route("**/api/projects/fixture-travel",lambda r:r.fulfill(json={"id":"fixture-travel","descripcion":"Web para agencia de viajes","status":"error","events":[],"puede_retomar_entrevista":True,"uso":{"entrada":0,"salida":0,"llamadas":0,"tope":80000,"agotado":False},"entrega":False}))
        page.route("**/api/projects/fixture-travel/events",lambda r:r.fulfill(content_type="text/event-stream",body='event: fin\ndata: {}\n\n'))
        page.goto(BASE+"/inicio")
        expect(page.get_by_role("link",name="Continuar último proyecto Web para agencia de viajes")).to_be_visible()
        toggle=page.get_by_role("button",name="Historial de proyectos")
        toggle.focus();page.keyboard.press("Enter")
        expect(toggle).to_have_attribute("aria-expanded","true")
        expect(page.get_by_text("Entrevista por retomar",exact=False)).to_be_visible()
        expect(page.get_by_role("link",name="Ver proyecto: Tablero")).to_be_visible()
        search=page.get_by_role("textbox",name="Buscar en tus proyectos")
        search.fill("tablero")
        expect(page.get_by_role("link",name="Abrir proyecto: Web para agencia de viajes")).to_have_count(0)
        search.fill("zzzz")
        expect(page.get_by_text("No encontramos proyectos con ese texto.")).to_be_visible()
        search.fill("")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.get_by_role("link",name="Abrir proyecto: Web para agencia de viajes").click()
        expect(page.get_by_role("button",name="Retomar entrevista")).to_be_visible()
        page.get_by_role("link",name="Volver al inicio").click()
        expect(page.get_by_role("button",name="Historial de proyectos")).to_be_visible()
        state.update(fail=True)
        page.get_by_role("button",name="Historial de proyectos").click()
        page.get_by_role("button",name="Actualizar").click()
        expect(page.get_by_text("No pudimos cargar tu historial. Intenta de nuevo.")).to_be_visible()
        state.update(fail=False,rows=[])
        page.get_by_role("button",name="Actualizar").click()
        expect(page.get_by_text("Todavía no hay proyectos en esta sesión.",exact=False)).to_be_visible()
        print(f"{w}x{h}: history, keyboard, search, resume navigation, empty and error recovery OK")
        page.close()
    b.close()
