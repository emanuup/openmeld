"""One-shot, compact IA comparison of the saved Eliges report; no real model calls."""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory(prefix="om-validacion-informe-") as tmp:
    os.environ.update(
        OPENFORGE_LOCAL="1",
        OPENFORGE_DATA=str(Path(tmp) / "db.json"),
        SUPABASE_URL="",
        SUPABASE_SERVICE_ROLE_KEY="",
    )

    from app import auditoria_evidencias as audit, ia
    from app.agentes import recomendacion

    repo = "fixture/base"
    project = {
        "id": "fixture-validacion-informe",
        "status": "esperando_aprobacion",
        "categoria": "general",
        "requisitos": {"objetivo": "gestor de tareas", "criterios": ["crear"]},
        "requisitos_confirmados": True,
        "proteccion_fuentes": [{"repo": repo, "rama": "main", "commit": "a" * 40}],
        "candidatos": [{
            "repo": repo,
            "commit": "a" * 40,
            "calificacion": {"estado": "evaluada", "puntos": 80},
            "seguridad": {
                "estado": "con_avisos",
                "pruebas": [{"nombre": "GuardDog", "estado": "aviso"}],
            },
        }],
        "recomendacion_ia": {
            "estado": "lista",
            "decision": {
                "motivo": "La base cubre los criterios principales.",
                "base": {"repo": repo},
                "complementos": [],
                "revision_informe": {
                    "decision": "continuar",
                    "motivo": "La evidencia parece suficiente.",
                    "fuentes": [repo],
                },
            },
        },
    }
    report = {
        "veredicto": "Revisión completada con pendientes",
        "conclusion": "Una fuente con diagnóstico concluyente y una advertencia conservada.",
        "cobertura": {"total": 1, "calificados": 1, "pendientes": 0, "bloqueados": 0},
    }

    async def run():
        answer = {
            "decision": "revisar",
            "motivo": "La advertencia de seguridad debe permanecer visible antes de continuar.",
            "fuentes": [repo],
        }
        with patch.object(ia, "estructurado", AsyncMock(return_value=answer)) as call:
            result = await recomendacion.validar_informe(project, report)
            call.assert_awaited_once()
            args = call.await_args.args
            payload = json.loads(args[2])
            assert args[0] == "evaluacion"
            assert payload["informe_persistido"] == report
            assert payload["recomendacion_previa"]["base"] == repo
            assert payload["catalogo_actual"][0]["repo"] == repo
            assert result["estado"] == "completada"
            assert result["decision"] == "revisar"
            assert result["fuentes"] == [repo]
            assert result["huella"] == audit.huella_revision(project)

        with patch.object(ia, "estructurado", AsyncMock(return_value={
            "decision": "continuar", "motivo": "No válido", "fuentes": ["inventado/repo"]
        })) as call:
            try:
                await recomendacion.validar_informe(project, report)
            except ValueError as exc:
                assert "fuera del catálogo" in str(exc)
            else:
                raise AssertionError("La IA no debe poder citar repositorios inventados.")
            call.assert_awaited_once()

    asyncio.run(run())
    print("PASS one-shot IA report comparison: one compact call, prior recommendation/report compared, invented sources rejected")
