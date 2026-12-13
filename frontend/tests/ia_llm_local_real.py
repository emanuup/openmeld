"""Opt-in live selector test; requires an already active LM Studio server."""
import os,re
from playwright.sync_api import sync_playwright,expect
assert os.getenv("OPENMELD_TEST_LLM_LOCAL")=="1","Explicit opt-in required"
with sync_playwright() as p:
    try:browser=p.chromium.launch()
    except Exception:browser=p.chromium.launch(channel="chrome")
    page=browser.new_page()
    page.goto("http://127.0.0.1:8000/inicio")
    page.get_by_role("button",name="Configurar IA",exact=True).click()
    d=page.get_by_role("dialog",name="Configurar IA")
    d.get_by_role("button",name="LLM local",exact=True).click()
    region=d.get_by_role("region",name="Motores LLM locales")
    model=os.environ["OPENMELD_TEST_MODELO"]
    option=region.get_by_role("button").filter(has_text=model)
    expect(option).to_be_enabled(timeout=25000)
    option.click()
    d.get_by_role("button",name="Listo",exact=True).click()
    button=page.get_by_role("button",name="Motor de IA: LM Studio")
    expect(button).to_contain_text(model)
    button.click()
    region=page.get_by_role("dialog",name="Motor de IA").get_by_role("region",name="Modelos disponibles")
    expect(region.get_by_role("button").filter(has_text=model)).to_have_attribute("aria-pressed","true",timeout=25000)
    browser.close()
    print("LIVE local model selected in browser:",model)
