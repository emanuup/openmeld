"""UI smoke: existing connection/health contracts intercepted; no real login or tokens."""
import os
from playwright.sync_api import sync_playwright, expect

URL = os.getenv("OPENMELD_TEST_URL", "http://127.0.0.1:8765/inicio")

with sync_playwright() as p:
    try:
        browser = p.chromium.launch()
    except Exception:
        browser = p.chromium.launch(channel="chrome")
    for size in ({"width": 1440, "height": 900}, {"width": 390, "height": 844}):
        page = browser.new_page(viewport=size)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        state = {"connected": False, "failed": False}
        def listar(route):
            if state["failed"]:
                return route.fulfill(status=503, json={"detail": "Sin conexión"})
            route.fulfill(json=[
                {"id": "cursor", "nombre": "Cursor", "riesgo": "medio", "disponible": True, "conectado": state["connected"], "login_publico": True},
                {"id": "gemini", "nombre": "Gemini", "riesgo": "medio", "disponible": False, "conectado": False},
            ])
        def estado(route):
            route.fulfill(json={"estado": "conectado" if state["connected"] else "pendiente"})
        def desconectar(route):
            state["connected"] = False
            route.fulfill(json={"ok": True})
        page.route("**/api/conexiones", listar)
        page.route("**/api/conexiones/cursor/iniciar", lambda route: route.fulfill(json={"url": "https://cursor.com/auth", "pide_codigo": False}))
        page.route("**/api/conexiones/cursor/estado", estado)
        page.route("**/api/conexiones/cursor", desconectar)
        page.route("**/api/health", lambda route: route.fulfill(json={"ia": {"modo_prueba": True, "proveedores": [
            {"id": "openai", "nombre": "OpenAI", "modelo": None, "conectado": False},
            {"id": "claude", "nombre": "Claude", "modelo": "example", "conectado": True},
            {"id": "gemini", "nombre": "Gemini", "modelo": None, "conectado": False}
        ], "tareas": {}, "tope_tokens_por_proyecto": 80000}}))
        page.goto(URL)
        prompt = page.get_by_role("textbox", name="Describe tu idea")
        prompt.fill("Quiero crear una tienda de cafe")
        trigger = page.get_by_role("button", name="Configurar IA", exact=True)
        expect(trigger).to_be_visible()
        trigger.click()
        dialog = page.get_by_role("dialog", name="Configurar IA")
        expect(dialog).to_be_visible()
        expect(dialog.get_by_text("CLI no detectada", exact=False)).to_be_visible()
        expect(dialog.get_by_text("OPENAI_API_KEY", exact=True)).to_be_visible()
        expect(dialog.get_by_text("Solo consulta.", exact=False)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert dialog.evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")
        page.keyboard.press("Escape")
        expect(dialog).not_to_be_visible()
        expect(trigger).to_be_focused()
        expect(prompt).to_have_value("Quiero crear una tienda de cafe")
        trigger.click()
        expect(dialog.get_by_role("button", name="Conectar", exact=True)).to_be_enabled()
        dialog.get_by_role("button", name="Conectar", exact=True).click()
        expect(dialog.get_by_role("button", name="Abrir autorización")).to_be_visible()
        state["connected"] = True
        dialog.get_by_role("button", name="Ya autoricé").click()
        expect(dialog.get_by_text("Cuenta detectada")).to_be_visible()
        dialog.get_by_role("button", name="Listo").click()
        expect(page.get_by_role("button", name="Motor de IA: Cursor")).to_be_visible()
        trigger.click()
        dialog.get_by_role("button", name="Desconectar", exact=True).click()
        expect(dialog.get_by_role("button", name="Conectar", exact=True)).to_be_visible()
        state["failed"] = True
        dialog.get_by_role("button", name="Actualizar").click()
        expect(dialog.get_by_text("No se pudieron consultar las conexiones CLI", exact=False)).to_be_visible()
        state["failed"] = False
        dialog.get_by_role("button", name="Actualizar").click()
        expect(dialog.get_by_role("button", name="Conectar", exact=True)).to_be_visible()
        dialog.get_by_role("button", name="Listo").click()
        expect(page.get_by_role("button", name="Motor de IA: Elegir IA")).to_be_visible()
        expect(prompt).to_have_value("Quiero crear una tienda de cafe")
        assert not errors, errors
        print(f"{size['width']}x{size['height']}: dialog, keyboard, CLI states, retry, selection, prompt and width OK")
        page.close()
    browser.close()
