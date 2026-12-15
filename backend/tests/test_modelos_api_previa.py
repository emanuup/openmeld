"""All nine API catalogues before connection; no persistence or inference."""
import os,sys,tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    os.environ["OPENFORGE_LOCAL"]="1"
    os.environ["OPENFORGE_DATA"]=str(Path(tmp)/"db.json")
    os.environ["OPENFORGE_CREDENTIAL_DIR"]=str(Path(tmp)/"credenciales")
    from app.main import app
    from app.ia import claves, modelos_disponibles as md
    from app.ia.proveedores.catalogo_cli import CATALOGO_CLI
    from app.ia.proveedores import CLIS
    sid="modelos_session_123456789"
    h={"X-Sesion":sid}
    secret="fixture-secret-never-store"
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
        with patch.object(md,"listar_api",new=AsyncMock(return_value=[{"id":"fixture-model","nombre":"Fixture model"}])) as listado,patch.object(claves,"probar",new=AsyncMock()) as inferencia:
            for id in claves.PROVEEDORES:
                url=f"/api/conexiones/api-key/{id}/modelos"
                r=c.post(url,json={"clave":secret},headers=h)
                assert r.status_code==200,r.text
                assert r.json()["modelos"][0]["id"]=="fixture-model"
                assert r.headers["cache-control"]=="no-store" and secret not in r.text
                assert listado.call_args.args[0].proveedor==id
                assert not claves.obtener(sid,id)
                assert c.post(url,json={"clave":secret},headers={**h,"Origin":"http://localhost:9999"}).status_code==403
                assert c.post(url,json={"clave":secret},headers={**h,"Origin":"https://example.com"}).status_code==403
                assert c.post(url,json={"clave":"short"},headers=h).status_code==400
            inferencia.assert_not_awaited()
            assert c.post("/api/conexiones/api-key/unknown/modelos",json={"clave":secret},headers=h).status_code==404
        for id in CATALOGO_CLI:
            assert c.post(f"/api/conexiones/{id}/iniciar",headers={**h,"Origin":"http://localhost:9999"}).status_code==403
            assert c.get(f"/api/conexiones/{id}/modelos",headers={**h,"Origin":"https://example.com"}).status_code==403
        remote=c.get("/api/conexiones",headers={**h,"Origin":"https://example.com"}).json()
        assert len(remote)==13 and all(not p["disponible"] and not p["instalado"] and not p["conectado"] for p in remote)
        assert all(hasattr(p,"modelos") and hasattr(p,"bloqueo_modelo") and hasattr(p,"compatible_local") for p in CLIS.values())
    assert not Path(tmp,"credenciales").exists()
    print("All 9 API preconnection catalogues: no persistence/inference, secret isolation; all 13 CLI share local security boundary.")
