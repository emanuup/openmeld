"""Browser QA for Sugerencias. No writes to real projects and no provider calls.
Run while localhost dev servers are active: python frontend/tests/recomendacion_smoke.py PROJECT_ID
"""
import copy
import json
import sys
import httpx
from playwright.sync_api import sync_playwright

pid=sys.argv[1]
url="http://localhost:5173/proyecto/"+pid
payload=httpx.get("http://127.0.0.1:8000/api/projects/"+pid,timeout=10).json()
assert payload["status"]=="esperando_aprobacion"
assert payload["recomendacion_ia"]["estado"]=="sin_fuentes"
with sync_playwright() as pw:
    b=pw.chromium.launch()
    page=b.new_page(viewport={"width":1440,"height":900})
    errors=[]
    writes=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    # All write requests are intercepted, even if an unexpected regression
    # tries to submit something while the real GET is still being shown.
    def guard(route):
        method=route.request.method
        if method not in ("GET","OPTIONS"):
            writes.append((method,route.request.url,route.request.post_data))
            route.fulfill(status=409,content_type="application/json",body=json.dumps({"detail":"Browser QA: no mutation"}))
        else:route.continue_()
    page.route("**/api/**",guard)
    page.goto(url,wait_until="networkidle",timeout=15000)
    panel=page.get_by_role("region",name="Recomendación de la IA")
    panel.wait_for(state="visible",timeout=15000)
    assert "Ninguna fuente reúne" in panel.inner_text()
    assert panel.get_by_role("button",name="Buscar alternativas").is_visible()
    assert page.get_by_role("button",name="Sugerencias (0)",exact=True).is_visible()
    assert not panel.get_by_role("button",name="Seleccionar combinación recomendada").count()
    assert not writes
    print("PASS real saved project: honest no-sources state, no inference or mutations on open")

    fixture=copy.deepcopy(payload)
    original=copy.deepcopy(fixture["candidatos"][0])
    def fuente(name,points,state):
        c=copy.deepcopy(original)
        repo="fixture/"+name
        e={"id":"E"+name,"repo":repo,"commit":"a"*40,"ruta":"src/booking.ts","desde":2,"hasta":20}
        auth={"sso":"indicios","api":"no_detectado","evidencia_sso":["package.json: next-auth"],"evidencia_api":[]}
        c.update(repo=repo,url="https://github.com/"+repo,licencia="MIT",licencia_veredicto="aprobada",sugerida=True,excluido=False,razon_exclusion=None,puntos=points,commit="a"*40,seguridad={"estado":state,"pruebas":[]},autenticacion=auth,calificacion={"estado":"evaluada","priorizar":False,"puntos":points,"cobertura":"Fixture"},evidencia_inspeccion=[e])
        f={"repo":repo,"aporte":"Aporta una capacidad del proyecto.","referencias":[e["id"]],"commit":c["commit"],"licencia":c["licencia"],"seguridad":state,"autenticacion":auth,"evidencias":[e]}
        return c,f
    base,base_rec=fuente("agenda",67,"sin_hallazgos")
    comp,comp_rec=fuente("auth",60,"con_avisos")
    high,_=fuente("high-score",99,"sin_hallazgos")
    fixture["candidatos"]=[base,comp,high]
    fixture["fuentes_admisibles_recomendacion"]=[c["repo"] for c in fixture["candidatos"]]
    fixture["recomendado"]=high["repo"]  # Legacy technical ranking is NOT the final IA decision.
    fixture["seleccion"]=[]
    fixture["recomendacion_ia"]={"estado":"lista","origen":"ia","version":"c"*64,"motivo":"La combinación cubre agenda y autenticación con menos adaptación.","integracion":"Adaptar los componentes y comprobar las interfaces.","pendientes":["Probar las reservas duplicadas."],"base":base_rec,"complementos":[comp_rec]}
    fixture["puede_generar_recomendacion"]=False
    expected=[base["repo"],comp["repo"]]
    selection=[]
    alternatives=[]
    generation=[]
    def get_project(route):
        if route.request.method=="GET":
            route.fulfill(status=200,content_type="application/json",body=json.dumps(fixture))
        else:guard(route)
    def select(route):
        body=route.request.post_data_json
        selection.append(body)
        assert route.request.method=="PUT" and body=={"repos":expected,"recomendacion_version":"c"*64}
        fixture["seleccion"]=expected
        route.fulfill(status=200,content_type="application/json",body='{"ok":true}')
    def search(route):
        alternatives.append(route.request.post_data_json)
        route.fulfill(status=409,content_type="application/json",body=json.dumps({"detail":"Búsqueda simulada"}))
    def generate(route):
        generation.append(route.request.post_data_json)
        route.fulfill(status=409,content_type="application/json",body=json.dumps({"detail":"Generación simulada"}))
    page.route("**/api/projects/"+pid,get_project)
    page.route("**/api/projects/"+pid+"/selection",select)
    page.route("**/api/projects/"+pid+"/investigation/alternatives",search)
    page.route("**/api/projects/"+pid+"/recommendation",generate)
    page.reload(wait_until="networkidle")
    panel=page.get_by_role("region",name="Recomendación de la IA")
    assert panel.is_visible()
    assert panel.get_by_text("Base principal",exact=True).is_visible()
    assert panel.get_by_text("Complemento",exact=True).is_visible()
    assert panel.get_by_text("Cómo se integrarían",exact=True).is_visible()
    assert panel.get_by_text("Probar las reservas duplicadas.",exact=True).is_visible()
    assert panel.get_by_text("SSO: Indicios detectados",exact=True).count()==2
    assert panel.get_by_text("API auth: No detectado",exact=True).count()==2
    assert panel.get_by_text("Diagnóstico con advertencias",exact=True).count()==1
    panel.get_by_text("Evidencias citadas (1)",exact=True).first.click()
    assert "a"*40 in panel.get_by_role("link",name="src/booking.ts",exact=False).first.get_attribute("href")
    assert page.locator(".om-r-carta").first.get_by_text("agenda",exact=True).is_visible()
    assert page.locator(".om-r-carta").first.get_by_text("Recomendada",exact=True).is_visible()
    assert not selection and not generation
    page.get_by_role("button",name="Todos (3)",exact=True).click()
    page.get_by_role("button",name="Sugerencias (2)",exact=True).click()
    assert page.locator(".om-r-carta").count()==2
    assert not page.locator(".om-r-carta").get_by_text("high-score",exact=True).count()
    assert not selection and not generation
    panel.get_by_role("button",name="Seleccionar combinación recomendada").click()
    assert len(selection)==1
    panel.get_by_role("button",name="Combinación seleccionada").wait_for()
    assert panel.get_by_role("button",name="Combinación seleccionada").is_disabled()
    assert page.get_by_role("heading",name="2 repositorios seleccionados").is_visible()
    page.reload(wait_until="networkidle")
    panel.get_by_role("button",name="Combinación seleccionada").wait_for()
    assert len(selection)==1 and not generation
    page.set_viewport_size({"width":390,"height":844})
    assert panel.bounding_box()["width"]<=390
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
    print("PASS controlled browser: final IA base differs from ranking, complementary sources, auth/evidence, explicit selection and reload, responsive")

    fixture["recomendacion_ia"]={"estado":"desactualizada","origen":"controles","motivo":"Cambió un diagnóstico."}
    fixture["puede_generar_recomendacion"]=True
    page.reload(wait_until="networkidle")
    assert not panel.get_by_role("button",name="Seleccionar combinación recomendada").count()
    assert panel.get_by_role("button",name="Actualizar recomendación").is_visible()
    assert not generation
    panel.get_by_role("button",name="Actualizar recomendación").click()
    page.get_by_role("alert").filter(has_text="Generación simulada").wait_for()
    assert len(generation)==1
    fixture["recomendacion_ia"]={"estado":"alternativas","origen":"ia","motivo":"No cubre agenda semanal.","orientacion":"Buscar agenda semanal y autenticación.","pendientes":["Agenda semanal"],"base":None,"complementos":[]}
    fixture["puede_generar_recomendacion"]=False
    page.reload(wait_until="networkidle")
    assert panel.get_by_text("Buscar agenda semanal y autenticación.",exact=True).is_visible()
    panel.get_by_role("button",name="Buscar alternativas").click()
    page.get_by_role("alert").filter(has_text="Búsqueda simulada").wait_for()
    assert alternatives==[{"orientacion":"Buscar agenda semanal y autenticación."}]
    assert not writes and not errors,(writes,errors)
    print("PASS controlled browser: stale advice, explicit refresh, orientation passed to alternative search; no real writes or IA")
    b.close()
