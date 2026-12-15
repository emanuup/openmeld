"""Catalogue and project model routing tests; no external calls or keys."""
import asyncio,os,sys,tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    os.environ["OPENFORGE_LOCAL"]="1"
    os.environ["OPENFORGE_DATA"]=str(Path(tmp)/"db.json")
    os.environ["SUPABASE_URL"]=""
    os.environ["SUPABASE_SERVICE_ROLE_KEY"]=""
    from app.main import app
    from app import ia
    from app.ia import claves, modelos_disponibles as md
    from app.ia.proveedores import CLIS,codex_seguro as seguro
    from app.ia.proveedores.codex_seguro import modelo_revisado
    from app.ia.proveedores.antigravity_local import AntigravityLocal
    from app.ia.proveedores.codex_local import CodexLocal
    assert set(md.URLS)==set(claves.PROVEEDORES)
    assert [x["id"] for x in md.normalizar_api("gemini",{"models":[{"name":"models/gemini-test","supportedGenerationMethods":["generateContent"]},{"name":"models/embed-test","supportedGenerationMethods":["embedContent"]}]})]==["gemini-test"]
    assert [x["id"] for x in md.normalizar_api("openai",{"data":[{"id":"gpt-test"},{"id":"text-embedding-3-small"},{"id":"gpt-image-1"}]})]==["gpt-test"]
    with patch.object(CodexLocal,"binario",return_value="codex.exe"),patch.object(seguro,"moderno",return_value=False):
        assert "gpt-5.1" in CodexLocal().comando("s","p",claves.Prueba,50,modelo="gpt-5.1")[0]
    assert "gemini-4-hydrogen-high" in AntigravityLocal().comando("s","p",claves.Prueba,50,modelo="gemini-4-hydrogen-high")[0]
    assert not modelo_revisado("gpt-6-sol")
    assert modelo_revisado("gpt-5.1-codex-max") and modelo_revisado("gpt-5.1-codex-mini")
    assert not modelo_revisado("codex-exp-fixture") and not modelo_revisado("test-gpt-5-fixture")
    sid="modelos_session_123456789"
    h={"X-Sesion":sid}
    other={"X-Sesion":"modelos_session_987654321"}
    secret="test-key-never-send-to-client"
    cred=claves.Credencial("openai","model-tested",secret)
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
        claves.guardar(sid,cred)
        url="/api/conexiones/api-openai/modelos"
        with patch.object(md,"listar_api",new=AsyncMock(return_value=[{"id":"model-new","nombre":"Model New"}])):
            r=c.get(url,headers=h)
            assert r.status_code==200 and secret not in r.text
            assert {f["id"] for f in r.json()["modelos"]}=={"model-new"}
            assert r.json()["actual_listado"] is False
            assert c.get(url,headers=other).status_code==409
            assert c.get(url,headers={**h,"Origin":"https://example.com"}).status_code==403
            assert c.get("/api/conexiones/api-unknown/modelos",headers=h).status_code==404
            with patch("app.orquestador.entrevistar",new=AsyncMock()):
                body={"descripcion":"Una tienda para mi negocio","conexion":"api-openai","modelo":"model-new"}
                for invalid in ({"descripcion":body["descripcion"]}, {"descripcion":body["descripcion"],"conexion":"prueba"}, {**body,"conexion":"prueba"}, {**body,"modelo":None}):
                    assert c.post("/api/projects",headers=h,json=invalid).status_code in (400,409)
                r=c.post("/api/projects",headers=h,json=body)
                assert r.status_code==200,r.text
                data=c.get("/api/projects/"+r.json()["id"]).json()
                assert data["modelo_ia"]=="model-new"
                assert c.post("/api/projects",headers=h,json={**body,"modelo":"model-forged"}).status_code==409
                assert c.post("/api/projects",headers=h,json={**body,"modelo":None}).status_code==409
                assert c.post("/api/projects",headers=h,json={**body,"conexion":"prueba"}).status_code==400
            with ia.conexion({"proveedor":"api-openai","sesion":sid,"modelo":"model-new"}),patch.object(claves,"ejecutar",new=AsyncMock(return_value=(claves.Prueba(ok=True),1,1))) as run:
                assert asyncio.run(ia.estructurado("entrevista","s","p",claves.Prueba)).ok
                assert run.call_args.args[0].modelo=="model-new"
                assert cred.modelo=="model-tested"
        with patch.object(md,"listar_api",new=AsyncMock(side_effect=RuntimeError(secret))):
            r=c.get(url,headers=h)
            assert r.json()["estado"]=="no_disponible" and secret not in r.text
            assert [f["id"] for f in r.json()["modelos"]]==["model-new"]
            assert all(f.get("bloqueo") and not f.get("verificado") for f in r.json()["modelos"])
        p=CLIS["codex"]
        with patch.object(seguro,"moderno",return_value=False),patch.object(p,"conectado",new=AsyncMock(return_value=True)),patch.object(p,"modelos",new=AsyncMock(return_value=[{"model":"gpt-5.1","displayName":"GPT 5.1"},{"model":"gpt-6-sol","displayName":"GPT 6 Sol"}])),patch.object(p,"modelo_configurado",new=AsyncMock(return_value="gpt-6-sol")),patch.object(p,"revision_conexion",new=AsyncMock(return_value="fixture-revision")),patch.object(p,"bloqueo_ejecucion",new=AsyncMock(return_value=None)),patch("app.orquestador.entrevistar",new=AsyncMock()):
            r=c.get("/api/conexiones/codex/modelos",headers=h)
            assert r.status_code==200 and len(r.json()["modelos"])==2
            assert r.json()["modelos"][1]["bloqueo"]
            body={"descripcion":"Tienda de articulos deportivos","conexion":"codex","modelo":"gpt-5.1"}
            r=c.post("/api/projects",headers=h,json=body)
            assert r.status_code==200,r.text
            assert c.get("/api/projects/"+r.json()["id"]).json()["modelo_ia"]=="gpt-5.1"
            assert c.post("/api/projects",headers=h,json={**body,"modelo":"gpt-6-sol"}).status_code==409
        with patch.object(seguro,"moderno",return_value=True),patch.object(p,"conectado",new=AsyncMock(return_value=True)),patch.object(p,"modelos",new=AsyncMock(return_value=[{"model":"future-model","displayName":"Future Model"}])),patch.object(p,"modelo_configurado",new=AsyncMock(return_value=None)),patch.object(p,"revision_conexion",new=AsyncMock(return_value="fixture-revision")):
            r=c.get("/api/conexiones/codex/modelos",headers=h)
            assert r.status_code==200 and r.json()["modelos"][0]["id"]=="future-model"
            assert not r.json()["modelos"][0].get("bloqueo")
        with ia.conexion({"proveedor":"antigravity","sesion":sid,"modelo":"gemini-4-hydrogen-low","revision":"fixture-revision"}),patch.object(CLIS["antigravity"],"revision_conexion",new=AsyncMock(return_value="fixture-revision")),patch.object(md,"validar",new=AsyncMock()),patch.object(CLIS["antigravity"],"estructurado",new=AsyncMock(return_value=(claves.Prueba(ok=True),1,1))) as run:
            assert asyncio.run(ia.estructurado("entrevista","s","p",claves.Prueba)).ok
            assert run.call_args.kwargs["modelo"]=="gemini-4-hydrogen-low"
    print("Model catalogue: all 9 API adapters, model pin, CLI flags, authorization, invalid model rejection, blocked models, fallback and secret isolation OK")
