"""Short deterministic checks: no long interview, real provider, network or user quota."""
import asyncio,json,os,sys,tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-grill-libertad-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",
        OPENFORGE_MOCK="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app.main import app
    from app import ia,store,orquestador
    from app.agentes import entrevistador as e
    from app.ia import llm_locales
    sid="fixture_grill_libertad_01"
    h={"X-Sesion":sid}
    motor={"proveedor":"local-lmstudio","modelo":"fixture","sesion":sid}
    q=e.Pregunta(id="q1",pregunta="¿Qué debe hacer?",ejemplo="")
    result=e.Entrevista(resumen="Entendido",preguntas=[q])
    req=e.Requisitos(nombre_negocio="Panel",tipo="web",productos=[],publico="Equipo",colores=[],tono="",idioma="español",funcionalidades=["Guardar precio"],textos=e.Textos(eslogan="",titular_portada="",subtitulo_portada="",boton_portada=""),fuera_de_alcance=[],objetivo="Consultar y guardar",criterios_aceptacion=["Guardar el registro precio tras reiniciar"]).model_dump()
    async def checks():
        # Seed recorded consumption above the old ceiling; one call tests the actual gate.
        uso={"entrada":120000,"salida":2000,"llamadas":5,"tope":80000,"agotado":True}
        with ia.conexion(motor),ia.presupuesto(uso),patch.object(llm_locales,"estructurado",AsyncMock(return_value=(result,17,5))) as run:
            assert uso["tope"] is None and not uso["agotado"]
            assert await ia.estructurado("entrevista","fixture","fixture",e.Entrevista,100)==result
            assert uso["entrada"]==120017 and uso["salida"]==2005 and run.await_count==1
            ia.fijar_presupuesto(uso,122100)
            try:await ia.estructurado("entrevista","fixture","fixture",e.Entrevista,100)
            except ia.IAConexionInterrumpida:pass
            else:raise AssertionError("optional budget did not block")
            assert run.await_count==1 and uso["agotado"]
            ia.fijar_presupuesto(uso,None)
            await ia.estructurado("entrevista","fixture","fixture",e.Entrevista,100)
            assert run.await_count==2 and not uso["agotado"] and uso["entrada"]==120034
        print("Legacy 80000 ceiling removed, recorded usage preserved, optional budget and removal verified")
        # No hidden 8000-token response clamp; explicit provider limits and
        # owner-selected project budgets remain independent.
        with patch.dict(os.environ,{"OPENFORGE_TOKENS_POR_LLAMADA":""}):
            assert ia._tope_configurado() is None
        with patch.dict(os.environ,{"OPENFORGE_TOKENS_POR_LLAMADA":"6000"}):
            assert ia._tope_configurado()==6000
        fresh=ia.uso_nuevo()
        with patch.object(ia,"TOPE_POR_LLAMADA",None),ia.conexion(motor),ia.presupuesto(fresh),patch.object(llm_locales,"estructurado",AsyncMock(return_value=(result,17,5))) as run:
            await ia.estructurado("entrevista","fixture","fixture",e.Entrevista,16000)
            assert run.await_args.args[-1]==16000
            assert fresh["entrada"]==17 and fresh["salida"]==5
            ia.fijar_presupuesto(fresh,10000)
            try:await ia.estructurado("entrevista","fixture","fixture",e.Entrevista,16000)
            except ia.IAConexionInterrumpida:pass
            else:raise AssertionError("explicit owner budget bypassed")
            assert run.await_count==1 and fresh["agotado"]
            ia.fijar_presupuesto(fresh,None)
            with patch.object(ia,"TOPE_POR_LLAMADA",6000):
                await ia.estructurado("entrevista","fixture","fixture",e.Entrevista,16000)
                assert run.await_args.args[-1]==6000
            assert fresh["entrada"]==34 and fresh["salida"]==10
        print("No default response clamp; explicit configuration and owner budget preserved")
        # Exercise compaction at a deliberately low byte threshold, not hundreds of turns.
        qs=[{"id":f"q{i}","pregunta":f"Detalle {i}"} for i in range(1,4)]
        answers={t["id"]:"Dato original "+t["id"]+" "+("x"*55) for t in qs}
        cache={}
        async def summarize(tarea,system,prompt,schema,max_tokens):
            block=json.loads(prompt.split("Bloque JSON:\n",1)[1])
            return e.ContextoResumido(turnos=[e.TurnoResumido(id=t["id"],acuerdos="Dato "+t["id"]) for t in block])
        with patch.object(e,"_UMBRAL_CONTEXTO",120),patch.object(e,"_BLOQUE_CONTEXTO",160),patch.object(ia,"estructurado",AsyncMock(side_effect=summarize)) as summarize_call:
            ctx=json.loads(await e.preparar_contexto("Panel",answers,qs,cache))
            assert ctx["contexto_preparado"] and ctx["conversacion_reciente"][-1]["respuesta"]==answers["q3"]
            assert cache and summarize_call.await_count
            before=summarize_call.await_count
            await e.preparar_contexto("Panel",answers,qs,cache)
            assert summarize_call.await_count==before
            with patch.object(ia,"estructurado",AsyncMock(return_value=e.ContextoResumido(turnos=[]))):
                omitted=json.loads(await e.preparar_contexto("Panel",answers,qs,{}))
                assert all("original" in b for b in omitted["bloques_anteriores"])
            assert len(answers)==3 and all("Dato original" in a for a in answers.values())
        print("Short context fixture: all original turns, cached summaries, latest verbatim, missing-ID fallback")
        await store.put_project({"id":"fixture","status":"entrevista","descripcion":"Panel","categoria":"general","ronda":1,
            "uso":ia.uso_nuevo(),"events":[],"conexion":motor,"preguntas":[q.model_dump()]})
    asyncio.run(checks())
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
        base="/api/projects/fixture"
        assert client.get(base+"/requirements-report",headers=h).status_code==409
        assert client.put(base+"/budget",headers={"X-Sesion":"fixture_grill_ajena_0001"},json={"tokens":12345}).status_code==404
        assert client.put(base+"/budget",headers=h,json={"tokens":0}).status_code==422
        assert client.put(base+"/budget",headers=h,json={"tokens":100000}).json()["tope"]==100000
        # Simulated quota/connection error, not a real call.
        with patch.object(ia,"estructurado",AsyncMock(side_effect=ia.IAConexionInterrumpida("Cuota de prueba agotada"))):
            assert client.post(base+"/answers",headers=h,json={"respuestas":{"q1":"Guardar precio exacto"}}).status_code==200
        p=client.get(base).json()
        assert p["status"]=="error" and p["puede_retomar_entrevista"] and p["respuestas_previas"]["q1"]=="Guardar precio exacto"
        assert p["uso"]["tope"]==100000
        # User can remove their optional budget and retry without losing context.
        assert client.put(base+"/budget",headers=h,json={"tokens":None}).json()["tope"] is None
        with patch.object(ia,"estructurado",AsyncMock(side_effect=[e.Seguimiento(suficiente=True,resumen="Claro"),e.Requisitos.model_validate(req)])):
            assert client.post(base+"/answers",headers=h,json={"respuestas":{}}).status_code==200
        p=client.get(base).json()
        assert p["status"]=="entrevista" and p["revision_requisitos"]
        assert len(p["respuestas_previas"])==1
        r=client.get(base+"/requirements-report",headers=h)
        assert r.status_code==200 and "Borrador pendiente de confirmación" in r.text
        assert "Guardar precio exacto" in r.text and "Guardar el registro precio tras reiniciar" in r.text
        assert r.headers["cache-control"]=="no-store"
        assert client.get(base+"/requirements-report",headers={"X-Sesion":"fixture_grill_ajena_0001"}).status_code==404
        asyncio.run(store.update("fixture",revision_requisitos=False,requisitos_confirmados=True,status="esperando_aprobacion"))
        assert "Confirmado por el usuario" in client.get(base+"/requirements-report",headers=h).text
        asyncio.run(store.update("fixture",status="trabajando"))
        assert client.put(base+"/budget",headers=h,json={"tokens":None}).status_code==409
        print("Owner-only budget/report, recovery after simulated quota failure, exact stored answer and draft/confirmed report OK")
