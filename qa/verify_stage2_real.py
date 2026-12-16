"""Real stage-2 acceptance through FastAPI retry and the production orchestrator.

Starts with the previously confirmed synthetic requirements. Only the stage-3
entry point is replaced by a recording boundary: no evaluation/build/deploy
is allowed. All stage-2 inference, GitHub reads, state writes and events are
real. Private checkpoints live in git-ignored .openmeld/qa-stage2.
"""
import argparse
import asyncio
import hashlib
import json
import os
import re
import secrets
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"backend"))
p=argparse.ArgumentParser(description=__doc__)
p.add_argument("--budget",type=int,default=60000)
p.add_argument("--seconds",type=int,default=720)
p.add_argument("--resume",default="")
p.add_argument("--report-name",default="stage2-complete-real")
args=p.parse_args()
assert args.budget>0 and args.seconds>0
run_id=args.resume or secrets.token_hex(8)
assert re.fullmatch(r"[a-f0-9]{16}",run_id)
private=ROOT/".openmeld"/"qa-stage2"/run_id
private.mkdir(parents=True,exist_ok=bool(args.resume))
os.environ.update(OPENFORGE_DATA=str(private/"db.json"),OPENFORGE_SESIONES=str(private/"sessions"),
                  OPENFORGE_LOCAL="1",OPENFORGE_MOCK="0",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
from app import ia, store, orquestador as o
from app.main import app
from app.agentes import investigador as inv, spari
from app.herramientas import github_investigacion as gh
from app.ia.proveedores import CLIS
from app.ia import modelos_disponibles
import httpx

baseline=json.loads((ROOT/"qa/reports/level1-real.json").read_text(encoding="utf-8"))
req=baseline["drafts"][-1]
model=baseline["model"]
assert re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",args.report_name)
out=ROOT/"qa"/"reports"/(args.report_name+".json")
report={"mode":"real_stage2_api_orchestrator","run_id":run_id,"model":model,
        "started":datetime.now(timezone.utc).isoformat(),"budget_estimated":args.budget,
        "deadline_seconds":args.seconds,"stage3":"recorded_boundary_not_executed",
        "requirements_count":len(req["criterios_aceptacion"]),"events":[],"status":"running"}
start=time.monotonic()
sid="qa_"+secrets.token_hex(12)
pid="qa-stage2-"+run_id

def log(step,**data):
    row={"step":step,"seconds":round(time.monotonic()-start,3),**data}
    report["events"].append(row)
    tmp=out.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(out)
    print(json.dumps(row,ensure_ascii=True),flush=True)

async def run():
    provider=CLIS["codex"]
    linked=False
    research_start=None
    boundary=[]
    previous=store.get_project(pid)
    async def handoff(pid_arg,fuentes,requirements,category,uso,usar_modelo=False):
        assert pid_arg==pid and requirements==req and usar_modelo
        boundary.append({"count":len(fuentes),"model_enabled":usar_modelo})
        log("stage3_boundary",candidates=len(fuentes))
    orig_event=o._evento
    async def observe(pid_arg,agent,status,message,data=None):
        await orig_event(pid_arg,agent,status,message,data)
        if pid_arg==pid and agent=="Investigador":
            project=store.get_project(pid)
            s=project.get("estado_investigacion") or inv.nuevo_estado()
            last=s.get("ultimo") or {}
            rows=(last.get("resultado") or {}).get("operaciones",[]) if last.get("accion")=="lote" else []
            kinds=[x["accion"] for x in rows]
            errors=sum(bool(x.get("resultado",{}).get("error")) for x in rows)
            log("investigator_event",event_status=status,last_action=last.get("accion"),
                batch_actions=kinds,batch_errors=errors,stats=inv.estadisticas(s),
                classified=len(s["clasificacion"]),pinned=len(s["commits"]),
                pertinent=sum(bool(c.get("pertinente")) for c in s["clasificacion"].values()),
                tokens=project["uso"]["entrada"]+project["uso"]["salida"])
    try:
        if previous and previous.get("conexion"):
            # Only this QA experiment's abandoned local permission, never
            # the user's native account or another project's permission.
            old=previous["conexion"].get("sesion","")
            assert re.fullmatch(r"qa_[a-f0-9]{24}",old)
            await provider.desconectar(old)
            await store.update(pid,conexion=None)
            report["old_qa_permission_revoked"]=True
        if not await provider.sesion_nativa(sid):raise RuntimeError("native_not_authorized")
        response=await provider.iniciar(sid)
        if not response.get("conectado"):raise RuntimeError("native_not_linked")
        linked=True
        revision=await provider.revision_conexion(sid)
        if not revision:raise RuntimeError("native_identity_not_verified")
        await modelos_disponibles.validar(sid,"codex",model,revision_esperada=revision)
        conn={"proveedor":"codex","sesion":sid,"modelo":model,"revision":revision}
        if previous:
            assert previous["requisitos"]==req and previous.get("modelo_ia")==model
            assert previous.get("etapa_orquestacion")=="investigacion"
            usage=previous["uso"]
            ia.fijar_presupuesto(usage,args.budget)
            await store.update(pid,conexion=conn,uso=usage,status="error",investigacion_reintento=True,
                               investigacion_detener=False)
        else:
            await store.put_project({"id":pid,"descripcion":"Synthetic QA task manager","status":"error",
                                     "etapa_orquestacion":"investigacion","categoria":"general",
                                     "conexion":conn,"modelo_ia":model,"uso":ia.uso_nuevo(args.budget),
                                     "requisitos":req,"requisitos_confirmados":True,"spari":True,"trasplante":True,
                                     "events":[],"investigacion_reintento":True,
                                     "estado_investigacion":inv.nuevo_estado()})
        log("native_connection_verified",model=model,resumed=bool(previous))
        research_start=time.monotonic()
        transport=httpx.ASGITransport(app=app,client=("127.0.0.1",50000))
        async with httpx.AsyncClient(transport=transport,base_url="http://127.0.0.1:49152",timeout=None) as c:
            route=f"/api/projects/{pid}/investigation/retry"
            denied=await c.post(route,headers={"X-Sesion":"qa_foreign_session_001"})
            assert denied.status_code==404
            with patch.object(o,"proteger",side_effect=handoff),patch.object(o,"_evento",side_effect=observe):
                response=await asyncio.wait_for(c.post(route,headers={"X-Sesion":sid,
                    "Origin":"http://127.0.0.1:49152"}),args.seconds)
            report["research_seconds"]=round(time.monotonic()-research_start,2)
            assert response.status_code==200,response.status_code
            view=await c.get(f"/api/projects/{pid}",headers={"X-Sesion":sid})
            assert view.status_code==200 and "estado_investigacion" not in view.json()
        project=store.get_project(pid)
        s=project["estado_investigacion"]
        if project["status"]=="error":
            report["status"]="product_interrupted"
            msg=str(project.get("error",""))
            # Only known safe error messages from our own app.
            if msg.startswith(("La CLI","No queda presupuesto","GitHub","No se pudo completar la consulta a GitHub","La IA repiti")):
                report["reason"]=msg[:300]
            else:report["reason"]="investigator_error"
            return 2
        assert project["etapa_orquestacion"]=="proteccion" and len(boundary)==1
        assert sum(e["agente"]=="Investigador" and e["estado"]=="listo" for e in project["events"])==1
        assert s["ultimo"]["accion"]=="finalizar"
        assert project["proteccion_fuentes"]==inv._resultado(s)["repos"]
        assert project["busqueda_informe"]==inv.estadisticas(s)
        assert not project["investigacion_reintento"]
        report["stage2_finished"]=True
        report["handoff"]=boundary[0]
        report["coverage"]=project.get("cobertura_spari",[])
        report["final_reason"]=str(s.get("motivo_final",""))[:1800]
        sources=[]
        for c in project["proteccion_fuentes"]:
            if not c["pertinente"]:continue
            refs=c.get("evidencia_inspeccion",[])
            for e in refs:
                assert e["repo"]==c["repo"] and e["commit"]==c["commit"]
                assert e["id"] in s["evidencias"] and e["id"] in s["referencias_presentadas"]
                assert not c["verificada"]
            assert set(c.get("capacidades_spari",[]))<=set(spari.capacidades(req))
            sources.append({"repo":c["repo"],"commit":c.get("commit"),"license_metadata":c.get("licencia"),
                            "reason":c.get("motivo_coincidencia","")[:800],
                            "capabilities":c.get("capacidades_spari",[]),"references":[
                                {k:e[k] for k in ("id","ruta","desde","hasta","commit")} for e in refs]})
        report["relevant_sources"]=sources
        # Independent read of one exact code reference, from the real immutable commit.
        # No source execution. Re-read only after natural stage completion.
        sample=next(((c,e) for c in sources for e in c["references"]
                     if e["ruta"].lower().endswith((".js",".jsx",".ts",".tsx",".vue",".svelte",".py",".html",".css"))),None)
        if sample is None:
            report["status"]="quality_failed_no_code_reference"
            return 3
        c,e=sample
        reread=await gh.leer(c["repo"],e["commit"],e["ruta"],e["desde"],e["hasta"])
        assert "error" not in reread and reread["desde"]==e["desde"] and reread["hasta"]==e["hasta"]
        assert any(not l.get("oculta") for l in reread["lineas"])
        ck=s["cache_referencias"].get(e["id"])
        cached=s["cache_herramientas"].get(ck)
        if cached:
            assert reread["lineas"]==cached["lineas"]
        report["independent_read"]={"repo":c["repo"],"commit":e["commit"],"path":e["ruta"],
                                    "range":[e["desde"],e["hasta"]],"same_cached_excerpt":bool(cached)}
        report["status"]="stage2_completed_with_evidence"
        log("stage2_acceptance",sources=len(sources),independent_read=report["independent_read"])
        return 0
    except asyncio.TimeoutError:
        report["status"]="experiment_deadline"
        project=store.get_project(pid)
        if project and project.get("etapa_orquestacion")=="investigacion":
            await store.update(pid,status="error",investigacion_reintento=True,
                               error="QA experiment deadline; checkpoint preserved.")
        return 2
    except Exception as exc:
        report["status"]="qa_blocked"
        report["reason"]=type(exc).__name__
        if isinstance(exc,RuntimeError) and str(exc) in {"native_not_authorized","native_not_linked","native_identity_not_verified"}:
            report["reason"]=str(exc)
        return 2
    finally:
        if research_start and "research_seconds" not in report:report["research_seconds"]=round(time.monotonic()-research_start,2)
        project=store.get_project(pid)
        if project:
            s=project.get("estado_investigacion") or inv.nuevo_estado()
            report["stats"]=inv.estadisticas(s)
            report["classified"]=len(s["clasificacion"])
            report["usage"]={k:project["uso"].get(k) for k in ("entrada","salida","llamadas","tope","agotado")}
            report["timing"]=project["uso"].get("tiempos_ia",{})
            # Retain only the synthetic research checkpoint, not the session permission.
            await store.update(pid,conexion=None)
        if linked:
            try:await provider.desconectar(sid)
            except Exception:report["session_cleanup"]="not_confirmed"
        report["finished"]=datetime.now(timezone.utc).isoformat()
        log("finished",status=report["status"],reason=report.get("reason"),stats=report.get("stats"),
            usage=report.get("usage"))

if __name__=="__main__":
    store.load()
    sys.exit(asyncio.run(run()))
