"""Controlled model decisions; prove old ceilings are not enforced."""
import asyncio,os,sys,tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-investigacion-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import store,ia,orquestador as o
    from app.main import app
    from app.agentes import investigador as inv
    from app.herramientas import github_investigacion as gh
    sid="fixture_investigacion_0001"
    h={"X-Sesion":sid}
    req={"objetivo":"Tablero de tareas","funcionalidades":["Mover tareas"]}
    def cand(i):return {"repo":f"fixture/repo{i}","rama":"main","descripcion":"Task board","licencia":"MIT","archivado":False}
    async def run():
        s=inv.nuevo_estado()
        decisiones=[inv.Decision(accion="buscar",consulta=q,pagina=p,cantidad=n) for q,p,n in [
            ("task board",1,30),("task board",2,30),("kanban",1,100),("drag drop",1,50),("task database",1,30)]]
        decisiones += [inv.Decision(accion="clasificar",repo="fake/noexiste",pertinente=True),
                       inv.Decision(accion="listar",repo="fixture/repo0"),
                       inv.Decision(accion="leer",repo="fixture/repo0",ruta="src/App.tsx",desde=2,hasta=5)]
        for i in range(10):
            decisiones.append(inv.Decision(accion="clasificar",repo=f"fixture/repo{i}",pertinente=True,motivo="Indicio de tablero"))
        decisiones.append(inv.Decision(accion="finalizar",motivo="Suficiente para calificar"))
        async def modelo(tarea,system,prompt,schema,max_tokens):
            d=decisiones.pop(0)
            if d.accion=="clasificar" and d.repo=="fixture/repo0":
                d.referencias=list(s["evidencias"])
            if d.accion=="clasificar" and d.repo=="fixture/repo1" and not d.referencias:
                # Invalid cross-repository reference must be refused, then corrected by model.
                decisiones.insert(0,d.model_copy(update={"referencias":[],"motivo":"Coincidencia por metadatos"}))
                d.referencias=list(s["evidencias"])
            return d
        with patch.object(ia,"estructurado",side_effect=modelo),patch.object(gh,"buscar",AsyncMock(return_value={"repos":[cand(i) for i in range(25)]})) as search,patch.object(gh,"fijar",AsyncMock(return_value={"commit":"a"*40})) as pin,patch.object(gh,"listar",AsyncMock(return_value={"entradas":[{"ruta":"src/App.tsx","tipo":"file"}]})),patch.object(gh,"leer",AsyncMock(return_value={"ruta":"src/App.tsx","desde":2,"hasta":5,"lineas":[{"linea":2,"texto":"function Board() {}"}]})):
            # Avoid repeating the deliberately invalid decision in the model fixture.
            orig=modelo
            async def once(*args,**kwargs):
                if decisiones and decisiones[0].repo=="fixture/repo1" and decisiones[0].motivo=="Coincidencia por metadatos":return decisiones.pop(0)
                return await orig(*args,**kwargs)
            with patch.object(ia,"estructurado",side_effect=once):
                r=await inv.investigar(req,{},estado=s)
            assert search.await_count==5 and search.call_args_list[1].args==("task board",2,30)
            assert len(r["repos"])==25 and sum(x["pertinente"] for x in r["repos"])==10
            assert pin.await_count==1 and r["repos"][0]["commit"]=="a"*40
            assert r["repos"][0]["evidencia_inspeccion"][0]["ruta"]=="src/App.tsx"
            assert not r["repos"][1]["evidencia_inspeccion"]
            assert "fake/noexiste" not in s["repos"] and r["estadisticas"]["archivos_inspeccionados"]==1
            assert not decisiones
        print("5 requests, second page, 25 unique repos, 10 relevant, pinned file evidence, fake ID and cross-repo evidence rejected")
        s2=inv.nuevo_estado()
        with patch.object(ia,"estructurado",AsyncMock(return_value=inv.Decision(accion="buscar",consulta="board"))),patch.object(gh,"buscar",AsyncMock(side_effect=gh.Interrumpida("Cuota GitHub"))):
            try:await inv.investigar(req,{},estado=s2)
            except gh.Interrumpida:pass
            else:raise AssertionError("quota must stop")
        assert len(s2["fallidas"])==1
        with patch.object(ia,"estructurado",AsyncMock(side_effect=[inv.Decision(accion="buscar",consulta="board"),inv.Decision(accion="finalizar") ])),patch.object(gh,"buscar",AsyncMock(return_value={"repos":[cand(0)]})):
            r=await inv.investigar(req,{},estado=s2)
        assert len(r["repos"])==1 and len(r["consultas"])==2
        await store.put_project({"id":"fixture","status":"trabajando","etapa_orquestacion":"investigacion","conexion":{"sesion":sid},"uso":ia.uso_nuevo(),"events":[],"requisitos":req,"estado_investigacion":s2})
        print("Quota interruption and resume preserve state and actual requests")
    asyncio.run(run())
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as c:
        p=store.get_project("fixture")
        assert p["status"]=="error" and p["investigacion_reintento"]
        base="/api/projects/fixture/investigation"
        assert c.post(base+"/retry",headers={"X-Sesion":"fixture_investigacion_0002"}).status_code==404
        with patch.object(o,"reintentar_investigacion",AsyncMock()) as retry:
            assert c.post(base+"/retry",headers=h).status_code==200
            retry.assert_awaited_once_with("fixture")
            assert c.post(base+"/retry",headers=h).status_code==409
        assert c.post(base+"/stop",headers=h).status_code==200 and p["investigacion_detener"]
        assert "estado_investigacion" not in c.get("/api/projects/fixture").json()
        print("Startup recovery, owner-only retry/stop, duplicate retry denied, checkpoint private")
