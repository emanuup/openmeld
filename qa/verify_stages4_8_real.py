"""Real QA continuation of the synthetic stage-3 project. No security mocks.

Each run keeps an isolated database and immutable source checkpoint. API calls
use the authorized native Codex identity, not a synthetic model response.
"""
import argparse, asyncio, copy, hashlib, json, os, re, secrets, sys, time
from pathlib import Path
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser()
parser.add_argument("--resume",default="")
parser.add_argument("--seconds",type=int,default=300)
parser.add_argument("--budget",type=int,default=None,help="Explicit synthetic QA budget; never reset recorded usage")
parser.add_argument("--replan",action="store_true",help="Regenerate an unapproved plan via the owner API, retaining the valid checkpoint")
parser.add_argument("--alternatives",action="store_true")
parser.add_argument("--retry-blocked",action="store_true",help="Replan the same approved source after an actual blocked build through owner API")
parser.add_argument("--review-alternative",action="store_true")
parser.add_argument("--through",type=int,choices=(4,5,6,7,8),default=8)
parser.add_argument("--report",default="level1-stages4-8")
args=parser.parse_args()
assert re.fullmatch(r"[a-zA-Z0-9_-]{1,80}",args.report)
source_path=ROOT/".openmeld/qa-stage3/a256f4c0409c2155/db.json"
source_bytes=source_path.read_bytes()
source=next(iter(json.loads(source_bytes)["projects"].values()))
assert source["estado_calificacion"]["finalizada"] and source["conexion"] is None
run_id=args.resume or secrets.token_hex(8)
assert re.fullmatch(r"[a-f0-9]{16}",run_id)
pid="qa-level1-"+run_id
private=ROOT/".openmeld"/"qa-level1"/run_id
private.mkdir(parents=True,exist_ok=bool(args.resume))
os.environ.update(OPENFORGE_DATA=str(private/"db.json"),OPENFORGE_SESIONES=str(private/"sessions"),
                  OPENFORGE_LOCAL="1",OPENFORGE_MOCK="0",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
sys.path.insert(0,str(ROOT/"backend"))
from app import ia,store,orquestador as o,workspace,runtime_local
from app.main import app
from app.ia.proveedores import CLIS
from app.ia import modelos_disponibles
from app.validacion import preflight
from app import trasplante
import httpx

out=ROOT/"qa/reports"/(args.report+".json")
start=time.monotonic()
sid="qa_"+secrets.token_hex(12)
model=json.loads((ROOT/"qa/reports/stage3-revalidated-compact.json").read_text(encoding="utf-8"))["model"]
report={"run_id":run_id,"model":model,"mode":"real_stages4_8_api","started":datetime.now(timezone.utc).isoformat(),
        "status":"running","events":[],"through":args.through}
def log(step,**data):
    row={"step":step,"seconds":round(time.monotonic()-start,3),**data}
    report["events"].append(row)
    temp=out.with_suffix(".tmp")
    temp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    temp.replace(out)
    print(json.dumps(row,ensure_ascii=True),flush=True)

def current():return store.get_project(pid)
def usage(p):
    return {k:(p.get("uso") or {}).get(k) for k in ("entrada","salida","llamadas","tope","agotado")}
def candidates(p):
    return [{"repo":x["repo"],"commit":x.get("commit"),"license":x.get("licencia"),
             "suggested":bool(x.get("sugerida")),"excluded":bool(x.get("excluido")),
             "score":x.get("puntos"),"security":x.get("seguridad"),"stack":x.get("stack_compatibilidad")}
            for x in p.get("candidatos",[]) if x.get("pertinente") or x.get("calificacion",{}).get("estado")=="evaluada"]

async def run():
    provider=CLIS["codex"]
    linked=False
    server=None;serving=None;sock=None
    original_event=o._evento
    async def observe(project_id,agent,status,message,data=None):
        await original_event(project_id,agent,status,message,data)
        if project_id!=pid:return
        if (data or {}).get("proteccion"):
            snapshot=data["proteccion"]
            log("protection_event",event_status=status,state=snapshot.get("estado"),
                rows=[{"repo":r["repo"],"state":r["estado"],"controls":[[c["id"],c["estado"]] for c in r["controles"]]} for r in snapshot["repositorios"]])
        elif status in ("listo","error","esperando") or agent in ("Planificador","Adaptador","Tester","Ejecutor","Orquestador"):
            p=current()
            log("agent_event",agent=agent,event_status=status,stage=p.get("etapa_orquestacion"),usage=usage(p))
    from unittest.mock import patch
    try:
        previous=current()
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
            assert previous["requisitos"]==source["requisitos"]
            assert previous["uso"]["entrada"]+previous["uso"]["salida"]>=source["uso"]["entrada"]+source["uso"]["salida"]
            await store.update(pid,conexion=conn)
        else:
            project=copy.deepcopy(source)
            project.update(id=pid,conexion=conn,status="error",proteccion_reintento=True,error="QA stage-4 continuation")
            await store.put_project(project)
        log("native_connection_verified",usage=usage(current()))
        base_url="http://127.0.0.1:49153"
        if args.through>=7:
            import socket,uvicorn
            sock=socket.socket();sock.bind(("127.0.0.1",0));sock.listen(128)
            base_url=f"http://127.0.0.1:{sock.getsockname()[1]}"
            os.environ["API_URL"]=base_url
            server=uvicorn.Server(uvicorn.Config(app,log_level="error",access_log=False,lifespan="off",timeout_graceful_shutdown=10))
            serving=asyncio.create_task(server.serve(sockets=[sock]))
            while not server.started:
                if serving.done():raise RuntimeError("isolated preview server failed")
                await asyncio.sleep(.1)
        headers={"X-Sesion":sid,"Origin":base_url}
        transport=httpx.ASGITransport(app=app,client=("127.0.0.1",50001))
        async with httpx.AsyncClient(transport=transport,base_url=base_url,timeout=None) as c:
            route=f"/api/projects/{pid}"
            async def call(method,suffix,body=None,expected=200):
                r=await c.request(method,route+suffix,headers=headers,**({"json":body} if body is not None else {}))
                if r.status_code!=expected:
                    log("api_rejected",endpoint=suffix,code=r.status_code,detail=str(r.json().get("detail",""))[:400])
                    raise RuntimeError("API "+suffix+" status "+str(r.status_code))
                return r
            with patch.object(o,"_evento",side_effect=observe):
                p=current()
                if args.budget is not None:
                    prior=usage(p)
                    assert args.budget>=prior["entrada"]+prior["salida"]
                    await call("PUT","/budget",{"tokens":args.budget})
                    assert current()["uso"]["llamadas"]==prior["llamadas"] and current()["uso"]["entrada"]==prior["entrada"] and current()["uso"]["salida"]==prior["salida"]
                    log("qa_budget_reconfigured",previous=prior["tope"],current=args.budget,consumed=prior["entrada"]+prior["salida"])
                p=current()
                if p["status"]=="error" and p.get("etapa_orquestacion")=="investigacion" and p.get("investigacion_reintento"):
                    await call("POST","/investigation/retry")
                    p=current()
                if args.alternatives and p["status"] in ("esperando_aprobacion","orquestacion"):
                    screen=json.loads((ROOT/"qa/reports/level1-alternatives-screen.json").read_text(encoding="utf-8"))
                    row=next(x for x in screen["candidates"] if preflight.apta(x["security"]["estado"]) and x["evidence"]["host_vite"])
                    hint=f"QA independiente encontro {row['source']['repo']} en GitHub, commit {row['commit']}, MIT, Vite y lock npm. Inspecciona esa alternativa primero con evidencia propia para los ocho criterios. No asumas aprobacion; Proteccion revisara el commit. Si basta como base, evita repetir busquedas; conserva carencias."
                    before=copy.deepcopy(p["requisitos"])
                    await call("POST","/investigation/alternatives",{"orientacion":hint})
                    p=current()
                    assert p["requisitos"]==before and p.get("investigaciones_previas")
                    log("alternatives_result",status=p["status"],usage=usage(p))
                if p.get("etapa_orquestacion")=="proteccion":
                    if p["status"]=="trabajando":
                        await store.update(pid,status="error",proteccion_reintento=True)
                    denied=await c.post(route+"/protection/retry",headers={"X-Sesion":"qa_foreign_session_001"})
                    assert denied.status_code==404
                    before=p["uso"]["llamadas"]
                    scanner_only=bool((p.get("estado_calificacion") or {}).get("finalizada"))
                    await call("POST","/protection/retry")
                    p=current()
                    if scanner_only:assert p["uso"]["llamadas"]==before,"Unexpected AI calls in scanner-only resume"
                if args.retry_blocked and p.get("status")=="error" and p.get("etapa_orquestacion")=="construccion" and (p.get("plan_integracion") or {}).get("esquema")==2:
                    repos=list(p["seleccion"])
                    assert repos and all(c["repo"] in repos for c in p["plan_integracion"]["componentes"])
                    await call("PUT","/selection",{"repos":repos})
                    await call("POST","/orchestration")
                    p=current()
                    log("retry_same_selection",repos=repos,usage=usage(p))
                if p.get("status")=="error" and not (p.get("etapa_orquestacion")=="construccion" and (p.get("plan_integracion") or {}).get("aprobado") and not any(h["estado"]=="bloqueada" for h in p["plan_integracion"].get("historias",[]))):
                    report["status"]="product_interrupted"
                    return 2
                report["candidates"]=candidates(p)
                report["stage4"]=p["status"]=="esperando_aprobacion" and not p.get("proteccion_reintento")
                log("stage4_result",status=p["status"],candidates=report["candidates"],recommended=p.get("recomendado"))
                if args.through==4:
                    report["status"]="stage4_completed" if report["stage4"] else "stage4_pending"
                    return 0 if report["stage4"] else 2
                eligible=[x for x in p.get("candidatos",[]) if x.get("sugerida") and not x.get("excluido")
                          and x.get("licencia")=="MIT" and preflight.apta((x.get("seguridad") or {}).get("estado"))]
                if not eligible and args.review_alternative:
                    # Selection for REVIEW is intentionally allowed by the product.
                    # A pending source is NOT eligible for construction. The real
                    # plan endpoint invokes stage 4 before any inference/build.
                    eligible=[x for x in p.get("candidatos",[]) if x.get("pertinente") and not x.get("excluido")
                              and x.get("licencia")=="MIT" and x.get("commit")
                              and x.get("seguridad",{}).get("estado")=="pendiente"]
                    if eligible:log("alternative_review_only",repo=eligible[0]["repo"])
                if not eligible:
                    report["status"]="no_eligible_source"
                    return 2
                chosen=next((x for x in eligible if x["repo"]==p.get("recomendado")),eligible[0])
                if p["status"]=="esperando_aprobacion":
                    denied=await c.put(route+"/selection",headers={"X-Sesion":"qa_foreign_session_001"},json={"repos":[chosen["repo"]]})
                    assert denied.status_code==404
                    invalid=await c.put(route+"/selection",headers=headers,json={"repos":["qa/missing-source"]})
                    assert invalid.status_code==422
                    # Select a single verified base; no unreviewed complementary source.
                    await call("PUT","/selection",{"repos":[chosen["repo"]]})
                    await call("POST","/orchestration")
                    assert current()["seleccion"]==[chosen["repo"]]
                report["stage5"]=current().get("seleccion")==[chosen["repo"]]
                log("stage5_selection",selected=current().get("seleccion"),commit=chosen["commit"])
                if args.through==5:
                    report["status"]="stage5_completed"
                    return 0
                p=current()
                if p["status"]=="orquestacion" and (not p.get("plan_integracion") or args.replan and not p["plan_integracion"].get("aprobado")):
                    await call("POST","/plan",{"ajuste":"Conservar los ocho criterios confirmados. Solo reutilizar la base seleccionada y aprobada; implementar el delta propio faltante sin copiar otras fuentes. No afirmar pruebas antes de ejecutarlas.","roles":{}})
                p=current()
                plan=p.get("plan_integracion") or {}
                expected=set(p["requisitos"]["criterios_aceptacion"])
                report["plan"]={"status":p["status"],"histories":len(plan.get("historias",[])),"blockers":plan.get("bloqueos",[]),
                                "error_plan":p.get("error_plan"),"usage":usage(p),"checkpoint":bool(p.get("estado_planificacion"))}
                log("stage6_plan",**report["plan"])
                if not plan or plan.get("bloqueos") or {h["criterio"] for h in plan.get("historias",[])}!=expected or plan.get("trasplante_hash")!=trasplante.sello(plan):
                    report["status"]="plan_not_ready"
                    return 2
                report["stage6"]=True
                if args.through==6:
                    report["status"]="stage6_completed"
                    return 0
                if plan.get("aprobado"):
                    await call("POST","/resume")
                else:
                    stale=await c.post(route+"/confirm-plan",headers=headers,json={"version":"0"*16})
                    assert stale.status_code==409
                    await call("POST","/confirm-plan",{"version":plan["version"]})
                p=current()
                log("stage7_8_result",status=p["status"],functional=p.get("resultado_funcional"),usage=usage(p),
                    acceptance=[{"criterion":x.get("criterio"),"state":x.get("estado")} for x in p.get("aceptacion",[])])
                if p["status"]!="listo" or p.get("resultado_funcional")!="verificado":
                    report["status"]="delivery_not_verified"
                    return 2
                artifact=await call("GET","/entrega.zip")
                zip_path=private/"level1-delivery.zip"
                zip_path.write_bytes(artifact.content)
                report["zip_sha256"]=hashlib.sha256(artifact.content).hexdigest()
                report["status"]="delivery_pending_independent_QA"
                return 0
    except asyncio.TimeoutError:
        report["status"]="experiment_deadline"
        return 2
    except Exception as exc:
        report["status"]="qa_blocked"
        report["reason"]=type(exc).__name__
        return 2
    finally:
        p=current()
        if p:
            report["usage"]=usage(p)
            report["product_status"]=p.get("status")
            report["product_stage"]=p.get("etapa_orquestacion")
            report["candidates"]=candidates(p)
            report["plan_checkpoint"]=bool(p.get("estado_planificacion"))
            err=p.get("error") or p.get("error_plan")
            if err:report["product_error"]=str(err)[:400]
            if p.get("status")=="trabajando":
                stage=p.get("etapa_orquestacion")
                if stage=="investigacion":
                    await store.update(pid,status="error",investigacion_reintento=True,investigacion_detener=False,error="QA interrupted; research checkpoint preserved")
                elif stage=="proteccion" and p.get("proteccion_en_plan"):
                    await store.update(pid,status="orquestacion",etapa_orquestacion="plan",proteccion_en_plan=False,error_plan="QA interrupted; source audit pending")
                elif stage=="proteccion":
                    await store.update(pid,status="error",proteccion_reintento=True,error="QA interrupted; retry preserved")
                elif stage=="plan":
                    await store.update(pid,status="orquestacion",error_plan="QA interrupted; plan checkpoint preserved")
                elif stage=="construccion":
                    await store.update(pid,status="pausado",pausa_solicitada=False)
            await store.update(pid,conexion=None)
            try:await asyncio.to_thread(runtime_local.detener,pid)
            except Exception:report["runtime_cleanup"]="not_confirmed"
        if server:
            server.should_exit=True
            try:await asyncio.wait_for(serving,15)
            except asyncio.TimeoutError:serving.cancel();await asyncio.gather(serving,return_exceptions=True)
        if sock:sock.close()
        if linked:
            try:await provider.desconectar(sid)
            except Exception:report["session_cleanup"]="not_confirmed"
        assert source_path.read_bytes()==source_bytes
        report["source_unchanged"]=True
        report["finished"]=datetime.now(timezone.utc).isoformat()
        log("finished",status=report["status"],usage=report.get("usage"))

async def main():
    try:return await asyncio.wait_for(run(),args.seconds)
    except asyncio.TimeoutError:
        report["status"]="experiment_deadline"
        log("deadline",status=report["status"])
        return 2

if __name__=="__main__":
    store.load()
    sys.exit(asyncio.run(main()))
