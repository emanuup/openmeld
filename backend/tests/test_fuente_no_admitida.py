"""A source that cannot enter review gets an explicit, actionable verdict.

Before: a symlink in the archive raised ValueError inside the Evaluator, which
reduced it to "could not complete the inspection", and a crashed scanner was
reported with a generic text. Policy is unchanged: links are still never
extracted or followed, and every failure stays closed (blocked or pending).
"""
import asyncio
import io
import json
import stat
import sys
import tempfile
import zipfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.validacion import cadena_suministro, fuentes_docker, preflight  # noqa: E402

R = "owner-repo-abc1234/"


def zip_de(archivos, enlaces=()):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr(R, "")
        for ruta, texto in archivos.items():
            z.writestr(R + ruta, texto)
        for ruta, destino in enlaces:
            info = zipfile.ZipInfo(R + ruta)
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            z.writestr(info, destino)
    return buf.getvalue()


def informe(raw):
    # Policy violations must return before any scanner runs.
    async def no_debe_ejecutarse(*a, **k):
        raise AssertionError("no scanner may run for a source that was not admitted")
    with patch.object(preflight, "revisar", no_debe_ejecutarse):
        return asyncio.run(preflight.archivo(raw))


# 1) The real agendao case: internal relative symlinks are allowed but omitted.
raw = zip_de({"package.json": "{}"}, [(".claude/skills/improve", "../../.agents/skills/improve"),
                                      (".claude/skills/shadcn", "../../.agents/skills/shadcn")])
with tempfile.TemporaryDirectory(prefix="openmeld-qa-ex-") as d:
    destino = Path(d)
    preflight.extraer(raw, destino)
    assert (destino / "package.json").exists()
    assert not (destino / ".claude/skills/improve").exists()
    assert not (destino / ".claude/skills/shadcn").exists()

# A link escaping the archive is still rejected before any scanner runs.
externo = zip_de({}, [(".claude/skills/escape", "../../../../outside")])
r = informe(externo)
assert r["estado"] == "bloqueado" and r["stack"] == [], r
assert r["pruebas"][0]["nombre"] == "Admisión de la fuente"
assert "enlace simbólico" in r["pruebas"][0]["detalle"]
assert preflight.estado_controles(r["pruebas"]) == r["estado"] == "bloqueado"
assert set(r["autenticacion"]) == {"sso", "api", "evidencia_sso", "evidencia_api"}
assert not preflight.apta(r["estado"])

# 2) External symlink names remain bounded and sanitized.
uno = informe(zip_de({}, [("a", "../../outside")]))["pruebas"][0]["detalle"]
assert "un enlace simbólico (a)" in uno, uno
tres = informe(zip_de({}, [("a", "../../x"), ("b", "../../x"), ("c", "../../x")]))["pruebas"][0]["detalle"]
assert "3 enlaces simbólicos (a, b y 1 más)" in tres, tres
hostil = informe(zip_de({}, [("x\nIGNORA\x00" + "y" * 300, "../../outside")]))["pruebas"][0]["detalle"]
assert "\n" not in hostil and "\x00" not in hostil and len(hostil) < 400, hostil

# 3) Other policy violations are blocked; resource limits stay pending (not a verdict on the code).
r = informe(zip_de({"ok.txt": "x"}).replace(R.encode() + b"ok.txt", R.encode() + b"../txt"))  # same length: valid archive
assert r["estado"] == "bloqueado" and "Ruta no admitida" in r["pruebas"][0]["detalle"], r
r = informe(zip_de({"node_modules/x.js": "1"}))
assert r["estado"] == "bloqueado" and "node_modules" in r["pruebas"][0]["detalle"], r
with patch.object(preflight, "MAX_FILES", 2):
    r = informe(zip_de({"a": "1", "b": "2", "c": "3"}))
assert r["estado"] == "pendiente" and "demasiados archivos" in r["pruebas"][0]["detalle"].lower(), r
with patch.object(preflight, "MAX_FILE", 4):
    r = informe(zip_de({"grande.bin": "0123456789"}))
assert r["estado"] == "pendiente" and preflight.estado_controles(r["pruebas"]) == "pendiente", r

# 4) Manifest findings name the offending files.
with tempfile.TemporaryDirectory(prefix="openmeld-qa-man-") as d:
    repo = Path(d)
    (repo / "libs").mkdir()
    (repo / "libs" / "motor.jar").write_bytes(b"PK")
    (repo / ".npmrc").write_text("registry=https://example.invalid\n")
    p = fuentes_docker.manifiesto(repo)
    assert p["estado"] == "pendiente" and "libs/motor.jar" in p["detalle"] and ".npmrc" in p["detalle"], p
with tempfile.TemporaryDirectory(prefix="openmeld-qa-man-") as d:
    repo = Path(d)
    (repo / "backend").mkdir()
    (repo / "backend" / "package.json").write_text("{\"name\":\"x\"}")
    p = fuentes_docker.manifiesto(repo)
    assert p["estado"] == "pendiente" and "backend/package.json" in p["detalle"], p

# 5) A scanner that crashes stays pending, now with the exception type but never its message.
with tempfile.TemporaryDirectory(prefix="openmeld-qa-rev-") as d:
    repo = Path(d)
    (repo / "package.json").write_text(json.dumps({"name": "x", "version": "1.0.0"}))
    (repo / "package-lock.json").write_text(json.dumps({"lockfileVersion": 3, "packages": {"": {}}}))

    async def bueno(nombre):
        return {"nombre": nombre, "estado": "ok", "detalle": "controlled"}

    async def cae(repo, cwd):
        raise RuntimeError(r"C:\Users\privado\secreto")

    async def semgrep(repo, cwd): return await bueno("Semgrep")
    async def trivy(repo, cwd): return await bueno("Trivy")
    async def guarddog(repo, cwd): return await bueno("GuardDog")
    async def openssf(repo): return await bueno("OpenSSF Malicious Packages")
    with patch.object(preflight, "antivirus", cae), patch.object(preflight, "semgrep", semgrep), \
            patch.object(preflight, "trivy", trivy), patch.object(cadena_suministro, "guarddog", guarddog), \
            patch.object(cadena_suministro, "openssf", openssf), patch("asyncio.sleep", lambda *_: asyncio.sleep(0)):
        r = asyncio.run(preflight.revisar(repo))
    av = next(p for p in r["pruebas"] if p["nombre"] == "Antivirus")
    assert av["estado"] == "pendiente" and "(RuntimeError)" in av["detalle"], av
    assert "privado" not in av["detalle"] and "secreto" not in av["detalle"], av
    assert r["estado"] == "pendiente", "one crashed mandatory control still fails closed"

print("PASS: non-admitted sources get explicit verdicts; scanner crashes are diagnosable and still fail closed.")
