"""Public catalogues remain stable when an individual adapter fails."""
import os,sys,tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as tmp:
    os.environ.update(OPENFORGE_LOCAL="1",OPENFORGE_DATA=str(Path(tmp)/"db.json"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app.main import app
    from app.ia import claves,llm_locales
    from app.ia.proveedores import CLIS
    from app.ia.proveedores.catalogo_cli import CATALOGO_CLI
    h={"X-Sesion":"catalogos_fixture_123456789"}
    base="/api/conexiones"
    def key(sid,provider):
        if provider=="openai":raise RuntimeError("fixture")
        return None
    async def local(id):
        if id=="local-ollama":raise RuntimeError("fixture")
        return {"id":id,"nombre":"LM Studio","instalado":True,"activo":False,"version":"fixture","modelos":[],"estado":"apagado"}
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
        with patch.object(claves,"obtener",side_effect=key),patch.object(CLIS["codex"],"disponible",side_effect=RuntimeError("fixture")),patch.object(llm_locales,"consultar",side_effect=local):
            api=c.get(base+"/api-key",headers=h);cli=c.get(base,headers=h);llm=c.get(base+"/llm-locales",headers=h)
            assert all(r.status_code==200 for r in (api,cli,llm))
            a={r["id"]:r for r in api.json()};b={r["id"]:r for r in cli.json()};d={r["id"]:r for r in llm.json()}
            assert set(a)==set(claves.PROVEEDORES) and len(a)==9
            assert set(b)==set(CATALOGO_CLI) and len(b)==13
            assert set(d)==set(llm_locales.MOTORES) and len(d)==2
            assert a["openai"]["estado_consulta"]=="no_verificado" and not a["openai"]["conectado"]
            assert a["claude"]["estado_consulta"]=="verificado"
            assert b["codex"]["estado_consulta"]=="no_verificado" and not b["codex"]["disponible"]
            assert d["local-ollama"]["estado"]=="no_verificado" and not d["local-ollama"]["activo"]
            assert d["local-lmstudio"]["estado"]=="apagado"
        with patch.dict(os.environ,{"OPENFORGE_LOCAL":"0"}):
            assert c.get(base+"/api-key",headers=h).status_code==403
            assert c.get(base+"/llm-locales",headers=h).status_code==403
            rows=c.get(base,headers=h).json()
            assert len(rows)==13 and all(r["estado_consulta"]=="no_verificado" and not r["conectado"] for r in rows)
print("Backend: 9/13/2 fixed identities, adapter exceptions isolated, local boundary preserved")
