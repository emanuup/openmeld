"""Real missing-project request and controlled network recovery in Chromium.

Uses fresh browser contexts and a unique nonexistent ID. No user project is
created, read or changed. The network-recovery case uses a synthetic record.
"""
import os
import uuid
from playwright.sync_api import sync_playwright, expect

BASE = os.environ.get("OPENMELD_QA_UI", "http://localhost:5173")
PID = "qa-recovery-fixture"
PROJECT = {"id": PID, "descripcion": "QA recovery fixture", "status": "entrevista",
           "events": [], "preguntas": [], "uso": {"entrada": 0, "salida": 0, "llamadas": 0,
                                                  "tope": None, "agotado": False},
           "entrega": False}
with sync_playwright() as p:
    browser = p.chromium.launch()
    try:
        for width, height in ((1440, 900), (390, 844)):
            page = browser.new_page(viewport={"width": width, "height": height})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            missing = "qa-missing-" + uuid.uuid4().hex
            with page.expect_response(lambda r: r.url.endswith("/api/projects/" + missing)) as response:
                page.goto(BASE + "/proyecto/" + missing)
            assert response.value.status == 404
            expect(page.get_by_role("heading", level=1)).to_have_text("No pudimos abrir tu proyecto")
            expect(page.get_by_role("alert")).to_contain_text("Proyecto no encontrado")
            expect(page.get_by_role("button", name="Reintentar conexión")).to_be_enabled()
            expect(page.get_by_role("group", name="Pasos de tu proyecto")).to_have_count(0)
            expect(page.get_by_role("link", name="Volver al inicio")).to_be_visible()

            network = {"available": False}
            def project(route):
                if network["available"]:
                    route.fulfill(json=PROJECT)
                else:
                    route.abort("failed")
            def events(route):
                if network["available"]:
                    route.fulfill(content_type="text/event-stream", body='event: fin\ndata: {"status":"entrevista"}\n\n')
                else:
                    route.abort("failed")
            page.route("**/api/projects/" + PID, project)
            page.route("**/api/projects/" + PID + "/events", events)
            page.goto(BASE + "/proyecto/" + PID)
            expect(page.get_by_role("heading", level=1)).to_have_text("No pudimos abrir tu proyecto")
            expect(page.get_by_role("alert")).to_be_visible()
            network["available"] = True
            retry = page.get_by_role("button", name="Reintentar conexión")
            retry.focus()
            expect(retry).to_be_focused()
            page.keyboard.press("Enter")
            expect(page.get_by_role("heading", level=1)).to_have_text("Cuéntanos un poco más")
            expect(page.get_by_role("alert")).to_have_count(0)
            expect(page.get_by_role("group", name="Pasos de tu proyecto")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
            assert not errors, errors
            print(f"PASS {width}x{height}: real 404, offline fixture, keyboard retry and restored interview.")
            page.close()
    finally:
        browser.close()
