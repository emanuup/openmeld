"""Pruebas focalizadas pytest para el criterio de cierre técnico de Eliges."""
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def test_estado_ejecucion_eliges():
    result = subprocess.run(
        ["node", "--test", str(ROOT / "tests" / "estado_ejecucion_eliges.test.mjs")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, (
        f"Node unit tests failed (exit={result.returncode})\n"
        f"STDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
    )
    assert "tests 4" in result.stdout
    assert "pass 4" in result.stdout
