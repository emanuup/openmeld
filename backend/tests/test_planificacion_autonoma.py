"""Autonomous V2 planning with a synthetic source and simulated model responses."""
import asyncio, io, json, os, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import ia, store, orquestacion_v2 as v2
    from app.agentes import planificador as p, adaptador
    from app.validacion import preflight
    from app.models import SolicitudPlan

    files={f"src/feature{i:03}.js":f"const label{i} = 'ORIGINAL_{i}';\n" for i in range(210)}
    files["src/large.js"]="//"+"a"*24010+"\nconst message = 'LARGE_ORIGINAL';\n"
    files["src/config.js"]="const token = 'ghp_"+"a"*36+"';"
    files["package.json"]='{"name":"fixture"}'
    out=io.BytesIO()
    with zipfile.ZipFile(out,"w") as z:
        for path,value in files.items():z.writestr("root/"+path,value)
    source=out.getvalue()
    root=Path(d)/"base"
    preflight.extraer(source,root)
    editable=v2.rutas_editables(root)
    assert len(editable)>200 and "src/large.js" in editable
    req={"criterios_aceptacion":["Primer criterio","Segundo criterio","Sin cobertura"],"funcionalidades":["Primer criterio","Segundo criterio"]}
    comp={"repo":"fixture/base","commit":"a"*40,"seguridad":{"estado":"sin_hallazgos"},"calificacion":{"estado":"evaluada","puntuacion":99},"evidencia":{"editables":editable}}
    refs=[]
    snapshots=[]
    async def progress(s):snapshots.append(json.loads(json.dumps(s)))
    acciones=[
        {"accion":"catalogo"},
        {"accion":"listar","repo":"fixture/base","pagina":3,"cantidad":100},
        {"accion":"leer","repo":"otro/repo","ruta":"src/feature000.js"},
        {"accion":"leer","repo":"fixture/base","ruta":"src/config.js"},
        *[{"accion":"leer","repo":"fixture/base","ruta":f"src/feature{i:03}.js"} for i in range(5)],
        {"accion":"leer","repo":"fixture/base","ruta":"src/large.js","desde":24000},
    ]
    n=0
    async def model(tarea,system,prompt,schema,max_tokens):
        global n
        assert schema==p.Decision
        ctx=json.loads(prompt); last=ctx["ultimo_resultado"]
        if last and last.get("referencia"):refs.append(last["referencia"])
        if n==1:assert last["items"][0]["calificacion"]["puntuacion"]==99
        if n==2:assert last["total"]>200 and any(x["ruta"]=="src/large.js" for x in last["items"])
        if n==3:assert "fuera" in last["error"]
        if n==4:assert "credenciales" in last["error"] and "ghp_" not in prompt
        if n<len(acciones):
            data=acciones[n]
        elif n==len(acciones):
            assert len(refs)==6 and last["total_caracteres"]>20000
            data={"accion":"definir","cobertura":{"requisito":"Primer criterio","repos":["fixture/base"],"enfoque":"Cambiar varios archivos","subtareas":[{"enfoque":"referencia inventada","referencias":["no-existe"]}]}}
        elif n==len(acciones)+1:
            assert "referencia editable" in last["error"]
            data={"accion":"definir","cobertura":{"requisito":"Primer criterio","repos":["fixture/base"],"enfoque":"Cambiar varios archivos","subtareas":[{"enfoque":"grupo uno","referencias":refs[:3]},{"enfoque":"grupo dos","referencias":refs[3:]}]}}
        elif n==len(acciones)+2:
            assert last["subtareas"]==2 and len(last["archivos"])==6
            raise ConnectionError("interrupcion de prueba")
        elif n==len(acciones)+3:
            assert "Primer criterio" in ctx["criterios_definidos"]
            data={"accion":"definir","cobertura":{"requisito":"Segundo criterio","repos":["fixture/base"],"enfoque":"Revisar base"}}
        else:data={"accion":"finalizar","resumen":"Plan listo","pendientes":["Sin cobertura"]}
        n+=1
        return schema.model_validate(data)

    async def run():
        global n
        with patch.object(ia,"estructurado",side_effect=model):
            try:await p.proponer(req,[comp],fuentes=lambda c:source,progreso=progress)
            except ConnectionError:pass
            else:raise AssertionError("esperaba interrupcion")
            n+=1
            proposal=await p.proponer(req,[comp],fuentes=lambda c:source,estado=snapshots[-1],progreso=progress)
        assert len(proposal.cobertura[0].archivos)==6
        roles={"ejecutores":{"proveedor":"fixture","modelo":"fixture"}}
        cobertura=[c.model_dump() for c in proposal.cobertura]
        deps={"Primer criterio":["Segundo criterio"],"Segundo criterio":[]}
        historias=v2.construir_historias(req["criterios_aceptacion"],cobertura,[comp],roles,dependencias=deps)
        assert [x["criterio"] for x in historias][:2]==["Segundo criterio","Sin cobertura"] or historias[0]["criterio"]=="Segundo criterio"
        first=next(x for x in historias if x["criterio"]=="Primer criterio")
        assert first["depende"]==["H002"]
        for bad in ({"Primer criterio":["Segundo criterio"],"Segundo criterio":["Primer criterio"]},{"Primer criterio":["Inventado"],"Segundo criterio":[]}):
            try:v2.construir_historias(req["criterios_aceptacion"],cobertura,[comp],roles,dependencias=bad)
            except ValueError:pass
            else:raise AssertionError(bad)
        assert SolicitudPlan().ciclos is None and SolicitudPlan(ciclos=40).ciclos==40
        assert v2.puede_intentar({"intentos":50},{"ciclos":None})
        assert not v2.puede_intentar({"intentos":4},{"ciclos":3})
        # Actual scoped edits, with five failed independent reviews followed by approval.
        revisions=0; edits=0
        async def execute(tarea,system,prompt,schema,max_tokens):
            nonlocal revisions,edits
            ctx=json.loads(prompt)
            if schema==adaptador.Plan:
                edits+=1
                cambios=[]
                for path,fragment in ctx["fragmentos"].items():
                    marker="LARGE_ORIGINAL" if path=="src/large.js" else f"ORIGINAL_{int(path[-6:-3])}"
                    assert marker in fragment
                    cambios.append(adaptador.Cambio(archivo=path,buscar=marker,reemplazar=f"NEW_{edits}",motivo="fixture"))
                return adaptador.Plan(resumen="fixture",cambios=cambios)
            assert schema==v2.Revision
            revisions+=1
            return schema(decision="solicitar_cambios" if revisions<=5 else "aprobar",evidencia=f"revision {revisions}")
        pid="autonomia-fixture"
        plan={"historias":historias,"ciclos":None}
        await store.put_project({"id":pid,"plan_integracion":plan,"checkpoint":{"directorio":"old"},"uso":{"por_tarea":{}}})
        adapt={"cambios":[]}
        async def no_pause(pid):return False
        with patch.object(ia,"estructurado",side_effect=execute):
            assert await v2.ejecutar_historias(pid,plan,root,adapt,lambda carpeta:"checkpoint-fixture",no_pause)
        actual=store.get_project(pid)["plan_integracion"]["historias"]
        h=next(x for x in actual if x["criterio"]=="Primer criterio")
        assert h["intentos"]==6 and h["estado"]=="revisada" and len(adapt["cambios"])==6
        assert "LARGE_ORIGINAL" not in (root/"src/large.js").read_text()
        assert (root/"src/feature209.js").read_text()==files["src/feature209.js"]
        assert (root/"package.json").read_text()==files["package.json"]
        assert store.get_project(pid)["checkpoint"]["directorio"]=="checkpoint-fixture"
        print("Autonomia: 212+ archivos, fuente >20KB, seis archivos en dos subtareas, referencia inventada/externa y credencial rechazadas, reanudacion, grafo, seis intentos, cambios reales y checkpoint OK")
    asyncio.run(run())
