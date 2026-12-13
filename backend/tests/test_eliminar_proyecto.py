"""Permanent deletion of managed project files, isolated fixtures only."""
import json,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",
                      SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app.main import app
    from app import store,workspace as w
    sid="sesion_fixture_00000001"
    other="sesion_fixture_00000002"
    def paths(pid):
        return [w.PROYECTOS/pid/"repo"/"src.js",w.REPOSITORIOS/pid/("a"*40+".zip"),
                w.EXPORTACIONES/(pid+".zip"),w.DATOS/"trabajo"/pid/"repo"/"old.js",
                w.DATOS/"previas"/pid/"index.html",w.DATOS/"capturas"/(pid+".png"),
                w.DATOS/"entregas"/(pid+".zip"),w.DATOS/"despliegues"/pid/"index.html"]
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
        for pid,owner,status in [("fixture-delete",sid,"listo"),("fixture-keep",other,"entrevista"),
                                 ("fixture-active",sid,"trabajando"),("fixture-failure",sid,"error")]:
            store._db["projects"][pid]={"id":pid,"descripcion":pid,"status":status,
                "conexion":{"sesion":owner,"proveedor":"codex"},"events":[{"mensaje":"private fixture"}],
                "uso":{},"slug":pid}
            store._db["slugs"][pid]=pid
            for f in paths(pid):
                f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b"fixture")
        store._save()
        h={"X-Sesion":sid}
        def borrar(pid,headers=h):return c.delete("/api/projects/"+pid,headers=headers)
        assert borrar("fixture-keep").status_code==404
        assert borrar("fixture-active").status_code==409
        assert borrar("fixture-delete",{}).status_code==400
        assert borrar("fixture-delete",{**h,"Origin":"https://example.org"}).status_code==403
        with patch.object(w,"eliminar",side_effect=PermissionError("fixture")):
            assert borrar("fixture-failure").status_code==503
            assert store.get_project("fixture-failure")["status"]=="error"
        assert all(f.exists() for f in paths("fixture-delete"))
        r=borrar("fixture-delete");assert r.status_code==200,r.text
        assert r.json()=={"ok":True}
        assert not any(f.exists() for f in paths("fixture-delete"))
        assert all(f.exists() for f in paths("fixture-keep")+paths("fixture-active")+paths("fixture-failure"))
        assert store.get_project("fixture-delete") is None
        assert not store.slug_taken("fixture-delete")
        persisted=json.loads(store.DATA_FILE.read_text(encoding="utf-8"))
        assert "fixture-delete" not in persisted["projects"] and "fixture-delete" not in persisted["slugs"]
        assert c.get("/api/projects/fixture-delete").status_code==404
        assert c.get("/api/projects/fixture-delete/entrega.zip").status_code==404
        assert c.get("/api/projects/fixture-delete/events").status_code==404
        assert all(p["id"]!="fixture-delete" for p in c.get("/api/projects",headers=h).json())
        assert borrar("fixture-delete").status_code==404
        store.load()
        assert store.get_project("fixture-delete") is None
    print("Deletion: persisted database, files, legacy artifacts and slug removed; other sessions and active projects protected; failure retryable")
