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
                "excluido":excluded,"licencia_veredicto":"aprobada","sugerida":True,
                "calificacion":{"estado":"evaluada","puntos":65},"stack_compatibilidad":{"estado":"compatible"},
                "evidencia_inspeccion":[{"id":"E1","repo":repo,"commit":sha*40,"ruta":"src/main.js","desde":1,"hasta":2}],
                "seguridad":{"estado":"sin_hallazgos","sha256_fuente":"e"*64,
                             "pruebas":[{"nombre":n,"estado":"ok"} for _,n in preflight.CONTROLES]}}
    rows=[c("a/base","a"),c("a/widget","b"),c("a/incompatible","c"),c("a/blocked","d",True)]
    rows[-1]["seguridad"]={"estado":"bloqueado","pruebas":[{"nombre":"Antivirus","estado":"bloqueado","amenaza_confirmada":True,"detalle":"ClamAV: malware/virus confirmado por el antivirus."}]}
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
        # Solo navegación externa o amenazas impiden elegir. Una pantalla
        # de acceso y la presencia de secretos ocultos no son malware.
        z=project("policy")
        z["candidatos"]=[
            {**c("a/login","1"),"calificacion":{"estado":"pendiente"},"sugerida":False,
             "evidencia_inspeccion":[{"posibles_credenciales":True}],
             "seguridad":{"estado":"con_avisos","pruebas":[{"nombre":"Trivy","estado":"aviso","detalle":"Posibles secretos"}]}},
            {**c("a/unknown","2"),"licencia":"NOASSERTION","licencia_veredicto":"excluida","excluido":True},
            {**c("a/other","3"),"url":"https://github.com/other/project"},
            {**c("a/mal","4"),"seguridad":{"estado":"bloqueado","pruebas":[{"nombre":"OpenSSF Malicious Packages","estado":"bloqueado","malware_confirmado":True}]}},
            {**c("a/site","5"),"seguridad":{"estado":"sin_hallazgos","destino_ui":"externo"}},
            {**c("a/error","6"),"seguridad":{"estado":"bloqueado","pruebas":[{"nombre":"Antivirus","estado":"bloqueado","detalle":"Defender: resultado de detecci?n o error; nombre de amenaza no verificable."}]}},
            {**c("a/pua","6b"),"seguridad":{"estado":"bloqueado","pruebas":[{"nombre":"Antivirus","estado":"bloqueado","detalle":"ClamAV: detecci?n PUA no confirmada como malware."}]}},
            {**c("a/virus","7"),"seguridad":{"estado":"bloqueado","pruebas":[{"nombre":"Antivirus","estado":"bloqueado","amenaza_confirmada":True,"detalle":"ClamAV: amenaza reportada por el antivirus."}]}},
            {**c("a/vuln","8"),"seguridad":{"estado":"bloqueado","pruebas":[{"nombre":"Trivy","estado":"bloqueado","detalle":"Vulnerabilidades altas/cr?ticas"}]}},
            {**c("a/guarddog","9"),"seguridad":{"estado":"con_avisos","pruebas":[{"nombre":"GuardDog","estado":"aviso","detalle":"Heur?stica"}]}},
            {**c("a/unavailable","a"),"seguridad":{"estado":"pendiente","pruebas":[]}},
            {**c("a/stack","b"),"stack_compatibilidad":{"estado":"incompatible","faltantes":["PostgreSQL"]}},
            {**c("a/low","c"),"puntos":0,"calificacion":{"estado":"evaluada","puntos":0}},
            {**c("a/gpl","d"),"licencia":"GPL-3.0-only","licencia_veredicto":"con_aviso","excluido":False},
            {**c("a/credentials","f"),"seguridad":{"estado":"con_avisos","pruebas":[{"nombre":"Secretos","estado":"aviso","detalle":"Credenciales expuestas; deben ocultarse."}]}},
            {**c("a/openssf-unclear","e"),"seguridad":{"estado":"bloqueado","pruebas":[{"nombre":"OpenSSF Malicious Packages","estado":"bloqueado","detalle":"Scanner result not conclusive"}]}}]
        store._db["projects"]["policy"]=z
        path="/api/projects/policy"
        public=client.get(path).json()["candidatos"]
        assert preflight._antivirus_malware_confirmado(["Win.Trojan.Agent-123"])
        assert preflight._antivirus_malware_confirmado(["Virus:Win32/Test"])
        assert not preflight._antivirus_malware_confirmado(["Win.PUA.Toolbar"])
        assert not preflight._antivirus_malware_confirmado(["Win.Adware.Bundle"])
        assert set(r["repo"] for r in public if r["bloqueo_seleccion"])=={"a/other","a/mal","a/virus","a/site"}
        for source in ("a/other","a/mal","a/virus","a/site"):
            assert client.put(path+"/selection",headers=h,json={"repos":["a/login",source]}).status_code==422
        valid=["a/login","a/error","a/unknown","a/pua","a/vuln","a/guarddog","a/unavailable","a/stack","a/low","a/gpl","a/credentials","a/openssf-unclear"]
        assert client.put(path+"/selection",headers=h,json={"repos":valid}).status_code==200
        assert client.post(path+"/orchestration",headers=h).status_code==200
        assert client.get(path).json()["seleccion"]==valid
        # Every manually selected, non-blocked source reaches the planning boundary,
        # including unknown-license and ambiguous-antivirus results.
        assert [x["repo"] for x in o.seleccionar(store.get_project("policy"),valid,preparar_plan=True)]==valid
        folder=Path(d)/"ui"
        folder.mkdir()
        page=folder/"login.tsx"
        page.write_text('<input type="password"><a href="/home">Home</a><link href="https://cdn.example/site.css">')
        assert preflight.destino_ui(folder) is None
        for text in ('<a href="https://example.org/">','<form action="//example.org/login">'):
            page.write_text(text)
            assert preflight.destino_ui(folder) is None,text
        page.write_text('window.location.href="https://example.org"')
        assert preflight.destino_ui(folder)=="externo"
        page.write_text('<meta http-equiv="refresh" content="0; url=https://example.org">')
        assert preflight.destino_ui(folder)=="externo"
        page.write_text('router.push("https://example.org/login")')
        assert preflight.destino_ui(folder)=="externo"
        page.write_text('<a href="https://github.com/a/login/issues">')
        assert preflight.destino_ui(folder) is None
        page.write_text('window.location.href="https://github.com/a/login/issues"')
        assert preflight.destino_ui(folder)=="a/login"
        for target,blocked in (("../inside",False),("../../outside",True)):
            data=io.BytesIO()
            with zipfile.ZipFile(data,"w") as archive:
                entry=zipfile.ZipInfo("root/folder/link")
                entry.external_attr=0o120777 << 16
                archive.writestr(entry,target)
            seg=asyncio.run(preflight.archivo(data.getvalue()))
            if blocked:
                assert seg["estado"]=="bloqueado"
            else:
                assert seg["estado"]!="bloqueado"
            assert bool(preflight.bloqueo_seleccion({"repo":"a/repo","seguridad":seg}))==blocked
        print("PASS UI credentials, manual selection, malware, virus, external URLs, symlinks, independent plan gates")
        assert put(["a/base","a/base"]).status_code==422
        # Selection count is determined by actual eligible sources, not a fixed quota.
        p3=project("p3")
        p3["candidatos"]=[c(f"a/repo{i}","a") for i in range(35)]
        p3["candidatos"].append({**c("a/pending","f"),"seguridad":{"estado":"pendiente"}})
        store._db["projects"]["p3"]=p3
        assert client.put("/api/projects/p3/selection",headers=h,json={"repos":["a/pending"]}).status_code==200
        many=[x["repo"] for x in reversed(p3["candidatos"])]
        with patch.object(orquestador,"construir",new=AsyncMock()) as build,patch.object(o.github,"descargar",new=AsyncMock()) as fetch:
            assert client.put("/api/projects/p3/selection",headers=h,json={"repos":many}).status_code==200
            assert client.get("/api/projects/p3").json()["seleccion"]==many
            assert client.post("/api/projects/p3/orchestration",headers=h).status_code==200
            build.assert_not_awaited()
            fetch.assert_not_awaited()
        print("36 candidates selected in exact user order, pending included, no installation or download")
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
