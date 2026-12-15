"""Browser smoke for read-only candidate diagnostics.
Run from the project root with the frontend/backend dev servers active:
python frontend/tests/diagnostico_cards_smoke.py PROJECT_ID
Only GETs are used; scanner states in the second half are browser-local fixtures.
"""
import copy
import json
import re
import sys
import httpx
from playwright.sync_api import sync_playwright

pid=sys.argv[1]
url="http://localhost:5173/proyecto/"+pid
r=httpx.get("http://127.0.0.1:8000/api/projects/"+pid,timeout=10)
r.raise_for_status()
payload=r.json()
assert payload["status"]=="esperando_aprobacion"
assert payload.get("candidatos")
repo=payload["candidatos"][0]["repo"]
with sync_playwright() as pw:
    b=pw.chromium.launch()
    page=b.new_page(viewport={"width":1440,"height":900})
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    def open_card():
        page.get_by_role("button",name=re.compile(r"^Todos \(")).click()
        card=page.locator(".om-r-carta").filter(has=page.get_by_role("checkbox",name="Seleccionar "+repo,exact=True))
        btn=card.get_by_role("button",name="Leer diagnóstico de seguridad")
        btn.click()
        dialog=page.get_by_role("dialog",name="Diagnóstico de seguridad")
        dialog.wait_for(state="visible")
        assert repo in dialog.inner_text()
        return card,btn,dialog
    page.goto(url,wait_until="networkidle",timeout=15000)
    repetir=page.locator("aside.om-r-voz").get_by_role("button",name="Repetir verificación")
    assert repetir.is_visible() and repetir.is_enabled()
    card,btn,dialog=open_card()
    resumen=card.locator(".om-auth-resumen")
    assert resumen.get_by_text("SSO",exact=True).count()==1
    assert resumen.get_by_text("API auth",exact=True).count()==1
    assert dialog.get_by_role("heading",name="Autenticación e integración").is_visible()
    assert dialog.get_by_role("heading",name="Resultados por herramienta").is_visible()
    page.keyboard.press("Escape")
    dialog.wait_for(state="hidden")
    assert btn.evaluate("(el)=>document.activeElement===el")
    cards=page.locator(".om-r-carta")
    assert cards.count()==len(payload["candidatos"])
    assert page.locator(".om-r-carta .om-auth-card").count()==cards.count()
    estados={"indicios":"Indicios detectados","no_detectado":"No detectado"}
    for real in payload["candidatos"]:
        actual=cards.filter(has=page.get_by_role("checkbox",name="Seleccionar "+real["repo"],exact=True))
        for label,key in [("SSO","sso"),("API auth","api")]:
            campo=actual.locator(".om-auth-campo").filter(has=page.get_by_text(label,exact=True))
            assert campo.locator(".om-auth-valor").inner_text()==estados.get((real.get("autenticacion") or {}).get(key),"Pendiente")
    evaluar=card.get_by_role("button",name="Ver evaluación técnica")
    evaluar.click()
    informe=page.get_by_role("dialog",name="Evaluación técnica")
    informe.wait_for(state="visible")
    assert informe.get_by_role("heading",name="Autenticación para el ensamblaje").is_visible()
    assert informe.get_by_role("heading",name="Adecuación al proyecto").is_visible()
    assert informe.get_by_role("heading",name="Valoración del Evaluador").is_visible()
    assert informe.get_by_role("heading",name="Comprobaciones técnicas y licencia").is_visible()
    original=payload["candidatos"][0]
    for e in original.get("evidencia_inspeccion") or []:
        link=informe.get_by_role("link").filter(has_text=e["ruta"]).first
        assert e["commit"] in link.get_attribute("href")
    page.keyboard.press("Escape")
    informe.wait_for(state="hidden")
    assert evaluar.evaluate("(el)=>document.activeElement===el")
    print("PASS real saved project; all candidate auth states, structured technical report, pinned evidence, dialog keyboard and focus restoration")
    fixture=copy.deepcopy(payload)
    c=next(x for x in fixture["candidatos"] if x["repo"]==repo)
    c.update(excluido=False,licencia="MIT",licencia_veredicto="aprobada",razon_exclusion=None,sugerida=False,
             seguridad={"estado":"pendiente","pruebas":[]},
             autenticacion={"sso":"pendiente","api":"pendiente","evidencia_sso":[],"evidencia_api":[]})
    page.route("**/api/projects/"+pid,lambda route:route.fulfill(status=200,content_type="application/json",body=json.dumps(fixture)) if route.request.method=="GET" else route.continue_())
    page.reload(wait_until="networkidle")
    card,btn,dialog=open_card()
    assert "Diagnóstico pendiente" in dialog.inner_text()
    assert card.locator(".om-auth-resumen").get_by_text("Pendiente",exact=True).count()==2
    assert dialog.locator(".om-auth-detalle").get_by_text("Pendiente",exact=True).count()==2
    assert dialog.get_by_text("No analizado",exact=True).count()==6
    assert dialog.get_by_text("Sin hallazgos",exact=True).count()==0
    dialog.get_by_role("button",name="Cerrar").click()
    dialog.wait_for(state="hidden")
    print("PASS missing evidence never displayed as a successful scan")
    c.update(excluido=True,razon_exclusion="Bloqueo de Trivy; revisar vulnerabilidades.",sugerida=False,seguridad={"estado":"bloqueado","pruebas":[{"nombre":n,"estado":s,"detalle":d} for n,s,d in [("Manifiesto npm","ok","Manifiesto y lockfile presentes."),("Antivirus","ok","Defender: sin amenazas detectadas."),("Semgrep","ok","0 hallazgos."),("Trivy","bloqueado","87 vulnerabilidades altas/críticas, 76 de otras severidades."),("GuardDog","aviso","7 indicios heurísticos; no confirman malware."),("OpenSSF Malicious Packages","ok","497 versiones contrastadas; 0 avisos MAL.")]]})
    c["autenticacion"]={"sso":"indicios","api":"no_detectado","evidencia_sso":["package.json: next-auth"],"evidencia_api":[]}
    fixture["proteccion_reintento"]=False
    fixture["proteccion_repetible"]=True
    calls=[]
    def repeat_route(route):
        calls.append(route.request.url)
        route.fulfill(status=409,content_type="application/json",body=json.dumps({"detail":"Prueba local del botón"}))
    page.route("**/protection/retry?repetir=true",repeat_route)
    page.reload(wait_until="networkidle")
    repetir=page.locator("aside.om-r-voz").get_by_role("button",name="Repetir verificación")
    assert repetir.is_visible()
    repetir.click()
    page.get_by_role("alert").filter(has_text="Prueba local del botón").wait_for()
    assert len(calls)==1 and repetir.is_enabled()
    card,btn,dialog=open_card()
    assert card.locator(".om-auth-resumen").get_by_text("Indicios detectados",exact=True).count()==1
    assert card.locator(".om-auth-resumen").get_by_text("No detectado",exact=True).count()==1
    assert dialog.locator(".om-auth-detalle").get_by_text("package.json: next-auth",exact=True).is_visible()
    assert "No disponible para reutilización" in dialog.inner_text()
    assert "87 vulnerabilidades altas/críticas" in dialog.inner_text()
    assert "7 indicios heurísticos" in dialog.inner_text()
    assert "Defender: sin amenazas detectadas" in dialog.inner_text()
    assert card.get_by_role("checkbox").is_disabled()
    assert dialog.get_by_text("Correcto",exact=True).count()==1
    assert dialog.get_by_text("Bloqueado por seguridad",exact=True).count()==1
    assert dialog.get_by_text("Sin avisos registrados",exact=True).count()==1
    page.set_viewport_size({"width":390,"height":844})
    bounds=dialog.bounding_box()
    assert bounds["width"]<=390 and bounds["height"]<=844 and bounds["x"]>=0 and bounds["y"]>=0
    assert dialog.evaluate("(el)=>el.scrollWidth<=el.clientWidth+1")
    dialog.get_by_role("button",name="Cerrar").click()
    dialog.wait_for(state="hidden")
    card.get_by_role("button",name="Ver evaluación técnica").click()
    informe=page.get_by_role("dialog",name="Evaluación técnica")
    informe.wait_for(state="visible")
    assert informe.locator(".om-auth-detalle").get_by_text("package.json: next-auth",exact=True).is_visible()
    assert informe.locator(".om-auth-detalle").get_by_text("No detectado",exact=True).is_visible()
    bounds=informe.bounding_box()
    assert bounds["width"]<=390 and bounds["height"]<=844 and bounds["x"]>=0 and bounds["y"]>=0
    assert informe.evaluate("(el)=>el.scrollWidth<=el.clientWidth+1")
    assert informe.locator(".om-diagnostico-contenido").evaluate("(el)=>el.scrollWidth<=el.clientWidth+1")
    informe.get_by_role("button",name="Cerrar").click()
    informe.wait_for(state="hidden")
    assert not errors,errors
    print("PASS sidebar repeat request, authentication states and evidence, six-tool report, blocked selection unchanged, mobile and close, no JS errors")
    b.close()
