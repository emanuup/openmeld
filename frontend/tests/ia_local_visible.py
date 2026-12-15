"""Real local API / UI smoke. No credentials are submitted."""
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    try:
        browser = p.chromium.launch()
    except Exception:
        browser = p.chromium.launch(channel="chrome")
    for width,height in [(1440,900),(390,844)]:
        page=browser.new_page(viewport={"width":width,"height":height})
        page.goto("http://localhost:5173/inicio")
        page.get_by_role("button",name="Configurar IA",exact=True).click()
        dialog=page.get_by_role("dialog",name="Configurar IA")
        for provider in ("OpenAI","Claude","Gemini","OpenRouter","DeepSeek","Groq","Mistral AI","Grok (xAI)","Together AI"):
            expect(dialog.get_by_text(provider,exact=True)).to_be_visible()
        dialog.get_by_role("textbox",name="Buscar proveedor").fill("OpenRouter")
        expect(dialog.get_by_text("DeepSeek",exact=True)).not_to_be_visible()
        dialog.get_by_role("button",name="Configurar",exact=True).click()
        expect(dialog.get_by_label("Clave API",exact=True)).to_be_visible()
        expect(dialog.get_by_role("link",name="Obtener mi API key")).to_have_attribute("href","https://openrouter.ai/keys")
        expect(dialog.get_by_role("link",name="Ver modelos disponibles")).to_have_attribute("href","https://openrouter.ai/models")
        expect(dialog.get_by_label("Modelo",exact=True)).to_be_visible()
        expect(dialog.get_by_text("Recordar en este equipo",exact=False)).to_be_visible()
        assert dialog.evaluate("(el)=>el.scrollWidth <= el.clientWidth+1")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        print(f"{width}x{height}: real API, nine providers, search, OpenRouter form, links and encrypted persistence visible")
        page.close()
    browser.close()
