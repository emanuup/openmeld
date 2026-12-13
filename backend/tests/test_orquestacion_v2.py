"""V2 orchestration contracts, real file changes and durable task state.
External model/build/scanner calls are simulated; browser has a separate test.
"""
import asyncio,hashlib,io,os,sys,tempfile,zipfile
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
    from app import store,workspace,orquestador as o,orquestacion as plan,orquestacion_v2 as v2,ensamblaje,ia
    from app.agentes import adaptador,tester
    from app.validacion import preflight,motor,sandbox,navegador
    pid="fixture-v2"
    original=archive({"package.json":'{"devDependencies":{"vite":"fixture"}}',
        "index.html":"<html><body><h1>Original</h1></body></html>",
        "src/main.js":"const value = 1;","LICENSE":"MIT fixture"})
    seg={"estado":"sin_hallazgos","pruebas":[]}
    criterio="Mostrar el título Bienvenido"
    async def run():
        workspace.inicializar()
        dest=Path(d)/"evidence"
        preflight.extraer(original,dest)
        c={"repo":"fixture/base","commit":"a"*40,"sha256":hashlib.sha256(original).hexdigest(),
           "licencia":"MIT","constructor":"Vite","seguridad":seg,"evidencia":ensamblaje.inspeccionar(dest)}
        workspace.original(pid,c["commit"],original)
        roles={r:{"proveedor":"codex","modelo":"fixture"} for r in plan.ROLES}
        cobertura=[{"requisito":criterio,"repos":["fixture/base"],"enfoque":"Cambiar encabezado",
                   "archivos":["index.html"],"comprobacion":{"tipo":"texto_visible","texto":"Bienvenido"}}]
        for bad in ("../secret.txt","src/openmeld-components/widget.js","package.json"):
            try:v2.construir_historias([criterio],[{**cobertura[0],"archivos":[bad]}],[c],roles)
            except ValueError:pass
            else:raise AssertionError(bad)
        historias=v2.construir_historias([criterio,"Persistir datos"],cobertura,[c],roles)
        assert len(historias)==2 and historias[1]["depende"]==["H001"]
        req={"nombre_negocio":"Base","funcionalidades":[criterio,"Persistir datos"],"criterios_aceptacion":[criterio,"Persistir datos"],"fuera_de_alcance":[]}
        pl={"esquema":2,"version":"v"*16,"aprobado":True,"bloqueos":[],"componentes":[c],"tareas":plan.tareas([c]),
            "criterios":req["criterios_aceptacion"],"ciclos":3,"historias":historias,"roles":roles}
        estricta="--entrega-estricta" in sys.argv
        if estricta:pl["metodologia_pruebas"]="tester-v2"
        await store.put_project({"id":pid,"status":"trabajando","etapa_orquestacion":"construccion",
            "conexion":{"proveedor":"codex","modelo":"fixture","sesion":"fixture"},"categoria":"general",
            "requisitos":req,"uso":ia.uso_nuevo(),"events":[],"correcciones":0,"plan_integracion":pl,
            "candidatos":[{"repo":"fixture/base","url":"https://github.com/fixture/base","estrellas":1,
                "ultimo_cambio":"2026-12-01","licencia":"MIT","constructor":"Vite"}]})
        calls=[]
        async def structured(tarea,system,prompt,schema,max_tokens):
            calls.append(tarea)
            if schema==adaptador.Plan:
                n=calls.count("adaptacion")
                texto="Incorrecto" if n==1 else "Bienvenido"
                buscar="Original" if n<=2 else "<h1>Bienvenido</h1>"
                reemplazar=texto if n<=2 else "<h1>Bienvenido</h1><p>Confirmado</p>"
                return adaptador.Plan(resumen="cambiar título",cambios=[adaptador.Cambio(archivo="index.html",buscar=buscar,reemplazar=reemplazar,motivo="fixture")])
            if schema==v2.Revision:
                assert tarea=="pruebas"
                if calls.count("pruebas")==1:return v2.Revision(decision="solicitar_cambios",evidencia="El texto no coincide.")
                return v2.Revision(decision="aprobar",evidencia="El cambio coincide con el título requerido.")
            if schema==tester.Informe:return tester.Informe(resumen="fixture",problemas=[])
            raise AssertionError(schema)
        builds=[]
        async def validate(repo,*args):
            html=(repo/"index.html").read_text()
            assert "Bienvenido" in html and "Incorrecto" not in html
            builds.append(html)
            (repo/"mutado.txt").write_text("no exportar")
            if len(builds)==1:await store.update(pid,pausa_solicitada=True)
            return [{"id":x,"nombre":x,"categoria":"Pruebas","herramienta":"fixture","estado":"ok","detalle":"ok","segundos":0} for x in ("instalacion","build","humo","licencia")]
        async def comprobar(url,hs):
            return [{"criterio":h["criterio"],"estado":("fallida" if len(builds)==2 else "verificada") if h["comprobacion"] else "pendiente_revision","evidencia":"fixture: falta confirmación visible" if len(builds)==2 else "fixture"} for h in hs]
        from app.agentes import tester_e2e, tester_autonomo
        from app.validacion import interacciones
        async def comprobar_nuevo(url,hs,datos,pausa,progreso,guardar,trace_dir):
            rs=await comprobar(url,hs)
            if not hs[0].get("suite_e2e"):
                contenido={"criterio":criterio,"escenarios":[{"id":"titulo","objetivo":"Mostrar titulo","resultado":"Bienvenido","modo":"visual"}],"casos":[{"escenario":"titulo","pasos":[interacciones.Paso(accion="visible",rol="heading",nombre="Bienvenido").model_dump()]}],"revision":{"suficiente":True,"escenarios_cubiertos":["titulo"],"motivo":"Literal"}}
                await guardar(hs[0],{"id":tester_autonomo.firma(contenido),**contenido})
            if rs[0]["estado"]=="verificada":
                rs[0]["e2e"]={"suite":hs[0]["suite_e2e"]["id"],"casos":[{"escenario":"titulo","estado":"ok","pasos":[{"paso":1,"accion":"visible","nombre":"Bienvenido","estado":"ok"}]}]}
            await progreso(rs)
            return rs
        with patch.object(tester_e2e,"probar",side_effect=comprobar_nuevo),patch.object(preflight,"archivo",new=AsyncMock(return_value=seg)),patch.object(sandbox,"modo",return_value="docker"),patch.object(motor,"validar",new=AsyncMock(side_effect=validate)),patch.object(navegador,"probar_historias",new=AsyncMock(side_effect=comprobar)),patch.object(ia,"estructurado",side_effect=structured):
            await o.construir(pid,"fixture/base","http://127.0.0.1")
            p=store.get_project(pid)
            assert p["status"]=="pausado",p.get("error")
            assert p["plan_integracion"]["historias"][0]["intentos"]==2
            assert p["plan_integracion"]["historias"][0]["estado"]=="revisada"
            assert p["checkpoint"]["directorio"].startswith("checkpoint-")
            assert not workspace.entrega(pid).exists()
            await store.update(pid,status="trabajando",pausa_solicitada=False)
            await o.construir(pid,"fixture/base","http://127.0.0.1")
            p=store.get_project(pid)
            assert p["status"]==("error" if estricta else "listo"),p.get("error")
            if estricta:
                assert not p.get("vista_previa") and not p.get("version_entrega") and not p.get("runtime_version")
                assert "La entrega no está lista" in p["error"]
            assert p["resultado_funcional"]=="revision"
            assert calls.count("adaptacion")==3 and len(builds)==3
            assert "Confirmado" in builds[-1]
            assert p["plan_integracion"]["historias"][0]["estado"]=="verificada"
            assert p["plan_integracion"]["historias"][1]["estado"]=="pendiente_revision"
            assert not workspace.entrega(pid).exists()
            assert not (workspace.proyecto(pid)/"repo"/"mutado.txt").exists()
        print("V2: exact scope, rejected change corrected, checkpoint resume, no duplicate edits, functional retry, partial delivery gate OK")
    asyncio.run(run())
