"""Public catalogue enrichment cannot change authorized availability."""
import asyncio, sys, os, tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
import httpx
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia import metadatos_modelos as meta, modelos_disponibles as md, claves

public={"openai":{"models":{
    "allowed":{"id":"allowed","reasoning":True,"structured_output":False,"limit":{"context":100000,"output":5000},"modalities":{"input":["text","image"],"output":["text"]},"api":"https://evil.invalid","name":"ignored"},
    "public-only":{"id":"public-only","reasoning":True},
    "mismatch":{"id":"other","reasoning":True},
}},"anthropic":{"models":{"allowed":{"id":"allowed","reasoning":False}}}}
async def parser():
    n=meta.normalizar(public)
    assert n["openai"]["allowed"]["context_tokens"]==100000
    assert "api" not in n["openai"]["allowed"] and "mismatch" not in n["openai"]
    assert n["claude"]["allowed"]["reasoning"] is False
    assert "allowed" not in n.get("gemini",{})
    orig=httpx.AsyncClient
    requests=[]
    def handle(req):
        requests.append(req)
        assert str(req.url)==meta.URL
        assert "authorization" not in req.headers and "cookie" not in req.headers and "x-sesion" not in req.headers
        return httpx.Response(200,json=public)
    with patch.object(meta.httpx,"AsyncClient",side_effect=lambda **kw:orig(transport=httpx.MockTransport(handle),**kw)):
        result=await meta.consultar("openai",["allowed","unknown"])
        assert list(result["modelos"])==["allowed"]
        result2=await meta.consultar("claude",["allowed"])
        assert result2["modelos"]["allowed"]["reasoning"] is False and len(requests)==1
        with patch.object(meta,"_hasta",0),patch.object(meta,"_actualizado",0),patch.object(meta,"_descargar",new=AsyncMock(side_effect=RuntimeError("failure"))):
            old=await meta.consultar("openai",["allowed"])
            assert old["estado"]=="no_actualizado"
asyncio.run(parser())
with tempfile.TemporaryDirectory() as tmp:
    os.environ["OPENFORGE_LOCAL"]="1"
    os.environ["OPENFORGE_CREDENTIAL_DIR"]=tmp
    os.environ["OPENFORGE_DATA"]=str(Path(tmp)/"db.json")
    from app.main import app
    sid="metadata_fixture_123456789"
    h={"X-Sesion":sid}
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
        endpoint="/api/conexiones/api-key/openai/metadatos"
        assert c.get(endpoint,headers=h).status_code==409
        cred=claves.Credencial("openai","allowed","fixture-not-real")
        claves.guardar(sid,cred)
        with patch.object(md,"listar_api",new=AsyncMock(return_value=[{"id":"allowed","nombre":"Allowed"}])),patch.object(meta,"_descargar",new=AsyncMock(return_value=meta.normalizar(public))),patch.object(meta,"_hasta",0):
            r=c.get(endpoint,headers=h)
            assert r.status_code==200 and list(r.json()["modelos"])==["allowed"]
            assert "public-only" not in r.text and "fixture-not-real" not in r.text
            assert c.get(endpoint,headers={**h,"Origin":"https://example.com"}).status_code==403
            assert c.get(endpoint,headers={"X-Sesion":"metadata_other_123456789"}).status_code==409
            assert c.post("/api/projects",headers=h,json={"descripcion":"Una tienda de cafe","conexion":"api-openai","modelo":"public-only"}).status_code==409
print("Models.dev: exact provider/ID, optional metadata, fixed public URL, no secrets, cache, stale state, authorization and public-only model rejection OK")
