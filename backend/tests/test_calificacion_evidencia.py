"""Stage 3: no eager manifest sweep, immutable evidence and safe handoff.

All GitHub and model responses here are controlled. The separate QA harness
exercises the real CLI and public repositories.
"""
import asyncio,json,sys
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.agentes import evaluador as ev,calificacion as ca
from app import ia
SHA="a"*40
A="fixture/base"
B="fixture/other1"
REQ={"objetivo":"Tareas","funcionalidades":["Crear tareas"],"criterios_aceptacion":["Crear tareas"]}

def source(i):
    repo=A if i==0 else f"fixture/other{i}"
    return {"repo":repo,"rama":"main","descripcion":"Tasks","licencia":"MIT","ultimo_cambio":"2026-01-01",
            "tamano_kb":100,"pertinente":i==0,"investigacion_autonoma":True,
            **({"commit":SHA,"evidencia_inspeccion":[{"id":"E1","repo":repo,"commit":SHA,"ruta":"src/App.js","desde":1,"hasta":2}]} if i==0 else {})}

async def baseline():
    rows=[source(i) for i in range(63)]
    calls=AsyncMock(return_value={"scripts":{"build":"vite build"},"dependencies":{"vite":"1"}})
    async def model(*args,**kwargs):
        assert calls.await_count==0,f"Before the first model decision, fetched {calls.await_count} manifests"
        return ca.Decision(accion="finalizar",motivo="No sufficient evidence")
    informe={"estado":"pendiente","pruebas":[],"autenticacion":{},"stack":[]}
    with patch.object(ev.github,"archivo_json",calls),patch.object(ia,"estructurado",side_effect=model), \
         patch.object(ev.github,"commit",AsyncMock(return_value=SHA)) as commit, \
         patch.object(ev.github,"descargar",AsyncMock(return_value=b"fixture")) as download, \
         patch.object(ev.preflight,"archivo",AsyncMock(return_value=informe)) as scan:
        result=await ev.evaluar(rows,REQ,{},estado_calificacion=ca.nuevo_estado())
        assert len(result["candidatos"])==63 and result["recomendado"] is None
        assert calls.await_count==0
        assert commit.await_count==62 and scan.await_count==download.await_count==len(rows)
        assert {call.args[0] for call in download.await_args_list}=={r["repo"] for r in rows}
        assert all(not c["sugerida"] for c in result["candidatos"])
    print("PASS 63 ungraded sources scanned once each, no redundant manifest requests or suggestions")

def grade(ref="E1",priority=True):
    return {"accion":"calificar","repo":A,"valoracion":{
        "puntos":85,"cobertura":"Indicio estatico de creacion","calidad_arquitectura":"No compilado",
        "reutilizacion":"Adaptar","esfuerzo_adaptacion":"Pendiente de build",
        "compatibilidad":"Hipotesis","licencias":"MIT, verificar obligaciones","referencias":[ref] if ref else [],
        "priorizar":priority,"decisiones_reuso":[{"capacidad":"Crear tareas","decision":"ADAPT","motivo":"Crear tarea",
                 "repos":[A],"referencias":[ref]}] if ref else []}}

async def strict():
    e=source(0)["evidencia_inspeccion"][0]
    k=json.dumps(["leer",A,SHA,e["ruta"],1,2],separators=(",",":"))
    fragment={"ruta":e["ruta"],"desde":1,"hasta":2,
              "lineas":[{"linea":1,"texto":"function addTask() {"},{"linea":2,"texto":"}"}]}
    context={"evidencias":{"E1":e},"cache_referencias":{"E1":k},"cache_herramientas":{k:fragment}}
    assert ca._cache_fragmento(context,e)==fragment
    assert ca._cache_fragmento(context,{**e,"commit":"b"*40}) is None
    assert not ca._fragmento_exacto(e,{**fragment,"lineas":fragment["lineas"][:1]})
    assert not ca._fragmento_exacto(e,{**fragment,"lineas":[{**l,"oculta":True} for l in fragment["lineas"]]})
    s=ca.nuevo_estado()
    def check_error(ctx):
        assert "error" in ctx["ultimo_resultado"],ctx["ultimo_resultado"]
    actions=[
        grade(),  # metadata alone is not enough in a current project
        lambda ctx:(check_error(ctx),{"accion":"recuperar","repo":A,"referencia":"fake"})[1],
        lambda ctx:(check_error(ctx),{"accion":"recuperar","repo":A,"referencia":"E1"})[1],
        lambda ctx:(assert_exact(ctx,fragment),grade("inventada"))[1],
        lambda ctx:(check_error(ctx),grade())[1],
        # Incompatible finalize+operations must not execute the supplied operation.
        {"accion":"finalizar","motivo":"invalid","operaciones":[{"accion":"leer","repo":A,"ruta":"not-read.js"}]},
        lambda ctx:(check_error(ctx),{"accion":"finalizar","motivo":"Indicios de creacion, ejecucion pendiente"})[1]
    ]
    async def model(task,system,prompt,schema,max_tokens):
        ctx=json.loads(prompt);a=actions.pop(0)
        return schema.model_validate(a(ctx) if callable(a) else a)
    with patch.object(ia,"estructurado",side_effect=model),patch.object(ca.gh,"leer",AsyncMock()) as read:
        result=await ca.calificar([source(0),source(1)],REQ,s,spari=True,contexto_investigacion=context)
        read.assert_not_awaited()
    assert not actions and result["finalizada"]
    assert result["cache_reusada"]==1 and result["referencias_presentadas"]["E1"]
    assert list(result["valoraciones"])==[A] and result["valoraciones"][A]["referencias"]==["E1"]
    assert result["fragmentos_calificacion"]["E1"]["lineas"]==fragment["lineas"]
    assert ca._dossier(result,context,{A:source(0)})[0]["referencia"]=="E1"
    result["referencias_presentadas"].clear()
    assert not ca._dossier(result,context,{A:source(0)})
    print("PASS current project rejects unpresented/unknown refs, exact cached range reused, malformed finalize cannot run tools")

