"""Read-only replay of the real stage-6 checkpoint and bounded feasibility probes.

Does not call an AI provider, approve a plan, change the original DB, fetch
packages/images, run repository scripts, or start its application.
"""
import ast,asyncio,copy,hashlib,json,os,subprocess,sys,tempfile,time
from pathlib import Path
from typing import get_args
from unittest.mock import AsyncMock,patch

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/".openmeld/qa-level1/eddbd0808270beb4/db.json"
raw=DB.read_bytes()
p=json.loads(raw)["projects"]["qa-level1-eddbd0808270beb4"]
os.environ.update(OPENFORGE_DATA=str(DB),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
sys.path.insert(0,str(ROOT/"backend"))
from app import ia,workspace,orquestacion as o,orquestacion_v2 as v2
from app.agentes import planificador as pl,tester_e2e
from app.validacion import preflight,interacciones,navegador
from app import trasplante

state=p["estado_planificacion"]["estado"]
proposal=pl.Propuesta.model_validate(state["final"])
repo=p["seleccion"][0]
c=next(c for c in p["candidatos"] if c["repo"]==repo)
sha=c["commit"]
archive=workspace.REPOSITORIOS/p["id"]/(sha+".zip")
blob=archive.read_bytes()
digest=hashlib.sha256(blob).hexdigest()
assert digest==c["seguridad"]["sha256_fuente"] and preflight.apta(c["seguridad"]["estado"])
req=p["requisitos"]
criteria=req["criterios_aceptacion"]
assert {x.requisito for x in proposal.cobertura}==set(criteria) and len(proposal.cobertura)==len(criteria)
adjustment="Conservar los ocho criterios confirmados. Solo reutilizar la base seleccionada y aprobada; implementar el delta propio faltante sin copiar otras fuentes. No afirmar pruebas antes de ejecutarlas."
report={"scope":"read-only checkpoint replay and metadata-only offline Docker probe",
        "source":{"repo":repo,"commit":sha,"archive_verified":True},
        "criteria":len(criteria),"references":len(state["referencias"]),
        "explicit_checks":sum(x.comprobacion is not None for x in proposal.cobertura),
        "usage":{"estimated":p["uso"]["entrada"]+p["uso"]["salida"],"cap":p["uso"]["tope"],"exhausted":p["uso"]["agotado"]},
        "telemetry":{k:p["uso"].get("tiempos_ia",{}).get(k) for k in ("planificacion","orquestacion")},
        "last_action":state["avance"]["ultima"],"proposal_bytes":len(json.dumps(state["final"],ensure_ascii=False).encode()),
        "final_saved":True,"plan_approved":False}

def key(config,componentes):
    # Evaluate the existing local trusted source expression, using synthetic
    # session and revision values. Never read a token or change a permission.
    tree=ast.parse((ROOT/"backend/app/orquestacion.py").read_text(encoding="utf-8"))
    node=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="clave_plan" for t in n.targets))
    return eval(compile(ast.Expression(node),"<actual-key-expression>","eval"),{"hashlib":hashlib,"json":json,"planificador":pl,"req":req,
        "componentes":componentes,"ajuste":adjustment,"config":config,"ciclos":None,"p":p})

async def replay(component):
    # No inference is allowed during this replay.
    with patch.object(ia,"estructurado",AsyncMock(side_effect=AssertionError("Unexpected real AI call"))) as model:
        result=await pl.proponer(req,[component],adjustment,fuentes=lambda _:blob,estado=copy.deepcopy(state),spari=True,trasplante=True)
        assert result.model_dump()==proposal.model_dump()
        model.assert_not_awaited()
    report["saved_proposal_replay_without_inference"]=True
    async def measure(task,system,prompt,schema,max_tokens):
        reserve=len((system+prompt+json.dumps(schema.model_json_schema())).encode())+1024+ia.tokens_respuesta(max_tokens)
        report["coordination"]={"prompt_bytes":len(prompt.encode()),"system_bytes":len(system.encode()),
            "schema_bytes":len(json.dumps(schema.model_json_schema()).encode()),"conservative_reservation":reserve,
            "remaining_estimate":report["usage"]["cap"]-report["usage"]["estimated"]}
        return pl.Coordinacion(resumen="Diagnostic placeholder, not an actual coordination.")
    with patch.object(ia,"estructurado",side_effect=measure):
        await pl.coordinar(proposal.model_dump(),o.tareas([component]),[])

