"""Pytest integration coverage for the Eliges technical close and durable restart."""
import asyncio
import json
import sys
import tempfile
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import auditoria_evidencias as audit, ia, orquestador, store


def _project():
    return {
        "id": "pytest-eliges-close",
        "status": "esperando_aprobacion",
        "etapa_orquestacion": None,
        "categoria": "general",
        "requisitos": {"objetivo": "fixture", "criterios": ["guardar"]},
        "proteccion_fuentes": [],
        "candidatos": [],
        "estado_calificacion": {"finalizada": True, "commits": {}, "valoraciones": {}},
        "auditoria_fuentes": {},
        "uso": ia.uso_nuevo(),
        "events": [],
        "proteccion_reintento": False,
    }


def _completed(project, *, report=None, completed_at=None, vigente=True):
    revision = audit.nueva_revision(project)
    revision.update(
        estado="completada",
        huella=audit.huella_revision(project),
        completada_en=completed_at or datetime.now(timezone.utc).isoformat(),
        informe=report or {
            "estado": "completada",
            "fecha": datetime.now(timezone.utc).isoformat(),
            "cobertura": {"total": 42, "calificados": 15, "concluyentes": 9,
                          "pendientes": 6, "bloqueados": 2},
            "validacion_ia": {"estado": "no_ejecutada", "decision": None},
        },
        vigente=vigente,
    )
    project["revision_evidencias"] = revision
    return revision


@pytest.fixture
def isolated_store(monkeypatch):
    with tempfile.TemporaryDirectory(prefix="pytest-eliges-") as tmp:
        db_file = Path(tmp) / "db.json"
        monkeypatch.setattr(store, "DATA_FILE", db_file)
        monkeypatch.setattr(store, "_db", {"projects": {}, "slugs": {}})
        yield db_file


def test_cobertura_catalogo_42_15_9_sale_de_registros_y_no_de_constantes():
    p = _project()
    repos = [f"fixture/repo-{i:02d}" for i in range(42)]
    p["proteccion_fuentes"] = [{"repo": repo, "commit": f"{i:040x}"}
                               for i, repo in enumerate(repos, 1)]
    p["candidatos"] = [
        {
            "repo": repo,
            "commit": f"{i:040x}",
            "calificacion": {"estado": "evaluada", "puntos": 70} if i <= 15 else None,
            "seguridad": (
                {"estado": "bloqueado"} if i <= 2 else
                {"estado": "con_avisos"} if i <= 9 else
                {"estado": "pendiente"}
            ),
        }
        for i, repo in enumerate(repos, 1)
    ]
    p["estado_calificacion"] = {
        "finalizada": True,
        "commits": {repo: f"{i:040x}" for i, repo in enumerate(repos, 1)},
        "valoraciones": {},
    }
    coverage = audit.cobertura(p)
    assert coverage["total"] == 42
    assert coverage["calificados"] == 15
    assert coverage["concluyentes"] == 9
    assert coverage["pendientes"] == 33
    assert coverage["bloqueados"] == 2


def test_revision_completada_y_vigente_cierra_etapa():
    p = _project()
    _completed(p)
    view = audit.vista_revision(p)
    assert audit.estado_revision(p) == "completada"
    assert view["estado"] == "completada"
    assert view["vigente"] is True
    assert view["informe"]["estado"] == "completada"
    assert view["informe"]["fecha"]
    assert audit.cierre_tecnico_completado(p)


def test_revision_completada_con_pendientes_sigue_cerrando_solo_lo_tecnico():
    p = _project()
    _completed(p, report={
        "estado": "completada", "fecha": datetime.now(timezone.utc).isoformat(),
        "cobertura": {"pendientes": 4, "bloqueados": 0},
        "validacion_ia": {"estado": "no_ejecutada"},
    })
    view = audit.vista_revision(p)
    assert view["vigente"] is True
    assert view["informe"]["cobertura"]["pendientes"] == 4
    assert audit.cierre_tecnico_completado(p)


