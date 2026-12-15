"""Preconnection model discovery for every API using mocked requests only."""
from playwright.sync_api import sync_playwright, expect
providers=[("openai","OpenAI"),("claude","Claude"),("gemini","Gemini"),("openrouter","OpenRouter"),("deepseek","DeepSeek"),("groq","Groq"),("mistral","Mistral AI"),("xai","Grok (xAI)"),("together","Together AI")]
with sync_playwright() as p:
    try: browser=p.chromium.launch()
    except Exception: browser=p.chromium.launch(channel="chrome")
    page=browser.new_page(viewport={"width":390,"height":844})
    state={}
    def catalogue(r):
        id=r.request.url.split("/")[-2]
        assert id in dict(providers)
        assert r.request.post_data_json["clave"]=="fixture-secret-not-real"
        state[id]=True
        r.fulfill(json={"modelos":[{"id":id+"-fixture","nombre":"Fixture model"}],"actual":None,"fuente":"API oficial","estado":"listado"})
    page.route("**/api/conexiones",lambda r:r.fulfill(json=[]))
    page.route("**/api/conexiones/api-key",lambda r:r.fulfill(json=[{"id":id,"nombre":name,"conectado":False,"modelo":None} for id,name in providers]))
    page.route("**/api/conexiones/api-key/*/modelos",catalogue)
    page.goto("http://127.0.0.1:8000/inicio")
    page.get_by_role("button",name="Configurar IA",exact=True).click()
    d=page.get_by_role("dialog",name="Configurar IA")
    for id,name in providers:
        d.get_by_role("textbox",name="Buscar proveedor",exact=True).fill(name)
        d.get_by_role("button",name="Configurar",exact=True).click()
        d.get_by_label("Clave API",exact=True).fill("fixture-secret-not-real")
        d.get_by_role("button",name="Buscar modelos",exact=True).click()
        picker=d.get_by_role("combobox",name="Modelo de "+name)
        expect(picker).to_be_visible()
        picker.select_option(id+"-fixture")
        expect(picker).to_have_value(id+"-fixture")
        assert d.locator("#ia-modelo").count()==1
        expect(d.get_by_role("button",name="Conectar y comprobar")).to_be_enabled()
        d.get_by_role("button",name="Cancelar",exact=True).click()
    assert len(state)==9
    print("All nine API providers: discover and choose model before connecting, mobile UI, no real credentials.")
    browser.close()
