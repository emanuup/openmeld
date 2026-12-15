"""Deployment uses a hosting credential and must require the project owner.

All hosting calls are controlled fixtures. Never performs a real deployment.
"""
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory(prefix="openmeld-qa-deploy-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp) / "db.json"),
                      OPENFORGE_SESIONES=str(Path(tmp) / "sessions"),
                      OPENFORGE_LOCAL="1", SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="")
    from fastapi.testclient import TestClient
    from app import despliegue, store, workspace
    from app.main import app

    pid = "fixture-qa-deploy"
    owner = "fixture_owner_deploy_001"
    foreign = "fixture_other_deploy_001"
    route = f"/api/projects/{pid}/deploy"
    root = workspace.despliegue(pid, escribir=True)
    root.mkdir(parents=True, exist_ok=True)
    (root / "index.html").write_text("<h1>QA fixture</h1>", encoding="utf-8")
    store._db["projects"][pid] = {
        "id": pid, "status": "listo", "events": [],
        "conexion": {"sesion": owner, "proveedor": "codex", "modelo": "fixture"},
        "requisitos": {"nombre_negocio": "QA Fixture"},
        "resultado_funcional": "verificado",
        "despliegue": {"proveedor": "vercel", "id": "fixture-existing"},
    }
    provider = Mock(implementado=True, nombre="Vercel fixture")
    provider.conectado.return_value = True
    provider.verificar = AsyncMock(return_value={"ok": True, "detalle": "fixture"})
    provider.desplegar = AsyncMock(return_value={"id": "fixture-new", "estado": "READY", "url": None})
    provider.estado = AsyncMock(return_value={"id": "fixture-new", "estado": "READY", "url": None})
    with patch.dict(despliegue.PROVEEDORES, {"vercel": provider}):
        with TestClient(app, base_url="http://127.0.0.1:49152", client=("127.0.0.1", 50000)) as c:
            for method in ("POST", "GET"):
                for headers, expected in (
                    ({"X-Sesion": foreign}, 404),
                    ({}, 400),
                    ({"X-Sesion": owner, "Origin": "https://example.invalid"}, 403),
                ):
                    r = c.request(method, route, headers=headers,
                                  **({"json": {"proveedor": "vercel"}} if method == "POST" else {}))
                    assert r.status_code == expected, (method, expected, r.status_code)
            provider.verificar.assert_not_awaited()
            provider.desplegar.assert_not_awaited()
            provider.estado.assert_not_awaited()
            h = {"X-Sesion": owner, "Origin": "http://127.0.0.1:49152"}
            assert c.post(route, json={"proveedor": "vercel"}, headers=h).status_code == 200
            assert c.get(route, headers=h).status_code == 200
            provider.verificar.assert_awaited_once()
            provider.desplegar.assert_awaited_once()
            provider.estado.assert_awaited_once_with("fixture-new")
            # Without a recorded owner, legacy records must not authorize publication.
            store._db["projects"][pid].pop("conexion")
            assert c.post(route, json={"proveedor": "vercel"}, headers=h).status_code == 404
            assert c.get(route, headers=h).status_code == 404
            provider.desplegar.assert_awaited_once()
            provider.estado.assert_awaited_once()
    print("PASS: owner-only publication and provider polling; no unauthorized hosting calls.")