def assert_exact(ctx,fragment):
    r=ctx["ultimo_resultado"]
    assert r["referencia"]=="E1" and r["lineas"]==fragment["lineas"]

async def subranges():
    ruta="src/App.js"
    e={"id":"E1","repo":A,"commit":SHA,"ruta":ruta,"desde":1,"hasta":3}
    fragment={"ruta":ruta,"desde":1,"hasta":3,"total_lineas":5,"posibles_credenciales":True,
              "lineas":[{"linea":1,"texto":"function addTask() {"},
                        {"linea":2,"texto":"[OCULTA]","oculta":True},{"linea":3,"texto":"}"}]}
    k=json.dumps(["leer",A,SHA,ruta,1,3])
    ctx={"evidencias":{"E1":e},"cache_referencias":{"E1":k},"cache_herramientas":{k:fragment}}
    s=ca.nuevo_estado()
    r=ca._leer_cache(s,ctx,A,SHA,ruta,2,3)
    assert r["lineas"]==fragment["lineas"][1:] and r["posibles_credenciales"]
    assert ca._leer_cache(s,ctx,A,SHA,ruta,1,4) is None
    assert ca._leer_cache(s,ctx,B,SHA,ruta,1,1) is None
    assert ca._leer_cache(s,ctx,A,"b"*40,ruta,1,1) is None
    assert ca._localizar_cache(s,ctx,A,SHA,ruta,"addTask",1,3) is None
    e2={**e,"id":"E2","desde":4,"hasta":5}
    r2={"ruta":ruta,"desde":4,"hasta":5,"total_lineas":5,"lineas":[{"linea":4,"texto":"const done = true;"},{"linea":5,"texto":"export { addTask };"}]}
    s["evidencias"]["E2"]=e2
    ca._guardar_fragmento(s,e2,r2)
    r=ca._leer_cache(s,ctx,A,SHA,ruta,3,99)
    assert r["hasta"]==5 and len(r["lineas"])==3
    match=ca._localizar_cache(s,ctx,A,SHA,ruta,"done",1,2)
    assert match["coincidencia_linea"]==4
    s["retomar_cache"]=True
    steps=[{"accion":"leer","repo":A,"ruta":ruta,"desde":1,"hasta":1},
           {"accion":"leer","repo":A,"ruta":"missing.js","desde":1,"hasta":2},
           {"accion":"finalizar","motivo":"Indicios; falta informacion remota"}]
    async def model(task,system,prompt,schema,max_tokens):
        data=json.loads(prompt)
        assert "Limitado" in data["acceso_remoto"]
        if len(steps)==1:assert "error" in data["ultimo_resultado"]
        return schema.model_validate(steps.pop(0))
    with patch.object(ia,"estructurado",side_effect=model),patch.object(ca.gh,"leer",AsyncMock()) as remote:
        result=await ca.calificar([source(0)],REQ,s,contexto_investigacion=ctx)
        remote.assert_not_awaited()
    assert result["finalizada"] and result["cache_reusada"]==1
    print("PASS exact subranges, EOF, redaction, missing ranges and pinned commit isolation; cached resume uses no remote reads")


async def main():
    await baseline()
    await strict()
    await subranges()
if __name__=="__main__":asyncio.run(main())
