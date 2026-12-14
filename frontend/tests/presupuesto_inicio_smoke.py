"""Verify the draft budget interaction without creating projects or using IA."""
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for width, height in [(1440, 900), (390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        posts = []
        def guard(route):
            if route.request.method == "POST":
                posts.append(route.request.url)
                route.abort()
            else:
                route.continue_()
        page.route("**/api/projects", guard)
        page.goto("http://localhost:5173/inicio")
        summary = page.locator("details").filter(has_text="Presupuesto de IA (opcional)").locator("summary")
        expect(summary).to_contain_text("Sin límite interno")
        summary.click()
        field = page.get_by_label("Límite estimado de tokens del proyecto")
        apply = page.get_by_role("button", name="Aplicar presupuesto")
        field.fill("0")
        expect(apply).to_be_disabled()
        expect(page.get_by_text("Escribe un entero positivo o déjalo vacío.")).to_be_visible()
        field.fill("1990000")
        expect(summary).to_contain_text("Cambios sin aplicar")
        expect(apply).to_be_enabled()
        apply.click()
        expect(summary).to_contain_text("1.990.000 tokens")
        expect(field).not_to_be_visible()
        expect(page.get_by_text("Presupuesto aplicado: 1.990.000 tokens.", exact=False)).to_be_visible()
        summary.click()
        field.fill("2000000")
        expect(summary).to_contain_text("Cambios sin aplicar")
        field.press("Enter")
        expect(summary).to_contain_text("2.000.000 tokens")
        summary.click()
        field.fill("")
        apply.click()
        expect(summary).to_contain_text("Sin límite interno")
        assert not posts
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(f"{width}x{height}: apply, edit, validation and remove budget OK; no project created")
        page.close()
    browser.close()
