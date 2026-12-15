"""Verify the updated local research article, without model or GitHub calls."""
import re
from playwright.sync_api import sync_playwright, expect

BASE="http://localhost:5173"
SLUG="/blog/reutilizacion-inteligente-evidencia"
with sync_playwright() as p:
    browser=p.chromium.launch()
    for width,height in [(1440,900),(390,844)]:
        page=browser.new_page(viewport={"width":width,"height":height})
        errors=[]
        page.on("pageerror",lambda e:errors.append(str(e)))
        page.goto(BASE+"/blog",wait_until="domcontentloaded",timeout=20000)
        article=page.locator("a[href='"+SLUG+"']").first
        expect(article).to_be_visible()
        article.click()
        expect(page).to_have_url(BASE+SLUG)
        expect(page.get_by_role("heading",level=1)).to_contain_text("De la búsqueda al ensamblaje")
        expect(page.get_by_role("heading",name="Investigador v3: más herramientas, la misma autonomía")).to_be_visible()
        expect(page.locator("#investigador-v3")).to_contain_text("Tree-sitter")
        expect(page.locator("#investigador-v3")).to_contain_text("HTTPX")
        results=page.locator("#research-results")
        expect(results).to_contain_text("313,41 s")
        expect(results).to_contain_text("360,06 s")
        expect(results).to_contain_text("13.952")
        expect(results).to_contain_text("0,235 s")
        expect(results).to_contain_text("6 de 8")
        expect(results).to_contain_text("compatibilidad real multimotor")
        expect(results).to_contain_text("La prueba real de Antigravity se interrumpió")
        expect(results.get_by_role("link",name=re.compile("Todo-app"))).to_have_attribute("href",re.compile("2bb5644ef115c655ea27ed8183f2af6147cc462a"))
        page.get_by_role("link",name="Investigador v3",exact=True).click()
        expect(page).to_have_url(BASE+SLUG+"#investigador-v3")
        historical=page.locator("details").filter(has=page.get_by_text("6. Resultados históricos del planificador",exact=True))
        historical.locator("summary").click()
        expect(historical).to_have_attribute("open","")
        expect(historical).to_contain_text("2.342")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),width
        assert not errors,errors
        print(f"{width}x{height}: article navigation, v3 evidence, historical results, limits and responsive layout OK")
        page.close()
    browser.close()
