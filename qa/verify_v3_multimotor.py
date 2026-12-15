"""Bounded real Antigravity V3 smoke with existing native authorization only.
Other installed/registered CLIs are inventoried without login or inference.
No accounts are created, models substituted or credentials reported.
"""
import asyncio,json,os,secrets,sys,tempfile,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"backend"))
out=ROOT/"qa/reports/v3-multimotor.json"
async def main():
    from app import ia
    from app.ia import modelos_disponibles as md
    from app.ia.proveedores import CLIS,canal
    from app.agentes import investigador as inv
    from app.herramientas import github_investigacion as gh
    result={"scope":"native account only; one real structured Antigravity decision, not a full stage",
            "providers":{n:{"available":bool(p.disponible()),"capabilities":canal.capacidades(p)} for n,p in CLIS.items()},
            "antigravity":{"status":"not_started"}}
    row=result["antigravity"]
    provider=CLIS["antigravity"]
    sid="qa_"+secrets.token_hex(12)
    start=time.monotonic()
    use=ia.uso_nuevo()
    # Only one bounded, small inference; the reservation remains enforced.
    repo="Rahulbabar222/Donezo-LocalStorage"
    sha="d8f2a54279c76889ec68fcde7a969f89395ab771"
    try:
        if not provider.disponible():
            row["status"]="not_available";return
        await asyncio.wait_for(provider.iniciar(sid,solo_existente=True),timeout=35)
        revision=await asyncio.wait_for(provider.revision_conexion(sid),timeout=20)
        if not revision:
            row["status"]="native_identity_unverified";return
        cat=await asyncio.wait_for(md.consultar(sid,"antigravity",revision_esperada=revision),timeout=25)
        model=cat.get("actual")
        if cat.get("estado")!="listado" or not model or not any(x.get("id")==model and not x.get("bloqueo") for x in cat.get("modelos",[])):
            row["status"]="configured_model_not_confirmed";return
        row["model"]=model
        conn={"proveedor":"antigravity","sesion":sid,"modelo":model,"revision":revision}
        use=ia.uso_nuevo(12000)
        with ia.conexion(conn),ia.presupuesto(use):
            decision=await asyncio.wait_for(ia.estructurado("investigacion",
                 "You are an investigator. Return only the structured decision. Do not run tools.",
                 f"Choose a single mapa operation for the known public repo {repo} to locate task features; use ruta src/App.jsx.",
                 inv.TurnoIA,256),timeout=100)
        row["action"]=decision.accion
        if decision.accion!="lote" or len(decision.operaciones)!=1:
            row["status"]="structured_response_unexpected";return
        op=decision.operaciones[0]
        if op.accion!="mapa" or op.repo!=repo or op.ruta not in ("src/App.jsx","",None):
            row["status"]="structured_response_unexpected";return
        async with gh.recursos():
            mapped=await gh.mapa(repo,sha,op.ruta or "src/App.jsx","task",cantidad=20)
        if "error" in mapped:
            row["status"]="map_error";return
        row["status"]="passed_real_structured_map"
        row["map_engine"]=mapped.get("motor","tree")
    except (PermissionError,RuntimeError,ValueError,asyncio.TimeoutError,ia.IAConexionInterrumpida) as exc:
        row["status"]="blocked_or_failed"
        row["error_type"]=type(exc).__name__
        if isinstance(exc,ia.IAConexionInterrumpida):
            row["diagnostic"]=str(exc)  # manager emits sanitized messages only
    finally:
        await provider.desconectar(sid)
        row.update(seconds=round(time.monotonic()-start,3),usage={k:use.get(k) for k in ("llamadas","entrada","salida")},timing=use.get("tiempos_ia",{}))
        out.write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding="utf-8")
        print(json.dumps(result,ensure_ascii=True),flush=True)
if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-v3-provider-") as d:
        os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_SESIONES=str(Path(d)/"sessions"),
                          OPENFORGE_LOCAL="1",OPENFORGE_MOCK="0",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(main())
