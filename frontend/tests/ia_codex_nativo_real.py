"""Live account reuse, consent and revocation; no inference or credential access."""
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    try:
        browser=p.chromium.launch()
    except Exception:
        browser=p.chromium.launch(channel="chrome")
    page=browser.new_page(viewport={"width":1440,"height":900})
    page.goto("http://127.0.0.1:8000/inicio")
    sid=page.evaluate("localStorage.getItem('openforge_sesion')")
    try:
        page.get_by_role("button",name="Configurar IA",exact=True).click()
        dialog=page.get_by_role("dialog",name="Configurar IA")
        dialog.get_by_role("button",name="CLI",exact=True).click()
        section=dialog.get_by_role("region",name="Proveedores CLI")
        section.get_by_role("textbox",name="Buscar proveedor CLI").fill("Codex")
        expect(section.get_by_text("Instalada · Lista para conectar",exact=True)).to_be_visible()
        section.get_by_role("button",name="Configurar",exact=True).click()
        with page.expect_response(lambda r: "/api/conexiones/codex/iniciar" in r.url,timeout=25000) as response:
            section.get_by_role("button",name="Conectar y comprobar",exact=True).click()
        result=response.value.json()
        assert response.value.ok and result.get("conectado") is True, "Native connection was not confirmed"
        assert not result.get("terminal"), "Duplicate login"
        expect(section.get_by_role("button",name="Elegido",exact=True)).to_be_visible(timeout=25000)
        dialog.get_by_role("button",name="Listo",exact=True).click()
        page.get_by_role("button",name="Motor de IA: Codex (ChatGPT)").click()
        motor=page.get_by_role("dialog",name="Motor de IA")
        expect(motor.get_by_text("CLI · Cuenta local compartida",exact=True)).to_be_visible(timeout=25000)
        expect(motor.get_by_text("Verificado por Codex app-server",exact=True)).to_be_visible(timeout=45000)
        assert motor.locator("dd").filter(has_text="@").count()==1
        motor.get_by_role("button",name="Desconectar",exact=True).click()
        expect(motor.get_by_text("Sin modelo de IA",exact=True)).to_be_visible(timeout=25000)
        print("Codex LIVE: reused existing account, no duplicate login, verified identity, disconnected OpenMeld only; no inference.")
    finally:
        if sid:
            page.request.delete("http://127.0.0.1:8000/api/conexiones/codex",headers={"X-Sesion":sid},timeout=15000)
        browser.close()
