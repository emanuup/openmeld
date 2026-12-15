"""Live local browser connection: no model prompt, no real project creation.

Uses a fresh browser session and removes only its OpenMeld permission at end.
Requires a locally authorized Antigravity account; otherwise no login is forced.
"""
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    try:
        browser=p.chromium.launch()
    except Exception:
        browser=p.chromium.launch(channel="chrome")
    page=browser.new_page(viewport={"width":1440,"height":900})
    page.goto("http://127.0.0.1:8000/inicio")
    page.get_by_role("button",name="Configurar IA",exact=True).click()
    dialog=page.get_by_role("dialog",name="Configurar IA")
    dialog.get_by_role("button",name="CLI",exact=True).click()
    section=dialog.get_by_role("region",name="Proveedores CLI")
    section.get_by_role("textbox",name="Buscar proveedor CLI").fill("Antigravity")
    expect(section.get_by_text("Instalada · Lista para conectar",exact=True)).to_be_visible()
    section.get_by_role("button",name="Configurar",exact=True).click()
    expect(section.get_by_text("Windows puede compartir",exact=False)).to_be_visible()
    with page.expect_response(lambda r: "/api/conexiones/antigravity/iniciar" in r.url, timeout=20000) as response:
        section.get_by_role("button",name="Conectar y comprobar",exact=True).click()
    result=response.value.json()
    try:
        assert response.value.ok and result.get("conectado") is True, "Native account not confirmed; requires manual authorization"
        expect(section.get_by_role("button",name="Elegido",exact=True)).to_be_visible(timeout=20000)
        expect(section.locator('svg[aria-label="Cuenta conectada"]')).to_have_count(1)
        dialog.get_by_role("button",name="Listo",exact=True).click()
        expect(page.get_by_role("button",name="Motor de IA: Google Antigravity CLI")).to_be_visible()
        page.get_by_role("button",name="Motor de IA: Google Antigravity CLI").click()
        motor=page.get_by_role("dialog",name="Motor de IA")
        expect(motor.get_by_text("Utiliza la cuenta de Antigravity de Windows.",exact=False)).to_be_visible()
        expect(motor.get_by_text("Verificado por Antigravity statusLine",exact=True)).to_be_visible(timeout=40000)
        assert motor.locator("dd").filter(has_text="@").count() == 1, "Expected exactly one verified email"
        expect(motor.get_by_text("Organización no informada por la CLI",exact=True)).to_be_visible()
        motor.get_by_role("button",name="Desconectar",exact=True).click()
        expect(motor.get_by_text("Sin modelo de IA",exact=True)).to_be_visible()
        print("Antigravity: LIVE API, existing native auth, connect, open lock, selected motor, disconnect OK; no inference.")
    finally:
        # Only the diagnostic OpenMeld session; never invoke agy logout.
        page.evaluate("""async () => {const sid=localStorage.getItem('openforge_sesion'); if(sid) await fetch('/api/conexiones/antigravity',{method:'DELETE',headers:{'X-Sesion':sid}});}""")
        browser.close()
