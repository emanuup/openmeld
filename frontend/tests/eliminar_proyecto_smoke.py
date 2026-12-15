"""Deletion controls using mock projects, never real user data."""
from playwright.sync_api import sync_playwright,expect
BASE="http://localhost:5173"
with sync_playwright() as pw:
    try:b=pw.chromium.launch()
    except Exception:b=pw.chromium.launch(channel="chrome")
    for w,h in [(1440,900),(390,844)]:
        page=b.new_page(viewport={"width":w,"height":h})
        rows=[{"id":"fixture-delete","descripcion":"Proyecto de prueba","status":"entrevista"},
              {"id":"fixture-active","descripcion":"Proyecto en proceso","status":"trabajando"}]
        state={"calls":0,"fail":True}
        page.route("**/api/projects",lambda r:r.fulfill(json=rows))
        def delete(r):
            assert r.request.method=="DELETE" and r.request.headers.get("x-sesion")
            state["calls"]+=1
            if state["fail"]:r.fulfill(status=503,json={"detail":"Borrado incompleto"})
            else:
                rows.pop(0);r.fulfill(json={"ok":True})
        page.route("**/api/projects/fixture-delete",delete)
        page.goto(BASE+"/inicio")
        page.get_by_role("button",name="Historial de proyectos").click()
        action=page.get_by_role("button",name="Eliminar proyecto: Proyecto de prueba")
        expect(action).to_be_enabled()
        expect(page.get_by_role("button",name="Eliminar proyecto: Proyecto en proceso")).to_be_disabled()
        action.click()
        dialog=page.get_by_role("dialog",name="¿Eliminar este proyecto?")
        expect(dialog).to_be_visible()
        dialog.get_by_role("button",name="Cancelar").click()
        assert state["calls"]==0
        expect(action).to_be_focused()
        action.click()
        dialog.get_by_role("button",name="Eliminar definitivamente").click()
        expect(dialog.get_by_role("alert")).to_contain_text("Borrado incompleto")
        expect(action).to_have_count(1)
        state["fail"]=False
        dialog.get_by_role("button",name="Eliminar definitivamente").click()
        expect(dialog).to_have_count(0)
        expect(action).to_have_count(0)
        expect(page.get_by_role("status")).to_contain_text("Proyecto eliminado")
        expect(page.get_by_role("link",name="Continuar último proyecto Proyecto en proceso")).to_be_visible()
        page.reload();page.get_by_role("button",name="Historial de proyectos").click()
        expect(action).to_have_count(0)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert state["calls"]==2
        print(f"{w}x{h}: confirm, cancel, failed deletion retry, refresh and remaining project OK")
        page.close()
    b.close()