with tempfile.TemporaryDirectory(prefix="openmeld-stage6-diagnosis-") as tmp:
    root=Path(tmp)/"source"
    preflight.extraer(blob,root)
    editables=v2.rutas_editables(root)
    comp={"repo":repo,"commit":sha,"sha256":digest,"seguridad":c["seguridad"],"evidencia":{"editables":editables}}
    configs=[{"proveedor":"codex","modelo":"gpt-6-sol","sesion":"synthetic_session_"+str(n),"revision":str(n)*32,"roles":{}} for n in (1,2)]
    report["same_inputs_new_session_changes_checkpoint_key"]=key(configs[0],[comp])!=key(configs[1],[comp])
    assert report["same_inputs_new_session_changes_checkpoint_key"]
    try:
        asyncio.run(replay(comp))
    except (ValueError,AssertionError) as e:
        report["replay_error_type"]=type(e).__name__
        # Continue independent diagnostics, no attempt to force a saved proposal.
    roles={r:{"proveedor":"codex","modelo":"gpt-6-sol"} for r in o.ROLES}
    try:
        stories=v2.construir_historias(criteria,proposal.model_dump()["cobertura"],[comp],roles)
        report["local_history_validation"]={"passed":True,"count":len(stories),"note":"No actual coordination or approval; structural validation only."}
    except ValueError as e:
        report["local_history_validation"]={"passed":False,"reason":str(e)}
    report["tester_capabilities"]={"actions":list(get_args(interacciones.Accion)),
        "restart_action":any("reinici" in a for a in get_args(interacciones.Accion)),
        "viewport_action":any("viewport" in a or "movil" in a for a in get_args(interacciones.Accion)),
        "technical_gate_for_actual_persistence":navegador.requiere_prueba_especifica(next(x for x in criteria if "reiniciar" in x)),
        "dynamic_suites":True,"browser_context_default":{"width":1280,"height":800}}
    # Only the two metadata files, from the approved immutable archive.
    probe=Path(tmp)/"probe";probe.mkdir()
    for n in ("package.json","package-lock.json"):
        (probe/n).write_bytes((root/n).read_bytes())
    lock=json.loads((probe/"package-lock.json").read_text(encoding="utf-8"))
    image=proposal.infraestructura.servicios[0].imagen
    assert image=="node:22-bookworm-slim"
    info=subprocess.run(["docker","image","inspect",image,"--format","{{.Id}}"],capture_output=True,text=True,timeout=15)
    assert info.returncode==0
    ident=info.stdout.strip()
    assert ident.startswith("sha256:")
    name="openmeld-diagnosis-"+os.urandom(6).hex()
    t=time.monotonic()
    try:
        proc=subprocess.run(["docker","run","--rm","--name",name,"--pull","never","--network","none","--cap-drop","ALL",
          "--security-opt","no-new-privileges","--read-only","--user","1000:1000","--cpus","2","--memory","2g",
          "--pids-limit","256","--tmpfs","/tmp:rw,nosuid,nodev,size=128m","--mount",f"type=bind,source={probe.resolve()},target=/workspace",
          "-w","/workspace","--entrypoint","npm",ident,"ci","--offline","--ignore-scripts","--no-audit","--no-fund"],capture_output=True,text=True,timeout=60)
        raw_out=(proc.stdout+"\n"+proc.stderr)
        report["offline_install_probe"]={"exit_code":proc.returncode,"seconds":round(time.monotonic()-t,2),
            "lock_entries":len(lock.get("packages",{})),"image":image,
            "diagnostic_codes":[x for x in ("ENOTCACHED","EROFS","EACCES","ENOENT","ETARGET","EINTEGRITY","ENOSPC","ERR_SOCKET_TIMEOUT") if x in raw_out],
            "scripts_disabled":True,"network_disabled":True,"metadata_only":True}
    except subprocess.TimeoutExpired:
        report["offline_install_probe"]={"status":"deadline","metadata_only":True,"scripts_disabled":True}
    finally:
        subprocess.run(["docker","rm","-f",name],capture_output=True,timeout=15)
assert DB.read_bytes()==raw
report["original_checkpoint_unchanged"]=True
out=ROOT/"qa/reports/stage6-diagnosis.json"
out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps(report,ensure_ascii=True))
