"""Live PATH smoke: actual installed model list; no public or managed requests."""
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as p:
    try: browser=p.chromium.launch()
    except Exception: browser=p.chromium.launch(channel="chrome")
    page=browser.new_page()
    urls=[]
    page.on("request",lambda r:urls.append(r.url))
    page.goto("http://127.0.0.1:8000/inicio")
    page.get_by_role("button",name="Configurar IA",exact=True).click()
    d=page.get_by_role("dialog",name="Configurar IA")
    d.get_by_role("button",name="CLI",exact=True).click()
    buscar=d.get_by_role("textbox",name="Buscar proveedor CLI")
    buscar.fill("OpenCode")
    d.get_by_role("button",name="Configurar",exact=True).click()
    region=d.get_by_label("Modelos de la CLI local")
    expect(region.get_by_text("Ver modelos de la CLI")).to_be_visible(timeout=40000)
    data=page.request.get("http://127.0.0.1:8000/api/conexiones/modelos-locales-cli/opencode",headers={"X-Sesion":page.evaluate("localStorage.getItem('openforge_sesion')")},timeout=40000).json()
    assert data["estado"]=="listado" and len(data["modelos"])>0
    region.get_by_text("Ver modelos de la CLI").click()
    expect(region.get_by_text(data["modelos"][0]["nombre"],exact=True).first).to_be_visible()
    expect(region.get_by_text(str(len(data["modelos"]))+" modelos reportados por la CLI local.")).to_be_visible()
    d.get_by_role("button",name="Cerrar",exact=True).click()
    buscar.fill("Claude Code")
    d.get_by_role("button",name="Configurar",exact=True).click()
    expect(d.get_by_text("Esta CLI no tiene aún un comando de listado compatible con OpenMeld.")).to_be_visible()
    d.get_by_role("button",name="Cerrar",exact=True).click()
    buscar.fill("Gemini CLI")
    d.get_by_role("button",name="Cómo instalar",exact=True).click()
    expect(d.get_by_label("Modelos de la CLI local")).to_have_count(0)
    assert not any("modelos-publicos-cli" in u or "/preparar" in u or "catalogo-candidato" in u for u in urls),urls
    browser.close()
    print("OpenCode local models",len(data["modelos"]),data.get("origen"),"; Claude honest unsupported; absent CLI skipped; no public or managed requests")
