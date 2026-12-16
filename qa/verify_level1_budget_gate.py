"""Read-only real checkpoint reservation measurement + owner API regression.

No native connection, provider calls, budget changes, or project writes.
The API check uses the saved project copied into an isolated temporary store,
a synthetic owner session, and a spy that must never be invoked.
"""
import asyncio
from copy import deepcopy
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import AsyncMock, patch

ROOT = Path(__file__).resolve().parents[1]
RUN = "eddbd0808270beb4"
DB = ROOT / ".openmeld" / "qa-level1" / RUN / "db.json"
PID = "qa-level1-" + RUN


def main():
    original = DB.read_bytes()
    p = json.loads(original)["projects"][PID]
    used = p["uso"]["entrada"] + p["uso"]["salida"]
    cap = p["uso"]["tope"]
    assert cap is not None and p["uso"]["agotado"]
    assert p["plan_integracion"]["aprobado"]
    sys.path.insert(0, str(ROOT / "backend"))
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-budget-") as tmp:
        os.environ.update(OPENFORGE_LOCAL="1",
                          OPENFORGE_DATA=str(Path(tmp) / "db.json"),
                          OPENFORGE_SESIONES=str(Path(tmp) / "sessions"),
                          SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="",
                          OPENFORGE_MOCK="1")
        from app import ia, store, orquestacion_v2 as v2, orquestador
        from app.agentes import construccion_autonoma as ex
        from app.main import app
        from fastapi.testclient import TestClient

        cp = v2.ruta_checkpoint(Path.home() / ".openmeld/workspace/projects" / PID, p["checkpoint"])
        rows = []

        # Spy on the real preventive guard, rather than duplicating its formula.
        # A provider dispatch is forbidden in this audit even if a gate regresses.
        real_guard = ia.supera_presupuesto
        async def measure():
            for h in p["plan_integracion"]["historias"]:
                if h["id"] not in ("H005", "H006"):
                    continue
                before = v2.entrada_historia(cp, h)
                usage = deepcopy(p["uso"])
                def guard(current, reserve=0):
                    denied = real_guard(current, reserve)
                    rows.append({"role": "adaptacion", "reservation": reserve,
                                 "remaining": cap-used, "fits": not denied, "story": h["id"]})
                    return denied
                with ia.presupuesto(usage), patch.object(ia, "supera_presupuesto", side_effect=guard), patch.object(ia, "_estructurado", new_callable=AsyncMock) as dispatch:
                    try:
                        await ex.ejecutar(h, before, lote=True)
                    except ia.IAConexionInterrumpida:
                        pass
                    else:
                        raise AssertionError("Preventive reserve did not reject the request")
                    assert dispatch.await_count == 0
                assert usage["entrada"] + usage["salida"] == used
        asyncio.run(measure())
        assert len(rows) == 2 and all(not r["fits"] for r in rows)
        owner = "qa_budget_owner_00001"
        p["conexion"] = {"sesion": owner, "proveedor": "codex", "modelo": "fixture"}
        store._db["projects"][PID] = p
        with patch.object(orquestador, "construir", new_callable=AsyncMock) as build:
            with TestClient(app, base_url="http://127.0.0.1:49152", client=("127.0.0.1", 50000)) as client:
                res = client.post("/api/projects/" + PID + "/resume", headers={"X-Sesion": owner})
                foreign = client.post("/api/projects/" + PID + "/resume", headers={"X-Sesion": "qa_budget_other_00001"})
            assert res.status_code == 409 and foreign.status_code == 404 and build.await_count == 0
    assert DB.read_bytes() == original
    report = {"mode": "offline_reservation_measurement_and_API_guard_on_copy",
              "calls": 0, "used": used, "cap": cap, "reservations": rows,
              "owner_resume_http": res.status_code, "foreign_resume_http": foreign.status_code,
              "build_invoked": False, "private_db_unchanged": True}
    path = ROOT / "qa/reports/level1-v3-budget-gate-retest.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
