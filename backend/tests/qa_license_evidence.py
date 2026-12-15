"""Inspect package-to-license evidence in an isolated, audited pip QA fixture."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_dependencias_pip_portable import contract, SOURCE, LOCK, LICENSE

async def main(root):
    from app import runtime_deps as dep, runtime_docker as d, workspace
    workspace.inicializar()
    src=root/"source";src.mkdir()
    for n,t in {"main.py":SOURCE,"requirements.txt":LOCK,"LICENSE":LICENSE}.items():
        (src/n).write_text(t,encoding="utf8",newline="")
    runtime=await asyncio.to_thread(d.planificar,contract())
    original=dep._auditar
    async def inspect(*args,**kwargs):
        res=await original(*args,**kwargs)
        snapshot=args[4]/"scan-cache"
        proc=await asyncio.to_thread(subprocess.run,[
            "trivy","fs","--config","","--ignorefile","","--scanners","vuln,secret,license",
            "--license-full","--list-all-pkgs","--include-dev-deps","--format","json","--quiet",
            "--skip-version-check","--timeout","2m",str(snapshot)],
            capture_output=True,encoding="utf8",errors="replace",timeout=150)
        if proc.returncode:
            raise RuntimeError("license inventory scanner incomplete")
        rows=json.loads(proc.stdout).get("Results",[])
        for row in rows:
            print(json.dumps({"Target":row.get("Target"),"Class":row.get("Class"),"Type":row.get("Type"),
                 "Packages":[{k:p.get(k) for k in ("Name","Version","Identifier","FilePath","Licenses","Locations")} for p in row.get("Packages",[])],
                 "Licenses":[{k:l.get(k) for k in ("Name","PkgName","FilePath","Confidence","Category","Severity")} for l in row.get("Licenses",[])]}),flush=True)
        return res
    record=None
    try:
        with patch.object(dep,"_auditar",side_effect=inspect):
            record=(await dep.preparar(runtime,src))["cli"]
        print("PASS audited probe",flush=True)
    finally:
        if record:await asyncio.to_thread(dep._remove,"volume",record["volumen"])

if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-license-evidence-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(main(root))
