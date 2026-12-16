"""Run isolated, named OpenMeld regression scripts and record actual results.

This suite uses the existing controlled fixtures; Chromium, local tools and
Docker tests are real where the individual script specifies them. It does not
certify a live AI/GitHub pilot. Never runs the separately named real IA tests.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TESTS = [
    ("1", "test_entrevista_natural.py", []),
    ("1", "test_grill_libertad.py", []),
    ("2", "test_investigador_autonomo.py", []),
    ("2", "test_investigacion_credenciales.py", []),
    ("3", "test_calificacion_autonoma.py", []),
    ("4", "test_te_protege.py", []),
    ("4", "test_guarddog_etapa4.py", []),
    ("4", "test_sugerencias_seguras.py", []),
    ("5", "test_orquestacion_multirepo.py", []),
    ("6", "test_planificacion_autonoma.py", []),
    ("6", "test_planificador_avance.py", []),
    ("6", "test_trasplante.py", []),
    ("6-7", "test_spari.py", ["--trasplante"]),
    ("7", "test_construccion_autonoma.py", []),
    ("7", "test_orquestacion_v2.py", []),
    ("8", "test_tester_e2e.py", []),
    ("8", "test_tester_autonomo.py", []),
    ("8", "test_previa_privada.py", []),
    ("8", "test_informe_ejecucion.py", []),
    ("0-8", "test_historial_proyectos.py", []),
    ("0-8", "test_eliminar_proyecto.py", []),
    ("0", "test_origen_escritorio.py", []),
]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--suite", choices=("core", "fixes", "docker", "v4"), default="core")
suite = parser.parse_args().suite
if suite == "fixes":
    TESTS = [("0", "test_origen_escritorio.py", []),
             ("8", "test_autorizacion_despliegue.py", []),
             ("7", "test_sandbox_interrupcion.py", []),
             ("0-8", "frontend/proyecto_carga_smoke.py", []),
             ("4", "test_sugerencias_seguras.py", []),
             ("4", "test_gate_controles_completos.py", []),
             ("4", "test_fuentes_docker.py", []),
             ("2", "test_diagnostico_error_cli.py", []),
             ("7", "test_construccion_autonoma.py", []),
             ("8", "test_informe_ejecucion.py", [])]
elif suite == "docker":
    TESTS = [("6-8", "test_construccion_entrega_docker.py", ["--trasplante"])]
elif suite == "v4":
    TESTS = [("7", "test_ensamblaje_v4.py", []),
             ("7", "test_construccion_contexto_v3.py", []),
             ("7", "test_construccion_autonoma.py", []),
             ("7", "test_orquestacion_v2.py", []),
             ("6-8", "test_ensamblaje_v4_docker.py", [])]
OUT = ROOT / "qa" / "reports" / ("regressions.json" if suite == "core" else f"regressions-{suite}.json")
OUT.parent.mkdir(parents=True, exist_ok=True)
report = {"kind": "controlled_regressions", "suite": suite, "started": datetime.now(timezone.utc).isoformat(), "cases": []}


def save():
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    for stage, name, args in TESTS:
        started = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="openmeld-qa-reg-") as tmp:
            env = {**os.environ, "OPENFORGE_DATA": str(Path(tmp) / "db.json"),
                   "OPENFORGE_SESIONES": str(Path(tmp) / "sessions"),
                   "OPENFORGE_LOCAL": "1", "OPENFORGE_MOCK": "1",
                   "SUPABASE_URL": "", "SUPABASE_SERVICE_ROLE_KEY": ""}
            try:
                path = (ROOT / "frontend" / "tests" / name.split("/",1)[1]) if name.startswith("frontend/") else (ROOT / "backend" / "tests" / name)
                result = subprocess.run([sys.executable, "-u", str(path), *args],
                                        cwd=ROOT, env=env, capture_output=True, text=True,
                                        encoding="utf-8", errors="replace", timeout=600 if suite in ("docker", "v4") else 120)
                # Keep the public QA record concise, not raw logs or environment.
                case = {"stage": stage, "test": name, "args": args,
                        "exit": result.returncode, "status": "passed" if result.returncode == 0 else "failed",
                        "seconds": round(time.monotonic() - started, 2)}
                if result.returncode:
                    print(result.stdout[-2500:], result.stderr[-4000:], flush=True)
            except subprocess.TimeoutExpired:
                case = {"stage": stage, "test": name, "args": args, "status": "timeout",
                        "seconds": round(time.monotonic() - started, 2)}
            report["cases"].append(case)
            print(json.dumps(case), flush=True)
            save()
    report["finished"] = datetime.now(timezone.utc).isoformat()
    report["passed"] = sum(x["status"] == "passed" for x in report["cases"])
    report["total"] = len(TESTS)
    save()
    return 0 if report["passed"] == len(TESTS) else 1


if __name__ == "__main__":
    sys.exit(main())
