"""Independent read-only QA search for a safe task-manager base.

No source execution. Actual GitHub search, exact commits, same production preflight.
The result is evidence for a new QA continuation, not a fabricated model grade.
"""
import asyncio,sys,json,time,hashlib,os
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"backend"))
from app.herramientas import github_investigacion as gh,github
from app.validacion import preflight
from app import ensamblaje
QUERY="todo-app vite localstorage license:mit pushed:>2026-10-01"
# Pick small plausible alternatives first; this is a QA comparison, not a product limit.
ORDER=["ejbpz/todo-app","HisnameisSky/ts-todo-app","ahmed62001/react-todo-app","14BryanEspinoza/todo-app","Tuannll/react-task-manager","Sagudelo01/task-flow"]
out=ROOT/"qa/reports/level1-alternatives-screen.json"
report={"query":QUERY,"candidates":[],"status":"running"}
def save():
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
async def run():
    async with gh.recursos():
        r=await gh.buscar(QUERY,1,30)
        assert "error" not in r
        by={x["repo"]:x for x in r["repos"]}
        for repo in ORDER:
            if repo not in by:continue
            c=by[repo]
            p=await gh.fijar(repo,c["rama"])
            if "error" in p:continue
            sha=p["commit"]
            archive=await github.descargar(repo,sha)
            t=time.monotonic()
            print("scanning",repo,sha,flush=True)
            security,info=await ensamblaje.evidencia(archive)
            row={"source":c,"commit":sha,"sha256":hashlib.sha256(archive).hexdigest(),
                 "security":security,"evidence":{k:info.get(k) for k in ("host_vite","avisos","editables","datos","datos_error")},
                 "seconds":round(time.monotonic()-t,2)}
            report["candidates"].append(row)
            save()
            print(json.dumps({"repo":repo,"status":security["estado"],"checks":[[x["nombre"],x["estado"],x["detalle"]] for x in security["pruebas"]],
                "host_vite":info.get("host_vite"),"edits":len(info.get("editables",[]))},ensure_ascii=True),flush=True)
            if preflight.apta(security["estado"]) and info.get("host_vite") and any(str(x).upper().startswith(("LICENSE","LICENCE","COPYING")) for x in info.get("avisos",[])):
                report["status"]="eligible_source_found"
                save()
                return
    report["status"]="no_eligible_source"
    save()
if __name__=="__main__":
    try:asyncio.run(asyncio.wait_for(run(),240))
    except asyncio.TimeoutError:
        report["status"]="deadline";save()
    except Exception as e:
        report["status"]="error";report["reason"]=type(e).__name__;save()
    sys.exit(0 if report["status"]=="eligible_source_found" else 2)