def test_revision_completada_con_bloqueos_no_oculta_bloqueos():
    p = _project()
    _completed(p, report={
        "estado": "completada", "fecha": datetime.now(timezone.utc).isoformat(),
        "cobertura": {"pendientes": 1, "bloqueados": 2},
        "validacion_ia": {"estado": "no_ejecutada"},
    })
    view = audit.vista_revision(p)
    assert view["vigente"] is True
    assert view["informe"]["cobertura"]["bloqueados"] == 2
    assert audit.cierre_tecnico_completado(p)


def test_ia_historica_revisar_no_es_aprobacion_actual_ni_impide_cierre_tecnico():
    p = _project()
    _completed(p, report={
        "estado": "completada", "fecha": datetime.now(timezone.utc).isoformat(),
        "validacion_ia": {"estado": "historica", "decision": "revisar"},
    })
    view = audit.vista_revision(p)
    assert view["vigente"] is True
    assert view["informe"]["validacion_ia"] == {
        "estado": "historica", "decision": "revisar"
    }
    assert audit.cierre_tecnico_completado(p)


def test_revision_desactualizada_no_cierra():
    p = _project()
    _completed(p)
    p["requisitos"]["criterios"].append("cambio")
    view = audit.vista_revision(p)
    assert view["estado"] == "desactualizada"
    assert view["vigente"] is False
    assert audit.cierre_tecnico_completado(p) is False


def test_campo_vigente_ausente_no_se_infiere_como_true():
    p = _project()
    _completed(p)
    del p["revision_evidencias"]["vigente"]
    view = audit.vista_revision(p)
    assert view["estado"] == "completada"
    assert view["vigente"] is False
    assert audit.cierre_tecnico_completado(p) is False


def test_proyecto_trabajando_no_cierra_aunque_revision_este_vigente():
    p = _project()
    _completed(p)
    p["status"] = "trabajando"
    assert p["status"] != "esperando_aprobacion"
    assert audit.vista_revision(p)["vigente"] is True
    assert audit.cierre_tecnico_completado(p) is False


def test_informe_no_persistido_no_cierra():
    p = _project()
    revision = _completed(p)
    revision["informe"] = None
    view = audit.vista_revision(p)
    assert view["informe"] is None
    assert view["vigente"] is True  # Vigencia técnica y existencia del informe son gates separados.
    assert audit.cierre_tecnico_completado(p) is False


def test_reintento_persiste_cierre_y_se_recupera_tras_reinicio(isolated_store, monkeypatch):
    p = _project()
    p["status"] = "trabajando"
    p["etapa_orquestacion"] = "proteccion"
    revision = audit.nueva_revision(p)
    revision["validacion_ia_historica"] = {
        "estado": "completada", "decision": "revisar",
        "motivo": "Contraste histórico original.", "fecha": "2026-12-01T00:00:00+00:00",
    }
    p["revision_evidencias"] = revision

    async def fake_proteger(pid, fuentes, requisitos, categoria, uso, **kwargs):
        assert kwargs == {"usar_modelo": False, "actualizar_recomendacion": False}
        assert store.get_project(pid)["status"] == "trabajando"
        # Simula el retorno de la fase técnica sin IA ni análisis de repositorios.
        await store.update(pid, proteccion_reintento=False)

    informe_fecha = datetime.now(timezone.utc).isoformat()
    monkeypatch.setattr(audit, "informe_revision", lambda actual, rev, error=None: {
        "estado": "completada", "fecha": informe_fecha,
        "cobertura": {"total": 42, "calificados": 15, "concluyentes": 9,
                      "pendientes": 6, "bloqueados": 2},
        "validacion_ia": {},
    })
    monkeypatch.setattr(orquestador, "proteger", fake_proteger)

    async def run():
        await store.put_project(deepcopy(p))
        await orquestador.reintentar_proteccion(p["id"])

    asyncio.run(run())

    saved = json.loads(isolated_store.read_text(encoding="utf-8"))["projects"][p["id"]]
    assert saved["status"] == "esperando_aprobacion"
    assert saved["etapa_orquestacion"] is None
    assert saved["revision_evidencias"]["estado"] == "completada"
    assert saved["revision_evidencias"]["vigente"] is True
    assert saved["revision_evidencias"]["informe"]["estado"] == "completada"
    assert saved["revision_evidencias"]["informe"]["fecha"] == informe_fecha
    assert saved["revision_evidencias"]["informe"]["validacion_ia"]["estado"] == "historica"
    assert saved["revision_evidencias"]["informe"]["validacion_ia"]["decision"] == "revisar"

    # Simulate a backend process restart by discarding memory and loading the same JSON file.
    store._db = {"projects": {}, "slugs": {}}
    store.load()
    recovered = store.get_project(p["id"])
    assert recovered["status"] == "esperando_aprobacion"
    assert recovered["revision_evidencias"]["vigente"] is True
    assert audit.estado_revision(recovered) == "completada"
    assert audit.vista_revision(recovered)["informe"]["estado"] == "completada"


