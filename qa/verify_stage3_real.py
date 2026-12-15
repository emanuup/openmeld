"""Real stage-3 run from the immutable prior QA stage-2 checkpoint.

Only the stage-4 boundary is intercepted; all model decisions and persisted
calification are real. No scanner, build, deployment or third-party execution.
"""
import argparse,asyncio,copy,hashlib,json,os,re,secrets,sys,time
from pathlib import Path
from datetime import datetime,timezone
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--source",default="stage2-v3-optimized")
parser.add_argument("--seconds",type=int,default=360)
parser.add_argument("--resume",default="")
parser.add_argument("--report-name",default="stage3-real")
args=parser.parse_args()
for name in (args.source,args.report_name):assert re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",name)
assert args.seconds>0
baseline=json.loads((ROOT/"qa/reports"/(args.source+".json")).read_text(encoding="utf-8"))
assert baseline["status"]=="stage2_completed_with_evidence"
source_id=baseline["run_id"]
assert re.fullmatch(r"[a-f0-9]{16}",source_id)
source_path=ROOT/".openmeld"/"qa-stage2"/source_id/"db.json"
source_bytes=source_path.read_bytes()
source=next(iter(json.loads(source_bytes)["projects"].values()))
assert source["id"]=="qa-stage2-"+source_id and source["conexion"] is None
assert source["requisitos_confirmados"] and source["etapa_orquestacion"]=="proteccion"
assert len(source["proteccion_fuentes"])==baseline["stats"]["total"]
run_id=args.resume or secrets.token_hex(8)
assert re.fullmatch(r"[a-f0-9]{16}",run_id)
pid="qa-stage3-"+run_id
private=ROOT/".openmeld"/"qa-stage3"/run_id
private.mkdir(parents=True,exist_ok=bool(args.resume))
os.environ.update(OPENFORGE_DATA=str(private/"db.json"),OPENFORGE_SESIONES=str(private/"sessions"),
                  OPENFORGE_LOCAL="1",OPENFORGE_MOCK="0",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
sys.path.insert(0,str(ROOT/"backend"))
from app import ia,store,orquestador as o
from app.main import app
from app.agentes import calificacion as ca,spari
from app.herramientas import github_investigacion as gh,licencias
from app.ia.proveedores import CLIS
from app.ia import modelos_disponibles
import httpx

out=ROOT/"qa/reports"/(args.report_name+".json")
start=time.monotonic()
sid="qa_"+secrets.token_hex(12)
model=baseline["model"]
initial_usage={k:source["uso"][k] for k in ("entrada","salida","llamadas","tope")}
report={"mode":"real_stage3_api_orchestrator","run_id":run_id,"source":args.source,
        "model":model,"started":datetime.now(timezone.utc).isoformat(),"initial_usage":initial_usage,
        "deadline_seconds":args.seconds,"status":"running","stage4":"recorded_boundary_not_executed","events":[]}
boundary=[]
class StageBoundary(BaseException):pass

def log(step,**data):
    row={"step":step,"seconds":round(time.monotonic()-start,3),**data}
    report["events"].append(row)
    tmp=out.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(out)
    print(json.dumps(row,ensure_ascii=True),flush=True)

def only_boundary(exc):
    if isinstance(exc,StageBoundary):return True
    if isinstance(exc,BaseExceptionGroup):return all(only_boundary(x) for x in exc.exceptions)
    return False

async def run():
    provider=CLIS["codex"]
    linked=False
    evaluation_start=None
    try:
        previous=store.get_project(pid)
        if previous and previous.get("conexion"):
            old=previous["conexion"].get("sesion","")
            assert re.fullmatch(r"qa_[a-f0-9]{24}",old)
            await provider.desconectar(old)
            await store.update(pid,conexion=None)
        if not await provider.sesion_nativa(sid):raise RuntimeError("native_not_authorized")
        response=await provider.iniciar(sid)
        if not response.get("conectado"):raise RuntimeError("native_not_linked")
        linked=True
        revision=await provider.revision_conexion(sid)
        if not revision:raise RuntimeError("native_identity_not_verified")
        await modelos_disponibles.validar(sid,"codex",model,revision_esperada=revision)
        conn={"proveedor":"codex","sesion":sid,"modelo":model,"revision":revision}
        if previous:
            assert previous["requisitos"]==source["requisitos"] and previous["proteccion_fuentes"]==source["proteccion_fuentes"]
            assert previous["uso"]["tope"]==source["uso"]["tope"]
            await store.update(pid,conexion=conn,status="error",proteccion_reintento=True)
        else:
            project=copy.deepcopy(source)
            project.update(id=pid,conexion=conn,status="error",proteccion_reintento=True,
                           estado_calificacion=ca.nuevo_estado(),error="QA stage-3 starting boundary")
            await store.put_project(project)
        orig_event=o._evento
        async def observe(project_id,agent,status,message,data=None):
            await orig_event(project_id,agent,status,message,data)
            if project_id!=pid:return
            p=store.get_project(pid)
            s=p.get("estado_calificacion") or ca.nuevo_estado()
            if agent=="Evaluador":
                last=s.get("ultimo") or {}
                rows=last.get("operaciones",[])
                log("evaluator_event",event_status=status,last_action=s.get("ultimo_accion"),
                    batch_actions=[x["accion"] for x in rows],batch_errors=sum(bool(x.get("resultado",{}).get("error")) for x in rows) if rows else int(bool(last.get("error"))),
                    stats=ca.estadisticas(s),tokens=p["uso"]["entrada"]+p["uso"]["salida"]-initial_usage["entrada"]-initial_usage["salida"])
            if agent.startswith("Protecci") and status=="trabajando" and data and "proteccion" in data:
                assert s["finalizada"]
                boundary.append(copy.deepcopy(data["proteccion"]))
                log("stage4_boundary",total=boundary[0]["total"],prioritized=[x["repo"] for x in boundary[0]["repositorios"]])
                raise StageBoundary()
        log("native_connection_verified",candidates=len(source["proteccion_fuentes"]),budget=source["uso"]["tope"])
        evaluation_start=time.monotonic()
        transport=httpx.ASGITransport(app=app,client=("127.0.0.1",50001))
        headers={"X-Sesion":sid,"Origin":"http://127.0.0.1:49153"}
        async with httpx.AsyncClient(transport=transport,base_url="http://127.0.0.1:49153",timeout=None) as c:
            # A prior conservative reservation may have rejected a larger prompt.
            # Reconfirm exactly the original budget through the owner API; never
            # increase the cap or reset usage. The normal reservation still applies.
            if previous and previous["uso"].get("agotado") and previous["uso"]["entrada"]+previous["uso"]["salida"]<initial_usage["tope"]:
                used=previous["uso"]["entrada"]+previous["uso"]["salida"]
                budget=await c.put(f"/api/projects/{pid}/budget",headers=headers,json={"tokens":initial_usage["tope"]})
                assert budget.status_code==200
                current=store.get_project(pid)["uso"]
                assert current["tope"]==initial_usage["tope"] and current["entrada"]+current["salida"]==used
                log("same_budget_reconfirmed",tope=current["tope"],consumed=used)
            route=f"/api/projects/{pid}/protection/retry"
            denied=await c.post(route,headers={"X-Sesion":"qa_foreign_session_001"})
            assert denied.status_code==404
            with patch.object(o,"_evento",side_effect=observe),patch.object(o.evaluador.github,"descargar",side_effect=AssertionError("QA may not download stage4 archives")),patch.object(o.preflight,"archivo",side_effect=AssertionError("QA may not execute stage4 scanners")):
                try:
                    response=await asyncio.wait_for(c.post(route,headers=headers),args.seconds)
                    assert response.status_code==200
                except BaseException as exc:
                    if not only_boundary(exc):raise
            view=await c.get(f"/api/projects/{pid}",headers=headers)
            assert view.status_code==200 and "estado_calificacion" not in view.json()
        report["evaluation_seconds"]=round(time.monotonic()-evaluation_start,2)
        p=store.get_project(pid)
        s=p["estado_calificacion"]
        if not boundary:
            report["status"]="product_interrupted"
            msg=str(p.get("error",""))
            report["reason"]=msg[:250] if msg.startswith(("La CLI","No queda presupuesto","GitHub","La evaluacion","No se pudo")) else "evaluation_interrupted"
            return 2
        assert len(boundary)==1 and s["finalizada"] and boundary[0]["total"]==len(source["proteccion_fuentes"])
        assert p["etapa_orquestacion"]=="proteccion" and not p.get("seleccion") and not p.get("recomendado")
        assert not p.get("candidatos")
        grades=s["valoraciones"]
        all_sources={x["repo"]:x for x in source["proteccion_fuentes"]}
        assert set(grades)<=set(all_sources)
        assert sum(e["agente"]=="Evaluador" and e["estado"]=="listo" for e in p["events"])>=1
        allowed=[]
        selected=[x["repo"] for x in boundary[0]["repositorios"]]
        for repo,v in grades.items():
            modelgrade=ca.Valoracion.model_validate(v)
            refs={x:s["evidencias"][x] for x in v["referencias"]}
            for ref,e in refs.items():
                assert e["repo"]==repo and e["commit"]==s["commits"][repo]
                assert ref in s["referencias_presentadas"]
            for d in v["decisiones_reuso"]:
                assert d["capacidad"] in spari.capacidades(p["requisitos"])
                assert all(ref in s["referencias_presentadas"] for ref in d["referencias"])
            spari.validar(modelgrade.decisiones_reuso,spari.capacidades(p["requisitos"]),all_sources,s["evidencias"],s["commits"],repo)
            if v["priorizar"] and v["referencias"] and licencias.revisar(all_sources[repo])["veredicto"]!="excluida":
                allowed.append(repo)
        assert set(selected)==set(allowed)
        assert all(x["estado"]=="espera" and all(c["estado"]=="espera" for c in x["controles"]) for x in boundary[0]["repositorios"])
        report["handoff"]=boundary[0]
        report["grades"]=grades
        report["conclusion"]=s["motivo"]
        report["stage3_finished"]=True
        report["pending_candidates"]=len(all_sources)-len(grades)
        # Independent read of actual cited code at immutable revision for each
        # prioritized source; no source execution and no raw snippets in report.
        if not selected:
            report["status"]="quality_failed_no_prioritized_source"
            return 3
        independent=[]
        async with gh.recursos():
            for repo in selected:
                v=grades[repo]
                e=next((s["evidencias"][ref] for ref in v["referencias"] if s["evidencias"][ref]["ruta"].lower().endswith((".js",".jsx",".ts",".tsx",".vue",".svelte",".py",".html",".css"))),None)
                if e is None:
                    report["status"]="quality_failed_no_code_reference"
                    return 3
                r=await gh.leer(repo,e["commit"],e["ruta"],e["desde"],e["hasta"])
                assert ca._fragmento_exacto(e,r)
                original=ca._cache_fragmento(source["estado_investigacion"],e)
                if original:assert original["lineas"]==r["lineas"]
                independent.append({"repo":repo,"commit":e["commit"],"ruta":e["ruta"],"desde":e["desde"],"hasta":e["hasta"],
                                    "reference":e["id"],"same_cached_excerpt":original is not None,
                                    "sha256_redacted_lines":hashlib.sha256(json.dumps(r["lineas"],sort_keys=True,ensure_ascii=False).encode()).hexdigest()})
        report["independent_reads"]=independent
        report["status"]="stage3_completed_with_evidence"
        log("stage3_acceptance",graded=len(grades),prioritized=len(selected),independent_reads=len(independent))
        return 0
    except asyncio.TimeoutError:
        report["status"]="experiment_deadline"
        return 2
    except Exception as exc:
        report["status"]="qa_blocked"
        report["reason"]=type(exc).__name__
        if isinstance(exc,RuntimeError) and str(exc) in ("native_not_authorized","native_not_linked","native_identity_not_verified"):
            report["reason"]=str(exc)
        return 2
    finally:
        if evaluation_start and "evaluation_seconds" not in report:report["evaluation_seconds"]=round(time.monotonic()-evaluation_start,2)
        p=store.get_project(pid)
        if p:
            s=p.get("estado_calificacion") or ca.nuevo_estado()
            report["stats"]=ca.estadisticas(s)
            report["usage"]={k:p["uso"].get(k) for k in ("entrada","salida","llamadas","tope","agotado")}
            report["delta_usage"]={k:report["usage"][k]-initial_usage[k] for k in ("entrada","salida","llamadas")}
            # The synthetic checkpoint deliberately remains at stage 4, never
            # reports scanner approval. Disconnect this QA permission only.
            await store.update(pid,conexion=None,status="error",proteccion_reintento=True,
                               error="QA stage-4 boundary; protection not executed." if boundary else p.get("error") or "QA interrupted; checkpoint preserved.")
        if linked:
            try:await provider.desconectar(sid)
            except Exception:report["session_cleanup"]="not_confirmed"
        assert hashlib.sha256(source_path.read_bytes()).digest()==hashlib.sha256(source_bytes).digest()
        report["source_unchanged"]=True
        report["finished"]=datetime.now(timezone.utc).isoformat()
        log("finished",status=report["status"],reason=report.get("reason"),stats=report.get("stats"),delta_usage=report.get("delta_usage"))

if __name__=="__main__":
    store.load()
    sys.exit(asyncio.run(run()))
