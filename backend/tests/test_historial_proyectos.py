"""Project history is session scoped and never exposes credentials or events."""
import os,sys,tempfile
from pathlib import Path
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app.main import app
    from app import store
    s1="sesion_fixture_00000001"
    s2="sesion_fixture_00000002"
    old_error="Aún falta definir la idea para buscar una base pertinente. Vuelve al inicio y completa la descripción."
    for pid,sid,day,status in [("uno",s1,1,"listo"),("dos",s1,2,"error"),("tres",s2,3,"entrevista"),("antiguo",None,4,"listo")]:
        p={"id":pid,"descripcion":pid,"creado":f"2026-12-0{day}T10:00:00+00:00","status":status,"events":[],"uso":{}}
        if sid:p["conexion"]={"sesion":sid,"proveedor":"codex","revision":"private-fixture"}
        if status=="error":p["error"]=old_error
        store._db["projects"][pid]=p
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
        r=c.get("/api/projects",headers={"X-Sesion":s1})
        assert r.status_code==200,r.text
        assert r.headers["cache-control"]=="no-store"
        rows=r.json();assert [p["id"] for p in rows]==["dos","uno"]
        assert rows[0]["puede_retomar_entrevista"]
        assert all(set(p)=={"id","descripcion","nombre","status","actualizado","revision_requisitos","puede_retomar_entrevista"} for p in rows)
        assert [p["id"] for p in c.get("/api/projects",headers={"X-Sesion":s2}).json()]==["tres"]
        assert c.get("/api/projects",headers={"X-Sesion":"sesion_fixture_00000003"}).json()==[]
        assert c.get("/api/projects").status_code==400
        assert c.get("/api/projects",headers={"X-Sesion":s1,"Origin":"https://example.org"}).status_code==403
    print("Session isolation, chronological history, recovery status, no sensitive fields, local boundary OK")
