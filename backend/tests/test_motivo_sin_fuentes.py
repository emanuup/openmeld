"""The 'no suggestion yet' explanation separates the situations the user must act on differently."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.agentes import recomendacion  # noqa: E402


def cand(repo, estado, pruebas, **extra):
    return {"repo": repo, "licencia": "MIT", "licencia_veredicto": "aprobada", "commit": "a" * 40,
            "seguridad": {"estado": estado, "pruebas": pruebas}, "calificacion": {"estado": "evaluada"},
            "sugerida": False, **extra}


prueba = [{"nombre": "Antivirus", "estado": "ok", "detalle": ""}]
proyecto = {"candidatos": [
    cand("a/bloqueada-1", "bloqueado", prueba),
    cand("a/bloqueada-2", "bloqueado", prueba),
    cand("a/pendiente", "pendiente", prueba),
    cand("a/sin-revisar-1", "pendiente", [], calificacion={}),
    cand("a/sin-revisar-2", "pendiente", [], calificacion={}),
    cand("a/sin-revisar-3", "pendiente", [], calificacion={}),
    cand("a/completa-no-apta", "sin_hallazgos", prueba),
]}
r = recomendacion._sin_fuentes(proyecto)
assert r["estado"] == "sin_fuentes" and r["origen"] == "controles" and r["base"] is None
m = r["motivo"]
assert m.startswith("Ninguna fuente reúne aún los requisitos"), m
assert "2 bloqueadas por seguridad" in m, m
assert "1 con revisión pendiente" in m, m
assert "1 con revisión completada que no cumple licencia, compatibilidad o evidencia" in m, m
assert "3 sin revisar (fuera de la revisión inicial)" in m, m
assert "sin diagnóstico concluyente" not in m, "blocked and not-reviewed are no longer lumped together"

# Singular forms and omitted categories.
m = recomendacion._sin_fuentes({"candidatos": [cand("a/b", "bloqueado", prueba)]})["motivo"]
assert "1 bloqueada por seguridad" in m and "pendiente" not in m and "sin revisar" not in m, m
m = recomendacion._sin_fuentes({"candidatos": []})["motivo"]
assert "Estado de las fuentes" not in m, m
print("PASS: the no-sources explanation distinguishes blocked, pending, reviewed-but-unfit and unreviewed.")
