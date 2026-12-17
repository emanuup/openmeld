"""Existing project migration is conservative, idempotent and makes no IA calls."""
import copy
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import store
from app.agentes.evaluador import reconciliar_proyecto_politica

SHA = "a" * 40

def candidato(repo, seguridad, licencia="MIT"):
    return {
        "repo": repo, "url": f"https://github.com/{repo}", "commit": SHA,
        "licencia": licencia, "licencia_veredicto": "excluida" if licencia == "NOASSERTION" else "aprobada",
        "excluido": licencia == "NOASSERTION", "razon_exclusion": "Instalaci?n bloqueada por seguridad.",
        "pertinente": True, "investigacion_autonoma": True, "sugerida": False,
        "calificacion": {"estado": "evaluada", "puntos": 82, "priorizar": False},
        "evidencia_inspeccion": [{"repo": repo, "commit": SHA, "id": "E1", "ruta": "app/book.ts", "desde": 1, "hasta": 3,
                                  "posibles_credenciales": False, "lineas_ocultas": []}],
        "seguridad": seguridad,
    }


def proyecto():
    agendao = candidato("franwer-ranger/agendao", {
        "estado": "bloqueado", "pruebas": [{"nombre": "Admision de la fuente", "estado": "bloqueado",
        "detalle": "El repositorio contiene 2 enlaces simbolicos (.claude/skills/improve, .claude/skills/shadcn). Por seguridad no se extraen ni se siguen enlaces."}]
    }, "NOASSERTION")
    malware = candidato("owner/malware", {"estado": "bloqueado", "pruebas": [{"nombre": "OpenSSF Malicious Packages", "estado": "bloqueado", "malware_confirmado": True}]})
    redirect = candidato("owner/redirect", {"estado": "bloqueado", "pruebas": [{"nombre": "Admision de la fuente", "estado": "bloqueado", "enlace_externo": True, "detalle": "Enlace simb?lico externo."}]})
    return {
        "id": "existing", "status": "esperando_aprobacion", "categoria": "general",
        "requisitos": {"funcionalidades": ["Reservas"], "criterios_aceptacion": ["Evitar duplicados"]},
        "requisitos_confirmados": True, "estado_calificacion": {"finalizada": True, "valoraciones": {"franwer-ranger/agendao": {"puntos": 82}}},
        "estado_investigacion": {"motivo_final": "Investigaci?n conservada"}, "candidatos": [agendao, malware, redirect],
        "proteccion_fuentes": copy.deepcopy([agendao, malware, redirect]), "seleccion": [agendao["repo"], malware["repo"], redirect["repo"]],
        "events": [{"agente": "Investigador", "mensaje": "historial conservado"}], "uso": {"entrada": 0, "salida": 0},
    }


p = proyecto()
assert reconciliar_proyecto_politica(p) is True
agendao, malware, redirect = p["candidatos"]
assert agendao["bloqueo_seleccion"] is None and agendao["sugerida"] is True
assert agendao["seguridad"]["estado"] == "pendiente"
assert agendao["seguridad"]["pruebas"][0]["estado"] == "aviso"
assert agendao["excluido"] is True and "Licencia" in agendao["razon_exclusion"]
assert malware["bloqueo_seleccion"] and not malware["sugerida"]
assert redirect["bloqueo_seleccion"] and not redirect["sugerida"]
assert p["seleccion"] == ["franwer-ranger/agendao"]
assert p["requisitos"]["funcionalidades"] == ["Reservas"]
assert p["estado_investigacion"]["motivo_final"] == "Investigaci?n conservada"
assert p["candidatos"][0]["evidencia_inspeccion"][0]["id"] == "E1"
assert len(p["events"]) == 2 and "No se consumieron tokens" in p["events"][-1]["mensaje"]
assert reconciliar_proyecto_politica(p) is False and len(p["events"]) == 2

# Exercise the real store startup migration and verify durable local persistence.
with tempfile.TemporaryDirectory(prefix="openmeld-policy-migration-") as d:
    db = Path(d) / "db.json"
    db.write_text(json.dumps({"projects": {"existing": proyecto()}, "slugs": {}}, ensure_ascii=False), encoding="utf-8")
    old_db = store._db
    try:
        with patch.object(store, "DATA_FILE", db), patch.dict(os.environ, {"OPENFORGE_LOCAL": "1", "SUPABASE_URL": "", "SUPABASE_SERVICE_ROLE_KEY": ""}):
            store.load()
            saved = json.loads(db.read_text(encoding="utf-8"))["projects"]["existing"]
            assert saved["politica_seleccion_version"] == 3
            assert saved["seleccion"] == ["franwer-ranger/agendao"]
            assert saved["candidatos"][0]["sugerida"] is True

        # Supabase-backed startup writes the migrated public projection once,
        # without publishing local session credentials or private checkpoints.
        remote_db = Path(d) / "remote.json"
        remote_db.write_text(json.dumps({"projects": {"existing": proyecto()}, "slugs": {}}, ensure_ascii=False), encoding="utf-8")
        remote_response = Mock(status_code=200)
        with patch.object(store, "DATA_FILE", remote_db), \
             patch.object(store, "SUPABASE_URL", "https://supabase.example"), \
             patch.object(store, "SUPABASE_KEY", "test-key"), \
             patch.object(store.httpx, "get", return_value=Mock(status_code=200, json=lambda: [])), \
             patch.object(store.httpx, "post", return_value=remote_response) as post:
            store.load()
            assert post.call_count == 1
            row = post.call_args.kwargs["json"]
            assert row["documento"]["politica_seleccion_version"] == 3
            assert "conexion" not in row["documento"]
            assert "estado_investigacion" not in row["documento"]
    finally:
        store._db = old_db

print("PASS saved projects migrated idempotently; agendao selectable/suggested, license still gates reuse, malware/redirect remain blocked, requirements/evidence/history preserved, no IA tokens; local and Supabase persistence covered")


