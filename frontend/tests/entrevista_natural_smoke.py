"""Conversation UI, follow-up and confirmation using API fixtures, no inference."""
from playwright.sync_api import sync_playwright, expect

BASE="http://localhost:5173"
with sync_playwright() as p:
    try: browser=p.chromium.launch()
    except Exception: browser=p.chromium.launch(channel="chrome")
    for width,height in [(1440,900),(390,844)]:
        page=browser.new_page(viewport={"width":width,"height":height})
        q={"id":"objetivo","pregunta":"¿Qué quieres crear?","ejemplo":"Un tablero de tareas"}
        q2={"id":"pregunta_1","pregunta":"¿Qué acciones debe tener?","ejemplo":"Mover tareas entre columnas"}
        state={"id":"fixture-grill","descripcion":"Hola, quiero crear algo","modo":"personal","status":"entrevista",
               "events":[{"agente":"Entrevistador","estado":"pregunta","mensaje":"Aclaremos tu idea","t":"2026-12-13"}],
               "preguntas":[q],"ronda":1,"uso":{"entrada":0,"salida":0,"llamadas":0,"tope":80000,"agotado":False},
               "entrega":False,"proveedor_ia":"codex","modelo_ia":"fixture"}
        def answer(route):
            data=route.request.post_data_json["respuestas"]
            assert data=={"objetivo":"Un tablero Kanban"},data
            state.update(preguntas=[q2],preguntas_previas=[q],respuestas_previas=data,ronda=2)
            route.fulfill(json={"ok":True})
        page.route("**/api/projects/fixture-grill/events",lambda r:r.fulfill(content_type="text/event-stream",body='event: fin\ndata: {"status":"entrevista"}\n\n'))
        page.route("**/api/projects/fixture-grill",lambda r:r.fulfill(json=state))
        page.route("**/api/projects/fixture-grill/answers",answer)
        page.goto(BASE+"/proyecto/fixture-grill")
        expect(page.get_by_role("heading",name="Definamos tu proyecto")).to_be_visible()
        with page.expect_popup() as docs:
            page.get_by_role("link",name="Documentación",exact=True).click()
        guide=docs.value
        expect(guide).to_have_url(BASE+"/documentacion")
        expect(guide.get_by_role("heading",level=1)).to_contain_text("Aprende a utilizar OpenMeld")
        guide.close()
        expect(page).to_have_url(BASE+"/proyecto/fixture-grill")
        expect(page.get_by_role("textbox",name=q["pregunta"])).to_be_visible()
        expect(page.get_by_role("button",name="Continuar")).to_be_disabled()
        page.get_by_role("textbox",name=q["pregunta"]).fill("Un tablero Kanban")
        page.get_by_role("button",name="Continuar").click()
        expect(page.get_by_role("textbox",name=q2["pregunta"])).to_be_visible()
        expect(page.get_by_text("Un tablero Kanban",exact=True)).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        state.update(preguntas=[],ronda=3)
        page.reload()
        expect(page.get_by_role("button",name="Revisar requisitos")).to_be_enabled()
        state.update(revision_requisitos=True,requisitos={"nombre_negocio":"Tablero","tipo":"web","publico":"equipo","productos":[],"colores":[],"funcionalidades":["Mover tareas"],"textos":{"titular_portada":""},"fuera_de_alcance":[],"objetivo":"Organizar tareas","compatible_mvp":True})
        page.reload()
        expect(page.get_by_role("heading",name="Confirma lo que acordamos")).to_be_visible()
        expect(page.get_by_text("Organizar tareas",exact=True)).to_be_visible()
        expect(page.get_by_role("button",name="Confirmar y buscar")).to_be_enabled()
        page.get_by_role("button",name="Ajustar requisitos").click()
        expect(page.get_by_role("button",name="Enviar ajuste")).to_be_disabled()
        page.get_by_role("textbox",name="¿Qué quieres corregir o añadir?").fill("Añadir prioridades")
        expect(page.get_by_role("button",name="Enviar ajuste")).to_be_enabled()
        state.update(status="error",puede_retomar_entrevista=True,revision_requisitos=False,error="Error anterior")
        page.reload()
        expect(page.get_by_role("button",name="Retomar entrevista")).to_be_enabled()
        expect(page.get_by_text("Un tablero Kanban",exact=True)).to_be_visible()
        print(f"{width}x{height}: unlimited interview UI, review, correction, recovery OK")
        page.close()
    browser.close()
