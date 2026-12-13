"""Exercise the skills-guided construction loop and real file writes with simulated IA/build."""
import asyncio, hashlib, io, json, os, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import store, workspace, orquestador as o, orquestacion as plan, orquestacion_v2 as v2, ensamblaje, ia
    from app.agentes import construccion_autonoma as ca, metodologias as m, tester
    from app.validacion import preflight,motor,sandbox,navegador

    b=io.BytesIO()
    files={"package.json":'{"devDependencies":{"vite":"fixture"}}',
           "index.html":"<html><body><h1>Original</h1></body></html>",
           "src/main.js":"const value = 1;","src/style.css":"body { color: black; }","LICENSE":"MIT fixture"}
    with zipfile.ZipFile(b,"w") as z:
        for name,value in files.items():z.writestr("root/"+name,value)
    original=b.getvalue()
    seg={"estado":"sin_hallazgos","pruebas":[]}
    criterio="Mostrar el título Bienvenido"
    nuevo="src/widgets/hello.js"

    async def run():
        workspace.inicializar()
        dest=Path(d)/"source"
        preflight.extraer(original,dest)
        c={"repo":"fixture/base","commit":"a"*40,"sha256":hashlib.sha256(original).hexdigest(),
           "licencia":"MIT","constructor":"Vite","seguridad":seg,"evidencia":ensamblaje.inspeccionar(dest)}
        b2=io.BytesIO()
        with zipfile.ZipFile(b2,"w") as z:
            for name,value in {"package.json":'{"name":"ordinary-source"}',"LICENSE":"MIT ordinary fixture","src/ordinary.js":"export const hello = 'TEMP';"}.items():z.writestr("ordinary/"+name,value)
        complemento=b2.getvalue()
        dest2=Path(d)/"source2";preflight.extraer(complemento,dest2)
        c2={"repo":"fixture/ordinary","commit":"b"*40,"sha256":hashlib.sha256(complemento).hexdigest(),"licencia":"MIT","constructor":None,"seguridad":seg,"evidencia":ensamblaje.inspeccionar(dest2),"estrategia":"fuente"}
        assert ensamblaje.contrato([c,c2])
        assert not ensamblaje.contrato([c,c2],permitir_fuentes=True)
        assert ensamblaje.contrato([c,{**c2,"seguridad":{"estado":"bloqueado"}}],permitir_fuentes=True)
        assert ensamblaje.contrato([c,{**c2,"licencia":"GPL-3.0"}],permitir_fuentes=True)
        roles={r:{"proveedor":"codex","modelo":"fixture"} for r in plan.ROLES}
        cobertura={"requisito":criterio,"repos":[c["repo"],c2["repo"]],"enfoque":"Componente y título",
            "archivos":["index.html","src/style.css"],"nuevos":[nuevo],
            "comprobacion":{"tipo":"texto_visible","texto":"Bienvenido"}}
        for bad in ("../evil.js","package.json","src/OpenMeld-Components/x.js","src/CON.js","src/style.css","src/secrets.js"):
            try:v2.construir_historias([criterio],[{**cobertura,"nuevos":[bad]}],[c,c2],roles)
            except ValueError:pass
            else:raise AssertionError(bad)
        hs=v2.construir_historias([criterio],[cobertura],[c,c2],roles,dependencias={criterio:[]})
        hs[0]["metodologia"]=m.VERSION
        pid="fixture-construccion-autonoma"
        workspace.original(pid,c["commit"],original)
        workspace.original(pid,c2["commit"],complemento)
        req={"nombre_negocio":"Base","funcionalidades":[criterio],"criterios_aceptacion":[criterio],"fuera_de_alcance":[]}
        pl={"esquema":2,"version":"w"*16,"aprobado":True,"bloqueos":[],"componentes":[c,c2],"tareas":plan.tareas([c,c2]),
            "criterios":[criterio],"ciclos":None,"historias":hs,"roles":roles,"metodologia":m.VERSION,"metodologia_pruebas":"tester-v2"}
        await store.put_project({"id":pid,"status":"trabajando","etapa_orquestacion":"construccion",
            "conexion":{"proveedor":"codex","modelo":"fixture","sesion":"fixture"},"categoria":"general",
            "requisitos":req,"uso":ia.uso_nuevo(),"events":[],"correcciones":0,"plan_integracion":pl,
            "candidatos":[{"repo":c["repo"],"url":"https://github.com/fixture/base","estrellas":1,
            "ultimo_cambio":"2026-12-01","licencia":"MIT","constructor":"Vite"}]})
        commands=iter([
            {"accion":"listar"},
            {"accion":"crear","archivo":"package.json","reemplazar":"invalid","motivo":"fixture"},
            {"accion":"listar_fuente","repo":"fixture/ordinary"},
            {"accion":"leer_fuente","repo":"fixture/ordinary","archivo":"src/ordinary.js"},
            {"accion":"crear","archivo":nuevo,"reemplazar":"export const hello = 'TEMP';","motivo":"Crear componente"},
            {"accion":"leer","archivo":"index.html"},
            {"accion":"editar","archivo":"index.html","buscar":"Original","reemplazar":"Bienvenido","motivo":"Título"},
            {"accion":"leer","archivo":"src/style.css"},
            {"accion":"editar","archivo":"src/style.css","buscar":"color: black","reemplazar":"background: white; color: black","motivo":"Diseño"},
            {"accion":"finalizar","motivo":"Cambios listos para pruebas"},
            {"accion":"leer","archivo":nuevo},
            {"accion":"editar","archivo":nuevo,"buscar":"TEMP","reemplazar":"FINAL","motivo":"Corregir compilación"},
            {"accion":"finalizar","motivo":"Corregido, volver a comprobar"},
            {"accion":"leer","archivo":nuevo},
            {"accion":"editar","archivo":nuevo,"buscar":"FINAL","reemplazar":"LISTO","motivo":"Corregir hallazgo reproducido"},
            {"accion":"finalizar","motivo":"Regresión corregida"},
        ])
        builds=[]; reviewers=0; diagn=0; actions=0
        async def structured(tarea,system,prompt,schema,max_tokens):
            nonlocal reviewers,diagn,actions
            if schema==tester.Informe:return schema(resumen="fixture",problemas=[])
            ctx=json.loads(prompt)
            if schema==ca.Accion:
                assert "Sub-Agent Orchestrator + OpenCode Ralph" in system
                actions+=1
                cmd=next(commands)
                if actions==3:assert "alcance aprobado" in ctx["ultimo_resultado"]["error"]
                if actions==5:cmd["referencias_fuente"]=[ctx["ultimo_resultado"]["referencia"]]
                if cmd["accion"]=="editar":cmd["referencia"]=ctx["ultimo_resultado"]["referencia"]
                if actions==11:assert "fixture compile failure" in ctx["revision_anterior"]["evidencia"]
                if actions==14:assert "Regresion reproducible" in ctx["revision_anterior"]["evidencia"]
                return schema.model_validate(cmd)
            if schema==v2.Revision:
                assert "Sub-Agent Orchestrator" in system and tarea=="pruebas"
                reviewers+=1
                return schema(decision="aprobar",evidencia="Revisión del fragmento fixture")
            if schema==ca.Diagnostico:
                assert "Orchestration Workflow" in system and tarea=="orquestacion"
                assert ctx["fallos"][0]["id"]=="build"
                diagn+=1
                return schema(historia="H001",motivo="Corregir el componente fixture")
            if schema==tester.Informe:return schema(resumen="fixture",problemas=[])
            raise AssertionError(schema)
        async def validate(repo,*args,**kwargs):
            assert (repo/"package.json").read_text()==files["package.json"]
            assert "Bienvenido" in (repo/"index.html").read_text()
            assert "background: white" in (repo/"src/style.css").read_text()
            contenido=(repo/nuevo).read_text()
            builds.append(contenido)
            (repo/"mutado.txt").write_text("no exportar")
            return [{"id":x,"nombre":x,"categoria":"Pruebas","herramienta":"fixture","estado":"fallo" if x=="build" and "TEMP" in contenido else "ok",
                      "detalle":"fixture compile failure" if x=="build" and "TEMP" in contenido else "ok","segundos":0}
                    for x in ("instalacion","build","humo","licencia")]
        from app.agentes import tester_e2e, tester_autonomo
        from app.validacion import interacciones
        llamadas_tester=[]
        async def aceptar(url,historias,datos,pausa,progreso,guardar,trace_dir):
            llamadas_tester.append(True)
            assert not await pausa()
            resultados=[{"criterio":h["criterio"],"estado":"verificada","evidencia":"fixture","exploracion":{"estado":"explorada","detalle":"fixture","pasos":[{"accion":"visible","nombre":"Bienvenido","estado":"ok"}]}} for h in historias]
            if len(llamadas_tester)==1:
                assert not historias[0].get("regresiones_exploratorias")
                contenido={"criterio":criterio,"escenarios":[{"id":"titulo","objetivo":"Mostrar título","resultado":"Bienvenido visible","modo":"visual"}],"casos":[{"escenario":"titulo","pasos":[interacciones.Paso(accion="visible",rol="heading",nombre="Bienvenido").model_dump()]}],"revision":{"suficiente":True,"escenarios_cubiertos":["titulo"],"motivo":"Criterio visual literal"}}
                suite={"id":tester_autonomo.firma(contenido),**contenido}
                await guardar(historias[0],suite)
                caso={"id":"fixture-regresion","motivo":"fixture","pasos":[{"accion":"ausente","rol":"texto","nombre":"Bienvenido","valor":""},{"accion":"pulsar","rol":"button","nombre":"Mostrar","valor":""},{"accion":"visible","rol":"texto","nombre":"Bienvenido","valor":""}]}
                resultados[0].update(estado="fallida",evidencia="Regresion reproducible fixture",nuevo_caso=caso)
            else:
                assert historias[0]["regresiones_exploratorias"][0]["id"]=="fixture-regresion"
                assert "LISTO" in builds[-1]
                suite=historias[0]["suite_e2e"]
                if "--sin-evidencia" not in sys.argv:
                    resultados[0]["e2e"]={"suite":suite["id"],"casos":[{"escenario":"titulo","estado":"ok","pasos":[{"paso":1,"accion":"visible","nombre":"Bienvenido","estado":"ok"}]}]}
                resultados[0]["regresiones"]=[{"caso":c,"estado":"ok","pasos":[{"paso":n,"accion":s["accion"],"nombre":s["nombre"],"estado":"ok"} for n,s in enumerate(c["pasos"],1)]} for c in historias[0]["regresiones_exploratorias"]]
            await progreso(resultados)
            return resultados
        with patch.object(preflight,"archivo",new=AsyncMock(return_value=seg)),patch.object(sandbox,"modo",return_value="docker"),patch.object(motor,"validar",side_effect=validate),patch.object(tester_e2e,"probar",side_effect=aceptar),patch.object(ia,"estructurado",side_effect=structured):
            await o.construir(pid,c["repo"],"http://127.0.0.1")
        p=store.get_project(pid)
        if "--sin-evidencia" in sys.argv:
            assert p["status"]=="error" and p["resultado_funcional"]=="revision",p
            assert p["aceptacion"][0]["estado"]=="pendiente_revision"
            assert not p.get("vista_previa") and not p.get("version_entrega") and not workspace.entrega(pid).exists()
            print("E2E final gate: claimed verification without frozen-suite execution cannot produce delivery.")
            return
        assert p["status"]=="listo",p.get("error")
        assert p["plan_integracion"]["metodologia_pruebas"]=="tester-v3"
        assert p["plan_integracion"]["historias"][0]["suite_e2e"]["id"]==p["aceptacion"][0]["e2e"]["suite"]
        assert len(builds)==3 and "TEMP" in builds[0] and "FINAL" in builds[1] and "LISTO" in builds[2]
        assert reviewers==5 and diagn==1
        assert len(llamadas_tester)==2 and p["aceptacion"][0]["exploracion"]["estado"]=="explorada"
        assert p["plan_integracion"]["historias"][0]["regresiones_exploratorias"][0]["id"]=="fixture-regresion"
        assert p["plan_integracion"]["historias"][0]["creados"]==[nuevo]
        assert p["plan_integracion"]["historias"][0]["estado"]=="verificada"
        assert (workspace.proyecto(pid)/"repo"/nuevo).is_file()
        assert not (workspace.proyecto(pid)/"repo"/"mutado.txt").exists()
        assert p["plan_integracion"]["historias"][0]["fuentes_reutilizadas"][0]["repo"]==c2["repo"]
        assert not p["ejecucion_informe"]["fuentes_sin_evidencia"]
        assert not (workspace.proyecto(pid)/"repo"/"src/ordinary.js").exists()
        assert list((workspace.proyecto(pid)/"repo"/"openmeld-docs"/"fuentes-consultadas").rglob("PROVENANCE.md"))
        # Security/installation failures must never be delegated as ordinary build repairs.
        with patch.object(ia,"estructurado",side_effect=AssertionError("no model")):
            for bad in ("instalacion","licencia","guarddog_deps","npm_audit","integracion"):
                assert await ca.diagnosticar(pl,[{"id":"instalacion","estado":"ok"},{"id":"licencia","estado":"ok"},{"id":bad,"estado":"fallo","detalle":"fixture"}]) is None
        print("Skills-guided role prompts, authorized new file, styling, forbidden path, build diagnosis/retry, real writes, checkpoints and fail-closed security OK")
    asyncio.run(run())

