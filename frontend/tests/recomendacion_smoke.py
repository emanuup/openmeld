"""Browser QA for the unified Eliges list. No writes to real projects and no provider calls.
Run while localhost dev servers are active: python frontend/tests/recomendacion_smoke.py PROJECT_ID
"""
import copy
import json
import sys
import httpx
from playwright.sync_api import sync_playwright,expect

pid=sys.argv[1]
url="http://localhost:5173/proyecto/"+pid
payload=httpx.get("http://127.0.0.1:8000/api/projects/"+pid,timeout=45).json()
assert payload["status"]=="esperando_aprobacion"
assert payload["recomendacion_ia"]["estado"] in ("lista","sin_fuentes","desactualizada","pendiente")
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
    page.goto(url,timeout=45000)
    panel=page.get_by_role("list",name="Repositorios")
    expect(panel).to_be_visible(timeout=45000)
    expect(panel.locator(".om-r-carta")).to_have_count(len(payload["candidatos"]))
    assert not page.get_by_role("button",name="Sugerencias",exact=False).count()
    assert not page.get_by_role("button",name="Actualizar recomendación").count()
    assert not writes
    permitidos={c["repo"] for c in payload["candidatos"] if not c.get("bloqueo_seleccion")}
    assert panel.locator("input:enabled").count()==len(permitidos)
    activas=set(payload.get("seleccion",[])) & permitidos
    if activas:
        sidebar=page.get_by_role("region",name="Tu selección")
        expect(sidebar.get_by_role("listitem")).to_have_count(len(activas))
        panel.locator(".om-r-carta").nth(len(payload["candidatos"])//2).scroll_into_view_if_needed()
        expect(sidebar).to_be_in_viewport()
        page.set_viewport_size({"width":390,"height":844})
        panel.locator(".om-r-carta").nth(len(payload["candidatos"])//2).scroll_into_view_if_needed()
        abrir=sidebar.get_by_role("button",name="Tu selección",exact=False)
        expect(abrir).to_be_in_viewport()
        abrir.click()
        expect(sidebar.get_by_role("listitem").first).to_be_in_viewport()
        abrir.click()
        page.set_viewport_size({"width":1440,"height":900})
    print("PASS read-only saved project, one row per source")
    fixture=copy.deepcopy(payload)
    fixture["events"]=[]
    fixture["ampliacion_disponible"]=None
    fixture["revision_evidencias"]=None
    fixture["proteccion_reintento"]=True
    original=copy.deepcopy(fixture["candidatos"][0])
    def fuente(name,points,state):
        c=copy.deepcopy(original)
        repo="fixture/"+name
        e={"id":"E"+name,"repo":repo,"commit":"a"*40,"ruta":"src/booking.ts","desde":2,"hasta":20}
        auth={"sso":"indicios","api":"no_detectado","evidencia_sso":["package.json: next-auth"],"evidencia_api":[]}
        c.update(repo=repo,bloqueo_seleccion=None,url="https://github.com/"+repo,licencia="MIT",licencia_veredicto="aprobada",sugerida=True,excluido=False,razon_exclusion=None,puntos=points,commit="a"*40,seguridad={"estado":state,"pruebas":[]},autenticacion=auth,calificacion={"estado":"evaluada","priorizar":False,"puntos":points,"cobertura":"Fixture"},evidencia_inspeccion=[e])
        f={"repo":repo,"aporte":"Aporta una capacidad del proyecto.","referencias":[e["id"]],"commit":c["commit"],"licencia":c["licencia"],"seguridad":state,"autenticacion":auth,"evidencias":[e]}
        return c,f
    base,base_rec=fuente("agenda",67,"sin_hallazgos")
    comp,comp_rec=fuente("auth",60,"con_avisos")
    high,_=fuente("high-score",99,"sin_hallazgos")
    fixture["candidatos"]=[high,comp,base]
    fixture["calificaciones_pendientes"]=[]
    fixture["solo_complementos"]=[comp["repo"]]
    comp["sugerida"]=False
    fixture["fuentes_admisibles_recomendacion"]=[c["repo"] for c in fixture["candidatos"]]
    fixture["recomendado"]=high["repo"]  # Legacy technical ranking is NOT the final IA decision.
    fixture["seleccion"]=[]
    fixture["recomendacion_ia"]={"estado":"lista","origen":"ia","version":"c"*64,"motivo":"La combinación cubre agenda y autenticación con menos adaptación.","integracion":"Adaptar los componentes y comprobar las interfaces.","pendientes":["Probar las reservas duplicadas."],"base":base_rec,"complementos":[comp_rec]}
    fixture["puede_generar_recomendacion"]=False
    expected=[base["repo"],comp["repo"]]
    fixture["recomendacion_ia"]["descartes"]=[{"repo":high["repo"],"motivo":"Duplica la agenda."}]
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
        assert route.request.method=="PUT"
        fixture["seleccion"]=body["repos"]
        route.fulfill(status=200,content_type="application/json",body='{"ok":true}')
    def search(route):
        alternatives.append(route.request.post_data_json)
        route.fulfill(status=409,content_type="application/json",body=json.dumps({"detail":"Búsqueda simulada"}))
    def generate(route):
        generation.append(route.request.post_data_json)
        route.fulfill(status=409,content_type="application/json",body=json.dumps({"detail":"Generación simulada"}))
    page.route("**/api/projects/"+pid+"/events",lambda r:r.fulfill(content_type="text/event-stream",body="event: fin\ndata: {}\n\n"))
    page.route("**/api/projects/"+pid,get_project)
    page.route("**/api/projects/"+pid+"/selection",select)
    page.route("**/api/projects/"+pid+"/investigation/alternatives",search)
    page.route("**/api/projects/"+pid+"/recommendation",generate)
    page.reload(wait_until="networkidle")
    expect(panel.locator(".om-r-carta")).to_have_count(3)
    expect(panel.locator(".om-r-carta").first).to_contain_text("Base recomendada por la IA")
    expect(panel.locator(".om-r-carta").nth(1)).to_contain_text("Complemento recomendado por la IA")
    first=panel.locator(".om-r-carta").first
    motivo=first.locator(".om-motivo-ia > summary")
    expect(motivo).to_contain_text("67/100")
    expect(motivo).to_contain_text("¿Por qué lo recomienda?")
    expect(first.get_by_text("Aporta una capacidad",exact=False)).not_to_be_visible()
    motivo.click()
    expect(first.get_by_text("Aporta una capacidad",exact=False)).to_be_visible()
    expect(first.get_by_text("La combinación cubre",exact=False)).to_be_visible()
    panel.locator(".om-r-carta").last.get_by_text("Ver valoración",exact=True).click()
    expect(panel.locator(".om-r-carta").last).to_contain_text("Duplica la agenda.")
    panel.get_by_text("Evidencias de la IA (1)",exact=True).first.click()
    assert "a"*40 in panel.get_by_role("link",name="src/booking.ts",exact=False).first.get_attribute("href")
    assert not selection and not generation
    opened=[]
    def failed_open(route):
        assert fixture["seleccion"]==expected
        opened.append(True)
        route.fulfill(status=409,json={"detail":"No se pudo abrir el plan de prueba."})
    page.route("**/api/projects/"+pid+"/orchestration",failed_open)
    avanzar=page.get_by_role("button",name="Continuar a Orquestación")
    # A recommendation is advisory. Users can start with any manual choice.
    panel.get_by_role("checkbox",name="Seleccionar fixture/auth").click()
    expect(avanzar).to_be_enabled()
    expect(panel.locator(".om-r-carta").nth(1).get_by_text("Aporta una capacidad",exact=False)).to_be_visible()
    panel.get_by_role("checkbox",name="Seleccionar fixture/agenda").click()
    expect(avanzar).to_be_enabled()
    assert selection==[{"repos":[comp["repo"]]},{"repos":expected}]
    resumen=page.get_by_role("region",name="Tu selección")
    expect(resumen.get_by_role("listitem").first).to_contain_text("fixture/agenda")
    expect(resumen.get_by_role("listitem").last).to_contain_text("fixture/auth")
    expect(resumen.get_by_role("heading")).to_have_text("Tu selección (2)")
    avanzar.click()
    page.get_by_role("alert").filter(has_text="No se pudo abrir el plan de prueba.").wait_for()
    assert len(opened)==1
    page.reload(wait_until="networkidle")
    expect(avanzar).to_be_enabled()
    assert len(selection)==2 and not generation
    page.set_viewport_size({"width":390,"height":844})
    assert page.evaluate("document.documentElement.scrollWidth<=window.innerWidth+1")
    resumen.get_by_role("button",name="Tu selección (2)").click()
    resumen.get_by_role("button",name="Quitar fixture/auth").click()
    expect(resumen.get_by_role("listitem")).to_have_count(1)
    expect(panel.get_by_role("checkbox",name="Seleccionar fixture/auth")).not_to_be_checked()
    resumen.get_by_role("button",name="Tu selección (1)").click()
    # A saved ungraded base remains selectable. The recommendation order survives reload.
    fixture["calificaciones_pendientes"]=[high["repo"]]
    fixture["ampliacion_disponible"]={"evaluar":1,"verificar":0}
    fixture["seleccion"]=[high["repo"]]
    high["calificacion"]={"estado":"pendiente"}
    fixture["fuentes_admisibles_recomendacion"]=expected
    page.reload(wait_until="networkidle")
    expect(first).to_contain_text("fixture/agenda")
    expect(panel.locator(".om-r-carta").nth(1)).to_contain_text("fixture/auth")
    expect(avanzar).to_be_enabled()
    sin_nota=panel.get_by_role("checkbox",name="Seleccionar fixture/high-score")
    expect(sin_nota).to_be_enabled()
    expect(sin_nota).to_be_checked()
    calificar=page.get_by_role("button",name="Calificar 1 pendiente con IA")
    expect(calificar).to_be_visible()
    grades=[]
    def grade(route):
        grades.append(route.request.method)
        fixture.update(calificaciones_pendientes=[],seleccion=[base["repo"]],ampliacion_disponible=None)
        high["calificacion"]={"estado":"evaluada","puntos":0}
        route.fulfill(json={"ok":True})
    page.route("**/api/projects/"+pid+"/assembly/explore?solo_calificar=true",grade)
    sin_nota.click()
    expect(sin_nota).not_to_be_checked()
    panel.get_by_role("checkbox",name="Seleccionar fixture/agenda").click()
    expect(avanzar).to_be_enabled()
    calificar.click()
    expect(avanzar).to_be_enabled()
    expect(sin_nota).to_be_enabled()
    assert grades==["POST"] and not writes
    checks=[]
    def validate(route):
        checks.append(1)
        fixture.update(proteccion_reintento=False,revision_evidencias={"estado":"completada","informe":{
            "veredicto":"Informe guardado","conclusion":"Prueba","consumo":{"tokens":10},
            "validacion_ia":{"estado":"completada","decision":"revisar","motivo":"Revisar la agenda.","fuentes":["fixture/agenda"]}}})
        route.fulfill(json={"ok":True,"validacion_solo":True})
    page.route("**/api/projects/"+pid+"/protection/retry",validate)
    validar=page.get_by_role("button",name="Validar informe con IA")
    validar.click()
    expect(panel.locator(".om-r-carta").first).to_contain_text("Revisar la agenda.")
    page.reload(wait_until="networkidle")
    expect(validar).to_have_count(0)
    expect(avanzar).to_be_enabled()
    assert checks==[1] and not writes and not errors,(checks,writes,errors)
    fixture["recomendacion_ia"]={"estado":"alternativas","origen":"ia","motivo":"No cubre agenda semanal.","orientacion":"Buscar agenda semanal y autenticación."}
    page.reload(wait_until="networkidle")
    page.get_by_role("button",name="Buscar alternativas").click()
    page.get_by_role("alert").filter(has_text="Búsqueda simulada").wait_for()
    assert alternatives==[{"orientacion":"Buscar agenda semanal y autenticación."}]
    assert not writes and not errors,(writes,errors)
    print("PASS one list, AI reasons, explicit choice, planning failure recovery, one validation, reload, alternatives")
    b.close()
