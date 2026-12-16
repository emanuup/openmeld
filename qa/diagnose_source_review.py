"""Re-run the mandatory source review for candidates of a stored project (read-only, no AI).

Same steps as agentes.evaluador: download the pinned commit, run preflight.archivo.
Nothing is written to the project store. Prints each control's real verdict and,
if a step raises, the traceback that the Evaluator would otherwise reduce to a type name.

Usage: python -X utf8 qa/diagnose_source_review.py <nombre_negocio> <owner/repo> [<owner/repo> ...]
Set OPENMELD_DIAG_LOOP=selector to reproduce the loop used by `uvicorn --reload` on Windows.
"""
import asyncio
import json
import os
import sys
import time
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.herramientas import github  # noqa: E402
from app.validacion import preflight  # noqa: E402


def commits(nombre):
    bd = json.loads((Path.home() / ".openmeld" / "db.json").read_text(encoding="utf-8"))
    p = next(x for x in bd["projects"].values()
             if (x.get("requisitos") or {}).get("nombre_negocio", "").casefold() == nombre.casefold())
    return {c["repo"]: c.get("commit") for c in p["candidatos"]}


async def revisar(repo, sha):
    inicio = time.monotonic()
    print(f"== {repo} @ {str(sha)[:12]}", flush=True)
    try:
        archivo = await github.descargar(repo, sha)
        print(f"   descargado: {len(archivo)} bytes", flush=True)
        informe = await preflight.archivo(archivo)
    except Exception as exc:  # noqa: BLE001 - diagnostic tool
        print(f"   EXCEPCION {type(exc).__name__}: {exc}")
        traceback.print_exc(limit=8)
        return
    print(f"   estado: {informe['estado']}  stack: {informe.get('stack')}  ({time.monotonic() - inicio:.0f}s)")
    for t in informe["pruebas"]:
        print(f"   - {t['nombre']}: {t['estado']} | {t.get('detalle', '')[:160]}")


async def principal(nombre, repos):
    mapa = commits(nombre)
    for repo in repos:
        await revisar(repo, mapa.get(repo))


if __name__ == "__main__":
    if os.name == "nt" and os.getenv("OPENMELD_DIAG_LOOP") == "selector":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(principal(sys.argv[1], sys.argv[2:]))
