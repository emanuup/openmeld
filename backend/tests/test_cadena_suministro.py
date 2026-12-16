"""Real offline GuardDog and live OSV checks. No malicious package is downloaded."""
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.validacion import cadena_suministro as c, preflight

def entry(name,version):
    return {"version":version,"resolved":f"https://registry.npmjs.org/{name}/-/{name.split('/')[-1]}-{version}.tgz","integrity":"sha512-fixture"}

def lock(items):
    return {"lockfileVersion":3,"packages":{"":{},**items}}

async def main():
    with tempfile.TemporaryDirectory(prefix="openmeld-chain-fixture-") as tmp:
        root=Path(tmp); repo=root/"source";repo.mkdir()
        (repo/"package.json").write_text('{"name":"openmeld-fixture","version":"1.0.0","scripts":{"build":"node --check index.js"}}',encoding="utf-8")
        (repo/"index.js").write_text("export const value=42;",encoding="utf-8")
        benign=lock({"node_modules/escape-html":entry("escape-html","1.0.3")})
        (repo/"package-lock.json").write_text(json.dumps(benign),encoding="utf-8")
        r=await c.guarddog(repo,root)
        assert r["estado"]=="ok",r
        print("Actual GuardDog offline source:",r,flush=True)
        r=await c.openssf(repo)
        assert r["estado"]=="ok",r
        print("Actual OSV benign:",r,flush=True)
        # Only query public advisory metadata, never install or fetch the package.
        bad=lock({"node_modules/alias":{**entry("@or-sdk/library-types-v1","9.0.1"),"name":"@or-sdk/library-types-v1"}})
        (repo/"package-lock.json").write_text(json.dumps(bad),encoding="utf-8")
        r=await c.openssf(repo)
        assert r["estado"]=="bloqueado" and "MAL-2026-11709" in r["detalle"],r
        print("Actual OSV malicious advisory blocked:",r,flush=True)
        # Unknown identity, incomplete output, and scanner errors fail closed.
        bad["packages"]["node_modules/alias"]["name"]="escape-html"
        (repo/"package-lock.json").write_text(json.dumps(bad),encoding="utf-8")
        assert (await c.openssf(repo))["estado"]=="pendiente"
        assert c.interpretar_guarddog(0,"{}")["estado"]=="pendiente"
        assert c.interpretar_guarddog(1,json.dumps({"issues":1,"results":{"rule":{"matches":[]}},"errors":{}}))["estado"]=="aviso"
        assert c.interpretar_guarddog(0,json.dumps({"issues":0,"results":{"rule":{}},"errors":{"x":"failed"}}))["estado"]=="pendiente"
        (repo/"package-lock.json").write_text(json.dumps(benign),encoding="utf-8")
        # Keep existing scanners' tests separate: check aggregation without rerunning them here.
        ok={"estado":"ok","detalle":"fixture"}
        with patch.object(preflight,"manifiesto",lambda *args,**kwargs:{**ok,"nombre":"Manifiesto npm"}),patch.object(preflight,"antivirus",AsyncMock(return_value={**ok,"nombre":"Antivirus"})),patch.object(preflight,"semgrep",AsyncMock(return_value={**ok,"nombre":"Semgrep"})),patch.object(preflight,"trivy",AsyncMock(return_value={**ok,"nombre":"Trivy"})):
            r=await preflight.revisar(repo)
            assert r["estado"]=="sin_hallazgos",r
            assert {x["nombre"] for x in r["pruebas"]}>={"GuardDog","OpenSSF Malicious Packages"}
            for state in ("pendiente","bloqueado"):
                with patch.object(c,"openssf",AsyncMock(return_value={"nombre":"OpenSSF Malicious Packages","estado":state,"detalle":"fixture"})):
                    r=await preflight.revisar(repo)
                    assert r["estado"]==state,r
            with patch.object(c,"guarddog",AsyncMock(return_value={"nombre":"GuardDog","estado":"pendiente","detalle":"fixture"})):
                assert (await preflight.revisar(repo))["estado"]=="con_avisos"
        print("Aggregation, strict identity, scanner failure and malware gate OK",flush=True)
asyncio.run(main())
