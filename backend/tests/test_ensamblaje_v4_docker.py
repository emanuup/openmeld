"""Controlled V4 model/scanner fixture; real product execution, Docker and Chromium.

Three ordinary sources (base + two donors, no special component manifest).
The donor dependency closure is traced, the engine produces the reviewed edits,
and a clean extraction of its actual ZIP is rebuilt and exercised independently.
No native AI calls, no external source execution on the host.
"""
import asyncio
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_ensamblaje_v4 import FILES, archive


async def run(tmp, mini=False):
    from app import store, workspace, orquestador as o, orquestacion, ensamblaje, ia, orquestacion_v2 as v2, runtime_local, entrega_local, trasplante as tr
    from app.agentes import ensamblaje_v4 as v4, constructor_universal as u, tester, tester_e2e as e2e, tester_autonomo as explorer
    from app.validacion import preflight, sandbox, motor, interacciones, preview_reiniciable
    from playwright.async_api import async_playwright, expect

    sandbox.IMAGEN = runtime_local.imagen()
    workspace.inicializar()
    pid = "fixture-miniswe-donors" if mini else "fixture-v4-ordinary-donors"
    sid = "sesion_fixture_v4_00001"
    version = "v"*16
    seg = {"estado": "sin_hallazgos", "pruebas": []}
    data_contract = {"perfil":"registro-local-v1","colecciones":{"precio":{"campos":{"valor":"numero"},"inicial":{"valor":10}}}}
    files = [dict(f) for f in FILES]
    files[0].update({
        "package.json": json.dumps({"name":"fixture-v4","version":"1.0.0","type":"module","scripts":{"build":"vite build"},"devDependencies":{"vite":"6.4.6"}}),
        "index.html": '<!doctype html><html><body><main><h1>Mi panel</h1><button id="calculate">Calcular</button><p id="value">Sin calcular</p></main><script type="module" src="/src/main.js"></script></body></html>',
        "openmeld-data.json": json.dumps(data_contract)})
    if mini:files[0].pop("openmeld-data.json")
    for i, f in enumerate(files[1:], 1):
        f["package.json"] = json.dumps({"name":"fixture-donor-"+str(i),"version":"1.0.0","type":"module"})
    cs, roots, archives = [], {}, []
    server=serving=sock=None
    origin="http://127.0.0.1:8000"
    try:
        if mini:
            import socket, uvicorn
            from app.main import app
            sock=socket.socket();sock.bind(("127.0.0.1",0));sock.listen(128)
            origin=f"http://127.0.0.1:{sock.getsockname()[1]}"
            os.environ["API_URL"]=origin
            server=uvicorn.Server(uvicorn.Config(app,log_level="error",access_log=False,lifespan="off"))
            serving=asyncio.create_task(server.serve(sockets=[sock]))
            while not server.started:
                if serving.done():raise RuntimeError("Local preview did not start")
                await asyncio.sleep(.1)
        for i, (repo, f) in enumerate(zip(("fixture/base","fixture/math","fixture/format"), files)):
            raiz = tmp / ("source-" + str(i))
            preflight.extraer(archive(f), raiz)
            if i == 0:
                result = await sandbox.ejecutar(["npm","install","--package-lock-only","--ignore-scripts","--no-audit","--no-fund","--fetch-retries=0"],raiz,timeout=90,red=True)
                assert result["codigo"] == 0, result["salida"]
                f["package-lock.json"] = (raiz/"package-lock.json").read_text(encoding="utf-8")
            raw = archive(f)
            commit = str(i+1)*40
            workspace.original(pid, commit, raw)
            roots[repo] = raiz
            archives.append(raw)
            cs.append({"repo":repo,"commit":commit,"sha256":hashlib.sha256(raw).hexdigest(),"licencia":"MIT",
                       "constructor":"Vite" if i==0 else None, "seguridad":seg,
                       "estrategia":"base" if i==0 else "fuente","evidencia":ensamblaje.inspeccionar(raiz)})
        assert not ensamblaje.contrato(cs,permitir_fuentes=True)
        assert all(c["evidencia"]["componente"] is None for c in cs)
        criterion = "Al pulsar Calcular se muestra el total redondeado y formateado de 10 como Total: 12.50"
        roles = {r:{"proveedor":"codex","modelo":"fixture"} for r in orquestacion.ROLES}
        req = {"nombre_negocio":"Mi panel","funcionalidades":[criterion],"criterios_aceptacion":[criterion],"fuera_de_alcance":[]}
        refs = [{"repo":c["repo"],"commit":c["commit"],"ruta":r,"id":"P"+str(i)}
                for i,(c,r) in enumerate(zip(cs,("src/main.js","src/total.js","src/format.js")))]
        cobertura = {"requisito":criterion,"repos":[c["repo"] for c in cs],"enfoque":"Conectar exports de dos donantes",
                     "archivos":["src/main.js"],"nuevos":["src/total.js","src/round.js","src/format.js"],
                     "delta_propio":"Conectar funciones y boton existente", "evidencias_reuso":refs,
                     "comprobacion":{"tipo":"boton_y_texto","boton":"Calcular","texto":"Total: 12.50"}}
        cobertura["trasplante"] = tr.contrato_criterio(cobertura,{c["repo"]:c for c in cs},roots,cs[0]["repo"])
        hs = v2.construir_historias([criterion],[cobertura],cs,roles)
        hs[0].update(metodologia="skills-v1",spari=True)
        plan = {"esquema":2,"version":version,"aprobado":True,"bloqueos":[],"componentes":cs,
                "tareas":orquestacion.tareas(cs),"criterios":[criterion],"ciclos":3,"historias":hs,"roles":roles,
                "metodologia":"skills-v1","metodologia_pruebas":"tester-v3",
                "trasplante_version":tr.VERSION,"trasplante_revision":tr.REVISION,
                "propuesta":{"orquestacion_v3":{"version":"fixture-v3"}},
                "runtime":{"perfil":"registro-local-v1","imagen":sandbox.IMAGEN,"contrato":data_contract}}
        if mini:
            # Actual base-only dependency preparation; controlled scanners as in original fixture.
            from app import orquestacion_v3 as v3
            with patch.object(preflight,"antivirus",new=AsyncMock(return_value={"estado":"ok","detalle":"scanner fixture"})):
                prep=await v3.preparar_dependencias({"resumen":"Fixture","infraestructura":None},cs,
                    lambda c:archives[cs.index(c)],None,None,{},estatico=True)
            assert not prep["bloqueos"],prep["bloqueos"]
            plan["runtime"]=None
            plan["imagen_build"]=prep["imagen_build"]
            plan["propuesta"]={**prep["propuesta"],"preparacion":prep["preparacion"],"orquestacion_v3":{"version":"fixture-v3"}}
            assert u.habilitado(plan)
        plan["trasplante_hash"]=plan["trasplante_aprobado"]=tr.sello(plan)
        await store.put_project({"id":pid,"spari":True,"trasplante":True,"status":"trabajando","etapa_orquestacion":"construccion",
            "conexion":{"proveedor":"codex","modelo":"fixture","sesion":sid},"categoria":"general","requisitos":req,
            "uso":ia.uso_nuevo(),"events":[],"correcciones":0,"plan_integracion":plan,
            "seleccion":[c["repo"] for c in cs],"candidatos":[{"repo":"fixture/base","url":"https://github.com/fixture/base",
            "estrellas":1,"ultimo_cambio":"2026-12-01","licencia":"MIT","constructor":"Vite"}]})
        from app.agentes import tester_playwright as pw4
        calls=[]
        steps = [
            {"accion":"cantidad","rol":"texto","nombre":"Total: 12.50","valor":"0"},
            {"accion":"visible","rol":"texto","nombre":"Sin calcular"},
            {"accion":"pulsar","rol":"button","nombre":"Calcular"},
            {"accion":"cantidad","rol":"texto","nombre":"Total: 12.50","valor":"1"},
            {"accion":"ausente","rol":"texto","nombre":"Sin calcular"}
        ]
        async def structured(tarea,system,prompt,schema,max_tokens):
            calls.append("Turno" if issubclass(schema,u.Turno) else schema.__name__)
            if schema == tester.Informe:
                return schema(resumen="Fixture comprobado",problemas=[])
            ctx = json.loads(prompt)
            if issubclass(schema,u.Turno):
                ids={v["ruta"]:k for k,v in ctx["donantes"].items()}
                if calls.count("Turno")==1:
                    target="./missing.js"  # force a real build failure and observe diagnostic
                else:
                    prior=ctx["revision_anterior"]
                    assert prior["constructor"]["estado"]=="fallo"
                    assert any(r["id"]=="build" and r["estado"]=="fallo" for r in prior["constructor"]["controles"])
                    target="./total.js"
                return schema(decision="aplicar",motivo="Fixture: copiar y conectar",archivos=[
                    {"archivo":r,"operacion":"copiar","referencia_copia":ids[r],"referencias_fuente":[ids[r]],"motivo":"Copiar modulo"}
                    for r in hs[0]["nuevos"]] + [{"archivo":"src/main.js","operacion":"escribir",
                    "contenido":"import { total } from '"+target+"';\nimport { format } from './format.js';\ndocument.querySelector('#calculate').addEventListener('click', () => { document.querySelector('#value').textContent = format(total(10)); });",
                    "motivo":"Conectar funciones al boton"}])
            if schema == v4.Propuesta:
                ids={v["ruta"]:k for k,v in ctx["donantes"].items()}
                return schema(decision="cambiar",motivo="Fixture: trasplante literal y conexion de exports",cambios=[
                    {"archivo":r,"accion":"crear","copiar_referencia":ids[r],"referencias_fuente":[ids[r]],"motivo":"Copiar modulo"}
                    for r in hs[0]["nuevos"]] + [
                    {"archivo":"src/main.js","accion":"editar","desde":1,"hasta":1,
                     "reemplazar":"import { total } from './total.js';\nimport { format } from './format.js';\ndocument.querySelector('#calculate').addEventListener('click', () => { document.querySelector('#value').textContent = format(total(10)); });",
                     "motivo":"Conectar funciones al boton"}])
            if schema == v2.Revision:
                assert len(ctx["atribuciones"])==3
                return schema(decision="aprobar",evidencia="Fixture: codigo donante y conexion revisados")
            if schema == e2e.PlanPruebas:
                return schema(accion="planificar",escenarios=[{"id":"total","objetivo":criterion,"resultado":"Total: 12.50","modo":"flujo"}])
            if schema==pw4.GeneracionCompacta:
                assert mini and 'ref=' in ctx["vista_real"] and ctx["escenario"]["id"]=="total"
                import re
                ref=re.search(r'button "Calcular".*?\[ref=(e[0-9]+)\]',ctx["vista_real"]).group(1)
                return schema(pasos=[{"a":x["accion"],"t":[ref] if x["accion"]=="pulsar" else [x["rol"],x["nombre"]],"v":x.get("valor","")} for x in steps])
            if schema == e2e.Generacion:
                return schema(casos=[{"escenario":"total","pasos":steps}])
            if schema == e2e.Cobertura:
                return schema(suficiente=True,escenarios_cubiertos=["total"],motivo="Fixture: estado inicial y resultado de ambos donantes")
            if schema == explorer.Decision:
                n=ctx["acciones_ejecutadas"]
                if n<len(steps):return schema(accion="interactuar",paso=steps[n])
                return schema(accion="finalizar",motivo="Fixture: recorrido adicional")
            raise AssertionError(schema)
        # Scanner outputs and model proposals are intentionally controlled. All
        # archive extraction, scope, plan hash, Docker, npm, browser, acceptance,
        # checkpoint, attribution and delivery logic are actual product code.
        with patch.object(preflight,"archivo",new=AsyncMock(return_value=seg)),patch.object(preflight,"revisar",new=AsyncMock(return_value=seg)),patch.object(preflight,"antivirus",new=AsyncMock(return_value={"estado":"ok","detalle":"scanner fixture"})),patch.object(ia,"estructurado",side_effect=structured):
            await o.construir(pid,"fixture/base",origin)
        p=store.get_project(pid)
        assert p["status"]=="listo",(p.get("error"),calls,[(r.get("id"),r.get("estado")) for r in p.get("validacion",[])])
        assert p["resultado_funcional"]=="verificado",p.get("aceptacion")
        assert calls.count("Revision")==1,calls
        if mini:
            assert calls.count("Turno")==2 and calls.count("Propuesta")==0,calls
            assert p["plan_integracion"]["historias"][0]["revision"]["constructor"]["motor"]==u.ENGINE
            assert calls.count("GeneracionCompacta")==1 and "Generacion" not in calls,calls
            assert p["plan_integracion"]["historias"][0].get("borrador_e2e_v4") is None
        else:assert calls.count("Propuesta")==1,calls
        assert e2e.resultado_completo(p["plan_integracion"]["historias"][0],p["aceptacion"][0])
        assert p["estado_edicion"] is None
        snapshot=entrega_local.ruta(pid,p["version_entrega"])
        provenance=json.loads((snapshot/"openmeld-docs/trasplante/PROVENANCE.json").read_text(encoding="utf-8"))
        at=provenance["historias"][0]["atribuciones"]
        assert len(at)==3 and len({a["repo"] for a in at})==2
        assert all(a["modo"]=="copia_exacta" and hashlib.sha256((snapshot/a["archivo_destino"]).read_text(encoding="utf-8").encode()).hexdigest()==a["sha256_texto"] for a in at)
        assert all((workspace.REPOSITORIOS/pid/(c["commit"]+".zip")).read_bytes()==raw for c,raw in zip(cs,archives))
        rawzip=workspace.entrega(pid).read_bytes()
        assert hashlib.sha256(rawzip).hexdigest()==p["entrega_sha256"]
        clean=tmp/"independent"
        preflight.extraer(rawzip,clean)
        assert (clean/"src/total.js").read_text(encoding="utf-8")==FILES[1]["src/total.js"]
        assert (clean/"src/format.js").read_text(encoding="utf-8")==FILES[2]["src/format.js"]
        print("PASS product "+("mini-SWE with real build failure and correction" if mini else "V4")+": two ordinary donors + base, protected E2E, checkpoint, exact attribution and ZIP",flush=True)
        with patch.object(preflight,"revisar",new=AsyncMock(return_value=seg)),patch.object(preflight,"antivirus",new=AsyncMock(return_value={"estado":"ok","detalle":"scanner fixture"})),sandbox.imagen_fijada(plan["imagen_build"] if mini else sandbox.IMAGEN):
            controls=await motor.validar(clean,"/qa/",tmp/"independent-dist","http://127.0.0.1:1/qa/",inventario_destino=tmp/"independent-notices",runtime_datos=True,herramientas_vite=mini)
        assert {"instalacion","npm_audit","licencias_dependencias","build","av_dist"}<={r["id"] for r in controls if r["estado"]=="ok"}
        assert not any(r["estado"]=="fallo" for r in controls)
        async with preview_reiniciable.servir(pid,tmp/"independent-dist","http://127.0.0.1:1/qa/") as url:
            async with async_playwright() as pw:
                b=await pw.chromium.launch()
                try:
                    ctx=await interacciones.contexto(b,url)
                    try:
                        page,errors=await interacciones.abrir(ctx,url)
                        await expect(page.get_by_text("Sin calcular",exact=True)).to_be_visible()
                        await expect(page.get_by_text("Total: 12.50",exact=True)).to_have_count(0)
                        await page.get_by_role("button",name="Calcular").click()
                        await expect(page.get_by_text("Total: 12.50",exact=True)).to_be_visible()
                        assert not errors
                    finally:await ctx.close()
                finally:await b.close()
        print("PASS independent ZIP source rebuild and Chromium functional interaction",flush=True)
    finally:
        runtime_local.detener(pid)
        if server:
            server.should_exit=True
            await asyncio.wait_for(serving,15)
        if sock:sock.close()


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-v4-docker-") as d:
        root=Path(d)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
            OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(root,mini="--mini" in sys.argv))
