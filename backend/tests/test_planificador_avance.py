"""Planning progress: equivalent searches, durable evidence, and safe batch reading."""
import asyncio, copy, hashlib, io, json, os, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def archive(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for name,text in files.items():z.writestr("root/"+name,text)
    return b.getvalue()

async def test():
    from app import ia, trasplante as tr
    from app.agentes import planificador as p
    from pydantic import ValidationError
    for forbidden in ("archivos","evidencias_reuso","trasplante"):
        try:
            p.DecisionTrasplante.model_validate({"accion":"definir","cobertura":{"requisito":"Filtrar","enfoque":"fixture",forbidden:[]}})
        except ValidationError:pass
        else:raise AssertionError("server-owned field accepted: "+forbidden)
    try:
        p.DecisionTrasplante.model_validate({"accion":"definir","cobertura":{"requisito":"Filtrar","enfoque":"fixture","subtareas":[{"enfoque":"fixture","fragmentos":[]}]}})
    except ValidationError:pass
    else:raise AssertionError("server-owned fragments accepted")
    A,B="fixture/base","fixture/donor"
    req={"criterios_aceptacion":["Filtrar","Guardar"]}
    sources={A:archive({"src/board.js":"export const tasks=[];","index.html":"<main>Tasks</main>"}),
             B:archive({"src/filter.js":"import './helper'; export const filterTasks = tasks=>tasks.filter(t=>t.done);",
                        "src/helper.js":"export const mode='completed';",
                        **{f"src/extra-{i:03}.js":f"export const x{i}='unrelated';" for i in range(205)}})}
    comps=[{"repo":r,"commit":ch*40,"sha256":hashlib.sha256(sources[r]).hexdigest(),"licencia":"MIT",
            "estrategia":"base" if r==A else "fuente","seguridad":{"estado":"sin_hallazgos"},"evidencia":{"editables":["src/board.js"]}} for r,ch in ((A,"a"),(B,"b"))]
    state={"cobertura":{},"referencias":{},"ultimo":None,"memoria":""}
    async def call(actions):
        actions=iter(actions)
        async def model(tarea,system,prompt,schema,max_tokens):
            ctx=json.loads(prompt);return schema.model_validate(next(actions)(ctx))
        with patch.object(ia,"estructurado",side_effect=model):
            return await p.proponer(req,comps,fuentes=lambda c:sources[c["repo"]],estado=state,spari=True,trasplante=True)
    class Pause(Exception):pass
    def first(ctx):
        assert [x["repo"] for x in ctx["registro_avance"]["fuentes"]]==[A,B]
        assert ctx["registro_avance"]["criterios_pendientes"]==["Filtrar","Guardar"]
        return {"accion":"buscar_funcion","repo":B,"consulta":"filterTasks filter"}
    def equivalent(ctx):
        assert ctx["ultimo_resultado"]["rutas_nuevas"]==["src/filter.js"]
        assert ctx["ultimo_resultado"]["ubicaciones"]["items"][0]["desde"] is not None
        assert not state["referencias"]
        return {"accion":"buscar_funcion","repo":B,"consulta":"filter filterTasks","motivo":"Comparar"}
    def reformulation(ctx):
        assert ctx["ultimo_resultado"]["rutas_nuevas"]==[]
        assert "Sin rutas nuevas" in ctx["ultimo_resultado"]["avance"]
        return {"accion":"buscar_funcion","repo":B,"consulta":"filterTasks","motivo":"Otra formulacion"}
    def invalid(ctx):
        assert ctx["ultimo_resultado"]["rutas_nuevas"]==[]
        return {"accion":"inspeccionar","lecturas":[{"repo":A,"ruta":"src/board.js"},{"repo":"evil/repo","ruta":"x.js"}]}
    def traversal(ctx):
        assert ctx["ultimo_resultado"]["error"]
        assert not state["referencias"]
        return {"accion":"inspeccionar","lecturas":[{"repo":A,"ruta":"src/board.js"},{"repo":B,"ruta":"../outside.js"}]}
    def good(ctx):
        assert ctx["ultimo_resultado"]["error"] and not state["referencias"]
        return {"accion":"inspeccionar","lecturas":[{"repo":A,"ruta":"src/board.js"},{"repo":B,"ruta":"src/filter.js"}]}
    def repeated(ctx):
        assert len(ctx["ultimo_resultado"]["lecturas"])==2
        assert ctx["ultimo_resultado"]["rastreos"][1]["resumen"]["archivos"]==2
        assert len(state["referencias"])==2
        return {"accion":"inspeccionar","lecturas":[{"repo":A,"ruta":"src/board.js"},{"repo":B,"ruta":"src/filter.js"}]}
    def missing(ctx):
        assert not ctx["ultimo_resultado"]["lecturas"]
        assert len(ctx["ultimo_resultado"]["lecturas_reutilizadas"])==2
        assert all("texto" not in x for x in ctx["ultimo_resultado"]["lecturas_reutilizadas"])
        return {"accion":"buscar_funcion","repo":B,"consulta":"zzzz_no_match_zzzz"}
    def pause(ctx):
        assert ctx["ultimo_resultado"]["total_coincidencias"]==0
        assert len(state["referencias"])==2
        raise Pause()
    with patch.object(tr,"indice",wraps=tr.indice) as index,patch.object(tr,"buscar",wraps=tr.buscar) as search:
        try:await call([first,equivalent,reformulation,invalid,traversal,good,repeated,missing,pause])
        except Pause:pass
        else:raise AssertionError("Expected interruption")
        # Two sources indexed once each. Equivalent lexical terms hit cache.
        assert index.call_count==2,index.call_count
    # Simulate persistence JSON roundtrip; no model-owned memory needed.
    state=json.loads(json.dumps(state));state["memoria"]=""
    def recall(ctx):
        f=ctx["registro_avance"]["fuentes"][1]
        assert f["total_referencias"]==1 and f["total_rastreos"]==1
        return {"accion":"evidencias","repo":B,"pagina":1,"cantidad":1}
    def extra(ctx):
        assert ctx["ultimo_resultado"]["referencias"]["total"]==1
        return {"accion":"leer","repo":A,"ruta":"src/board.js","desde":5,"motivo":"Ver segundo fragmento"}
    def define(ctx):
        refsA=[k for k,v in state["referencias"].items() if v["repo"]==A]
        refsB=[k for k,v in state["referencias"].items() if v["repo"]==B]
        assert len(refsA)==2
        return {"accion":"definir","cobertura":{"requisito":"Filtrar","repos":[A,B],
                "enfoque":"Adaptar filtro observado","delta_propio":"Adaptar estructura de tareas",
                "referencias_reuso":refsA+refsB,"subtareas":[{"enfoque":"Adaptar filtro","referencias":refsA}],
                "comprobacion":{"tipo":"texto_visible","texto":"Filtered"}}}
    def finish(ctx):
        assert ctx["registro_avance"]["criterios_pendientes"]==["Guardar"]
        return {"accion":"finalizar","resumen":"Parcial"}
    prop=await call([recall,extra,define,finish])
    assert prop.pendientes==["Guardar"] and len(prop.cobertura[0].trasplante["fuentes"])==2
    assert len(prop.cobertura[0].subtareas)==2
    for sub in prop.cobertura[0].subtareas:
        assert len(sub.referencias)==len(sub.fragmentos)==1
        ref=state["referencias"][sub.referencias[0]]
        f=sub.fragmentos[0]
        assert (f.archivo,f.desde,f.hasta)==(ref["ruta"],ref["desde"],ref["hasta"])
    # A batch must validate each literal criterion and all references before
    # any coverage is committed; it cannot invent server-owned fragments.
    state.pop("final",None)
    state["cobertura"].clear()
    state.pop("firma",None)
    ref=next(k for k,v in state["referencias"].items() if v["repo"]==A)
    def cov(criterion,refs):
        return {"requisito":criterion,"repos":[A],"enfoque":"Fixture evidence",
                "referencias_reuso":refs,"subtareas":[]}
    def invalid_batch(ctx):
        return {"accion":"definir_lote","coberturas":[cov("Filtrar",[ref]),cov("Guardar",["inventada"])]}
    def valid_batch(ctx):
        assert ctx["ultimo_resultado"].get("error") and not state["cobertura"]
        return {"accion":"definir_lote","coberturas":[cov("Filtrar",[ref]),cov("Guardar",[ref])]}
    def batch_finish(ctx):
        assert len(ctx["ultimo_resultado"]["definidas"])==2
        assert ctx["registro_avance"]["criterios_pendientes"]==[]
        return {"accion":"finalizar","resumen":"Dos criterios"}
    prop=await call([invalid_batch,valid_batch,batch_finish])
    assert len(prop.cobertura)==2 and not prop.pendientes
    try:
        p.DecisionTrasplante.model_validate({"accion":"definir_lote","coberturas":[{**cov("Filtrar",[ref]),"archivos":[]}]})
    except ValidationError:pass
    else:raise AssertionError("batch accepted server-owned fields")
    print("PASS atomic coverage batches preserve literal criteria, exact references and server-owned fields")
    # One corrective response for invalid structured output; no fallback or
    # retries on authorization/quota. Existing validated state is not cleared.
    state.pop("final",None)
    state.pop("firma",None)
    calls=[]
    async def malformed_then_valid(tarea,system,prompt,schema,max_tokens):
        calls.append((system,prompt))
        if len(calls)==1:
            raise ia.IAConexionInterrumpida("La CLI no pudo completar la llamada. Indicio de diagn\u00f3stico: esquema. No se cambi\u00f3 de motor.")
        assert "respuesta anterior no cumplio" in system
        assert prompt==calls[0][1]
        return schema(accion="finalizar",resumen="Correccion del formato")
    with patch.object(ia,"estructurado",side_effect=malformed_then_valid):
        corrected=await p.proponer(req,comps,fuentes=lambda c:sources[c["repo"]],estado=state,spari=True,trasplante=True)
    assert len(calls)==2 and len(corrected.cobertura)==2
    state.pop("final",None)
    with patch.object(ia,"estructurado",side_effect=ia.IAConexionInterrumpida("La CLI: cuota agotada")) as blocked:
        try:await p.proponer(req,comps,fuentes=lambda c:sources[c["repo"]],estado=state,spari=True,trasplante=True)
        except ia.IAConexionInterrumpida:pass
        else:raise AssertionError("quota failure must stop")
        assert blocked.call_count==1
    print("PASS one schema correction only; same evidence and no quota retry")
    # Reject stale state even when source archives remain legitimate.
    with patch.object(ia,"estructurado") as blocked:
        try:await p.proponer({**req,"criterios_aceptacion":["Changed"]},comps,fuentes=lambda c:sources[c["repo"]],estado=state,spari=True,trasplante=True)
        except ValueError:pass
        else:raise AssertionError("stale planning state accepted")
        blocked.assert_not_called()
    print("PASS progress ledger, equivalent searches, cached indexes, batch read/trace, safe rejection, JSON resume, stale identity and explicit missing criteria")

with tempfile.TemporaryDirectory(prefix="openmeld-test-avance-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    asyncio.run(test())
