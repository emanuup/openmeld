"""Short UI checks with controlled API responses; no real IA or projects."""
import json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
BASE="http://localhost:5173"
pid="fixture-grill-libertad"
with sync_playwright() as pw:
    b=pw.chromium.launch()
    for w,h in [(1440,900),(390,844)]:
        page=b.new_page(viewport={"width":w,"height":h},accept_downloads=True)
        uso={"entrada":120000,"salida":2000,"llamadas":5,"tope":None,"agotado":False,"presupuesto_usuario":True}
        req={"nombre_negocio":"Panel de prueba","tipo":"web","productos":[],"publico":"Equipo","colores":[],"tono":"","idioma":"español","funcionalidades":["Guardar precio"],"textos":{"eslogan":"","titular_portada":"","subtitulo_portada":"","boton_portada":""},"fuera_de_alcance":[],"objetivo":"Consultar precio","criterios_aceptacion":["Guardar precio"]}
        state={"id":pid,"status":"entrevista","descripcion":"Panel","events":[],"uso":uso,"revision_requisitos":True,"requisitos_confirmados":False,
            "requisitos":req,"preguntas":[],"preguntas_previas":[{"id":"q1","pregunta":"¿Qué necesitas?","ejemplo":""}],"respuestas_previas":{"q1":"Guardar precio exacto"},"ronda":2,"entrega":False}
        page.route("**/api/projects/"+pid,lambda r:r.fulfill(json=state))
        page.route("**/api/projects/"+pid+"/events",lambda r:r.fulfill(status=200,content_type="text/event-stream",body="event: fin\ndata: {}\n\n"))
        calls=[]
        def budget(r):
            val=r.request.post_data_json["tokens"];calls.append(val)
            uso.update(tope=val,agotado=val is not None and val<=122000)
            r.fulfill(json=uso)
        page.route("**/api/projects/"+pid+"/budget",budget)
        def report(r):
            assert r.request.headers.get("x-sesion")
            r.fulfill(status=200,content_type="text/markdown; charset=utf-8",body="# Informe de requisitos\nGuardar precio exacto")
        page.route("**/api/projects/"+pid+"/requirements-report",report)
        page.goto(BASE+"/proyecto/"+pid)
        expect(page.get_by_text("Informe de requisitos · Grill Me",exact=True)).to_be_visible()
        expect(page.get_by_text("Borrador para revisar",exact=False)).to_be_visible()
        with page.expect_download() as d:
            page.get_by_role("button",name="Descargar informe").click()
        assert "Guardar precio exacto" in Path(d.value.path()).read_text(encoding="utf-8")
        page.get_by_text("Consumo de IA y presupuesto opcional",exact=True).click()
        expect(page.get_by_text("Sin límite interno",exact=False).first).to_be_visible()
        field=page.get_by_label("Presupuesto de tokens (vacío = sin límite interno)")
        field.fill("100000")
        page.get_by_role("button",name="Guardar presupuesto").click()
        expect(page.get_by_role("button",name="Confirmar y buscar")).to_be_disabled()
        field.fill("")
        page.get_by_role("button",name="Guardar presupuesto").click()
        expect(page.get_by_role("button",name="Confirmar y buscar")).to_be_enabled()
        assert calls==[100000,None],calls
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        print(f"{w}x{h}: registered usage above old ceiling, draft report download, optional cap and removal")
        page.close()
    b.close()
