"""Stable release discovery is read-only and independent of qualification."""
import asyncio,sys,os
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia.proveedores import versiones_cli as v
from fastapi.testclient import TestClient
async def main():
    with patch.object(v,"instalado",side_effect=lambda id:id in ("codex","opencode")),patch.object(v,"version_instalada",side_effect=lambda id:("0.63.0","@openai/codex","manifest_npm") if id=="codex" else ("1.19.6","opencode-ai","manifest_npm")),patch.object(v,"_json",new=AsyncMock(side_effect=lambda url:{"name":"@openai/codex","version":"0.177.4"} if "codex" in url else {"name":"@opencode/cli","version":"2.5.1"})) as fetch:
        rows=await v.consultar_instaladas()
        d={r["id"]:r for r in rows}
        assert len(rows)==13
        assert d["codex"]["estado"]=="actualizacion_disponible"
        assert d["opencode"]["estado"]=="migracion"
        assert d["copilot"]["estado"]=="no_instalada"
        assert fetch.await_count==2
        await v.consultar_instaladas()
        assert fetch.await_count==2
        assert all(r.get("modo")=="path" for r in rows if r["instalada"])
    v._cache.clear()
    async def publicacion(id):
        return "1.2.3", "fixture oficial", v.NPM.get(id) or id
    with patch.object(v,"instalado",return_value=False),patch.object(v,"version_instalada") as local,patch.object(v,"_estable",side_effect=publicacion) as fetch:
        rows=await v.consultar_catalogo()
        assert len(rows)==13 and all(r["estado"]=="no_instalada" and r["version_estable"]=="1.2.3" and r["estado_publicacion"]=="consultado" for r in rows)
        assert fetch.await_count==13
        local.assert_not_called()
        await v.consultar_catalogo()
        assert fetch.await_count==13
    v._cache.clear()
    with patch.object(v,"_json",new=AsyncMock(return_value={"name":"@openai/codex","version":"1.0.0-beta.1"})):
        try: await v._estable("codex")
        except ValueError: pass
        else: raise AssertionError("Prerelease accepted as stable")
asyncio.run(main())
os.environ["OPENFORGE_LOCAL"]="1"
from app.main import app
with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
    h={"X-Sesion":"versiones_fixture_123456789"}
    with patch.object(v,"consultar_catalogo",new=AsyncMock(return_value=[{"id":"codex","estado":"actualizacion_disponible"}])):
        r=c.get("/api/conexiones/versiones-cli",headers=h)
        assert r.status_code==200 and r.headers["cache-control"]=="no-store"
        assert c.get("/api/conexiones/versiones-cli",headers={**h,"Origin":"https://example.com"}).status_code==403
        assert c.get("/api/conexiones/versiones-cli").status_code==400
print("Official version registry: stable only, migration, cached, absent tool skip, local boundary, no install")
