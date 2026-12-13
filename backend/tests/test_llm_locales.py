"""Local LLM discovery, session boundary and structured inference with loopback fixtures."""
import asyncio,os,sys,json
from pathlib import Path
from unittest.mock import AsyncMock,patch
import httpx
from pydantic import BaseModel
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import llm_locales as l,modelos_disponibles as md
from app import ia
from app.main import app
from fastapi.testclient import TestClient

class Result(BaseModel):
    ok:bool

async def main():
    def cli(exe,*args):
        if args==("--version",):return "CLI commit: fixture"
        if args==("ls","--llm","--json"):return json.dumps([{"type":"llm","modelKey":"local/model","displayName":"Local model"},{"type":"embedding","modelKey":"embedding"}])
        if args==("ps","--json"):return "[]"
    async def get(id,path):
        if id=="local-lmstudio" and path=="/v1/models":return {"data":[{"id":"local/model"},{"id":"not-on-disk"}]}
        if id=="local-ollama" and path=="/api/tags":return {"models":[{"name":"local:latest"},{"name":"remote:cloud","remote_host":"https://example.com"}]}
        if id=="local-ollama" and path=="/api/ps":return {"models":[{"name":"local:latest"}]}
        return None
    with patch.object(l,"_binario",return_value="fixture.exe"),patch.object(l,"_comando",side_effect=cli),patch.object(l,"_get",side_effect=get):
        rows=await l.listar()
        assert rows[0]["modelos"]==[{"id":"local:latest","nombre":"local:latest","cargado":True,"disponible":True}]
        assert [m["id"] for m in rows[1]["modelos"]]==["local/model"]
        for id,model in (("local-ollama","local:latest"),("local-lmstudio","local/model")):
            cat=await md.consultar("test_session_123456789",id)
            assert cat["estado"]=="listado" and cat["modelos"][0]["id"]==model
            await md.validar("test_session_123456789",id,model)
            try:await l.validar(id,"invented")
            except ValueError:pass
            else:raise AssertionError("Unlisted model accepted")
            requests=[]
            def handler(req):
                requests.append(req)
                body=json.loads(req.content)
                assert req.url.host=="127.0.0.1"
                assert not req.headers.get("authorization")
                assert body["model"]==model
                if req.url.path=="/api/show":return httpx.Response(200,json={"capabilities":["completion"]})
                assert body["stream"] is False
                if id=="local-ollama":
                    assert body["format"]["type"]=="object"
                    return httpx.Response(200,json={"model":model,"message":{"content":'{"ok":true}'},"prompt_eval_count":3,"eval_count":2})
                assert body["response_format"]["type"]=="json_schema"
                return httpx.Response(200,json={"model":model,"choices":[{"message":{"content":'{"ok":true}'}}],"usage":{"prompt_tokens":3,"completion_tokens":2}})
            original=httpx.AsyncClient
            def client(*args,**kwargs):
                assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
                return original(*args,**kwargs,transport=httpx.MockTransport(handler))
            with patch.object(l.httpx,"AsyncClient",side_effect=client):
                uso=ia.uso_nuevo()
                with ia.conexion({"proveedor":id,"modelo":model,"sesion":"test_session_123456789"}),ia.presupuesto(uso):
                    assert (await ia.estructurado("entrevista","system","prompt",Result,64)).ok
                assert uso["llamadas"]==1 and uso["entrada"]==3 and uso["salida"]==2
        with patch.object(l,"_get",new=AsyncMock(return_value=None)):
            d=await l.consultar("local-lmstudio")
            assert d["instalado"] and not d["activo"] and not d["modelos"][0]["disponible"]
            try:await l.validar("local-lmstudio","local/model")
            except ValueError:pass
            else:raise AssertionError("Offline model accepted")
asyncio.run(main())
h={"X-Sesion":"local_fixture_123456789"}
with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
    with patch.object(l,"listar",new=AsyncMock(return_value=[])):
        assert c.get("/api/conexiones/llm-locales",headers=h).status_code==200
        assert c.get("/api/conexiones/llm-locales",headers={**h,"Origin":"https://example.com"}).status_code==403
        assert c.get("/api/conexiones/llm-locales").status_code==400
    from app.models import NuevoProyecto
    assert NuevoProyecto(descripcion="Proyecto local prueba",conexion="local-lmstudio",modelo="local/model").conexion=="local-lmstudio"
    assert c.post("/api/projects",headers=h,json={"descripcion":"Proyecto local prueba","conexion":"local-lmstudio"}).status_code==409
    with patch.object(l,"validar",new=AsyncMock(side_effect=ValueError("No disponible"))):
        assert c.post("/api/projects",headers=h,json={"descripcion":"Proyecto local prueba","conexion":"local-lmstudio","modelo":"bad"}).status_code==409
print("Local discovery, downloaded/available distinction, cloud filtering, exact model, loopback transport, JSON schema, usage and local-only routes OK")
