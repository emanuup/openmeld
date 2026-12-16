"""Real isolated V4 QA through owner API; no model or scanner substitution.

A new, explicitly authorized experiment. A fixed, synthetic owner requirement
is used so independent acceptance expectations do not depend on the model.
Discovery is separate from source selection to permit evidence inspection.
All retries retain the same private database, exact criteria and token cap.
"""
import argparse
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sys
import time
from datetime import datetime, timezone
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--run", required=True)
parser.add_argument("--phase", choices=("discover","plan","build"), default="discover")
parser.add_argument("--base")
parser.add_argument("--donor")
parser.add_argument("--alternatives-hint", default="")
parser.add_argument("--replan", action="store_true")
parser.add_argument("--constructor-universal", action="store_true")
parser.add_argument("--retry-blocked",action="store_true")
parser.add_argument("--recover-interrupted-plan", action="store_true",help="Only after QA runner and its children have been stopped; preserve usage and evidence")
parser.add_argument("--authorized-cap",type=int,choices=(150000,),help="Explicit owner approval only: cumulative cap for existing public pilot 7d93a61f24bc508e")
parser.add_argument("--repair-round",action="store_true",help="Owner-approved one round using the new dynamic Healer, preserve cumulative attempts")
parser.add_argument("--seconds", type=int, default=600)
parser.add_argument("--cli-timeout", type=int, choices=(120,180), default=120)
args = parser.parse_args()
assert re.fullmatch(r"[a-f0-9]{16}", args.run)
assert args.seconds > 0
os.environ["OPENFORGE_CLI_TIMEOUT"]=str(args.cli_timeout)
assert not args.authorized_cap or (args.run=="7d93a61f24bc508e" and args.phase=="build" and args.constructor_universal and not args.retry_blocked and not args.replan)
assert not args.repair_round or (args.run=="7d93a61f24bc508e" and args.authorized_cap==150000 and args.phase=="build" and args.constructor_universal)
if args.repair_round:os.environ["OPENMELD_TESTER_REPAIR_ROUND"]="observacion-dinamica-v1"
CAP = args.authorized_cap or 120000
MODEL = "gpt-6-sol"
PID = "qa-v4-real-" + args.run
private = ROOT / ".openmeld" / "qa-v4-real" / args.run
old_db = ROOT / ".openmeld/qa-level1/eddbd0808270beb4/db.json"
old_hash = hashlib.sha256(old_db.read_bytes()).hexdigest()
private.mkdir(parents=True, exist_ok=True)
os.environ.update(OPENFORGE_DATA=str(private/"db.json"), OPENFORGE_SESIONES=str(private/"sessions"),
                  OPENFORGE_LOCAL="1",OPENFORGE_MOCK="0",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
if args.constructor_universal:
    os.environ["OPENMELD_CONSTRUCTOR_UNIVERSAL"]="1"
sys.path.insert(0,str(ROOT/"backend"))

from app import ia,store,workspace,orquestador as o,orquestacion,trasplante,runtime_local
from app.agentes import investigador, entrevistador, spari
from app.ia.proveedores import CLIS
from app.ia import modelos_disponibles
from app.main import app
from app.validacion import preflight
import httpx
import uvicorn

C1 = "Al escribir un titulo y pulsar agregar, la nueva tarea aparece en la lista; un titulo vacio no crea una tarea."
C2 = 'Al exportar, una vista CSV visible contiene las tareas reales, una por fila con encabezado titulo; un titulo con coma y comillas dobles se escapa correctamente segun CSV.'
REQ = entrevistador.Requisitos(
    nombre_negocio="Tareas CSV QA", tipo="Gestor de tareas web local", publico="Una persona",
    productos=[], colores=[], tono="Sencillo", idioma="es",
    funcionalidades=[C1,C2], criterios_aceptacion=[C1,C2],
    textos={"eslogan":"Tareas CSV QA","titular_portada":"Tareas CSV QA","subtitulo_portada":"Lista y exportacion","boton_portada":"Agregar"},
    objetivo="Reutilizar una aplicacion pequena de tareas que NO tenga exportacion CSV y un modulo JS de otro repositorio que implemente serializacion CSV.",
    restricciones=[
        "Experimento QA multifuente: investigar al menos una base y un donante complementario, con evidencia de codigo de ambas; no basta una base que ya tenga CSV.",
        "Base web Vite/JS o React pequena, MIT, con package-lock.json reproducible; preferir repositorios recientes y sin dependencias innecesarias.",
        "Donante ordinario publico MIT, con implementacion pequena y autocontenida de serializacion CSV, idealmente JS sin dependencias externas, no solo README. Preferir tambien lock npm reproducible para controles de proteccion.",
        "Exportar en texto visible accesible, no descarga ni envio de red. Encabezado titulo, una fila por tarea. Escapar campos CSV con comas y comillas, sin agregar librerias.",
        "Sin autenticacion, backend, nube ni servicios externos. No inventar aprobaciones; se mantienen todos los controles."
    ], fuera_de_alcance=["Descarga de archivos","Cuenta de usuario","Backend remoto","Edicion, borrado y persistencia como criterios de este piloto"],
    categoria_base="general", compatible_mvp=True
).model_dump()
report_path = ROOT/"qa/reports"/("v4-real-"+args.run+".json")
report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.exists() else {
    "run_id":args.run,"project_id":PID,"mode":"real_multisource_qa_owner_api",
    "model":MODEL,"cap":CAP,"requirements_origin":"fixed synthetic QA owner; stage1 not retested",
    "requirements":REQ,"started":datetime.now(timezone.utc).isoformat(),"events":[]}
assert report["requirements"] == REQ and (report["cap"]==CAP or args.authorized_cap==150000 and report["cap"]==120000)
start = time.monotonic()
sid = "qa_"+secrets.token_hex(12)
def current():return store.get_project(PID)
def usage():
    p=current()
    if not p:return None
    u=p["uso"]
    assert u["tope"]==CAP or args.authorized_cap==150000 and u["tope"]==120000
    return {k:u[k] for k in ("entrada","salida","llamadas","tope","agotado")}
def log(step,**data):
    row={"step":step,"phase":args.phase,"seconds":round(time.monotonic()-start,2),**data}
    report["events"].append(row)
    t=report_path.with_suffix(".tmp")
    t.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    t.replace(report_path)
    print(json.dumps(row,ensure_ascii=True),flush=True)
def candidates(p):
    return [{"repo":c["repo"],"commit":c.get("commit"),"license":c.get("licencia"),
             "constructor":c.get("constructor"),"suggested":bool(c.get("sugerida")),
             "excluded":bool(c.get("excluido")),"security":(c.get("seguridad") or {}).get("estado"),
             "score":c.get("puntos"),"reason":c.get("motivo_coincidencia"),
             "capabilities":c.get("capacidades_spari",[]),
             "reuse":(c.get("calificacion") or {}).get("decisiones_reuso",[]),
             "references":[{k:e.get(k) for k in ("id","ruta","desde","hasta","commit")} for e in c.get("evidencia_inspeccion",[])]}
            for c in p.get("candidatos",[]) if c.get("pertinente") or c.get("calificacion")]
async def run():
    provider=CLIS["codex"]
    linked=False
    server=None;serving=None;sock=None
    original_event=o._evento
    async def observe(pid,agent,status,message,data=None):
        await original_event(pid,agent,status,message,data)
        if pid!=PID:return
        p=current()
        d={"agent":agent,"status":status,"stage":p.get("etapa_orquestacion"),"usage":usage()}
        if agent=="Investigador":
            s=p.get("estado_investigacion") or {}
            d["progress"]={k:s.get(k) for k in ("turnos_ia","operaciones_github","mapas")}
            d["classified"]=len(s.get("clasificacion",{}))
        if agent=="Evaluador":d["graded"]=len((p.get("estado_calificacion") or {}).get("valoraciones",{}))
        if (data or {}).get("proteccion"):
            d["controls"]=[{"repo":r["repo"],"status":r["estado"],"checks":[[c["id"],c["estado"]] for c in r["controles"]]} for r in data["proteccion"]["repositorios"]]
        log("agent",**d)
    try:
        previous=current()
        if previous:
            assert previous["requisitos"]==REQ
            assert previous["uso"]["tope"]==CAP or args.authorized_cap==150000 and previous["uso"]["tope"]==120000
            if args.authorized_cap:
                assert previous["plan_integracion"]["aprobado"] and previous["plan_integracion"]["propuesta"]["constructor_workspace"]=="workspace-miniswe-v1"
                assert previous["plan_integracion"]["version"]=="mPt-x-VTmxFE2sfp"
                assert previous["checkpoint"] and previous["uso"]["entrada"]+previous["uso"]["salida"]>=107312
            if args.recover_interrupted_plan:
                assert previous["status"]=="trabajando" and previous.get("etapa_orquestacion")=="plan" and not previous.get("plan_integracion")
                await store.update(PID,status="orquestacion",error_plan="QA process interrupted; plan evidence preserved")
                log("recovered_interrupted_plan",usage=usage())
            if previous["uso"].get("agotado") and not (args.authorized_cap and previous["uso"]["tope"]==120000):
                report["status"]="budget_exhausted";return 2
            if previous.get("conexion"):
                old=previous["conexion"].get("sesion","")
                assert re.fullmatch(r"qa_[a-f0-9]{24}",old)
                await provider.desconectar(old)
                await store.update(PID,conexion=None)
        elif args.phase!="discover":
            raise RuntimeError("No existing discovery")
        if not await provider.sesion_nativa(sid):raise RuntimeError("native_not_authorized")
        response=await provider.iniciar(sid)
        if not response.get("conectado"):raise RuntimeError("native_not_linked")
        linked=True
        revision=await provider.revision_conexion(sid)
        if not revision:raise RuntimeError("native_identity_not_verified")
        await modelos_disponibles.validar(sid,"codex",MODEL,revision_esperada=revision)
        conn={"proveedor":"codex","sesion":sid,"modelo":MODEL,"revision":revision}
        if previous:await store.update(PID,conexion=conn)
        else:
            await store.put_project({"id":PID,"descripcion":"QA real V4 tareas CSV","status":"error",
                "etapa_orquestacion":"investigacion","categoria":"general","conexion":conn,"modelo_ia":MODEL,
                "uso":ia.uso_nuevo(CAP),"requisitos":REQ,"requisitos_confirmados":True,
                "spari":True,"trasplante":True,"events":[],"investigacion_reintento":True,
                "estado_investigacion":investigador.nuevo_estado()})
        log("native_connection_verified",usage=usage())
        base_url="http://127.0.0.1:49153"
        if args.phase=="build":
            sock=socket.socket();sock.bind(("127.0.0.1",0));sock.listen(128)
            base_url=f"http://127.0.0.1:{sock.getsockname()[1]}"
            os.environ["API_URL"]=base_url
            server=uvicorn.Server(uvicorn.Config(app,log_level="error",access_log=False,lifespan="off",timeout_graceful_shutdown=10))
            serving=asyncio.create_task(server.serve(sockets=[sock]))
            while not server.started:
                if serving.done():raise RuntimeError("local preview server failed")
                await asyncio.sleep(.1)
        transport=httpx.ASGITransport(app=app,client=("127.0.0.1",50001))
        async with httpx.AsyncClient(transport=transport,base_url=base_url,timeout=None) as c:
            route=f"/api/projects/{PID}"
            headers={"X-Sesion":sid,"Origin":base_url}
            async def call(method,path,body=None,expected=200):
                res=await c.request(method,route+path,headers=headers,**({"json":body} if body is not None else {}))
                if res.status_code!=expected:
                    log("api_rejected",path=path,code=res.status_code,detail=str(res.json().get("detail",""))[:250])
                    raise RuntimeError("API "+path+" "+str(res.status_code))
                return res
            if args.authorized_cap and current()["uso"]["tope"]==120000:
                from copy import deepcopy
                before=deepcopy(current()["uso"])
                protected={k:deepcopy(current()[k]) for k in ("plan_integracion","checkpoint","requisitos","seleccion")}
                denied=await c.put(route+"/budget",headers={"X-Sesion":"qa_foreign_session_001","Origin":base_url},json={"tokens":CAP})
                assert denied.status_code==404 and current()["uso"]==before
                await call("PUT","/budget",{"tokens":CAP})
                after=current()["uso"]
                assert after["tope"]==CAP and not after["agotado"]
                assert {k:v for k,v in after.items() if k not in ("tope","agotado")}=={k:v for k,v in before.items() if k not in ("tope","agotado")}
                assert all(current()[k]==v for k,v in protected.items())
                report["cap"]=CAP
                log("owner_authorized_budget_extension",previous_cap=120000,new_cap=CAP,previous_consumption=before["entrada"]+before["salida"],usage=usage(),foreign_owner_rejected=True,plan_checkpoint_preserved=True)
            assert current()["uso"]["tope"]==CAP and report["cap"]==CAP
            with patch.object(o,"_evento",side_effect=observe):
                p=current()
                if args.phase=="discover":
                    if args.alternatives_hint and p["status"] in ("esperando_aprobacion","orquestacion"):
                        await call("POST","/investigation/alternatives",{"orientacion":args.alternatives_hint})
                    elif p.get("etapa_orquestacion")=="investigacion" and p["status"]=="error":
                        denied=await c.post(route+"/investigation/retry",headers={"X-Sesion":"qa_foreign_session_001"})
                        assert denied.status_code==404
                        await call("POST","/investigation/retry")
                    elif (p.get("etapa_orquestacion")=="proteccion" or p["status"]=="esperando_aprobacion") and p.get("proteccion_reintento"):
                        await call("POST","/protection/retry")
                    p=current()
                    report["discovery"]={"research_complete":(p.get("estado_investigacion") or {}).get("ultimo",{}).get("accion")=="finalizar",
                        "grading_complete":bool((p.get("estado_calificacion") or {}).get("finalizada")),"candidates":candidates(p)}
                    report["status"]="selection_pending" if p["status"]=="esperando_aprobacion" else "discovery_interrupted"
                    log("discovery_result",status=report["status"],usage=usage(),candidate_count=len(report["discovery"]["candidates"]))
                    return 0 if report["status"]=="selection_pending" else 2
                if args.retry_blocked and p["status"]=="error" and p.get("etapa_orquestacion")=="construccion":
                    assert any(h["estado"]=="bloqueada" for h in p["plan_integracion"]["historias"])
                    repos=list(p["seleccion"])
                    assert repos==[c["repo"] for c in p["plan_integracion"]["componentes"]]
                    await call("PUT","/selection",{"repos":repos})
                    await call("POST","/orchestration")
                    p=current()
                    log("retry_same_selection",usage=usage())
                if p["status"]=="esperando_aprobacion":
                    assert args.base and args.donor and args.base!=args.donor
                    cs={x["repo"]:x for x in p["candidatos"]}
                    for repo in (args.base,args.donor):
                        x=cs[repo]
                        assert x["licencia"]=="MIT" and not x.get("excluido") and x.get("sugerida") and preflight.apta(x["seguridad"]["estado"])
                    assert cs[args.base]["constructor"]=="Vite"
                    await call("PUT","/selection",{"repos":[args.base,args.donor]})
                    await call("POST","/orchestration")
                p=current()
                assert len(p.get("seleccion",[]))>=2
                if p["status"]=="orquestacion" and (not p.get("plan_integracion") or args.replan and not p["plan_integracion"].get("aprobado")):
                    await call("POST","/plan",{"ajuste":"Conserva exactamente los dos criterios confirmados. Usa la base para la lista y el donante ordinario para serializar CSV mediante codigo existente trazable. No reimplementes CSV sin reutilizar el donante. Prefiere alcance pequeno, imports locales y copia de archivos autocontenidos. No agregues dependencias. No cambies permisos ni afirmes pruebas ejecutadas.","roles":{}})
                    p=current()
                plan=p.get("plan_integracion") or {}
                report["plan"]={"version":plan.get("version"),"blockers":plan.get("bloqueos"),
                    "stories":[{"id":h["id"],"criterion":h["criterio"],"repos":h["repos"],"files":h["archivos"],"new_files":h.get("nuevos",[])} for h in plan.get("historias",[])],
                    "components":[{k:x.get(k) for k in ("repo","commit","sha256","licencia","estrategia")} for x in plan.get("componentes",[])]}
                if not plan or plan.get("bloqueos") or plan.get("trasplante_hash")!=trasplante.sello(plan) or {h["criterio"] for h in plan.get("historias",[])}!={C1,C2}:
                    report["status"]="plan_not_ready";return 2
                if args.constructor_universal and plan.get("propuesta",{}).get("constructor_workspace")!="workspace-miniswe-v1":
                    report["status"]="constructor_not_approved";return 2
                donor=plan["componentes"][1]
                if donor["estrategia"]!="fuente" or not any(h["criterio"]==C2 and donor["repo"] in h["repos"] and h.get("trasplante") for h in plan["historias"]):
                    report["status"]="plan_missing_donor_integration";return 2
                log("exact_plan_ready",version=plan["version"],usage=usage())
                if args.phase=="plan":
                    report["status"]="exact_plan_ready"
                    return 0
                if plan.get("aprobado"):
                    await call("POST","/resume")
                else:
                    stale=await c.post(route+"/confirm-plan",headers=headers,json={"version":"0"*16})
                    assert stale.status_code==409
                    await call("POST","/confirm-plan",{"version":plan["version"]})
                p=current()
                report["acceptance"]=p.get("aceptacion",[])
                log("build_result",status=p["status"],functional=p.get("resultado_funcional"),usage=usage())
                if p["status"]!="listo" or p.get("resultado_funcional")!="verificado":
                    report["status"]="delivery_not_verified";return 2
                res=await call("GET","/entrega.zip")
                assert hashlib.sha256(res.content).hexdigest()==p["entrega_sha256"]
                (private/"delivery.zip").write_bytes(res.content)
                report["zip_sha256"]=p["entrega_sha256"]
                report["status"]="delivery_pending_independent_QA"
                return 0
    except asyncio.CancelledError:
        report["status"]="experiment_deadline"
        raise
    except Exception as exc:
        report["status"]="qa_blocked"
        report["reason"]=type(exc).__name__
        if isinstance(exc,RuntimeError):report["detail"]=str(exc)[:200]
        log("qa_error",reason=report["reason"],detail=report.get("detail"))
        return 2
    finally:
        p=current()
        if p:
            report["usage"]=usage()
            report["product_status"]=p["status"];report["product_stage"]=p.get("etapa_orquestacion")
            report["product_error"]=str(p.get("error") or p.get("error_plan") or "")[:400]
            report["candidates"]=candidates(p)
            if p["status"]=="trabajando":
                stage=p.get("etapa_orquestacion")
                if stage=="investigacion":await store.update(PID,status="error",investigacion_reintento=True,investigacion_detener=False,error="QA deadline; checkpoint preserved")
                elif stage=="proteccion":await store.update(PID,status="error",proteccion_reintento=True,error="QA deadline; checkpoint preserved")
                elif stage=="plan":await store.update(PID,status="orquestacion",error_plan="QA deadline; plan checkpoint preserved")
                elif stage=="construccion":await store.update(PID,status="pausado",pausa_solicitada=False)
            await store.update(PID,conexion=None)
            try:await asyncio.to_thread(runtime_local.detener,PID)
            except Exception:report["runtime_cleanup"]="not_confirmed"
        if server:
            server.should_exit=True
            try:await asyncio.wait_for(serving,15)
            except asyncio.TimeoutError:serving.cancel();await asyncio.gather(serving,return_exceptions=True)
        if sock:sock.close()
        if linked:
            try:await provider.desconectar(sid)
            except Exception:report["qa_session_cleanup"]="not_confirmed"
        report["previous_db_unchanged"]=hashlib.sha256(old_db.read_bytes()).hexdigest()==old_hash
        assert report["previous_db_unchanged"]
        report["finished"]=datetime.now(timezone.utc).isoformat()
        log("finished",status=report.get("status"),usage=report.get("usage"),previous_db_unchanged=True)
async def main():
    try:return await asyncio.wait_for(run(),args.seconds)
    except asyncio.TimeoutError:return 2
if __name__=="__main__":
    sys.exit(asyncio.run(main()))
