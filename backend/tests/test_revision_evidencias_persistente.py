"""One-shot evidence review lifecycle: persistence, report, usage and invalidation."""
import os
import sys
import tempfile
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory(prefix="om-review-") as tmp:
    os.environ.update(
        OPENFORGE_LOCAL="1",
        OPENFORGE_DATA=str(Path(tmp) / "db.json"),
        SUPABASE_URL="",
        SUPABASE_SERVICE_ROLE_KEY="",
    )

    from app import auditoria_evidencias as audit
    from app.validacion import preflight

    repo = "fixture/revision"
    commit = "a" * 40
    digest = "b" * 64
    requisitos = {"objetivo": "tablero de tareas", "criterios": ["crear", "editar"]}
    pruebas = [
        {"nombre": nombre, "estado": "ok", "detalle": "fixture"}
        for _id, nombre in preflight.CONTROLES
    ]
    for prueba in pruebas:
        if prueba["nombre"] == "GuardDog":
            prueba["estado"] = "aviso"

    ficha = {
        "repo": repo,
        "commit": commit,
        "seguridad": {
            "estado": "con_avisos",
            "sha256_fuente": digest,
            "pruebas": deepcopy(pruebas),
        },
        "autenticacion": {},
        "stack": ["Vite"],
    }
    controles = [
        {"id": _id, "nombre": nombre, "estado": next(
            p["estado"] for p in pruebas if p["nombre"] == nombre
        ), "detalle": "fixture"}
        for _id, nombre in preflight.CONTROLES
    ]
    fila = {"repo": repo, "estado": "con_avisos", "reutilizado": True, "controles": controles}
    firma = audit.politica()
    registro = audit.registrar(ficha, fila, firma, requisitos)

    proyecto = {
        "id": "fixture-one-shot",
        "status": "esperando_aprobacion",
        "categoria": "general",
        "requisitos": requisitos,
        "requisitos_confirmados": True,
        "proteccion_fuentes": [{"repo": repo, "rama": "main", "commit": commit}],
        "candidatos": [{
            "repo": repo,
            "commit": commit,
            "calificacion": {"estado": "evaluada", "puntos": 80},
            "seguridad": deepcopy(ficha["seguridad"]),
        }],
        "estado_calificacion": {
            "commits": {repo: commit},
            "valoraciones": {repo: {"puntos": 80}},
        },
        "auditoria_fuentes": {repo: registro},
        "uso": {
            "entrada": 100,
            "salida": 20,
            "llamadas": 2,
            "por_tarea": {"evaluacion": {"entrada": 80, "salida": 15, "llamadas": 1}},
        },
    }

    revision = audit.nueva_revision(proyecto)
    proyecto["revision_evidencias"] = revision
    assert audit.estado_revision(proyecto) == "en_curso"

    # Simulate the one operation; opening the saved report must not change this.
    proyecto["uso"].update(entrada=135, salida=31, llamadas=3)
    proyecto["uso"]["por_tarea"]["evaluacion"].update(entrada=95, salida=22, llamadas=2)
    informe = audit.informe_revision(proyecto, revision)
    assert informe["veredicto"] == "Revisión completada con pendientes"
    assert informe["cobertura_por_control"]["licencias"]["pendiente"] == 1
    assert informe["fuentes_reutilizadas"] == 1
    assert informe["fuentes_revisadas"] == 0
    assert informe["fuentes_sin_checkpoint"] == 0
    assert informe["consumo"] == {
        "entrada": 35, "salida": 11, "llamadas": 1, "tokens": 46,
        "por_tarea": {"evaluacion": {"entrada": 15, "salida": 7, "llamadas": 1}},
    }

    proyecto["revision_evidencias"] = {
        **revision,
        "estado": "completada",
        "huella": audit.huella_revision(proyecto),
        "completada_en": datetime.now(timezone.utc).isoformat(),
        "informe": informe,
    }
    assert audit.estado_revision(proyecto) == "completada"
    proyecto["revision_evidencias"]["vigente"] = audit.estado_revision(proyecto) == "completada"
    vista = audit.vista_revision(proyecto)
    assert vista["vigente"] is True
    assert vista["informe"]["conclusion"] == informe["conclusion"]
    assert audit.estado_revision(deepcopy(proyecto)) == "completada"

    # Incomplete coverage is not approval and does not turn a completed review
    # into a new action on the next visit.
    # Unresolved diagnostics remain in the saved report; only an input
    # identity change, not an incomplete verdict, invalidates this one-shot run.
    proyecto["estado_calificacion"]["commits"][repo] = "c" * 40
    proyecto["candidatos"][0]["commit"] = "c" * 40
    assert audit.estado_revision(proyecto) == "desactualizada"
    proyecto["estado_calificacion"]["commits"][repo] = commit
    proyecto["candidatos"][0]["commit"] = commit

    # Requirement/source/policy changes invalidate the old report; expiration
    # also becomes an explicit stale state rather than a hidden rescan.
    proyecto["requisitos"]["criterios"].append("eliminar")
    assert audit.estado_revision(proyecto) == "desactualizada"
    proyecto["requisitos"]["criterios"].pop()
    proyecto["revision_evidencias"]["huella"] = audit.huella_revision(proyecto)
    proyecto["revision_evidencias"]["completada_en"] = (
        datetime.now(timezone.utc) - audit.VIGENCIA - timedelta(minutes=1)
    ).isoformat()
    assert audit.estado_revision(proyecto) == "desactualizada"

    # Interrupted work remains resumable and its partial report is durable.
    incompleta = audit.nueva_revision(proyecto)
    proyecto["revision_evidencias"] = {
        **incompleta,
        "estado": "interrumpida",
        "huella": audit.huella_revision(proyecto),
        "informe": audit.informe_revision(
            proyecto, incompleta, error="La revisión se interrumpió."
        ),
    }
    assert audit.estado_revision(proyecto) == "interrumpida"
    assert audit.vista_revision(proyecto)["informe"]["motivo_interrupcion"] == "La revisión se interrumpió."

    print("PASS one-shot review: stable second visit, persisted verdict/conclusion, source reuse, usage delta, invalidation and recovery")
