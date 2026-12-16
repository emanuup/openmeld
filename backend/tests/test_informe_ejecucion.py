"""Report projection, owner-only API, real Chromium via controlled fixture. No IA/network/quota."""
import asyncio, json, os, sys, tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-informe-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app.main import app
    from app import store,ia,informe_ejecucion as inf
    from app.agentes.entrevistador import Entrevista
    from app.ia import llm_locales
    sid="fixture_informe_00000001"
    h={"X-Sesion":sid}
    motor={"proveedor":"local-lmstudio","modelo":"fixture-model","sesion":sid}
    async def preparar():
        uso=ia.uso_nuevo()
        uso.update(entrada=120, salida=30,llamadas=2)
        with ia.conexion(motor),ia.presupuesto(uso),patch.object(llm_locales,"estructurado",AsyncMock(return_value=(Entrevista(resumen="fixture",preguntas=[]),17,5))):
            await ia.estructurado("entrevista","fixture","fixture",Entrevista,100)
        assert uso["por_motor"]==[{"tarea":"entrevista","proveedor":"local-lmstudio","modelo":"fixture-model","entrada":17,"salida":5,"llamadas":1}]
        raiz=Path(tmp)/"fuente";raiz.mkdir()
        (raiz/"package.json").write_text(json.dumps({"dependencies":{"react":"^19.0.0"},"devDependencies":{"vite":"6.4.6"}}))
        (raiz/"package-lock.json").write_text(json.dumps({"packages":{"node_modules/react":{"version":"19.0.0"},"node_modules/vite":{"version":"6.4.6"}}}))
        stack=inf.stack_declarado(raiz,None)
        assert {x["nombre"] for x in stack}=={"Node.js / npm","React","Vite"}
        assert "19.0.0" in next(x["evidencia"] for x in stack if x["nombre"]=="React")
        req={"nombre_negocio":"Panel de prueba","objetivo":"Guardar precio","criterios_aceptacion":["Guardar precio","Mostrar precio"],"funcionalidades":["Panel"],"productos":[],"colores":[],"publico":"Equipo","tipo":"web","idioma":"español","tono":"","fuera_de_alcance":[],"textos":{"eslogan":"","titular_portada":"","subtitulo_portada":"","boton_portada":""}}
        q=[{"id":"q1","pregunta":"¿Qué quieres?"},{"id":"q2","pregunta":"¿Quién lo usa?"}]
        def event(agente,estado,datos=None):return {"agente":agente,"estado":estado,"datos":datos,"mensaje":"fixture","t":"2026-12-13T18:00:00Z"}
        def cand(name,seg,ex=False,sug=False):
            return {"repo":"fixture/"+name,"licencia":"MIT","pertinente":True,"excluido":ex,"sugerida":sug,"seguridad":{"estado":seg},"criterios":[]}
        def review(name,state,guard):
            return {"repo":"fixture/"+name,"estado":state,"commit":"a"*40,"controles":[{"id":"guarddog","nombre":"GuardDog","estado":guard}]}
        prot={"estado":"finalizada","total":4,"repositorios":[review("base","sin_hallazgos","ok"),review("blocked","bloqueado","bloqueado"),review("pending","pendiente","ok")]}
        tests=[{"id":x,"nombre":x,"estado":"ok","detalle":"Comprobación fixture","herramienta":"fixture"} for x in ("instalacion","build","humo","licencia")]
        tests.append({"id":"lint","nombre":"Lint","estado":"omitida","detalle":"Sin script","herramienta":"ESLint"})
        acept=[{"criterio":c,"estado":"verificada","evidencia":"Prueba exacta"} for c in req["criterios_aceptacion"]]
        acept[1]["e2e"]={"suite":"fixture-suite","casos":[{"escenario":"mostrar precio","estado":"ok","pasos":[{"paso":1,"accion":"visible","nombre":"Precio","estado":"ok"}]}]}
        plan={"version":"fixtureplan","aprobado":True,"alcance":"Módulo declarado","componentes":[{"repo":"fixture/base","commit":"a"*40,"licencia":"MIT","constructor":"Vite","seguridad":{"estado":"sin_hallazgos"}}],"tareas":[{"id":"validar","titulo":"Validar","rol":"validador","estado":"listo"}],"capacidades":{"subagentes_nativos":False},"roles":{"validador":{"proveedor":"not-used","modelo":"never-called"}}}
        p={"id":"fixture-informe","status":"listo","descripcion":"Panel","requisitos":req,"requisitos_confirmados":True,"resultado_funcional":"verificado",
           "events":[event("Entrevistador","pregunta",{"preguntas":[q[0]]}),event("Entrevistador","pregunta",{"preguntas":[q[1]]}),event("Entrevistador","listo",{"requisitos":req}),event("Protección","listo",{"proteccion":prot}),event("Tester","listo")],
           "preguntas_previas":q,"respuestas_previas":{"q1":"Panel","q2":"Equipo"},"conexion":motor,"uso":uso,
           "busqueda_informe":{"total":4,"consultas":2,"fallidas":0,"peticiones_http":6,"cache_local_aciertos":3,"mapas":2},"candidatos":[cand("base","sin_hallazgos",sug=True),cand("blocked","bloqueado",ex=True),cand("pending","pendiente"),cand("other","pendiente")],"seleccion":["fixture/base"],"plan_integracion":plan,
           "ejecucion_informe":{"version_plan":"fixtureplan","stack":stack,"fuentes_revisadas":[{"repo":"fixture/base","commit":"a"*40}],"adaptacion":{"resumen":"Montaje declarado","cambios":[{"aplicado":True}]},"validacion":tests,"aceptacion":acept,"informe":{"resumen":"Comentario registrado","problemas":[{"gravedad":"media","problema":"Lint omitido","correccion":"Añadir lint"}]},"informe_con_modelo":True}}
        await store.put_project(p)
    asyncio.run(preparar())
    def metricas(r):return {m["nombre"]:m["valor"] for sec in r["secciones"] for m in sec["metricas"]}
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
        base="/api/projects/fixture-informe/execution-report"
        r=c.get(base,headers=h)
        assert r.status_code==200 and r.headers["cache-control"]=="no-store"
        data=r.json();m=metricas(data)
        assert data["estado"]=="verificado"
        assert [m[k] for k in ("Peticiones HTTP reales","Reutilizaciones de datos locales","Mapas estructurales")]==[6,3,2]
        assert "Escenario E2E" in json.dumps(data,ensure_ascii=False)
        assert [m[k] for k in ("Preguntas registradas","Respuestas guardadas","Criterios confirmados","Resultados recibidos por OpenMeld","GuardDog sin hallazgos","Todos los controles sin hallazgos","Bloqueados por seguridad","Opciones elegibles","Sugerencias","Seleccionados","Criterios comprobados","Pruebas omitidas","Total registrado","Llamadas sin atribución histórica")]==[2,2,2,4,2,1,1,4,1,1,2,1,172,2],m
        assert "not-used" not in r.text and sid not in r.text
        assert "fixture/pending" in r.text and "Seleccionable para revisión" in r.text
        md=c.get(base+"?formato=md",headers=h)
        assert md.status_code==200 and "attachment" in md.headers["content-disposition"]
        assert md.text==inf.markdown(data)
        assert c.get(base,headers={"X-Sesion":"fixture_informe_ajena_01"}).status_code==404
        assert c.get(base).status_code in (400,404)
        assert c.get(base+"?formato=html",headers=h).status_code==422
        p=store.get_project("fixture-informe")
        p["ejecucion_informe"]["aceptacion"][1]["estado"]="pendiente_revision"
        partial=c.get(base,headers=h).json()
        assert partial["estado"]=="revision" and metricas(partial)["Criterios sin verificar"]==1
        p["status"]="error";p["plan_integracion"]["version"]="new-plan"
        p["error"]="GuardDog: revisión pendiente"
        stale=c.get(base,headers=h).json()
        assert stale["estado"]=="error" and metricas(stale)["Pruebas correctas"] is None
        assert "Comentario registrado" not in json.dumps(stale)
        p["status"]="trabajando"
        live=c.get(base,headers=h)
        assert live.status_code==200 and live.json()["estado"]=="en_curso"
        # Historical incomplete interview: don't turn unknown into zero.
        asyncio.run(store.put_project({"id":"hist","status":"error","descripcion":"Chatbot","conexion":motor,"events":[],"uso":ia.uso_nuevo(),"preguntas_previas":[{"id":"q1","pregunta":"Pregunta histórica"}],"respuestas_previas":{"q1":"Respuesta"}}))
        historic=c.get("/api/projects/hist/execution-report",headers=h).json()
        assert historic["estado"]=="error" and metricas(historic)["Preguntas registradas"]==1
        assert metricas(historic)["Resultados recibidos por OpenMeld"] is None and metricas(historic)["GuardDog sin hallazgos"] is None
        print("Actual report API: exact counts, owner auth, equivalent Markdown, no invented model attribution, stale plan/partial/unknown states OK")
        # Real browser renders the actual projection through the TestClient, not a fabricated report.
        from playwright.sync_api import sync_playwright,expect
        p["status"]="listo";p["plan_integracion"]["version"]="fixtureplan";p["ejecucion_informe"]["aceptacion"][1]["estado"]="verificada"
        p["vista_previa"]=None;p["entrega"]=False
        with sync_playwright() as pw:
            browser=pw.chromium.launch()
            for w,hh in [(1440,900),(390,844)]:
                page=browser.new_page(viewport={"width":w,"height":hh},accept_downloads=True)
                # Only the controlled project's routes; no real account/browser session.
                def route(r):
                    url=r.request.url.split("/api/",1)[1]
                    rr=c.get("/api/"+url,headers=h)
                    r.fulfill(status=rr.status_code,body=rr.content,content_type=rr.headers.get("content-type","application/json"))
                page.route("**/api/projects/fixture-informe",route)
                page.route("**/api/projects/fixture-informe/execution-report*",route)
                page.route("**/api/projects/fixture-informe/events",lambda r:r.fulfill(status=200,content_type="text/event-stream",body="event: fin\ndata: {}\n\n"))
                page.set_default_timeout(7000)
                page.on("pageerror",lambda exc:print("CHROMIUM ERROR",exc,flush=True))
                # Vite may take longer on a cold load; wait for the actual UI
                # elements below rather than unrelated load-blocking resources.
                page.goto("http://localhost:5173/proyecto/fixture-informe",wait_until="domcontentloaded",timeout=20000)
                page.get_by_role("button",name="Ver informe final").click()
                panel=page.get_by_role("region",name="Informe final de ejecución y entrega")
                expect(panel).to_be_visible()
                expect(panel.get_by_text("Entrega verificada dentro del alcance comprobado",exact=True)).to_be_visible()
                sec=panel.locator("section").filter(has_text="4. Te protege")
                sec.get_by_text("Ver detalle (3)",exact=True).click()
                expect(sec.get_by_text("fixture/blocked",exact=True)).to_be_visible()
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                with page.expect_download() as download:
                    panel.get_by_role("button",name="Descargar informe (.md)").click()
                txt=Path(download.value.path()).read_text(encoding="utf-8")
                assert "GuardDog sin hallazgos: 2" in txt and "Total registrado: 172" in txt
                page.get_by_role("button",name="Cerrar informe").click()
                expect(panel).to_have_count(0)
                print(f"{w}x{hh}: actual report view, detail, download and close OK")
                page.close()
            browser.close()
