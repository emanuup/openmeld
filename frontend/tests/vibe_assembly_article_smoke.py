"""Local browser checks for the Vibe Assembly perspective; no AI calls."""
from playwright.sync_api import sync_playwright, expect

BASE = "http://localhost:5173"
SLUG = "/blog/vibe-assembly"
with sync_playwright() as p:
    browser = p.chromium.launch()
    for width, height in [(1440, 900), (390, 844), (320, 800)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(BASE + "/blog", wait_until="domcontentloaded", timeout=20000)
        link = page.locator("a[href='" + SLUG + "']").first
        expect(link).to_be_visible()
        link.click()
        expect(page).to_have_url(BASE + SLUG)
        expect(page.get_by_role("heading", level=1)).to_contain_text("Vibe Assembly")
        for section in ["va-diagnosis","va-background","va-definition","va-method","va-hypotheses","va-evidence","va-experiment","va-conclusion","va-references"]:
            expect(page.locator("#" + section)).to_be_visible()
        expect(page.locator(".om-research-note")).to_contain_text("Sin revisi\u00f3n por pares")
        expect(page.locator(".om-va-stage")).to_have_count(6)
        expect(page.locator(".om-va-example")).to_be_visible()
        expect(page.locator(".om-va-study-grid .om-va-study")).to_have_count(2)
        expect(page.locator(".om-va-study-grid")).to_contain_text("55,8 %")
        expect(page.locator(".om-va-study-grid")).to_contain_text("+19 %")
        expect(page.locator(".om-va-timeline li")).to_have_count(5)
        expect(page.locator(".om-va-results-grid")).to_contain_text("13/13")
        details = page.locator(".om-va-detail")
        assert details.count() >= 8
        assert page.locator(".om-va-detail[open]").count() == 0
        first_detail = details.first
        first_detail.locator("summary").focus()
        first_detail.locator("summary").press("Enter")
        expect(first_detail).to_have_attribute("open", "")
        expect(first_detail.locator(".om-research-detail-content")).to_be_visible()
        first_detail.locator("summary").press("Enter")
        expect(first_detail).not_to_have_attribute("open", "")
        for detail in details.all():
            detail.locator("summary").click()
            expect(detail.locator(".om-research-detail-content")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), ("expanded", width)
        for detail in details.all():
            detail.locator("summary").click()
        expect(page.locator("#va-references li")).to_have_count(15)
        assert page.locator(".om-va-cite").count() >= 15
        for href in page.locator(".om-va-cite").evaluate_all("(links) => links.map(link => link.getAttribute('href'))"):
            assert page.locator(href).count() == 1, href
        assert page.locator("#va-references a[href^='https://']").count() == 15
        page.locator(".om-va-cite").first.click()
        expect(page).to_have_url(BASE + SLUG + "#va-ref-5")
        expect(page.locator("#va-ref-5")).to_contain_text("Karpathy")
        page.get_by_role("link", name="Propuesta 2.0", exact=True).click()
        expect(page).to_have_url(BASE + SLUG + "#va-definition")
        expect(page.locator("#va-evidence")).to_contain_text("13/13")
        expect(page.locator("#va-evidence a[href='/blog/reutilizacion-inteligente-evidencia']")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, page.evaluate("document.documentElement.scrollWidth"))
        assert not errors, errors
        page.locator("#va-evidence a[href='/blog/reutilizacion-inteligente-evidencia']").click()
        expect(page).to_have_url(BASE + "/blog/reutilizacion-inteligente-evidencia")
        expect(page.locator("#native-dependencies")).to_be_visible()
        print(f"PASS {width}x{height}: listing, article, references, diagram, anchors, prior article, no overflow or JS errors")
        page.close()
    browser.close()
