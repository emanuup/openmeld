"""Check project-to-home navigation without real project creation."""
from playwright.sync_api import sync_playwright, expect

BASE = "http://127.0.0.1:8765"
PROJECT = {"id": "test-volver", "descripcion": "Quiero una pagina de cafe", "modo": "personal", "status": "entrevista", "events": [], "preguntas": [], "uso": {"entrada": 0, "salida": 0, "llamadas": 0, "tope": 80000, "agotado": False}, "entrega": False}

with sync_playwright() as p:
    try:
        browser = p.chromium.launch()
    except Exception:
        browser = p.chromium.launch(channel="chrome")
    for width, height in [(1440, 900), (390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        page.route("**/api/projects/test-volver/events", lambda route: route.fulfill(content_type="text/event-stream", body='event: fin\ndata: {"status":"entrevista"}\n\n'))
        page.route("**/api/projects/test-volver", lambda route: route.fulfill(json=PROJECT))
        page.route("**/api/conexiones", lambda route: route.fulfill(json=[]))
        page.route("**/api/health", lambda route: route.fulfill(json={"ia": {"modo_prueba": True, "proveedores": []}}))
        page.goto(BASE + "/proyecto/test-volver")
        expect(page.get_by_role("heading", level=1)).to_have_text("Cuéntanos un poco más")
        link = page.get_by_role("link", name="Volver al inicio")
        expect(link).to_be_visible()
        link.focus()
        expect(link).to_be_focused()
        page.keyboard.press("Enter")
        expect(page).to_have_url(BASE + "/inicio")
        expect(page.get_by_role("textbox", name="Describe tu idea")).to_have_value(PROJECT["descripcion"])
        expect(page.get_by_role("button", name="Personal", exact=True)).to_have_attribute("aria-pressed", "true")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(f"{width}x{height}: regreso por teclado, prompt y modo conservados")
        page.close()
    browser.close()
