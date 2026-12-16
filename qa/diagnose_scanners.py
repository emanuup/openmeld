"""Diagnose why the mandatory source scanners cannot complete (no AI, no project writes).

Runs each control against a tiny throw-away repository and prints the real
exception that preflight.revisar() currently collapses into a generic message.

Usage: backend\\.venv\\Scripts\\python.exe -X utf8 qa/diagnose_scanners.py [control ...]
"""
import asyncio
import shutil
import sys
import tempfile
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.validacion import cadena_suministro, preflight  # noqa: E402


def disponibilidad():
    print("loop policy:", type(asyncio.get_event_loop_policy()).__name__)
    print("defender   :", preflight._defender())
    for nombre in ("clamscan", "semgrep", "trivy", "guarddog"):
        print(f"{nombre:11}:", shutil.which(nombre))


async def correr(nombre, func, repo, cwd):
    try:
        r = await asyncio.wait_for(func(repo, cwd) if nombre != "openssf" else func(repo), 55)
        print(f"[{nombre}] -> {r.get('estado')}: {r.get('detalle')}")
    except BaseException as exc:  # noqa: BLE001 - diagnostic tool
        print(f"[{nombre}] EXCEPCION {type(exc).__name__}: {exc!r}")
        traceback.print_exc(limit=6)


async def main(seleccion):
    funciones = {
        "antivirus": preflight.antivirus,
        "semgrep": preflight.semgrep,
        "trivy": preflight.trivy,
        "guarddog": cadena_suministro.guarddog,
    }
    with tempfile.TemporaryDirectory(prefix="openmeld-diag-") as d:
        repo = Path(d) / "repo"
        repo.mkdir()
        (repo / "package.json").write_text('{"name":"x","version":"1.0.0"}', encoding="utf-8")
        (repo / "index.js").write_text("console.log('hola')\n", encoding="utf-8")
        cwd = Path(d) / "cwd"
        cwd.mkdir()
        for nombre in (seleccion or funciones):
            await correr(nombre, funciones[nombre], repo, cwd)


if __name__ == "__main__":
    import os
    # `uvicorn --reload` on Windows runs a SelectorEventLoop, which cannot spawn processes.
    if os.name == "nt" and os.getenv("OPENMELD_DIAG_LOOP") == "selector":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    disponibilidad()
    asyncio.run(main(sys.argv[1:]))
