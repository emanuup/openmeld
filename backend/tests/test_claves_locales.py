"""Local API credential contract; no external calls or real credentials."""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    os.environ["OPENFORGE_LOCAL"] = "1"
    os.environ["OPENFORGE_DATA"] = str(Path(tmp) / "db.json")
    os.environ["SUPABASE_URL"] = ""
    os.environ["SUPABASE_SERVICE_ROLE_KEY"] = ""
    from app import ia, store
    from app.main import app
    from app.ia import claves

    sid = "session_test_123456789"
    other = "session_test_987654321"
    headers = {"X-Sesion": sid}
    url = "/api/conexiones/api-key"
    fake = "test-only-not-a-real-key"
    payload = {"clave": fake, "modelo": "example-model"}
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000)) as c:
        with patch.object(claves, "probar", new=AsyncMock()):
            assert c.get(url, headers=headers).status_code == 200
            assert c.post(url + "/openai", json=payload, headers={**headers, "Origin":"https://example.com"}).status_code == 403
            assert c.post(url + "/openai", json=payload, headers=headers).status_code == 200
            assert fake not in c.get(url, headers=headers).text
            assert c.get(url, headers={"X-Sesion":other}).json()[0]["conectado"] is False
            with patch("app.orquestador.entrevistar", new=AsyncMock()), patch("app.ia.modelos_disponibles.listar_api",new=AsyncMock(return_value=[{"id":"example-model","nombre":"Example"}])):
                r = c.post("/api/projects", headers=headers, json={"descripcion":"Una tienda para mi negocio", "conexion":"api-openai", "modelo":"example-model"})
                assert r.status_code == 200, r.text
                pid = r.json()["id"]
                assert fake not in c.get("/api/projects/" + pid).text
                assert fake not in store.DATA_FILE.read_text()
                assert c.post("/api/projects/"+pid+"/answers", headers={"X-Sesion":other}, json={"respuestas":{}}).status_code == 403
                with ia.conexion({"proveedor":"prueba"}):
                    import asyncio
                    try:
                        asyncio.run(ia.estructurado("entrevista", "", "", claves.Prueba))
                    except ia.IANoDisponible:
                        pass
                    else:
                        raise AssertionError("Explicit mock called IA")
                with ia.conexion({"proveedor":"api-openai","sesion":sid}), patch.object(claves, "ejecutar", new=AsyncMock(return_value=(claves.Prueba(ok=True), 4, 3))) as run:
                    usage = ia.uso_nuevo()
                    with ia.presupuesto(usage):
                        assert asyncio.run(ia.estructurado("entrevista", "", "", claves.Prueba)).ok
                    assert usage["llamadas"] == 1
                    assert run.call_args.args[0].clave == fake
            assert c.delete(url+"/openai", headers=headers).status_code == 200
            assert not claves.obtener(sid,"openai")
        with patch.object(claves, "probar", new=AsyncMock(side_effect=RuntimeError(fake))):
            r = c.post(url+"/openai", json=payload, headers=headers)
            assert r.status_code == 422 and fake not in r.text
        with patch.dict(os.environ, {"OPENFORGE_LOCAL":"0"}):
            assert c.get(url, headers=headers).status_code == 403
    print("API credentials: local-only, isolated sessions, no secret in response/disk, routing, deletion, mock mode, rejection OK")
