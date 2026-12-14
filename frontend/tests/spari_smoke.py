"""SPARI UI smoke: real Chromium and controlled project API, no model usage."""
import re
from playwright.sync_api import sync_playwright, expect

BASE = "http://localhost:5173"
PID = "fixture-spari-ui"
repo = "fixture/base"
donor = "fixture/donor"
ref = {"id":"E-fixture","repo":donor,"commit":"b"*40,"ruta":"src/board.js","desde":1,"hasta":4}
candidate = {"repo":repo,"url":"https://github.com/"+repo,"descripcion":"Fixture board","estrellas":10,"licencia":"MIT",
             "licencia_veredicto":"aprobada","ultimo_cambio":"2026-12-01","constructor":"Vite","riesgos":[],"criterios":[],
             "puntos":90,"excluido":False,"razon_exclusion":None,"verificada":False,"recomendado":True,"sugerida":True,
             "pertinente":True,"seguridad":{"estado":"sin_hallazgos","pruebas":[]},"capacidades_spari":["Mover tareas"],
             "analisis_trasplante":{"estado":"indicios","archivos":2,"sin_resolver":0,"paquetes":["npm:fixture"]},
             "calificacion":{"estado":"evaluada","decisiones_reuso":[{"capacidad":"Mover tareas","decision":"COMPOSE","motivo":"Combinar base y componente",
              "repos":[repo,donor],"referencias":[ref["id"]],"delta_propio":"Adaptar retorno"}],"evidencias_reuso":[ref]}}
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for w,h in [(1440,900),(390,844)]:
        page = browser.new_page(viewport={"width":w,"height":h})
        page.set_default_timeout(15000)
        calls=[]
        def projects(route):
            if route.request.method=="POST":
                calls.append(route.request.post_data_json)
                route.fulfill(json={"id":PID})
            else:
                route.fulfill(json=[])
        page.route("**/api/projects",projects)
        state={"id":PID,"descripcion":"Tablero de tareas","status":"esperando_aprobacion","events":[],
               "uso":{"entrada":0,"salida":0,"llamadas":0,"tope":None,"agotado":False},"entrega":False,
               "spari":True,"candidatos":[candidate],"recomendado":repo,"seleccion":[repo],"proveedor_ia":"codex","modelo_ia":"fixture"}
        page.route("**/api/projects/"+PID,lambda route:route.fulfill(json=state))
        page.route("**/api/projects/"+PID+"/events",lambda route:route.fulfill(content_type="text/event-stream",body="event: fin\ndata: {}\n\n"))
        page.goto(BASE+"/inicio",wait_until="domcontentloaded")
        toggle=page.get_by_role("checkbox",name=re.compile("Reutilizaci.n inteligente"))
        expect(toggle).to_be_checked()
        toggle.uncheck();expect(toggle).not_to_be_checked()
        toggle.check();expect(toggle).to_be_checked()
        transplant=page.get_by_role("checkbox",name=re.compile("Trasplante de funcionalidades"))
        expect(transplant).to_be_checked()
        transplant.uncheck();expect(transplant).not_to_be_checked()
        transplant.check();toggle.uncheck();expect(transplant).to_be_disabled();expect(transplant).not_to_be_checked()
        toggle.check();expect(transplant).to_be_checked()
        assert not calls
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.goto(BASE+"/proyecto/"+PID,wait_until="domcontentloaded")
        page.locator("summary").filter(has_text="Por qué").first.click()
        expect(page.get_by_text("Capacidades investigadas: Mover tareas")).to_be_visible()
        expect(page.get_by_text(re.compile("Trasplante: indicios; 2 archivos"))).to_be_visible()
        expect(page.get_by_text("Decisiones de reutilización (SPARI)")).to_be_visible()
        expect(page.get_by_text("COMPOSE",exact=True)).to_be_visible()
        expect(page.get_by_text("Código faltante: Adaptar retorno")).to_be_visible()
        link=page.get_by_role("link",name="fixture/donor/src/board.js",exact=False)
        expect(link).to_have_attribute("href",f"https://github.com/{donor}/blob/{'b'*40}/src/board.js#L1-L4")
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        state.update(status="orquestacion",plan_integracion={"version":"a"*16,"aprobado":False,"esquema":2,"ciclos":None,
            "alcance":"Plan de prueba","bloqueos":[],"criterios":["Mover tareas"],"componentes":[{"repo":repo,"commit":"a"*40,"licencia":"MIT","seguridad":{"estado":"sin_hallazgos"}}],
            "tareas":[],"roles":{},"propuesta":{"resumen":"Plan con SPARI","cobertura":[],"pendientes":[]},
            "historias":[{"id":"H001","criterio":"Mover tareas","repos":[repo,donor],"enfoque":"Adaptar componente","archivos":["src/board.js"],"depende":[],
                          "comprobacion":{"tipo":"texto_visible","texto":"Listo","boton":""},"tipo":"ajustar","modelo":{"proveedor":"codex","modelo":"fixture"},
                          "estado":"pendiente","intentos":0,"spari":True,"delta_propio":"Adaptar retorno","evidencias_reuso":[ref],
                          "trasplante":{"estado":"indicios","destinos":["src/board.js"],"fuentes":[{"repo":donor,"commit":"b"*40,"estrategia":"fuente","mapa":{"semillas":["src/board.js"],"archivos":[{"ruta":"src/board.js"}],"sin_resolver":[],"compartidos":[],"pruebas":[]},"compatibilidad":[{"paquete":"npm:fixture","estado":"no_declarado_destino","origen":["1.0.0"],"destino":[]}]}]}}]})
        page.reload(wait_until="domcontentloaded")
        page.locator("summary").filter(has_text="Mover tareas").first.click()
        expect(page.get_by_text("Delta propio (SPARI):",exact=True)).to_be_visible()
        page.get_by_text("Contrato de trasplante (indicios)",exact=True).click()
        expect(page.get_by_text("Destinos autorizados: src/board.js")).to_be_visible()
        expect(page.get_by_text(re.compile("npm:fixture: no_declarado_destino"))).to_be_visible()
        page.get_by_text("Evidencias de reutilización",exact=True).click()
        expect(page.get_by_role("link",name=donor+"/src/board.js")).to_be_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not calls
        print(f"{w}x{h}: toggle, candidate decisions, pinned evidence, plan delta and responsive UI OK")
        page.close()
    browser.close()