def test_api_proyecta_revalidacion_selectiva_sin_ia_y_preserva_historica_si_se_interrumpe(isolated_store):
    from app import main
    from starlette.background import BackgroundTasks
    from unittest.mock import patch

    p = _project()
    p["requisitos_confirmados"] = True
    p["proteccion_fuentes"] = [{"repo": "fixture/base", "commit": "a" * 40}]
    p["candidatos"] = [{
        "repo": "fixture/base",
        "commit": "a" * 40,
        "calificacion": {"estado": "evaluada", "puntos": 80},
        "seguridad": {"estado": "con_avisos", "pruebas": []},
    }]
    p["uso"]["agotado"] = True
    decision = {
        "estado": "completada",
        "decision": "revisar",
        "motivo": "Revisar advertencias antes de reutilizar.",
        "fuentes": ["fixture/base"],
        "fecha": "2026-12-10T10:00:00+00:00",
    }
    _completed(p, report={
        "estado": "completada",
        "veredicto": "Revisión completada con pendientes",
        "conclusion": "Una fuente revisada.",
        "fecha": datetime.now(timezone.utc).isoformat(),
        "cobertura": {"total": 1, "calificados": 1, "concluyentes": 1, "pendientes": 0, "bloqueados": 0},
        "consumo": {"tokens": 0},
        "validacion_ia": decision,
    })
    asyncio.run(store.put_project(deepcopy(p)))

    fresh_view = main.ver(p["id"])
    assert fresh_view["revalidacion_selectiva_disponible"] is False
    assert fresh_view["proteccion_reintento"] is False

    # Un cambio de requisitos o política deja desactualizado el informe con contraste IA previo.
    p["requisitos"]["criterios"].append("reservas")
    asyncio.run(store.put_project(deepcopy(p)))
    stale_view = main.ver(p["id"])
    assert stale_view["revision_evidencias"]["estado"] == "desactualizada"
    assert stale_view["proteccion_reintento"] is False
    assert stale_view["revalidacion_selectiva_disponible"] is True

    # Incluso con presupuesto IA agotado, la revalidación selectiva sin IA se acepta y conserva el contraste histórico.
    tasks = BackgroundTasks()
    with patch.object(main, "_dueno_orquestacion", return_value=None):
        resp = asyncio.run(main.reintentar_proteccion(p["id"], None, tasks, repetir=False))
    assert resp == {"ok": True, "validacion_solo": False}

    en_curso = store.get_project(p["id"])
    assert en_curso["revision_evidencias"]["tipo"] == "reanudacion_selectiva_sin_ia"
    assert en_curso["revision_evidencias"]["validacion_ia_historica"] == decision
    assert len(en_curso["revision_evidencias_historicas"]) == 1

    # Si esa reanudación se interrumpe antes de cerrar, sigue disponible y no duplica el archivo histórico al reintentar.
    en_curso["status"] = "esperando_aprobacion"
    en_curso["etapa_orquestacion"] = None
    en_curso["revision_evidencias"]["estado"] = "interrumpida"
    asyncio.run(store.put_project(deepcopy(en_curso)))

    interrupted_view = main.ver(p["id"])
    assert interrupted_view["revalidacion_selectiva_disponible"] is True

    tasks2 = BackgroundTasks()
    with patch.object(main, "_dueno_orquestacion", return_value=None):
        resp2 = asyncio.run(main.reintentar_proteccion(p["id"], None, tasks2, repetir=False))
    assert resp2 == {"ok": True, "validacion_solo": False}
    retried = store.get_project(p["id"])
    assert retried["revision_evidencias"]["validacion_ia_historica"] == decision
    assert len(retried["revision_evidencias_historicas"]) == 1
