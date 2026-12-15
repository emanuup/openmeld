"""Real orchestration/checkpoints and file edits with simulated external transports."""
import asyncio,hashlib,io,json,os,sys,tempfile,zipfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
def archive(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for name,content in files.items():z.writestr("root/"+name,content)
    return b.getvalue()
with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import store,workspace,orquestador as o,orquestacion as plan,ensamblaje,ia
    from app.agentes import adaptador,tester
    from app.validacion import preflight,motor,sandbox,navegador
    pid="fixture-loop"
    host=archive({"package.json":'{"devDependencies":{"vite":"fixture"}}',"index.html":"<html><body><h1>Original</h1></body></html>","src/main.js":"const value = 1;","LICENSE":"MIT fixture"})
    widget=archive({"package.json":"{}","openmeld-component.json":'{"entry":"src/widget.js","tag":"fixture-widget"}',"src/widget.js":"customElements.define('fixture-widget',class extends HTMLElement {});","LICENSE":"MIT fixture"})
    seg={"estado":"sin_hallazgos","pruebas":[]}
    async def run():
        workspace.inicializar()
        cs=[]
        for i,(repo,sha,contenido) in enumerate([("fixture/base","a"*40,host),("fixture/widget","b"*40,widget)]):
            dest=Path(d)/f"evidence-{i}";preflight.extraer(contenido,dest)
            cs.append({"repo":repo,"commit":sha,"sha256":hashlib.sha256(contenido).hexdigest(),"licencia":"MIT","constructor":"Vite","seguridad":seg,"evidencia":ensamblaje.inspeccionar(dest)})
            workspace.original(pid,sha,contenido)
        assert not ensamblaje.contrato(cs)
        req={"nombre_negocio":"Base","funcionalidades":["mostrar widget"],"criterios_aceptacion":["mostrar widget"],"fuera_de_alcance":[]}
        pl={"version":"x"*16,"aprobado":True,"bloqueos":[],"componentes":cs,"tareas":plan.tareas(cs),"criterios":["mostrar widget"],"ciclos":3}
        await store.put_project({"id":pid,"status":"trabajando","etapa_orquestacion":"construccion","conexion":{"proveedor":"codex","modelo":"fixture","sesion":"fixture"},"categoria":"general","requisitos":req,"uso":ia.uso_nuevo(),"events":[],"correcciones":0,"plan_integracion":pl,
          "candidatos":[{"repo":"fixture/base","url":"https://github.com/fixture/base","estrellas":1,"ultimo_cambio":"2026-12-01","licencia":"MIT","constructor":"Vite"}]})
        calls=[]
        async def validate(repo,*args):
            calls.append((repo/"src/main.js").read_text())
            (repo/"mutated-by-build.txt").write_text("do not export")
            def r(id,state):return {"id":id,"nombre":id,"categoria":"Pruebas","herramienta":"fixture","estado":state,"detalle":state,"segundos":0}
            # First pause at safe validation boundary, then fail, then pass after correction.
            if len(calls)==1:await store.update(pid,pausa_solicitada=True)
            return [r(x,"fallo" if x=="build" and len(calls)==2 else "ok") for x in ("instalacion","build","humo","licencia")]
        async def structured(tarea,system,prompt,schema,max_tokens):
            if schema==adaptador.Plan:
                if "Corrige" in system:return adaptador.Plan(resumen="corregir",cambios=[adaptador.Cambio(archivo="src/main.js",buscar="const value = 1;",reemplazar="const value = 2;",motivo="fixture")])
                return adaptador.Plan(resumen="adaptar",cambios=[])
            if schema==tester.Informe:return tester.Informe(resumen="fixture",problemas=[])
            raise AssertionError(schema)
        async def integracion(*args):return {"id":"integracion","nombre":"integracion","categoria":"Pruebas","herramienta":"fixture","estado":"ok","detalle":"ok","segundos":0}
        with patch.object(preflight,"archivo",new=AsyncMock(return_value=seg)),patch.object(sandbox,"modo",return_value="docker"),patch.object(motor,"validar",new=AsyncMock(side_effect=validate)),patch.object(navegador,"probar_componentes",new=AsyncMock(side_effect=integracion)),patch.object(ia,"estructurado",side_effect=structured),patch.object(adaptador,"adaptar",wraps=adaptador.adaptar) as adaptar:
            await o.construir(pid,"fixture/base","http://127.0.0.1")
            p=store.get_project(pid)
            assert p["status"]=="pausado",p.get("error")
            assert p["checkpoint"]["version"]==pl["version"]
            assert not workspace.entrega(pid).exists()
            await store.update(pid,status="trabajando",pausa_solicitada=False)
            await o.construir(pid,"fixture/base","http://127.0.0.1")
            p=store.get_project(pid)
            assert p["status"]=="listo",p.get("error")
            assert adaptar.call_count==1 and p["correcciones"]==1 and len(calls)==3
            assert "value = 2" in calls[-1]
            with zipfile.ZipFile(workspace.entrega(pid)) as z:
                assert not any("mutated-by-build" in name for name in z.namelist())
                assert "value = 2" in z.read("repo/src/main.js").decode()
                assert any("PROVENANCE.md" in name for name in z.namelist())
            assert p["aceptacion"][0]["estado"]=="pendiente_revision"
        print("Orchestrator: pause, resume checkpoint, actual correction, validation gate and clean export verified with simulated scanner/build/provider")
    asyncio.run(run())
