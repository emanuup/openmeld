"""Live model catalogues, selection and revocation. No model inference."""
from playwright.sync_api import sync_playwright, expect
with sync_playwright() as p:
    try: browser=p.chromium.launch()
    except Exception: browser=p.chromium.launch(channel="chrome")
    for provider,name in [("codex","Codex (ChatGPT)"),("antigravity","Google Antigravity CLI")]:
        page=browser.new_page(viewport={"width":1440,"height":900})
        page.goto("http://127.0.0.1:8000/inicio")
        sid=page.evaluate("localStorage.getItem('openforge_sesion')")
        try:
            page.get_by_role("button",name="Configurar IA",exact=True).click()
            d=page.get_by_role("dialog",name="Configurar IA")
            d.get_by_role("button",name="CLI",exact=True).click()
            d.get_by_role("textbox",name="Buscar proveedor CLI").fill(name)
            d.get_by_role("button",name="Configurar",exact=True).click()
            with page.expect_response(lambda r:f"/api/conexiones/{provider}/iniciar" in r.url,timeout=45000) as resp:
                d.get_by_role("button",name="Conectar y comprobar",exact=True).click()
            assert resp.value.ok and resp.value.json().get("conectado"), "No existing account confirmed"
            expect(d.get_by_role("button",name="Elegido",exact=True)).to_be_visible(timeout=30000)
            d.get_by_role("button",name="Listo",exact=True).click()
            page.get_by_role("button",name=f"Motor de IA: {name}").click()
            d=page.get_by_role("dialog",name="Motor de IA")
            models=d.get_by_role("region",name="Modelos disponibles")
            try:
                expect(models.get_by_text("Fuente: CLI oficial.",exact=False)).to_be_visible(timeout=45000)
            except AssertionError:
                print(provider,"catalogue panel:",models.inner_text(timeout=5000)[:400])
                raise
            cat=page.request.get(f"http://127.0.0.1:8000/api/conexiones/{provider}/modelos",headers={"X-Sesion":sid},timeout=45000).json()
            assert cat["estado"]=="listado" and len(cat["modelos"])>0
            available=[m for m in cat["modelos"] if not m.get("bloqueo")]
            assert available
            chosen=available[0]
            options=models.get_by_role("button").filter(has_text=chosen["id"])
            opts=[o for o in options.all() if o.is_enabled() and o.get_attribute("aria-pressed")=="false"]
            assert opts
            opts[-1].click()
            d.get_by_role("button",name="Listo",exact=True).click()
            expect(page.get_by_role("button",name=f"Motor de IA: {name}")).to_contain_text(chosen["id"])
            print(provider,"LIVE catalogue",len(cat["modelos"]),"selectable",len(available),"selected model on composer; no inference")
        finally:
            if sid: page.request.delete(f"http://127.0.0.1:8000/api/conexiones/{provider}",headers={"X-Sesion":sid},timeout=20000)
            page.close()
    browser.close()
