"""Optional metadata in shared model picker must not create model options."""
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    try: browser=p.chromium.launch()
    except Exception: browser=p.chromium.launch(channel="chrome")
    page=browser.new_page(viewport={"width":390,"height":844})
    page.route("**/api/conexiones",lambda r:r.fulfill(json=[]))
    page.route("**/api/conexiones/api-key",lambda r:r.fulfill(json=[{"id":"openai","nombre":"OpenAI","modelo":"fixture","conectado":True}]))
    page.route("**/api/conexiones/api-openai/modelos",lambda r:r.fulfill(json={"modelos":[{"id":"fixture","nombre":"Fixture"},{"id":"other","nombre":"Other"}],"actual":"fixture","fuente":"API oficial","estado":"listado"}))
    page.route("**/api/conexiones/api-key/openai/metadatos",lambda r:r.fulfill(json={"fuente":"Models.dev","estado":"publico","modelos":{"fixture":{"context_tokens":100000,"reasoning":True},"public-only":{"context_tokens":1000000}}}))
    page.goto("http://127.0.0.1:8000/inicio")
    page.get_by_role("button",name="Motor de IA: Elegir IA").click()
    d=page.get_by_role("dialog",name="Motor de IA")
    d.get_by_role("button",name="OpenAI API Key Elegir").click()
    models=d.get_by_role("region",name="Modelos disponibles")
    expect(models.get_by_text("Información del modelo",exact=True)).to_be_visible()
    models.get_by_text("Información del modelo",exact=True).click()
    expect(models.get_by_text("Contexto publicado",exact=True)).to_be_visible()
    expect(models.get_by_text("Metadatos públicos: Models.dev",exact=False)).to_be_visible()
    assert models.get_by_text("public-only",exact=False).count()==0
    models.get_by_role("button",name="Other other Elegir").click()
    expect(models.get_by_text("Información del modelo",exact=True)).to_have_count(0)
    browser.close()
    print("Optional public metadata shown only for authorized selected model; no extra selectable model.")
