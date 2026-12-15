"""Shared model refresh lifecycle for API/CLI (mocked network, no inference)."""
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    try: browser=p.chromium.launch()
    except Exception: browser=p.chromium.launch(channel="chrome")
    for provider,name in [("api-openai","OpenAI · API"),("codex","Codex (ChatGPT)")]:
        page=browser.new_page(viewport={"width":390,"height":844})
        # Older Playwright has no page.clock. Intercept only the catalogue's
        # five-minute interval so the actual callback and cleanup are tested.
        page.add_init_script("""(() => {
          const originalSet = window.setInterval.bind(window);
          const originalClear = window.clearInterval.bind(window);
          let callback = null;
          const marker = 987654321;
          window.setInterval = (fn, ms, ...args) => {
            if (ms === 300000) { callback = () => fn(...args); return marker; }
            return originalSet(fn, ms, ...args);
          };
          window.clearInterval = (id) => {
            if (id === marker) { callback = null; return; }
            return originalClear(id);
          };
          window.__tickCatalogue = () => { if (callback) callback(); };
          window.__catalogueTimerActive = () => callback !== null;
        })()""")
        requests=[]
        state={"models":["fixture-old","fixture-keep"],"fail":False}
        page.route("**/api/conexiones",lambda r:r.fulfill(json=[{"id":"codex","nombre":"Codex (ChatGPT)","instalado":True,"disponible":True,"conectado":True,"compatible":True,"cuenta_compartida":True}]))
        page.route("**/api/conexiones/api-key",lambda r:r.fulfill(json=[{"id":"openai","nombre":"OpenAI","modelo":"fixture-default","conectado":True}]))
        page.route("**/api/conexiones/codex/identidad",lambda r:r.fulfill(json={"correo":None,"workspace":None,"plan":None,"conectado":True,"directorio":"Isolated"}))
        def catalogue(r):
            requested=r.request.url.split("/")[-2]
            requests.append(requested)
            if state["fail"]:
                r.fulfill(status=502,json={"detail":"Fixture unavailable"})
            else:
                r.fulfill(json={"modelos":[{"id":m,"nombre":m} for m in state["models"]],"actual":None,"fuente":"API oficial" if requested.startswith("api-") else "CLI oficial","estado":"listado"})
        page.route("**/api/conexiones/*/modelos",catalogue)
        page.goto("http://127.0.0.1:8000/inicio")
        page.get_by_role("button",name="Motor de IA: Elegir IA").click()
        d=page.get_by_role("dialog",name="Motor de IA")
        d.get_by_role("button",name="OpenAI API Key Elegir" if provider.startswith("api-") else "Codex (ChatGPT) CLI Elegir").click()
        models=d.get_by_role("region",name="Modelos disponibles")
        def option(model): return models.get_by_role("button",name=model+" "+model,exact=False)
        expect(option("fixture-old")).to_be_visible()
        option("fixture-old").click()
        assert requests==[provider],requests
        # A scheduled refresh replaces the catalogue without silently switching the choice.
        state["models"]=["fixture-keep","fixture-new"]
        assert page.evaluate("window.__catalogueTimerActive()")
        page.evaluate("window.__tickCatalogue()")
        expect(option("fixture-new")).to_be_visible()
        expect(option("fixture-old")).to_have_count(0)
        expect(models.get_by_text("El modelo elegido ya no está confirmado",exact=False)).to_be_visible()
        assert requests==[provider,provider],requests
        option("fixture-keep").click()
        # A transient failure must not make stale entries newly selectable.
        state["fail"]=True
        models.get_by_role("button",name="Actualizar modelos").click()
        expect(models.get_by_text("No se pudo actualizar el catálogo.",exact=False)).to_be_visible()
        expect(option("fixture-keep")).to_be_disabled()
        assert requests==[provider]*3,requests
        # Recover without losing the selected model, and pause while closed.
        state["fail"]=False
        models.get_by_role("button",name="Actualizar modelos").click()
        expect(option("fixture-keep")).to_be_enabled()
        expect(option("fixture-keep")).to_have_attribute("aria-pressed","true")
        d.get_by_role("button",name="Listo",exact=True).click()
        expect(page.get_by_role("button",name="Motor de IA: "+name)).to_contain_text("fixture-keep")
        total=len(requests)
        expect(d).not_to_be_visible()
        page.wait_for_function("!window.__catalogueTimerActive()")
        page.evaluate("window.__tickCatalogue()")
        assert len(requests)==total,requests
        page.get_by_role("button",name="Motor de IA: "+name).click()
        expect(option("fixture-keep")).to_be_enabled()
        assert len(requests)==total+1,requests
        assert all(x==provider for x in requests),requests
        page.close()
        print(provider,"refresh on open, 5-minute update, removed model, recovery, pause and provider isolation OK")
    browser.close()
