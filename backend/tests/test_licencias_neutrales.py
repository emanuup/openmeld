"""Same licensing policy for every user; legacy purpose is ignored."""
import os,sys,tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",
                      OPENFORGE_MOCK="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app.main import app
    from app.models import NuevoProyecto
    from app.herramientas import github,licencias
    from app import ia
    from app.agentes import evaluador
    from app import categorias
    for mode in ("personal","comercial",None):
        data={"descripcion":"Un tablero para organizar tareas","conexion":"codex","modelo":"fixture"}
        if mode is not None:data["modo"]=mode
        assert "modo" not in NuevoProyecto.model_validate(data).model_dump()
    for license in ("MIT","Apache-2.0"):
        assert licencias.revisar({"licencia":license})["veredicto"]=="aprobada"
    for license in ("MPL-2.0","GPL-3.0-only","AGPL-3.0-only","GPL-2.0-or-later","LGPL-3.0-only"):
        assert licencias.revisar({"licencia":license})["veredicto"]=="con_aviso"
    for license in (None,"NOASSERTION","GPL-fake","proprietary","CC-BY-NC-4.0"):
        assert licencias.revisar({"licencia":license})["veredicto"]=="excluida"
    fixture={"repo":"fixture/kanban","descripcion":"Kanban","licencia":"AGPL-3.0",
             "estrellas":15,"ultimo_cambio":"2026-12-01","tamano_kb":1024,"archivado":False}
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
        with patch.object(github,"repo",new=AsyncMock(return_value=fixture)),patch.object(github,"archivo_json",new=AsyncMock(return_value={"dependencies":{"vite":"*"},"scripts":{"build":"vite build"}})),patch.object(ia,"estructurado",new=AsyncMock(side_effect=ia.IANoDisponible("fixture"))):
            for path in ("/api/github/license/fixture/kanban","/api/github/repo/fixture/kanban"):
                responses=[c.get(path,params=params) for params in ({},{"modo":"personal"},{"modo":"comercial"})]
                assert all(r.status_code==200 for r in responses)
                a,b,z=[r.json() for r in responses]
                assert a==b==z,(path,a,b,z)
                if "/license/" in path: assert a["veredicto"]=="con_aviso"
                else: assert a["licencia_veredicto"]=="con_aviso" and not a["excluido"]
    print("Neutral license policy: legacy modes identical, copyleft warnings, unknown excluded")
