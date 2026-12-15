"""Bounded real stage-2 experiment using the preceding synthetic Level-1 brief.

Existing native Codex authorization only; no new login, no model fallback,
no project mutation, no download/execution of third-party code. Public GitHub
read tools are real. Budget/deadline apply to this experiment, not the product.
"""
import argparse
import asyncio
import json
import os
import secrets
import sys
import tempfile
import time
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"backend"))
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--seconds",type=int,default=150)
parser.add_argument("--budget",type=int,default=12000)
args=parser.parse_args()
assert args.seconds>0 and args.budget>=4000
baseline=json.loads((ROOT/"qa"/"reports"/"level1-real.json").read_text(encoding="utf-8"))
req=baseline["drafts"][-1]
model=baseline["model"]
out=ROOT/"qa"/"reports"/"investigador-lotes-real.json"
report={"mode":"real_stage2_only","model":model,"deadline_seconds":args.seconds,
        "budget_estimated":args.budget,"started":datetime.now(timezone.utc).isoformat(),
        "baseline":"level1-real.json, same recorded requirements and model",
        "events":[],"status":"running"}
start=time.monotonic()


def save():
    tmp=out.with_suffix(".tmp")
    tmp.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf-8")
    tmp.replace(out)


def log(step,**data):
    row={"step":step,"seconds":round(time.monotonic()-start,2),**data}
    report["events"].append(row)
    save()
    print(json.dumps(row,ensure_ascii=True),flush=True)


async def run():
    from app import ia
    from app.agentes import investigador as inv
    from app.ia.proveedores import CLIS
    from app.ia import modelos_disponibles
    sid="qa_"+secrets.token_hex(12)
    provider=CLIS["codex"]
    usage=ia.uso_nuevo(args.budget)
    state=inv.nuevo_estado()
    attempted=False
    research_start=None
    async def progress(s):
        last=s.get("ultimo") or {}
        summary={"last_action":last.get("accion"),
                 "classified":len(s["clasificacion"]),"pinned":len(s["commits"]),
                 "stats":inv.estadisticas(s),
                 "tokens_estimated":usage["entrada"]+usage["salida"]}
        if last.get("accion")=="lote":
            rows=(last.get("resultado") or {}).get("operaciones",[])
            summary["batch_actions"]=[r["accion"] for r in rows]
            summary["batch_pending"]=(last.get("resultado") or {}).get("pendientes_sin_ejecutar")
        log("research_progress",**summary)
    try:
        if not await provider.sesion_nativa(sid):
            raise RuntimeError("native_not_authorized")
        attempted=True
        result=await provider.iniciar(sid)
        if not result.get("conectado"):
            raise RuntimeError("native_not_linked")
        revision=await provider.revision_conexion(sid)
        if not revision:raise RuntimeError("native_identity_not_verified")
        await modelos_disponibles.validar(sid,"codex",model,revision_esperada=revision)
        log("same_model_verified",model=model)
        conn={"proveedor":"codex","sesion":sid,"modelo":model,"revision":revision}
        research_start=time.monotonic()
        with ia.conexion(conn),ia.presupuesto(usage):
            result=await asyncio.wait_for(inv.investigar(req,{},estado=state,progreso=progress,spari=True),args.seconds)
        report["status"]="research_finished"
        report["coverage"]={"candidates":len(result["repos"]),
                            "relevant":sum(bool(c["pertinente"]) for c in result["repos"]),
                            "with_inspection":sum(bool(c["evidencia_inspeccion"]) for c in result["repos"])}
    except asyncio.TimeoutError:
        report["status"]="experiment_deadline"
    except ia.IAConexionInterrumpida as exc:
        report["status"]="model_interrupted"
        # The manager's error is already a sanitized user-facing message.
        report["reason"]=str(exc)[:300]
    except Exception as exc:
        report["status"]="blocked"
        # Never persist raw CLI logs, URLs, tokens or local paths.
        report["reason"]=type(exc).__name__
        if isinstance(exc,RuntimeError) and str(exc) in {"native_not_authorized","native_not_linked","native_identity_not_verified"}:
            report["reason"]=str(exc)
    finally:
        report["research_seconds"]=round(time.monotonic()-research_start,2) if research_start else None
        if attempted:
            try:await provider.desconectar(sid)
            except Exception:report["session_cleanup"]="not_confirmed"
        report["stats"]=inv.estadisticas(state)
        report["classified"]=len(state["clasificacion"])
        report["pinned"]=len(state["commits"])
        report["usage"]={k:usage.get(k) for k in ("entrada","salida","llamadas","tope","agotado")}
        report["finished"]=datetime.now(timezone.utc).isoformat()
        log("finished",status=report["status"],stats=report["stats"],usage=report["usage"])
    return 0 if report["status"]=="research_finished" else 2


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-research-") as tmp:
        p=Path(tmp)
        os.environ.update(OPENFORGE_DATA=str(p/"db.json"),OPENFORGE_SESIONES=str(p/"sessions"),
                          OPENFORGE_LOCAL="1",OPENFORGE_MOCK="0",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        sys.exit(asyncio.run(run()))
