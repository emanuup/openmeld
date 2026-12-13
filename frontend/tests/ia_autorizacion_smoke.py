"""Shared authorization UI for terminal and URL-based providers; no real login."""
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    try:
        browser=p.chromium.launch()
    except Exception:
        browser=p.chromium.launch(channel="chrome")
    for proveedor, nombre, terminal in [("codex","Codex (ChatGPT)",True),("gemini","Gemini CLI",False),("cursor","Cursor",False)]:
        page=browser.new_page(viewport={"width":390,"height":844})
        state={"estado":"pendiente","starts":0,"checks":0}
        def catalogo(r):
            r.fulfill(json=[{"id":proveedor,"nombre":nombre,"instalado":True,"disponible":True,"conectado":state["estado"]=="conectado","compatible":True,"login_publico":True}])
        def iniciar(r):
            state["starts"]+=1
            r.fulfill(json={"terminal":True} if terminal else {"url":"https://example.com/authorize","pide_codigo":False})
        def comprobar(r):
            state["checks"]+=1
            r.fulfill(json={"estado":state["estado"],"mensaje":"Error de prueba" if state["estado"]=="error" else "Terminal terminada" if state["estado"]=="finalizado" else None})
        page.route("**/api/conexiones",catalogo)
        page.route("**/api/conexiones/api-key",lambda r:r.fulfill(json=[]))
        page.route(f"**/api/conexiones/{proveedor}/iniciar",iniciar)
        page.route(f"**/api/conexiones/{proveedor}/estado",comprobar)
        page.goto("http://localhost:5173/inicio")
        page.get_by_role("button",name="Configurar IA",exact=True).click()
        dialog=page.get_by_role("dialog",name="Configurar IA")
        dialog.get_by_role("button",name="CLI",exact=True).click()
        dialog.get_by_role("button",name="Configurar",exact=True).click()
        dialog.get_by_role("button",name="Conectar y comprobar",exact=True).click()
        auth=dialog.get_by_role("region",name="Autorización")
        expect(auth.get_by_role("list",name="Pasos de autorización")).to_be_visible()
        if terminal:
            expect(auth.get_by_text("Proceso de autorización iniciado",exact=True)).to_be_visible()
        else:
            expect(auth.get_by_role("button",name="Abrir autorización",exact=True)).to_be_visible()
        auth.get_by_role("button",name="Comprobar conexión",exact=True).click()
        expect(auth.get_by_text("Aún no se ha confirmado",exact=False)).to_be_visible()
        state["estado"]="error"
        auth.get_by_role("button",name="Comprobar conexión",exact=True).click()
        expect(auth.get_by_text("Error de prueba",exact=True)).to_be_visible()
        auth.get_by_role("button",name="Reintentar autorización",exact=True).click()
        expect(auth.get_by_role("list",name="Pasos de autorización")).to_be_visible()
        assert state["starts"]==2
        state["estado"]="finalizado"
        auth.get_by_role("button",name="Comprobar conexión",exact=True).click()
        expect(auth.get_by_text("Autorización sin confirmar",exact=True)).to_be_visible()
        state["estado"]="conectado"
        auth.get_by_role("button",name="Comprobar conexión",exact=True).click()
        expect(dialog.get_by_role("button",name="Elegido",exact=True)).to_be_visible()
        assert dialog.evaluate("(el)=>el.scrollWidth <= el.clientWidth+1")
        page.close()
        print(f"{proveedor}: shared steps, pending, error, retry, terminal completion, verified connection OK")
    browser.close()
