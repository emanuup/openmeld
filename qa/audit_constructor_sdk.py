"""Resolve candidate OpenHands runtime without installing or executing it.

Use the existing pinned official Python image. Only binary wheels are permitted;
the resolver operates in an empty, private directory, with no secrets. The
report is an audit, not an approval to execute the packages.
"""
import asyncio
import argparse
import hashlib
import json
from pathlib import Path
import os
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.validacion import sandbox
IMAGE = "sha256:bc21b0346f531d55bcf3759f1f03df668fa0f0ba6bb1f5fa50f395f9dd680ea7"
PINS = ["openhands-sdk==1.69.0", "openhands-tools==1.69.0",
        "litellm==1.108.3", "agent-client-protocol==1.0.0"]
PARSER = argparse.ArgumentParser(description=__doc__)
PARSER.add_argument("--sdk-only",action="store_true")
ARGS = PARSER.parse_args()
if ARGS.sdk_only:
    PINS.remove("openhands-tools==1.69.0")
OUT = ROOT / "qa/reports" / ("constructor-sdk-core-resolution.json" if ARGS.sdk_only else "constructor-sdk-resolution.json")

async def main():
    assert sandbox.modo() == "docker"
    report = {"image": IMAGE, "pins": PINS, "installed": False,
              "executed_candidate": False, "network": "public PyPI metadata/binary resolution only"}
    with tempfile.TemporaryDirectory(prefix="openmeld-sdk-resolve-") as d:
        root = Path(d)
        with sandbox.imagen_fijada(IMAGE):
            result = await sandbox.ejecutar(
                ["python", "-m", "pip", "--isolated", "install", "--dry-run",
                 "--ignore-installed", "--only-binary=:all:", "--disable-pip-version-check",
                 "--no-input", "--no-cache-dir", "--index-url", "https://pypi.org/simple",
                 "--report", "/app/resolve.json", *PINS],
                root, timeout=180, red=True)
        report["resolver_exit"] = result["codigo"]
        report["seconds"] = result["segundos"]
        if result["codigo"] == 0:
            resolved = json.loads((root/"resolve.json").read_text(encoding="utf-8"))
            deps = []
            for entry in resolved["install"]:
                meta=entry["metadata"]
                info=entry["download_info"]
                url=urlsplit(info["url"])
                sha=info["archive_info"]["hashes"]["sha256"]
                assert url.scheme=="https" and url.hostname=="files.pythonhosted.org" and url.path.endswith(".whl")
                assert re.fullmatch(r"[0-9a-f]{64}",sha)
                deps.append({"name":meta["name"],"version":meta["version"],"sha256":sha,
                             "url":info["url"],"license":meta.get("license_expression") or meta.get("license") or "",
                             "requires_python":meta.get("requires_python"),"classifiers":[x for x in meta.get("classifier",[]) if x.startswith("License ::")]})
            report["packages"]=deps
            report["state"]="resolved_not_security_approved"
        else:
            report["state"]="resolution_blocked"
            # Only resolver diagnostics; no environment or third-party source text.
            report["diagnostic"]="\n".join(l for l in result["salida"].splitlines() if l.startswith(("ERROR:", "No matching", "ResolutionImpossible", "Could not find")))[-2400:]
            if not report["diagnostic"]:report["diagnostic"]="Binary resolution did not finish."
    OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    print(json.dumps({k:v for k,v in report.items() if k!="packages"}|{"package_count":len(report.get("packages",[]))},ensure_ascii=True),flush=True)
    return 0 if report["state"]=="resolved_not_security_approved" else 2
if __name__=="__main__":
    sys.exit(asyncio.run(main()))
