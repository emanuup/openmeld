"""Verify connection state transitions without touching real accounts."""
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    try:
        browser = p.chromium.launch()
    except Exception:
        browser = p.chromium.launch(channel="chrome")
    page = browser.new_page()
    state = {"connected": False}
    def catalogue(route):
        route.fulfill(json=[
            {"id":"gemini","nombre":"Gemini CLI","instalado":False,"disponible":False,"conectado":False,"compatible":False,"proximamente":False},
            {"id":"codex","nombre":"Codex (ChatGPT)","instalado":True,"disponible":True,"conectado":state["connected"],"compatible":True,"login_publico":True},
            {"id":"claude","nombre":"Claude Code","instalado":True,"disponible":False,"conectado":False,"proximamente":True},
        ])
    page.route("**/api/conexiones", catalogue)
    page.route("**/api/conexiones/codex", lambda route: (state.update(connected=False), route.fulfill(json={"ok":True})))
    page.goto("http://localhost:5173/inicio")
    page.get_by_role("button",name="Configurar IA",exact=True).click()
    dialog=page.get_by_role("dialog",name="Configurar IA")
    dialog.get_by_role("button",name="CLI",exact=True).click()
    section=dialog.get_by_role("region",name="Proveedores CLI")
    expect(section.locator('svg[aria-label="Cuenta sin conectar"]')).to_have_count(3)
    expect(section.locator('p.font-medium').first).to_have_text("Codex (ChatGPT)")
    state["connected"]=True
    dialog.get_by_role("button",name="Actualizar conexiones").click()
    expect(section.locator('svg[aria-label="Cuenta conectada"]')).to_have_count(1)
    expect(section.get_by_text("Instalada · Cuenta conectada",exact=True)).to_be_visible()
    section.get_by_role("button",name="Elegir",exact=True).click()
    expect(section.get_by_role("button",name="Elegido",exact=True)).to_be_visible()
    section.get_by_role("button",name="Desconectar",exact=True).click()
    expect(section.locator('svg[aria-label="Cuenta conectada"]')).to_have_count(0)
    expect(section.locator('svg[aria-label="Cuenta sin conectar"]')).to_have_count(3)
    print("Verified: installed first, open lock only when connected, selection and closed lock after disconnect.")
    browser.close()
