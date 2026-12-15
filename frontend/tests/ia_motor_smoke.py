"""Motor selector and identity card with controlled metadata; no account login."""
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    try:
        browser=p.chromium.launch()
    except Exception:
        browser=p.chromium.launch(channel="chrome")
    for width,height in [(1440,900),(390,844)]:
        page=browser.new_page(viewport={"width":width,"height":height})
        state={"connected":True,"deleted":False}
        page.route("**/api/conexiones",lambda r:r.fulfill(json=[{"id":"codex","nombre":"Codex (ChatGPT)","instalado":True,"disponible":True,"conectado":state["connected"],"compatible":True,"login_publico":True}]))
        page.route("**/api/conexiones/api-key",lambda r:r.fulfill(json=[{"id":"openai","nombre":"OpenAI","modelo":"test-model","conectado":True,"recordar":True}]))
        page.route("**/api/conexiones/codex/identidad",lambda r:r.fulfill(json={"correo":"test@example.com","workspace":"Equipo de prueba","plan":"pro","tipo":"chatgpt","directorio":"Carpeta aislada de la sesión de OpenMeld","conectado":True}))
        def borrar(r):
            state.update(connected=False,deleted=True)
            r.fulfill(json={"ok":True})
        page.route("**/api/conexiones/codex",borrar)
        page.route("**/api/conexiones/codex/iniciar",lambda r:r.fulfill(json={"terminal":True}))
        page.goto("http://localhost:5173/inicio")
        page.get_by_role("button",name="Motor de IA: Elegir IA").click()
        dialog=page.get_by_role("dialog",name="Motor de IA",exact=True)
        expect(dialog.get_by_text("Sin modelo de IA",exact=True)).to_be_visible()
        dialog.get_by_role("button",name="Codex (ChatGPT) CLI Elegir").click()
        expect(dialog.get_by_text("test@example.com",exact=True)).to_be_visible()
        expect(dialog.get_by_text("Equipo de prueba",exact=True)).to_be_visible()
        assert dialog.evaluate("(el)=>el.scrollWidth <= el.clientWidth+1")
        dialog.get_by_role("button",name="Cambiar cuenta",exact=True).click()
        expect(dialog.get_by_text("Se cerrará la sesión",exact=False)).to_be_visible()
        dialog.get_by_role("button",name="Cancelar",exact=True).click()
        assert not state["deleted"]
        dialog.get_by_role("button",name="OpenAI API Key Elegir").click()
        expect(dialog.locator("dd").filter(has_text="test-model")).to_be_visible()
        expect(dialog.get_by_text("test@example.com",exact=True)).not_to_be_visible()
        dialog.get_by_role("button",name="Codex (ChatGPT) CLI Elegir").click()
        expect(dialog.get_by_text("test@example.com",exact=True)).to_be_visible()
        dialog.get_by_role("button",name="Cambiar cuenta",exact=True).click()
        dialog.get_by_role("button",name="Continuar",exact=True).click()
        expect(page.get_by_role("dialog",name="Configurar IA",exact=True).get_by_text("Se abrió la terminal oficial",exact=False)).to_be_visible()
        assert state["deleted"]
        page.close()
        print(f"{width}x{height}: selector, account metadata, API model, confirmation and switch OK")
    browser.close()
