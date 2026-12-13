"""Scanner reports distinguish detected threats, heuristics and vulnerable dependencies."""
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.validacion import preflight as p, cadena_suministro as c


async def main():
    with tempfile.TemporaryDirectory(prefix="openmeld-report-") as d:
        repo = Path(d)
        secret = "SYNTHETIC_SECRET_VALUE_NOT_FOR_DISPLAY"
        with patch.object(p, "_defender", return_value="fixture"), patch.object(
            p, "_run", AsyncMock(return_value=(2, "Threat : Trojan:Win32/Fixture.Test!x\nPath: " + secret))
        ):
            r = await p.antivirus(repo, repo)
            assert r["estado"] == "bloqueado" and "Trojan:Win32/Fixture.Test!x" in r["detalle"]
            assert secret not in json.dumps(r)
        with patch.object(p, "_defender", return_value="fixture"), patch.object(
            p, "_run", AsyncMock(return_value=(2, "ERROR " + secret))
        ):
            r = await p.antivirus(repo, repo)
            assert r["estado"] == "bloqueado" and "no verificable" in r["detalle"]
            assert secret not in json.dumps(r)
        with patch.object(p, "_defender", return_value=None), patch.object(
            p.shutil, "which", return_value="fixture"
        ), patch.object(p, "_run", AsyncMock(return_value=(1, "/tmp/" + secret + ": Eicar-Test-Signature FOUND"))):
            r = await p.antivirus(repo, repo)
            assert r["estado"] == "bloqueado" and "Eicar-Test-Signature" in r["detalle"]
            assert secret not in json.dumps(r)
        semgrep = {"errors": [], "paths": {"scanned": ["fixture.js"]},
                   "results": [{"check_id":"javascript.security.fixture", "extra":{"lines":secret}}]}
        with patch.object(p.shutil, "which", return_value="fixture"), patch.object(
            p, "_run", AsyncMock(return_value=(0, json.dumps(semgrep)))
        ):
            r = await p.semgrep(repo, repo)
            assert r["estado"] == "bloqueado" and "javascript.security.fixture" in r["detalle"]
            assert "no equivalen a malware confirmado" in r["detalle"] and secret not in json.dumps(r)
        trivy = {"Results":[{"Type":"npm","Vulnerabilities":[{"Severity":"HIGH","VulnerabilityID":"CVE-2026-12345"},
                 {"Severity":"LOW","VulnerabilityID":"CVE-2026-12346"}],"Secrets":[{"Match":secret}]}]}
        with patch.object(p.shutil, "which", return_value="fixture"), patch.object(
            p, "_run", AsyncMock(return_value=(0,json.dumps(trivy)))
        ):
            r = await p.trivy(repo, repo)
            assert r["estado"] == "bloqueado" and "1 vulnerabilidades altas" in r["detalle"]
            assert "1 posibles secretos" in r["detalle"] and "CVE-2026-12345" in r["detalle"]
            assert secret not in json.dumps(r)
            trivy["Results"][0]["Vulnerabilities"] = [{"Severity":"LOW"}]
            trivy["Results"][0]["Secrets"] = []
            p._run.return_value = (0,json.dumps(trivy))
            r = await p.trivy(repo, repo)
            assert r["estado"] == "ok" and "1 de otras severidades" in r["detalle"]
        r = c.interpretar_guarddog(1,json.dumps({"issues":1,"results":{"capability-filesystem-read":[{"code":secret}]},"errors":{}}))
        assert r["estado"] == "bloqueado" and "capability-filesystem-read" in r["detalle"]
        assert "no confirman malware" in r["detalle"] and secret not in json.dumps(r)
        assert c.interpretar_guarddog(0,"{}")["estado"] == "pendiente"
        print("Threat identifiers, heuristic distinction, vulnerability IDs, secret redaction and unchanged security states OK")

if __name__ == "__main__":
    asyncio.run(main())
