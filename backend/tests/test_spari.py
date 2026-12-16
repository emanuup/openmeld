"""SPARI profile end-to-end agent contract tests with controlled model and GitHub.

No external source execution, real model tokens or user project state.
"""
import asyncio
import io
import hashlib
import subprocess
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"), OPENFORGE_LOCAL="1", SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="")
    from app import ia, orquestacion_v2 as v2
    from app.agentes import investigador as inv, calificacion as cal, evaluador as ev, planificador as plan, spari, construccion_autonoma as build
    from app.herramientas import github_investigacion as gh
    from app.validacion import preflight
    from app.models import NuevoProyecto

    from app import trasplante as tr
    use_transplant="--trasplante" in sys.argv
    A, B = "fixture/base", "fixture/donor"
    SHAS = {A:"a"*40, B:"b"*40}
    REQ = {"objetivo":"Tablero", "funcionalidades":["Mover tareas", "Exportar"], "criterios_aceptacion":["Mover tareas", "Exportar"]}
    CANDS = [{"repo":r, "rama":"main", "descripcion":"Tablero", "licencia":"MIT", "archivado":False} for r in SHAS]

    def decision_model(actions, check=None):
        async def model(tarea, system, prompt, schema, max_tokens):
            assert "SPARI" in system, (tarea, system)
            ctx=json.loads(prompt)
            if check: check(ctx)
            action=actions.pop(0)
            return schema.model_validate(action(ctx) if callable(action) else action)
        return model

    async def research():
        state=inv.nuevo_estado()
        def ref(repo): return next(k for k,v in state["evidencias"].items() if v["repo"]==repo)
        def check_free_search(ctx):
            assert "error" not in ctx["ultimo_resultado"]["resultado"]
            assert len(state["consultas"])==1 and not state["estrategia_spari"]
            return {"accion":"buscar","consulta":"kanban","capacidad":"Mover tareas","pregunta_decision":"Que componente mueve tareas","condicion_cierre":"Al hallar implementaciones comparables"}
        actions=[
            {"accion":"buscar","consulta":"sin estrategia"},
            check_free_search,
            {"accion":"leer","repo":A,"ruta":"src/board.js","desde":1,"hasta":1},
            {"accion":"leer","repo":B,"ruta":"src/board.js","desde":1,"hasta":1},
            {"accion":"clasificar","repo":A,"pertinente":True,"capacidades_encontradas":["Inventado"]},
            lambda ctx: (assert_unconfirmed_tag(ctx["ultimo_resultado"]["resultado"]), {"accion":"clasificar","repo":A,"pertinente":True,"capacidades_encontradas":["Mover tareas"],"referencias":[ref(A)]})[1],
            lambda ctx: {"accion":"clasificar","repo":B,"pertinente":True,"capacidades_encontradas":["Mover tareas"],"referencias":[ref(B)]},
            {"accion":"finalizar","motivo":"Mover tareas tiene indicios; exportar pendiente."}
        ]
        with patch.object(ia,"estructurado",side_effect=decision_model(actions)), patch.object(gh,"buscar",AsyncMock(return_value={"repos":CANDS})) as search, patch.object(gh,"fijar",AsyncMock(side_effect=lambda repo,rama:{"commit":SHAS[repo]})), patch.object(gh,"leer",AsyncMock(return_value={"desde":1,"hasta":1,"lineas":[{"linea":1,"texto":"export function move() {}"}]})):
            result=await inv.investigar(REQ,{},estado=state,spari=True)
        assert not actions and search.await_count==2
        assert state["estrategia_spari"][0]["capacidad"]=="Mover tareas"
        assert result["cobertura_spari"]==[
            {"capacidad":"Mover tareas","candidatos":[A,B],"con_indicios":[A,B]},
            {"capacidad":"Exportar","candidatos":[],"con_indicios":[]}]
        print("SPARI research: free query without strategy, optional valid strategy, no invented coverage; two pinned candidates and explicit gap")
        return result

    def assert_unconfirmed_tag(result):
        assert "aviso" in result and result["clasificacion"]["pertinente"]
        assert result["clasificacion"]["capacidades"]==[]

    def assert_error(result):
        assert "error" in result, result

    async def evaluate(result):
        state=cal.nuevo_estado()
        refs={c["repo"]:c["evidencia_inspeccion"][0]["id"] for c in result["repos"]}
        grade={"puntos":90,"cobertura":"indicios","calidad_arquitectura":"modular","reutilizacion":"componente","esfuerzo_adaptacion":"limitado","compatibilidad":"pendiente de prueba","licencias":"MIT","priorizar":True}
        composition={"capacidad":"Mover tareas","decision":"COMPOSE","motivo":"Base y complemento","repos":[A,B],"referencias":[refs[A],refs[B]]}
        def rate(repo,decisions):
            return {"accion":"calificar","repo":repo,"valoracion":{**grade,"decisiones_reuso":decisions}}
        actions=[
            rate(A,[{**composition,"referencias":[refs[A],"inventada"]}]),
            lambda ctx:(assert_error(ctx["ultimo_resultado"]),rate(A,[{**composition,"decision":"BUILD","delta_propio":""}]))[1],
            lambda ctx:(assert_error(ctx["ultimo_resultado"]),rate(A,[composition]))[1],
            rate(B,[{"capacidad":"Mover tareas","decision":"REFERENCE","motivo":"Codigo de referencia","repos":[B],"referencias":[refs[B]]}]),
            {"accion":"finalizar","motivo":"Cobertura parcial"}
        ]
        async def ficha(c,categoria):
            return {**c,"constructor":"Vite","licencia_veredicto":"aprobada","excluido":False,"riesgos":[],"criterios":[]}
        base_zip=archive("export function move() { return 1; }") if use_transplant else b"base"
        donor_zip=archive("export function move() { return 2; }") if use_transplant else b"donor"
        async def scan(archivo):
            blocked=archivo==donor_zip
            return {"estado":"bloqueado" if blocked else "sin_hallazgos","pruebas":[],"autenticacion":{},"stack":[]}
        with patch.object(ia,"estructurado",side_effect=decision_model(actions)), patch.object(ev,"_ficha",side_effect=ficha), patch.object(ev.github,"descargar",AsyncMock(side_effect=lambda repo,sha:donor_zip if repo==B else base_zip)), patch.object(preflight,"archivo",side_effect=scan):
            final=await ev.evaluar(result["repos"],REQ,{},estado_calificacion=state,spari=True,trasplante=use_transplant)
        assert not actions
        grades={c["repo"]:c for c in final["candidatos"]}
        assert grades[A]["calificacion"]["referencias"]==[refs[A]]
        assert set(e["repo"] for e in grades[A]["calificacion"]["evidencias_reuso"])=={A,B}
        assert grades[B]["excluido"] and not grades[B]["sugerida"]
        if use_transplant:
            assert grades[A]["analisis_trasplante"]["archivos"]==1
            assert "analisis_trasplante" not in grades[B]
        assert any(x["repo"]==B and x["estado"]=="bloqueado" for x in grades[A]["calificacion"]["decisiones_reuso"][0]["estado_fuentes"])
        print("SPARI evaluator: cross-source evidence persisted; invented evidence and unsupported BUILD rejected; security gate preserved")
        return grades

    def archive(text):
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:
            z.writestr("root/src/board.js",text)
            z.writestr("root/package.json",'{"name":"fixture"}')
        return buf.getvalue()

    async def planning(grades):
        sources={A:archive("export function move() { return 'old'; }"),B:archive("export function move() { return 'new'; }")}
        comps=[{"repo":r,"commit":SHAS[r],"sha256":hashlib.sha256(sources[r]).hexdigest(),"licencia":"MIT","estrategia":"base" if r==A else "fuente","seguridad":{"estado":"sin_hallazgos"},"calificacion":grades[r]["calificacion"],"evidencia":{"editables":["src/board.js"]}} for r in SHAS]
        with patch.object(ia,"estructurado",AsyncMock()) as forbidden:
            try:
                await plan.proponer(REQ,[comps[0],{**comps[1],"seguridad":{"estado":"bloqueado"}}],fuentes=lambda c:sources[c["repo"]],spari=True)
            except ValueError:pass
            else:raise AssertionError("Blocked donor must not reach the plan")
            forbidden.assert_not_awaited()
        refs=[]
        def check(ctx):
            last=ctx["ultimo_resultado"]
            if last and last.get("referencia"):refs.append(last["referencia"])
        def cover(delta,rs):
            return {"accion":"definir","cobertura":{"requisito":"Mover tareas","repos":[A,B],"enfoque":"Adaptar componente","delta_propio":delta,"referencias_reuso":rs,"subtareas":[{"enfoque":"Adaptar retorno","referencias":[refs[0]]}]}}
        actions=[{"accion":"leer","repo":A,"ruta":"src/board.js"},{"accion":"leer","repo":B,"ruta":"src/board.js"},
                 lambda ctx:cover("",refs),lambda ctx:(assert_error(ctx["ultimo_resultado"]),cover("Adaptar retorno",[refs[0],"inventada"]))[1],
                 lambda ctx:(assert_error(ctx["ultimo_resultado"]),cover("Adaptar retorno",refs))[1],{"accion":"finalizar","resumen":"Composicion","pendientes":["Exportar"]}]
        if use_transplant:
            def search_after_read(ctx):
                return {"accion":"buscar_funcion","repo":B,"consulta":"move"}
            def reject_fake_trace(ctx):
                assert "src/board.js" in ctx["ultimo_resultado"]["coincidencias"]["items"]
                return {"accion":"rastrear","repo":B,"referencias":["inventada"]}
            def valid_trace(ctx):
                assert_error(ctx["ultimo_resultado"])
                return {"accion":"rastrear","repo":B,"referencias":[refs[1]]}
            def finish_trace(ctx):
                assert ctx["ultimo_resultado"]["resumen"]["archivos"]==1
                return cover("",refs)
            actions[2:3]=[search_after_read,reject_fake_trace,valid_trace,finish_trace]
        with patch.object(ia,"estructurado",side_effect=decision_model(actions,check)):
            proposal=await plan.proponer(REQ,comps,fuentes=lambda c:sources[c["repo"]],spari=True,trasplante=use_transplant)
        assert not actions and len(proposal.cobertura[0].evidencias_reuso)==2
        stories=v2.construir_historias(REQ["criterios_aceptacion"],[c.model_dump() for c in proposal.cobertura],comps,{"ejecutores":{"proveedor":"fixture","modelo":"fixture"}})
        story=stories[0]
        assert story["delta_propio"]=="Adaptar retorno" and len(story["evidencias_reuso"])==2
        assert not stories[1]["repos"]
        if use_transplant:
            ct=story["trasplante"]
            assert ct["destinos"]==["src/board.js"] and [f["repo"] for f in ct["fuentes"]]==[A,B]
            assert tr.rutas_fuente(ct,B)=={"src/board.js"}
            print("Transplant: server-derived contract with pinned donor trace")
        print("SPARI planning: rejects absent delta and invented source; verified P evidence survives history construction")
        return story

    async def execution(story):
        story.update(spari=True,metodologia="skills-v1")
        refs={}
        actions=iter(["leer", "leer_fuente", "bad_edit", "edit", "finalizar"])
        async def model(tarea,system,prompt,schema,max_tokens):
            assert "SPARI" in system
            ctx=json.loads(prompt)
            assert ctx["delta_propio"]=="Adaptar retorno"
            if schema==v2.Revision:
                assert ctx["fuentes"][0]["repo"]==B and "new" in ctx["despues"]
                return schema(decision="aprobar",evidencia="Fuente observada; cambio limitado")
            last=ctx["ultimo_resultado"]
            if last and last.get("referencia"):
                refs["donor" if last.get("repo")==B else "base"]=last["referencia"]
            action=next(actions)
            if action=="leer": return schema(accion="leer",archivo="src/board.js")
            if action=="leer_fuente": return schema(accion="leer_fuente",repo=B,archivo="src/board.js")
            if action in ("bad_edit","edit"):
                if action=="edit": assert "inventada" in last["error"]
                return schema(accion="editar",archivo="src/board.js",referencia=refs["base"],buscar="'old'",reemplazar="'new'",motivo="Adaptar retorno",referencias_fuente=["inventada" if action=="bad_edit" else refs["donor"]])
            return schema(accion="finalizar",motivo="Cambio listo para prueba")
        donor=archive("export function move() { return 'new'; }")
        source={"repo":B,"commit":SHAS[B],"sha256":hashlib.sha256(donor).hexdigest(),"estrategia":"fuente","seguridad":{"estado":"sin_hallazgos"}}
        with patch.object(ia,"estructurado",side_effect=model):
            before={"src/board.js":"export function move() { return 'old'; }"}
            after,rev,_=await build.ejecutar(story,before,fuentes=[(source,donor)])
        assert after["src/board.js"]=="export function move() { return 'new'; }"
        assert rev["decision"]=="aprobar" and rev["fuentes"][0]["repo"]==B
        # Actually execute the assembled synthetic module, not the model's claim.
        module=Path(tmp)/"board.mjs"
        module.write_text(after["src/board.js"]+"\nif (move() !== 'new') throw new Error('wrong result');\n",encoding="utf-8")
        subprocess.run(["node",str(module)],check=True,timeout=10)
        results=[{"id":"instalacion","estado":"ok"},{"id":"licencia","estado":"ok"},{"id":"build","estado":"fallo","detalle":"src/board.js: invalid return"}]
        for evidence,expected in [("invented",False),("src/board.js: invalid return",True)]:
            async def diagnose(tarea,system,prompt,schema,max_tokens):
                assert "SPARI" in system and "primer fallo" in system
                return schema(historia=story["id"],motivo="Corregir retorno",control="build",evidencia_literal=evidence)
            with patch.object(ia,"estructurado",side_effect=diagnose):
                correction=await build.diagnosticar({"historias":[story]},results)
            assert bool(correction)==expected
        print("SPARI execution: verified donor attribution, real assembled JS execution, invented failure evidence rejected")

    async def run():
        assert NuevoProyecto(descripcion="Tablero de tareas").spari is False
        assert NuevoProyecto(descripcion="Tablero de tareas",spari=True).spari is True
        results=await research()
        grades=await evaluate(results)
        story=await planning(grades)
        await execution(story)
        print("PASS: SPARI controlled agent flow; no real AI calls")

    asyncio.run(run())

    # Actual FastAPI request/persistence with no account/model access.
    from fastapi.testclient import TestClient
    from app.main import app
    from app import orquestador, store
    from app.ia import modelos_disponibles
    sid="fixture_spari_session_0001"
    with patch.object(modelos_disponibles,"validar",AsyncMock()), patch.object(orquestador,"entrevistar",AsyncMock()) as interview:
        with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
            for enabled in (True,False):
                r=client.post("/api/projects",headers={"X-Sesion":sid},json={"descripcion":"Tablero de tareas","conexion":"local-ollama","modelo":"fixture","spari":enabled,"trasplante":use_transplant})
                assert r.status_code==200,r.text
                pid=r.json()["id"]
                project=client.get("/api/projects/"+pid,headers={"X-Sesion":sid}).json()
                assert project["spari"] is enabled and store.get_project(pid)["spari"] is enabled
                assert project["trasplante"] is (enabled and use_transplant)
                assert project.get("spari_revision")== (spari.REVISION if enabled else None)
            assert interview.await_count==2
    print("PASS: actual API creates and persists enabled/disabled profile with pinned revision; interview mocked")
