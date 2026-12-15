"""Creation -> real orchestrator -> real interviewer -> selected engine boundary.

All engine replies are fixtures, no real credentials, network, or model invocation.
"""
import asyncio
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(OPENFORGE_LOCAL="1",OPENFORGE_DATA=str(Path(tmp)/"db.json"),
                      SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="",OPENFORGE_MOCK="1",
                      OPENFORGE_PROYECTOS_POR_HORA="100")
    from app.main import app
    from app import ia
    from app.ia import claves, llm_locales, modelos_disponibles as md
    from app.ia.proveedores import CLIS
    from app.agentes.entrevistador import Entrevista, Pregunta

    sid="rutas_fixture_123456789"
    h={"X-Sesion":sid}
    cred=claves.Credencial("openai","api-fixture","fixture-not-a-key")
    cli=CLIS["antigravity"]
    cli_model="gemini-4-hydrogen-low"
    local_model="local-fixture"
    result=Entrevista(resumen="Respuesta del motor seleccionado",preguntas=[
        Pregunta(id="fixture",pregunta="Pregunta del motor",ejemplo="Ejemplo")])
    modelos={"api-openai":cred.modelo,"antigravity":cli_model,"local-lmstudio":local_model}
    async def local_catalog(id):
        assert id=="local-lmstudio"
        return {"id":id,"nombre":"LM Studio","instalado":True,"activo":True,"version":None,"estado":"activo",
                "modelos":[{"id":local_model,"nombre":local_model,"disponible":True,"cargado":True}]}
    with patch.object(claves,"obtener",side_effect=lambda s,p:cred if (s,p)==(sid,"openai") else None), \
         patch.object(md,"listar_api",new=AsyncMock(return_value=[{"id":cred.modelo,"nombre":cred.modelo}])), \
         patch.object(cli,"compatible_local",return_value=True), \
         patch.object(cli,"conectado",new=AsyncMock(return_value=True)), \
         patch.object(cli,"bloqueo_ejecucion",new=AsyncMock(return_value=None)), \
         patch.object(cli,"revision_conexion",new=AsyncMock(return_value="revision-fixture")), \
         patch.object(cli,"modelo_configurado",new=AsyncMock(return_value=cli_model)), \
         patch.object(cli,"modelos",new=AsyncMock(return_value=[{"id":cli_model}])), \
         patch.object(llm_locales,"consultar",side_effect=local_catalog), \
         patch.object(claves,"ejecutar",new=AsyncMock(return_value=(result,3,2))) as api_run, \
         patch.object(cli,"estructurado",new=AsyncMock(return_value=(result,3,2))) as cli_run, \
         patch.object(llm_locales,"estructurado",new=AsyncMock(return_value=(result,3,2))) as local_run:
        runs=dict(zip(modelos,(api_run,cli_run,local_run)))
        with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
            def project(engine):
                r=c.post("/api/projects",headers=h,json={"descripcion":"Quiero una tienda de cafe para mi negocio","conexion":engine,"modelo":modelos[engine]})
                assert r.status_code==200,r.status_code
                return c.get("/api/projects/"+r.json()["id"],headers=h).json()
            for engine,model in modelos.items():
                before={k:v.await_count for k,v in runs.items()}
                d=project(engine)
                assert d["status"]=="entrevista",d.get("error")
                assert "modo" not in d
                assert d["proveedor_ia"]==engine and d["modelo_ia"]==model
                assert d["preguntas"][0]["id"]=="fixture"
                assert d["uso"]["llamadas"]==1
                assert all(v.await_count==before[k]+int(k==engine) for k,v in runs.items())
                if engine=="api-openai":assert api_run.call_args.args[0].modelo==model
                elif engine=="antigravity":assert cli_run.call_args.kwargs["modelo"]==model
                else:assert local_run.call_args.args[:2]==(engine,model)
                print(engine,"real interview uses only selected adapter, model and token budget")
                before={k:v.await_count for k,v in runs.items()}
                runs[engine].side_effect=RuntimeError("fixture failure")
                try:
                    d=project(engine)
                    assert d["status"]=="error",d.get("status")
                    assert d["proveedor_ia"]==engine and d["modelo_ia"]==model
                    assert not d.get("preguntas")
                    assert all(v.await_count==before[k]+int(k==engine) for k,v in runs.items())
                    print(engine,"failure stops project, no alternate adapter or rules")
                finally:runs[engine].side_effect=None
        async def independent_quota():
            # Saturate CLI catalogue capacity; the API catalogue can still respond.
            await md._CUPO_CLI.acquire()
            await md._CUPO_CLI.acquire()
            try:
                data=await asyncio.wait_for(md.consultar(sid,"api-openai",forzar=True),2)
                assert data["estado"]=="listado"
            finally:
                md._CUPO_CLI.release();md._CUPO_CLI.release()
            await md._CUPO_API.acquire()
            await md._CUPO_API.acquire()
            try:
                data=await asyncio.wait_for(md.consultar(sid,"antigravity",forzar=True),2)
                assert data["estado"]=="listado"
            finally:
                md._CUPO_API.release();md._CUPO_API.release()
        asyncio.run(independent_quota())
        print("Independent API/CLI catalogue capacity in both directions")
