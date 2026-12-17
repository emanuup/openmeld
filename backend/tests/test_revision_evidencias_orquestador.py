"""Exercise the orchestrator's review finalization without IA or scanners."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory(prefix="om-review-worker-") as tmp:
    os.environ.update(
        OPENFORGE_LOCAL="1",
        OPENFORGE_DATA=str(Path(tmp) / "db.json"),
        SUPABASE_URL="",
        SUPABASE_SERVICE_ROLE_KEY="",
    )
    from app import auditoria_evidencias as audit, ia, store, orquestador
    from app.validacion import preflight

    repo = "fixture/worker"
    commit = "d" * 40
    digest = "e" * 64
    requirements = {"objetivo": "gestor", "criterios": ["crear"]}
    checks = [
        {"nombre": name, "estado": "aviso" if name == "GuardDog" else "ok", "detalle": "fixture"}
        for _id, name in preflight.CONTROLES
    ]
    security = {"estado": "con_avisos", "sha256_fuente": digest, "pruebas": checks}
    ficha = {"repo": repo, "commit": commit, "seguridad": security, "autenticacion": {}, "stack": ["Vite"]}
    fila = {
        "repo": repo,
        "estado": "con_avisos",
        "reutilizado": True,
        "controles": [
            {"id": _id, "nombre": name, "estado": next(x["estado"] for x in checks if x["nombre"] == name)}
            for _id, name in preflight.CONTROLES
        ],
    }
    registro = audit.registrar(ficha, fila, audit.politica(), requirements)
    proyecto = {
        "id": "worker-review",
        "status": "trabajando",
        "etapa_orquestacion": "proteccion",
        "categoria": "general",
        "requisitos": requirements,
        "requisitos_confirmados": True,
        "proteccion_fuentes": [{"repo": repo, "rama": "main", "commit": commit}],
        "candidatos": [{
            "repo": repo,
            "commit": commit,
            "calificacion": {"estado": "evaluada", "puntos": 77},
            "seguridad": security,
        }],
        "estado_calificacion": {"finalizada": True, "commits": {repo: commit}, "valoraciones": {repo: {"puntos": 77}}},
        "auditoria_fuentes": {repo: registro},
        "uso": ia.uso_nuevo(),
        "events": [],
    }
    revision = audit.nueva_revision(proyecto)
    proyecto["revision_evidencias"] = revision

    async def fake_proteger(pid, fuentes, req, categoria, uso, **kwargs):
        assert pid == proyecto["id"]
        assert kwargs.get("usar_modelo") is False
        assert kwargs.get("actualizar_recomendacion") is False
        uso["entrada"] += 12
        uso["salida"] += 3
        uso["llamadas"] += 1
        await store.update(
            pid,
            status="esperando_aprobacion",
            etapa_orquestacion=None,
            proteccion_reintento=False,
            uso=uso,
        )

    async def fake_validar(actual, informe):
        assert informe["veredicto"]
        uso=actual["uso"]
        uso["entrada"]+=4
        uso["salida"]+=2
        uso["llamadas"]+=1
        await store.update(actual["id"],uso=uso)
        return {
            "estado":"completada","decision":"continuar",
            "motivo":"El informe coincide con los diagnósticos recuperados.",
            "fuentes":[repo],"fecha":"2026-12-16T00:00:00+00:00",
        }
    async def run():
        await store.put_project(proyecto)
        with patch.object(orquestador, "proteger", side_effect=fake_proteger) as proteger, \
             patch.object(orquestador.recomendacion, "validar_informe", side_effect=fake_validar) as validar, \
             patch.object(orquestador, "_generar_recomendacion", AsyncMock(side_effect=AssertionError("No recommendation call"))):
            await orquestador.reintentar_proteccion(proyecto["id"])
            proteger.assert_awaited_once()
            validar.assert_not_awaited()
        actual = store.get_project(proyecto["id"])
        saved = actual["revision_evidencias"]
        assert actual["status"] == "esperando_aprobacion"
        assert saved["estado"] == "completada"
        assert saved["id"] == revision["id"]
        assert saved["informe"]["fuentes_reutilizadas"] == 1
        assert saved["informe"]["consumo"]["tokens"] == 15
        assert saved["informe"]["consumo"]["llamadas"] == 1
        assert saved["informe"]["validacion_ia"]["estado"] == "no_ejecutada"
        assert saved["informe"]["validacion_ia"]["decision"] is None
        assert audit.estado_revision(actual) == "completada"
        print("PASS scanner-only orchestrator finalizes a durable report, skips AI comparison and preserves one-shot checkpoints")

    asyncio.run(run())
