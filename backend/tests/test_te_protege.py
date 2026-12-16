"""Protection phase integration and fail-closed progress; no provider or external repo calls."""
import asyncio, os, sys, tempfile, json
from pathlib import Path
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-protection-") as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app.main import app
    from app import store,orquestador as o,ia
    from app.agentes import evaluador as ev
    from app.validacion import preflight as pf
    from app.validacion import cadena_suministro as cs
    sid="sesion_fixture_00000001"
    def cand(i,pert=True):
        return {"repo":f"fixture/repo{i}","rama":"main","licencia":"MIT","constructor":"Vite","pertinente":pert,"puntos":100-i,"excluido":False,
          "criterios":[{"ok":True} for _ in range(5)],"estrellas":10,"descripcion":"Fixture","riesgos":[]}
    rows=[cand(i) for i in range(4)]+[cand(4,False)]
    req={"nombre_negocio":"Fixture","stack_requerido":["Vite"]}
    async def main():
        repo=Path(d)/"source";repo.mkdir()
        (repo/"package.json").write_text(json.dumps({"scripts":{"build":"node index.js"},"devDependencies":{"vite":"1.0.0"}}))
        (repo/"package-lock.json").write_text(json.dumps({"lockfileVersion":3,"packages":{"":{}}}))
        (repo/"index.js").write_text("export const fixture=1;")
        progress=[]
        async def log(id,state,r):progress.append((id,state))
        ok=lambda n:{"nombre":n,"estado":"ok","detalle":"fixture"}
        with patch.object(pf,"antivirus",AsyncMock(return_value=ok("Antivirus"))),patch.object(pf,"semgrep",AsyncMock(return_value=ok("Semgrep"))),patch.object(pf,"trivy",AsyncMock(return_value=ok("Trivy"))),patch.object(cs,"guarddog",AsyncMock(side_effect=TimeoutError)),patch.object(cs,"openssf",AsyncMock(return_value=ok("OpenSSF Malicious Packages"))):
            report=await pf.revisar(repo,log)
            assert report["estado"]=="con_avisos"
            for id,_ in pf.CONTROLES:
                assert (id,"analizando") in progress
                assert (id,"pendiente" if id=="guarddog" else "ok") in progress
        print("Real preflight aggregation and progress with controlled scanner timeout OK")
        calls=[]
        async def archive(data,progreso=None):
            idx=len(calls);calls.append(data)
            estado=["sin_hallazgos","bloqueado","pendiente"][idx%3]
            pruebas=[]
            for id,n in pf.CONTROLES:
                await progreso(id,"analizando",None)
                st=("bloqueado" if estado=="bloqueado" else "pendiente") if id=="openssf" and estado!="sin_hallazgos" else "ok"
                p={"nombre":n,"estado":st,"detalle":"fixture"}
                pruebas.append(p);await progreso(id,st,p)
            return {"estado":estado,"pruebas":pruebas,"autenticacion":{},"stack":["Vite"]}
        p={"id":"fixture","status":"trabajando","descripcion":"fixture","categoria":"general","requisitos":req,"uso":ia.uso_nuevo(),"events":[],"conexion":{"sesion":sid},"etapa_orquestacion":"proteccion","proteccion_fuentes":rows}
        await store.put_project(p)
        with patch.object(ev,"_ficha",AsyncMock(side_effect=lambda c,cat:dict(c))),patch.object(ev.github,"commit",AsyncMock(return_value="a"*40)),patch.object(ev.github,"descargar",AsyncMock(return_value=b"fixture")),patch.object(pf,"archivo",side_effect=archive),patch.object(ia,"estructurado",AsyncMock(side_effect=AssertionError("No model call"))):
            await o.proteger("fixture",rows,req,{},p["uso"])
            q=store.get_project("fixture")
            assert q["status"]=="esperando_aprobacion" and q["proteccion_reintento"]
            assert len(calls)==4
            assert [c["sugerida"] for c in q["candidatos"]]==[True,True,False,True,False]  # OpenSSF sin MAL confirmado: advertencia, no descarte
            assert not q["candidatos"][1]["excluido"] and not q["candidatos"][1].get("bloqueo_seleccion")
            events=q["events"]
            assert events[0]["agente"]=="Evaluador" and events[1]["estado"]=="listo"
            snapshots=[e["datos"]["proteccion"] for e in events if e["agente"]=="Protección"]
            assert snapshots[0]["repositorios"][0]["estado"]=="espera"
            assert snapshots[-1]["estado"]=="finalizada" and snapshots[-1]["sugeridas"]==3
            assert [r["estado"] for r in snapshots[-1]["repositorios"]]==["sin_hallazgos","bloqueado","pendiente","sin_hallazgos"]
            assert events[-1]["agente"]=="Tú"
            assert all(len(s["repositorios"])==4 for s in snapshots)
            await o.proteger("fixture",[],req,{},p["uso"])
            s=[e["datos"]["proteccion"] for e in store.get_project("fixture")["events"] if e["agente"]=="Protección"][-1]
            assert s["estado"]=="finalizada" and s["repositorios"]==[] and len(calls)==4
        print("No candidate cap, ordered events, mixed outcomes, empty shortlist, no model retry OK")
    asyncio.run(main())
    asyncio.run(store.put_project({"id":"interrumpido","status":"trabajando","etapa_orquestacion":"proteccion","proteccion_fuentes":rows,"events":[],"conexion":{"sesion":sid}}))
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
        h={"X-Sesion":sid}
        interrupted=store.get_project("interrumpido")
        assert interrupted["status"]=="error" and interrupted["proteccion_reintento"]
        assert interrupted["events"][-1]["agente"]=="Protección" and interrupted["events"][-1]["estado"]=="error"
        p=store.get_project("fixture")
        p.update(status="trabajando",etapa_orquestacion="proteccion",proteccion_reintento=False)
        assert client.put("/api/projects/fixture/selection",headers=h,json={"repos":[]}).status_code==409
        assert client.post("/api/projects/fixture/protection/retry",headers=h).status_code==409
        p.update(status="error",proteccion_reintento=True)
        assert client.post("/api/projects/fixture/protection/retry",headers={"X-Sesion":"sesion_fixture_00000002"}).status_code==404
        with patch.object(o,"reintentar_proteccion",AsyncMock()) as retry:
            assert client.post("/api/projects/fixture/protection/retry",headers=h).status_code==200
            retry.assert_awaited_once_with("fixture")
            assert client.post("/api/projects/fixture/protection/retry",headers=h).status_code==409
        assert "proteccion_fuentes" not in client.get("/api/projects/fixture").json()
        p.update(status="error",etapa_orquestacion="construccion",proteccion_reintento=True)
        assert client.post("/api/projects/fixture/protection/retry",headers=h).status_code==409
        print("Owner retry, no duplicate retry, no early selection, private source metadata OK")
