"""An aggregate source verdict requires evidence from every mandatory control."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.validacion import preflight

def ok(name):
    return {"nombre": name, "estado": "ok", "detalle": "controlled result"}

for manifest in ("Manifiesto npm", "Manifiesto de fuente"):
    controls = [ok(manifest), ok("Antivirus"), ok("Semgrep"), ok("Trivy"),
                ok("OpenSSF Malicious Packages")]
    assert preflight.estado_controles(controls) == "sin_hallazgos"
    for i in range(len(controls)):
        partial = controls[:i] + controls[i+1:]
        assert preflight.estado_controles(partial) == "pendiente", (
            "Missing mandatory evidence", controls[i]["nombre"])
    assert preflight.estado_controles(controls + [ok("Antivirus")]) == "pendiente"
    antivirus_aviso = [dict(x) for x in controls]
    next(x for x in antivirus_aviso if x["nombre"] == "Antivirus")["estado"] = "aviso"
    assert preflight.estado_controles(antivirus_aviso) == "con_avisos"
    assert preflight.estado_controles(controls + [
        {"nombre": "GuardDog", "estado": "aviso"}]) == "con_avisos"
    assert preflight.estado_controles(controls + [
        {"nombre": "GuardDog", "estado": "pendiente"}]) == "con_avisos"
    assert preflight.estado_controles([{"nombre": "Antivirus", "estado": "bloqueado"}]) == "bloqueado"
    assert preflight.estado_controles([ok(manifest)]) == "pendiente"
print("PASS: missing/duplicate mandatory results fail closed; GuardDog advisory preserved.")
