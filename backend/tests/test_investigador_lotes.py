"""Controlled latency and state/security regressions for grouped research.

No real model, GitHub account, remote code execution or existing project data.
Both benchmark paths receive the same evidence and model-selected actions.
"""
import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
ISOLATION=tempfile.TemporaryDirectory(prefix="openmeld-qa-lotes-")
os.environ.update(OPENFORGE_LOCAL="1",OPENFORGE_DATA=str(Path(ISOLATION.name)/"db.json"),
                  OPENFORGE_SESIONES=str(Path(ISOLATION.name)/"sessions"),
                  SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
from app.agentes import investigador as inv
from app import ia
from app.herramientas import github_investigacion as gh
from pydantic import ValidationError

A,B="fixture/tasks","fixture/filter"
SHAS={A:"a"*40,B:"b"*40}
REQ={"objetivo":"Gestor de tareas","funcionalidades":["Crear tareas","Filtrar tareas"],
     "criterios_aceptacion":["Crear tareas","Filtrar tareas"]}
CANDS={r:{"repo":r,"rama":"main","licencia":"MIT","descripcion":"Task fixture"} for r in SHAS}


def op(a,**kw):return {"accion":a,**kw}
def lote(*ops):return op("lote",operaciones=list(ops))
def buscar(q,**kw):
    return op("buscar",consulta=q,capacidad="Crear tareas",pregunta_decision="Implementaciones existentes",
              condicion_cierre="Evidencia de alternativas",**kw)
def leer(r,path="src/tasks.js",desde=1,hasta=4):
    return op("leer",repo=r,ruta=path,desde=desde,hasta=hasta)
def ref(state,repo,path="src/tasks.js",desde=1,hasta=4):
    return next(k for k,e in state["evidencias"].items()
                if (e["repo"],e["ruta"],e["desde"],e["hasta"])==(repo,path,desde,hasta))


async def drive(state,decisions,**kw):
    snapshots=[]
    async def model(task,system,prompt,schema,max_tokens):
        assert "SPARI" in system
        ctx=json.loads(prompt)
        d=decisions.pop(0)
        await asyncio.sleep(.04)  # identical controlled model latency
        return schema.model_validate(d(ctx) if callable(d) else d)
    async def progress(s):
        snapshots.append(json.loads(json.dumps(s)))
    with patch.object(ia,"estructurado",side_effect=model):
        r=await inv.investigar(REQ,{},estado=state,progreso=progress,spari=True,**kw)
    assert not decisions
    return r,snapshots


class Transport:
    def __init__(self):
        self.active=0;self.peak=0;self.calls=[]
    async def call(self,name,args,result):
        self.calls.append((name,args));self.active+=1
        self.peak=max(self.peak,self.active)
        try:
            await asyncio.sleep(.025)
            return result
        finally:self.active-=1
    async def search(self,q,p,n):
        return await self.call("search",(q,p,n),{"repos":[CANDS[A if q=="tasks" else B]],"incompleta":False})
    async def pin(self,r,branch):
        return await self.call("pin",(r,branch),{"commit":SHAS[r]})
    async def listdir(self,r,sha,path,p,n):
        return await self.call("list",(r,sha,path,p,n),{"entradas":[{"ruta":"src/tasks.js","tipo":"file"}]})
    async def read(self,r,sha,path,start,end):
        assert sha==SHAS[r]
        return await self.call("read",(r,sha,path,start,end),
            {"ruta":path,"desde":start,"hasta":end,"total_lineas":20,
             "lineas":[{"linea":i,"texto":"// fixture line "+str(i)} for i in range(start,end+1)]})


async def compare(grouped):
    s=inv.nuevo_estado();t=Transport()
    def grade(r,cap):
        return op("clasificar",repo=r,pertinente=True,motivo="Evidence observed",
                  referencias=[ref(s,r)],capacidades_encontradas=[cap])
    searches=[buscar("tasks"),buscar("filters")]
    reads=[op("listar",repo=A),op("listar",repo=B),leer(A),leer(B),leer(A,"src/filter.js")]
    if grouped:
        decisions=[lote(*searches),lote(*reads),
                   lambda ctx:lote(grade(A,"Crear tareas"),grade(B,"Filtrar tareas")),
                   op("finalizar",motivo="Coverage observed")]
    else:
        decisions=searches+reads+[lambda ctx:grade(A,"Crear tareas"),lambda ctx:grade(B,"Filtrar tareas"),
                                   op("finalizar",motivo="Coverage observed")]
    start=time.monotonic()
    with patch.object(gh,"buscar",side_effect=t.search),patch.object(gh,"fijar",side_effect=t.pin),patch.object(gh,"listar",side_effect=t.listdir),patch.object(gh,"leer",side_effect=t.read):
        result,snapshots=await drive(s,decisions)
    return result,t,round(time.monotonic()-start,3),snapshots


async def cache_and_security():
    s=inv.nuevo_estado();t=Transport()
    def recover(ctx):
        assert len(s["evidencias"])==1
        r=ref(s,A)
        # The first operation retrieves known evidence. No unknown/cross-repo
        # reference or newly guessed repository may authorize another action.
        return lote(op("recuperar",repo=A,referencias=[r]),
                    op("recuperar",repo=B,referencias=[r]),
                    leer(A,desde=2,hasta=3),
                    op("clasificar",repo=B,pertinente=True,referencias=[r],capacidades_encontradas=["Crear tareas"]),
                    leer("fake/unseen"),
                    buscar("tasks"))
    def check(ctx):
        rows=ctx["ultimo_resultado"]["resultado"]["operaciones"]
        assert rows[0]["reutilizada"] and rows[0]["resultado"]["referencia"]==ref(s,A)
        assert "error" in rows[1]["resultado"]
        assert rows[2]["reutilizada"] and [l["linea"] for l in rows[2]["resultado"]["lineas"]]==[2,3]
        assert all("error" in rows[i]["resultado"] for i in (3,4))
        assert rows[5]["reutilizada"]
        return buscar("tasks",refrescar=True)
    with patch.object(gh,"buscar",side_effect=t.search),patch.object(gh,"fijar",side_effect=t.pin),patch.object(gh,"leer",side_effect=t.read):
        result,_=await drive(s,[lote(buscar("tasks"),buscar("tasks"),buscar("filters")),
                        lote(leer(A),leer(A),leer("fake/unseen")),
                        recover,check,op("finalizar",motivo="Done")])
        assert [name for name,args in t.calls].count("search")==3
        assert [name for name,args in t.calls].count("pin")==1
        assert [name for name,args in t.calls].count("read")==1
        assert len(s["evidencias"])==2 and not s["clasificacion"]
        assert result["estadisticas"]["cache_aciertos"]==5
        # Reload a persisted checkpoint and recover the same fragment.
        restored=json.loads(json.dumps(s))
        previous_calls=len(t.calls)
        await drive(restored,[op("recuperar",repo=A,referencias=[ref(restored,A)]),
                              op("finalizar",motivo="Resume")])
        assert len(t.calls)==previous_calls
    print("PASS cache: duplicate searches/reads, exact refresh, contained range, JSON resume, fake and cross-repo references rejected")


async def interruption():
    s=inv.nuevo_estado();saved=[]
    async def progress(state):saved.append(json.loads(json.dumps(state)))
    async def search(q,p,n):
        if q=="quota":
            await asyncio.sleep(.01)
            raise gh.Interrumpida("Quota fixture")
        await asyncio.sleep(.025)
        return {"repos":[CANDS[A]],"incompleta":False}
    decision=inv.Decision.model_validate(lote(buscar("tasks"),buscar("quota"),buscar("tasks"),buscar("never")))
    with patch.object(ia,"estructurado",AsyncMock(return_value=decision)),patch.object(gh,"buscar",side_effect=search) as remote:
        try:await inv.investigar(REQ,{},estado=s,progreso=progress,spari=True)
        except gh.Interrumpida:pass
        else:raise AssertionError("Interruption must stop research")
        assert remote.await_count==2,remote.call_args_list
    restored=saved[-1]
    assert A in restored["repos"] and len(restored["fallidas"])==1
    assert restored["ultimo"]["resultado"]["pendientes_sin_ejecutar"]==1
    with patch.object(gh,"buscar",AsyncMock(return_value={"repos":[CANDS[B]]})) as remote:
        await drive(restored,[lote(buscar("tasks"),buscar("quota")),op("finalizar",motivo="Resumed")])
        assert remote.await_count==1 and remote.call_args.args[0]=="quota"
    assert set(restored["repos"])=={A,B}
    print("PASS interruption: successful sibling persisted; later wave not dispatched; resume reuses evidence")


async def vistas_grandes():
    s=inv.nuevo_estado()
    rows=[{"repo":f"fixture/repo{i:03}","rama":"main","licencia":"MIT",
           "descripcion":"Task component "+("long description "*30),"temas":["task"]*20}
          for i in range(90)]
    async def search(q,p,n):
        j=int(q)*30
        return {"repos":rows[j:j+30],"total_github":30,"incompleta":False}
    def check(ctx):
        last=ctx["ultimo_resultado"]
        assert inv._bytes_json(last)<inv.CONTEXTO_LOTE_BYTES
        assert all(x["resultado"]["vista_parcial"] for x in last["resultado"]["operaciones"])
        assert len(s["repos"])==90
        assert sum(len(x["resultado"]["repos"]) for x in s["ultimo"]["resultado"]["operaciones"])==90
        return op("catalogo",pagina=90,cantidad=1)
    def recovered(ctx):
        row=ctx["ultimo_resultado"]["resultado"]["repos"][0]
        assert row["repo"]=="fixture/repo089" and row["descripcion"]==rows[-1]["descripcion"]
        return op("finalizar",motivo="Complete catalog preserved")
    with patch.object(gh,"buscar",side_effect=search):
        r,_=await drive(s,[lote(buscar("0"),buscar("1"),buscar("2")),check,recovered])
    assert len(r["repos"])==90
    # Large excerpts expose exact references and no silently shortened line.
    raw={"repo":A,"referencia":"Efixture","desde":1,"hasta":3,"lineas":[
        {"linea":i,"texto":"x"*5000} for i in range(1,4)]}
    ultimo={"accion":"lote","resultado":{"operaciones":[{"accion":"leer","resultado":raw}]}}
    vista=inv._vista_ultimo(ultimo)["resultado"]["operaciones"][0]["resultado"]
    assert vista["vista_parcial"] and vista["referencia"]=="Efixture"
    assert all(len(l["texto"])==5000 for l in vista["lineas"])
    assert len(raw["lineas"])==3
    assert inv._vista_ultimo({"accion":"recuperar","resultado":raw})["resultado"]==raw
    print("PASS context: 90 candidates retained, compact batch view, full paginated access, exact fragments")


def registro_fuentes_y_cobertura():
    s=inv.nuevo_estado()
    s["repos"]={A:CANDS[A],B:CANDS[B]}
    s["capacidades_spari"]=["Crear tareas","Filtrar tareas"]
    s["evidencias"]={"Efull":{"repo":A,"ruta":"src/tasks.js","desde":1,"hasta":4},
                     "Epartial":{"repo":B,"ruta":"src/filter.js","desde":1,"hasta":4}}
    s["referencias_presentadas"]={"Efull":True}
    s["clasificacion"]={A:{"pertinente":True,"referencias":["Efull"],"capacidades":["Crear tareas"]}}
    view=inv._avance(s)
    assert view["capacidades_con_indicios_clasificados"]==["Crear tareas"]
    assert view["capacidades_sin_indicios_clasificados"]==["Filtrar tareas"]
    assert view["candidatos_no_clasificados_no_obligatorios"]==1
    assert view["fuentes_con_fragmentos_completos"]==[{"repo":A,"referencias_completas":1,
        "muestra":[["Efull","src/tasks.js",1,4]],"clasificada":True,"pertinente":True}]
    assert not view["evidencias_recientes"][-1]["presentada_completa"]
    print("PASS progress ledger: complete references, real classified coverage, explicit gaps")


def ventanas_priorizan_evidencia():
    # Reproduce the real pilot shape: five individually useful code ranges
    # and one directory result exceed the combined context window. Uniform
    # slicing previously made all five code references partial.
    rows=[]
    for i,n in enumerate((20,24,26,26,30)):
        result={"repo":A,"commit":SHAS[A],"ruta":f"src/file{i}.js",
                "referencia":f"Efixture{i}","desde":1,"hasta":n,
                "lineas":[{"linea":j,"texto":"x"*(40+i*3)} for j in range(1,n+1)]}
        rows.append({"indice":i+1,"accion":"leer","solicitud":{"repo":A,"ruta":result["ruta"],"desde":1,"hasta":n},
                     "resultado":result,"reutilizada":False})
    rows.append({"indice":6,"accion":"listar","resultado":{"entradas":[{"ruta":"src/App.jsx","tipo":"file"}]},
                 "reutilizada":False})
    raw={"accion":"lote","resultado":{"operaciones":rows}}
    assert inv._bytes_json(raw)>inv.CONTEXTO_LOTE_BYTES
    old_limit=max(500,(inv.CONTEXTO_LOTE_BYTES-1200)//len(rows))
    old=[inv._vista_resultado(f["resultado"],old_limit) for f in rows]
    assert all(r.get("vista_parcial") for r in old[:5])
    view=inv._vista_ultimo(raw)
    assert inv._bytes_json(view)<=inv.CONTEXTO_LOTE_BYTES
    projected=[f["resultado"] for f in view["resultado"]["operaciones"]]
    complete=[i for i,r in enumerate(projected[:5]) if not r.get("vista_parcial")]
    assert len(complete)>=3,complete
    for i in complete:assert projected[i]==rows[i]["resultado"]
    assert all(projected[i]["referencia"]==rows[i]["resultado"]["referencia"] for i in range(5))
    assert all(len(rows[i]["resultado"]["lineas"])==rows[i]["resultado"]["hasta"] for i in range(5))
    print("PASS adaptive context: uniform 0 complete code excerpts, adaptive",len(complete),"; exact refs and window preserved")


async def referencia_parcial():
    s=inv.nuevo_estado()
    def grade():
        return op("clasificar",repo=A,pertinente=True,motivo="Observed",
                  referencias=[ref(s,A,hasta=2)],capacidades_encontradas=["Crear tareas"])
    async def read(repo,sha,path,first,last):
        return {"ruta":path,"desde":first,"hasta":last,"lineas":[
            {"linea":i,"texto":"x"*4800} for i in range(first,last+1)]}
    def reject(ctx):
        assert all(x["resultado"]["vista_parcial"] for x in ctx["ultimo_resultado"]["resultado"]["operaciones"])
        return grade()
    def recover(ctx):
        assert "error" in ctx["ultimo_resultado"]["resultado"]
        assert not s["clasificacion"]
        return op("recuperar",repo=A,referencias=[ref(s,A,hasta=2)])
    def approve(ctx):
        assert not ctx["ultimo_resultado"]["resultado"].get("vista_parcial")
        assert ref(s,A,hasta=2) in s["referencias_presentadas"]
        return grade()
    with patch.object(gh,"buscar",AsyncMock(return_value={"repos":[CANDS[A]]})),patch.object(gh,"fijar",AsyncMock(return_value={"commit":SHAS[A]})),patch.object(gh,"leer",side_effect=read) as tool:
        r,_=await drive(s,[buscar("tasks"),lote(leer(A,hasta=2),leer(A,"src/other.js",hasta=2)),
                           reject,recover,approve,op("catalogo",repo=A,pagina=2,cantidad=1),
                           op("finalizar",motivo="Evidence recovered")])
        assert tool.await_count==2
    assert r["repos"][0]["pertinente"] and len(r["repos"][0]["evidencia_inspeccion"])==1
    print("PASS evidence: partial view cannot authorize classification; recovery enables exact reference")


async def invalid():
    # The actual provider-facing schema must not duplicate operation fields.
    schema=inv.TurnoIA.model_json_schema()
    assert set(schema["properties"])=={"accion","operaciones","motivo","memoria"}
    assert len(json.dumps(schema))<len(json.dumps(inv.Decision.model_json_schema()))
    assert inv.TurnoIA.model_validate(buscar("tasks")).decision().accion=="buscar"
    try:inv.TurnoIA.model_validate(lote(op("finalizar")))
    except ValidationError:pass
    else:raise AssertionError("Provider-facing batch must reject nested finalization")
    try:inv.Decision.model_validate(lote(op("finalizar")))
    except ValidationError:pass
    else:raise AssertionError("Finalization inside a batch must be refused")
    try:inv.Decision.model_validate(lote(*[buscar(str(i)) for i in range(inv.VENTANA_LOTE+1)]))
    except ValidationError:pass
    else:raise AssertionError("Per-turn window must be enforced")
    s=inv.nuevo_estado()
    # Guessed repo returned during the same batch is still not observed by model.
    with patch.object(gh,"buscar",AsyncMock(return_value={"repos":[CANDS[A]]})),patch.object(gh,"fijar",AsyncMock()) as pin:
        def verify(ctx):
            rows=ctx["ultimo_resultado"]["resultado"]["operaciones"]
            assert "error" in rows[1]["resultado"]
            return op("finalizar",motivo="Observed")
        await drive(s,[lote(buscar("tasks"),leer(A)),verify])
        pin.assert_not_awaited()
    s=inv.nuevo_estado()
    with patch.object(ia,"estructurado",AsyncMock(return_value=inv.Decision(accion="lote"))) as model:
        try:await inv.investigar(REQ,{},estado=s,spari=True)
        except ValueError:pass
        else:raise AssertionError("Repeated invalid decision must stop")
        assert model.await_count==2
    print("PASS validation: no nested finalization, no invented dependencies, invalid repeat stops")


async def main():
    single,st,seconds1,_=await compare(False)
    batched,bt,seconds2,_=await compare(True)
    assert single["repos"]==batched["repos"] and single["cobertura_spari"]==batched["cobertura_spari"]
    assert single["motivo"]==batched["motivo"]
    assert single["estadisticas"]["turnos_ia"]==10
    assert batched["estadisticas"]["turnos_ia"]==4
    assert single["estadisticas"]["acciones"]==batched["estadisticas"]["acciones"]==10
    assert st.peak==1 and 1<bt.peak<=inv.CONCURRENCIA_GITHUB
    assert sorted(st.calls)==sorted(bt.calls)
    report={"mode":"controlled_latency_fixture","same_repositories_evidence_and_coverage":True,
            "single":{"turns":10,"seconds":seconds1,"peak_remote_concurrency":st.peak,"tool_calls":len(st.calls)},
            "batched":{"turns":4,"seconds":seconds2,"peak_remote_concurrency":bt.peak,"tool_calls":len(bt.calls)}}
    print("BENCHMARK",json.dumps(report))
    await cache_and_security()
    await interruption()
    await vistas_grandes()
    registro_fuentes_y_cobertura()
    ventanas_priorizan_evidencia()
    await referencia_parcial()
    await invalid()
    if "--report" in sys.argv:
        out=Path(__file__).resolve().parents[2]/"qa"/"reports"/"investigador-lotes.json"
        out.parent.mkdir(parents=True,exist_ok=True)
        out.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print("PASS all grouped research regressions; no real inference used")


if __name__=="__main__":
    try:asyncio.run(main())
    finally:ISOLATION.cleanup()
