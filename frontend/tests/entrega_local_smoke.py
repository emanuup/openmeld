"""Real browser UI, mocked API and runtime state; no user project changes."""
from playwright.sync_api import sync_playwright,expect
BASE="http://localhost:5173"
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for w,h in [(1440,900),(390,844)]:
        ctx=b.new_context(viewport={"width":w,"height":h},permissions=["clipboard-read","clipboard-write"])
        page=ctx.new_page()
        pid="fixture-delivery-ui"
        path=r"C:\Users\Fixture\.openmeld\workspace\projects\fixture\entregas\abcdefgh12345678"
        state={"id":pid,"descripcion":"Panel integrado","status":"listo","events":[],"uso":{"entrada":100,"salida":50,"llamadas":2,"tope":80000,"agotado":False},
            "entrega":True,"carpeta_disponible":True,"runtime_version":"a"*16,"resultado_funcional":"verificado","veredicto":"funciona",
            "proveedor_ia":"codex","modelo_ia":"fixture","aceptacion":[{"criterio":"Guardar dato","estado":"verificada"}]}
        runtime={"estado":"activo","url":"http://127.0.0.1:54321"}
        calls=[]
        def action(r):
            url=r.request.url
            if url.endswith("/folder/open"):calls.append("open");r.fulfill(json={"ok":True})
            elif url.endswith("/folder"):r.fulfill(json={"ruta":path})
            elif url.endswith("/runtime/start"):
                calls.append("start");runtime.update(estado="activo",url="http://127.0.0.1:54322");r.fulfill(json=runtime)
            elif url.endswith("/runtime/stop"):
                calls.append("stop");runtime.clear();runtime.update(estado="detenido");r.fulfill(json=runtime)
            elif url.endswith("/runtime"):r.fulfill(json=runtime)
            else:raise AssertionError(url)
        page.route("**/api/projects/"+pid,lambda r:r.fulfill(json=state))
        page.route("**/api/projects/"+pid+"/events",lambda r:r.fulfill(content_type="text/event-stream",body='event: fin\ndata: {}\n\n'))
        for suffix in ("folder","folder/open","runtime","runtime/start","runtime/stop"):
            page.route("**/api/projects/"+pid+"/"+suffix,action)
        page.goto(BASE+"/proyecto/"+pid)
        link=page.get_by_role("link",name="Probar mi aplicación")
        expect(link).to_have_attribute("href","http://127.0.0.1:54321")
        page.get_by_role("button",name="Ver ubicación").click()
        expect(page.get_by_text(path,exact=True)).to_be_visible()
        page.get_by_role("button",name="Abrir carpeta").click()
        expect(page.get_by_role("button",name="Abrir carpeta")).to_be_enabled()
        assert "open" in calls
        page.get_by_role("button",name="Copiar ruta").click()
        expect(page.get_by_text("Ruta copiada.",exact=True)).to_be_visible()
        assert page.evaluate("navigator.clipboard.readText()")==path
        page.get_by_role("button",name="Detener aplicación").click()
        expect(page.get_by_role("button",name="Iniciar aplicación")).to_be_enabled()
        expect(link).to_have_count(0)
        page.get_by_role("button",name="Iniciar aplicación").click()
        expect(link).to_have_attribute("href","http://127.0.0.1:54322")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert calls==["open","stop","start"],calls
        print(f"{w}x{h}: link, folder, clipboard, stop/start and no overflow")
        ctx.close()
    b.close()
