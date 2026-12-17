"""Pytest entry points for OpenMeld backend regressions and browser smoke checks.

Legacy scripts isolate their temporary persistence and mock model calls. Subprocesses
keep module-level fixtures and environment changes independent between regressions.
"""
from pathlib import Path
import os
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
REGRESIONES = [
    "test_auditoria_evidencias.py",
    "test_revalidacion_selectiva.py",
    "test_revision_historica_sin_ia.py",
    "test_revision_evidencias_orquestador.py",
    "test_revision_evidencias_persistente.py",
    "test_validacion_informe_ia.py",
    "test_politica_seleccion_migracion.py",
    "test_cadena_suministro.py",
]


@pytest.mark.parametrize("script", REGRESIONES)
def test_regresion_openmeld_con_pytest(script):
    result = subprocess.run(
        [sys.executable, str(ROOT / "tests" / script)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, (
        f"{script} falló (exit={result.returncode})\n"
        f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )


@pytest.mark.parametrize(
    ("script", "arguments"),
    [
        ("te_protege_smoke.py", []),
        ("diagnostico_cards_smoke.py", ["0-5jNMEUSOyb0KhN"]),
    ],
)
def test_smoke_frontend_con_pytest(script, arguments):
    env = os.environ.copy()
    env.setdefault("OPENMELD_FRONTEND_URL", "http://127.0.0.1:5174")
    env.setdefault("OPENMELD_API_URL", "http://127.0.0.1:8001")
    result = subprocess.run(
        [sys.executable, str(PROJECT / "frontend" / "tests" / script), *arguments],
        cwd=PROJECT / "frontend",
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, (
        f"{script} falló (exit={result.returncode})\n"
        f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
