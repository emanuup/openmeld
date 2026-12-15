"""Recovery from an exhausted source selection, without loosening any gate."""
import os,sys,tempfile,copy
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-qa-alternatives-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_SESIONES=str(Path(tmp)/"sessions"),
                      OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from fastapi.testclient import TestClient
    from app import store,orquestador,ia
    from app.main import app
    from app.agentes import investigador
    pid="fixture-alternatives"
    owner="fixture_owner_alternatives"
    sha="a"*40
    evidence={"id":"E1","repo":"fixture/base","commit":sha,"ruta":"App.js","desde":1,"hasta":2}
    p={"id":pid,"status":"orquestacion","requisitos_confirmados":True,
       "requisitos":{"objetivo":"Tareas","criterios_aceptacion":["Crear tareas"]},"events":[],
       "conexion":{"sesion":owner,"proveedor":"codex","modelo":"fixture"},
       "uso":ia.uso_nuevo(60000),"estado_investigacion":investigador.nuevo_estado(),
       "estado_calificacion":{"finalizada":True,"valoraciones":{"fixture/base":{"puntos":90}}},
       "candidatos":[{"repo":"fixture/base","commit":sha,"excluido":True,
         "seguridad":{"estado":"bloqueado","pruebas":[{"nombre":"Trivy","estado":"bloqueado","detalle":"private scanner output"}]}}],
       "proteccion_fuentes":[{"repo":"fixture/base","evidencia_inspeccion":[evidence]}],
       "seleccion":["fixture/base"],"plan_integracion":{"aprobado":False,"bloqueos":["fixture/base: review failed"]}}
    p["uso"].update(entrada=200,salida=100,llamadas=2)
    old=copy.deepcopy(p)
    store._db["projects"][pid]=p
    route=f"/api/projects/{pid}/investigation/alternatives"
    work=AsyncMock()
    with patch.object(orquestador,"reintentar_investigacion",work):
        with TestClient(app,base_url="http://127.0.0.1:49152",client=("127.0.0.1",50000)) as c:
            h={"X-Sesion":owner,"Origin":"http://127.0.0.1:49152"}
            assert c.post(route,json={},headers={"X-Sesion":"fixture_foreign_alternatives_001"}).status_code==404
            assert c.post(route,json={}).status_code==400
            assert c.post(route,json={},headers={**h,"Origin":"https://example.invalid"}).status_code==403
            p["plan_integracion"]["aprobado"]=True
            assert c.post(route,json={},headers=h).status_code==409
            p["plan_integracion"]["aprobado"]=False
            p["uso"]["agotado"]=True
            assert c.post(route,json={},headers=h).status_code==409
            p["uso"]["agotado"]=False
            assert c.post(route,json={"orientacion":"a"*501},headers=h).status_code==422
            work.assert_not_awaited()
            assert c.post(route,json={"orientacion":"Buscar fuentes con lock npm"},headers=h).status_code==200
            work.assert_awaited_once_with(pid)
            saved=store.get_project(pid)
            assert saved["status"]=="trabajando" and saved["etapa_orquestacion"]=="investigacion"
            assert saved["requisitos"]==old["requisitos"] and saved["uso"]==old["uso"]
            assert saved["seleccion"]==[] and saved["plan_integracion"] is None and saved["estado_calificacion"] is None
            hist=saved["investigaciones_previas"][0]
            assert hist["candidatos"]==old["candidatos"] and hist["proteccion_fuentes"]==old["proteccion_fuentes"]
            assert hist["estado_calificacion"]==old["estado_calificacion"]
            feedback=saved["estado_investigacion"]["revision_anterior"]
            assert feedback==[{"repo":"fixture/base","commit":sha,"estado":"bloqueado","controles":[{"nombre":"Trivy","estado":"bloqueado"}]}]
            assert "private scanner output" not in str(feedback)
            view=c.get(f"/api/projects/{pid}").json()
            assert "investigaciones_previas" not in view and "estado_investigacion" not in view
            assert c.post(route,json={},headers=h).status_code==409
            work.assert_awaited_once()
    print("PASS: real API recovery transition, immutable audit history, requirements/budget preserved, owner/origin/approval guards")

