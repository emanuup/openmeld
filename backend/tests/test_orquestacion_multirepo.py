"""API and assembly contract, controlled fixture, no provider calls or external execution."""
import asyncio, io, json, os, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def zip_repo(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for k,v in files.items():z.writestr("root/"+k,v)
    return b.getvalue()

with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app.main import app
    from app import store, workspace, orquestacion as o, ensamblaje as e, orquestador, ia
    from app.agentes import planificador
    from app.validacion import preflight
    from pydantic import BaseModel
    sid="sesion_fixture_00000001"
    h={"X-Sesion":sid}
    host=zip_repo({"package.json":json.dumps({"devDependencies":{"vite":"1"}}),"index.html":"<html><body><h1>Base</h1></body></html>","LICENSE":"MIT fixture"})
    mod=zip_repo({"package.json":"{}","openmeld-component.json":json.dumps({"entry":"src/widget.js","tag":"fixture-widget"}),"src/widget.js":"customElements.define('fixture-widget', class extends HTMLElement { connectedCallback(){this.textContent='Componente integrado'} });","LICENSE":"MIT fixture"})
    bad=zip_repo({"package.json":"{}","LICENSE":"MIT fixture","src/widget.js":"// no contract"})
    archives={"a/base":host,"a/widget":mod,"a/incompatible":bad}
    def c(repo,sha,excluded=False):
        return {"repo":repo,"commit":sha*40,"licencia":"MIT","constructor":"Vite","rama":"main",
                "excluido":excluded,"seguridad":{"estado":"sin_hallazgos"}}
    rows=[c("a/base","a"),c("a/widget","b"),c("a/incompatible","c"),c("a/blocked","d",True)]
    def project(pid):
        return {"id":pid,"descripcion":"Base y componente web","status":"esperando_aprobacion","categoria":"general",
                "conexion":{"sesion":sid,"proveedor":"codex","modelo":"fixture","revision":"fixture-revision"},
                "requisitos":{"nombre_negocio":"Base","funcionalidades":["mostrar componente"],"criterios_aceptacion":["mostrar componente"]},
                "uso":ia.uso_nuevo(),"events":[],"candidatos":rows}
    report={"estado":"sin_hallazgos","pruebas":[],"stack":[],"autenticacion":{}}
    proposal=planificador.Propuesta(resumen="Reutilizar base y componente",cobertura=[planificador.Cobertura(requisito="mostrar componente",repos=["a/base"],enfoque="Montaje")])
    coord=planificador.Coordinacion(resumen="Plan listo",riesgos=[],dependencias={"mostrar componente":[]})
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
        store._db["projects"]["p1"]=project("p1")
        store._db["projects"]["p2"]=project("p2")
        def put(repos,headers=h):return client.put("/api/projects/p1/selection",json={"repos":repos},headers=headers)
        assert put(["a/base"],{"X-Sesion":"sesion_fixture_00000002"}).status_code==404
        assert put(["a/blocked"]).status_code==422
        assert put(["a/no"]).status_code==422
        assert put(["a/base","a/base"]).status_code==422
        # Selection count is determined by actual eligible sources, not a fixed quota.
        p3=project("p3")
        p3["candidatos"]=[c(f"a/repo{i}","a") for i in range(35)]
        p3["candidatos"][0]["seguridad"]={"estado":"pendiente"}
        store._db["projects"]["p3"]=p3
        many=[x["repo"] for x in reversed(p3["candidatos"])]
        with patch.object(orquestador,"construir",new=AsyncMock()) as build,patch.object(o.github,"descargar",new=AsyncMock()) as fetch:
            assert client.put("/api/projects/p3/selection",headers=h,json={"repos":many}).status_code==200
            assert client.get("/api/projects/p3").json()["seleccion"]==many
            assert client.post("/api/projects/p3/orchestration",headers=h).status_code==200
            build.assert_not_awaited()
            fetch.assert_not_awaited()
        print("35 candidates selected in exact user order, including pending for review, no installation or download")
        assert put(["a/base","a/widget"]).status_code==200
        assert client.get("/api/projects/p1").json()["seleccion"]==["a/base","a/widget"]
        assert client.post("/api/projects/p1/orchestration",headers=h).status_code==200
        assert client.post("/api/projects/p1/confirm-plan",headers=h,json={"version":"x"*16}).status_code==409
        async def download(repo,sha):return archives[repo]
        with patch.object(o.github,"descargar",new=AsyncMock(side_effect=download)),patch.object(preflight,"revisar",new=AsyncMock(return_value=report)),patch.object(planificador,"proponer",new=AsyncMock(return_value=proposal)),patch.object(planificador,"coordinar",new=AsyncMock(return_value=coord)):
            assert client.post("/api/projects/p1/plan",headers=h,json={}).status_code==200
            p=store.get_project("p1");plan=p["plan_integracion"]
            assert p["status"]=="orquestacion" and not plan["aprobado"] and not plan["bloqueos"],p
            assert len(plan["componentes"])==2 and len(plan["tareas"])==5
            assert (workspace.proyecto("p1")/"documentacion"/"AGENTS.md").exists()
            # Real source assembly without executing downloaded code.
            root=Path(d)/"test-host"
            preflight.extraer(host,root)
            tags,changes=e.integrar(root,[(plan["componentes"][1],mod)])
            assert tags==["fixture-widget"] and changes[0]["aplicado"]
            assert "<fixture-widget>" in (root/"index.html").read_text()
            assert (root/"src/openmeld-components/1/LICENSE").exists()
            assert o.fuente("p1",plan["componentes"][1])==mod
            assert client.post("/api/projects/p1/confirm-plan",headers=h,json={"version":"x"*16}).status_code==409
            with patch.object(orquestador,"construir",new=AsyncMock()) as build:
                assert client.post("/api/projects/p1/confirm-plan",headers=h,json={"version":plan["version"]}).status_code==200
                build.assert_awaited_once()
                assert client.post("/api/projects/p1/confirm-plan",headers=h,json={"version":plan["version"]}).status_code==409
                assert client.post("/api/projects/p1/pause",headers=h,json={}).status_code==200
                assert store.get_project("p1")["pausa_solicitada"]
                store.get_project("p1")["status"]="pausado"
                assert client.post("/api/projects/p1/resume",headers=h,json={}).status_code==200
                assert build.await_count==2
            assert client.put("/api/projects/p2/selection",headers=h,json={"repos":["a/base","a/incompatible"]}).status_code==200
            assert client.post("/api/projects/p2/plan",headers=h,json={}).status_code==200
            p2=store.get_project("p2");p2plan=p2["plan_integracion"]
            assert not p2plan["bloqueos"] and p2plan["componentes"][1]["estrategia"]=="fuente"
            assert not p2plan["aprobado"]
            with patch.object(orquestador,"construir",new=AsyncMock()) as build:
                assert client.post("/api/projects/p2/confirm-plan",headers=h,json={"version":p2plan["version"]}).status_code==200
                build.assert_awaited_once()
            # Read-only reuse does not exempt a source from its actual security review.
            store._db["projects"]["p4"]=project("p4")
            assert client.put("/api/projects/p4/selection",headers=h,json={"repos":["a/base","a/incompatible"]}).status_code==200
            with patch.object(preflight,"revisar",new=AsyncMock(side_effect=[report,{**report,"estado":"bloqueado"}])):
                assert client.post("/api/projects/p4/plan",headers=h,json={}).status_code==200
            p4plan=store.get_project("p4")["plan_integracion"]
            assert p4plan["bloqueos"]
            assert client.post("/api/projects/p4/confirm-plan",headers=h,json={"version":p4plan["version"]}).status_code==422
        try:o.validar_grafo([{"id":"a","depende":["b"]},{"id":"b","depende":["a"]}])
        except ValueError:pass
        else:raise AssertionError("cycle not rejected")
    # Verify real dispatch wrapper, mocked transport, exact role/provider/model and shared usage.
    class R(BaseModel):ok:bool
    calls=[]
    async def transport(c,tarea,system,prompt,schema,max_tokens):
        calls.append((c["proveedor"],c["modelo"],tarea))
        ia._uso.get()["entrada"]+=1
        ia._uso.get()["llamadas"]+=1
        await asyncio.sleep(.01)
        return R(ok=True)
    async def routing():
        uso=ia.uso_nuevo()
        cfg={"proveedor":"codex","modelo":"base","roles":{"planificador":{"proveedor":"api-openai","modelo":"planner"},"validador":{"proveedor":"local-ollama","modelo":"test"}}}
        with patch.object(ia,"_estructurado",side_effect=transport),ia.conexion(cfg),ia.presupuesto(uso):
            await asyncio.gather(*(ia.estructurado(t,"","",R) for t in ("planificacion","orquestacion","adaptacion","pruebas")))
        assert calls==[("api-openai","planner","planificacion"),("codex","base","orquestacion"),("codex","base","adaptacion"),("local-ollama","test","pruebas")]
        assert uso["llamadas"]==4 and all(c["llamadas"]==1 for c in uso["por_rol"].values())
    asyncio.run(routing())
    print("Selection, session, plan version, source pinning, real module assembly, pause/resume API, blocked integration, role routing OK")
