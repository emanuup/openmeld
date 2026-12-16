"""V3 tool/navigation and provider-independent safety regressions.
HTTP and model transport are controlled; Tree-sitter workers are real.
"""
import asyncio
import base64
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
import httpx

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
isolation=tempfile.TemporaryDirectory(prefix="openmeld-v3-test-")
os.environ.update(OPENFORGE_LOCAL="1",OPENFORGE_DATA=str(Path(isolation.name)/"db.json"),
                  OPENFORGE_SESIONES=str(Path(isolation.name)/"sessions"),
                  SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
from app import ia
from app.ia import modelos_disponibles as md
from app.agentes import investigador as inv
from app.herramientas import github_investigacion as gh
from app.ia.proveedores import CLIS

A="fixture/tasks";B="fixture/other";SHA="a"*40;TREE="b"*40
TOKEN="ghp_"+"Q"*30
PAYLOAD="\n".join([
    "export function createTask(title) {", "  return {title, done:false};", "}",
    "const token = '"+TOKEN+"';",
    "export const filterTasks = (tasks) => tasks.filter(t => !t.done);",
    "export function saveTasks(tasks) {", '  localStorage.setItem("tasks", JSON.stringify(tasks));', "}",
]).encode()

def fixture():
    calls=[];clients=[]
    client_class=httpx.AsyncClient
    async def respond(req):
        assert req.url.host=="api.github.com" and req.method=="GET"
        assert "authorization" not in req.headers and "cookie" not in req.headers
        path=req.url.path;calls.append(path)
        await asyncio.sleep(.005)
        if path.endswith("/git/commits/"+SHA):
            return httpx.Response(200,json={"sha":SHA,"tree":{"sha":TREE}})
        if path.endswith("/git/trees/"+TREE):
            assert req.url.params["recursive"]=="1"
            return httpx.Response(200,json={"sha":TREE,"truncated":False,"tree":[
                {"path":"src","type":"tree","mode":"040000"},
                {"path":"src/tasks.js","type":"blob","mode":"100644","size":len(PAYLOAD)},
                {"path":"src/filter.js","type":"blob","mode":"100644","size":15},
                {"path":".env","type":"blob","mode":"100644"},
                {"path":"private.key","type":"blob","mode":"100644"},
                {"path":"src/link","type":"blob","mode":"120000"},
                {"path":"src/submodule","type":"commit","mode":"160000"},
                {"path":"src/"+TOKEN,"type":"blob","mode":"100644"}
            ]})
        if path.endswith("/contents/src/tasks.js"):
            assert req.url.params["ref"]==SHA
            return httpx.Response(200,json={"type":"file","encoding":"base64","size":len(PAYLOAD),
                                           "content":base64.b64encode(PAYLOAD).decode()})
        if path.endswith("/contents/src"):
            return httpx.Response(200,json=[{"path":"src/tasks.js","type":"file","size":len(PAYLOAD)},
                                            {"path":"src/filter.js","type":"file","size":15}])
        if path.endswith("/commits/main"):
            return httpx.Response(200,json={"sha":SHA})
        if path.endswith("/quota"):return httpx.Response(429,json={})
        raise AssertionError("Unexpected request "+path)
    def factory(**kw):
        assert kw["trust_env"] is False and kw["follow_redirects"] is False
        c=client_class(transport=httpx.MockTransport(respond),**kw)
        clients.append(c);return c
    return calls,clients,factory

async def tools():
    calls,clients,factory=fixture()
    with patch.object(gh.httpx,"AsyncClient",side_effect=factory):
        async with gh.recursos() as scope:
            m=await gh.mapa(A,SHA,consulta="filter tasks",cantidad=1)
            m2=await gh.mapa(A,SHA,consulta="filter tasks",pagina=2,cantidad=1)
            assert m["total_mapa"]==3 and m["entradas"][0]["ruta"]=="src/filter.js"
            assert m2["entradas"][0]["ruta"]=="src/tasks.js"
            assert not m["truncado_github"]
            x,y=await asyncio.gather(gh.leer(A,SHA,"src/tasks.js",1,3),gh.leer(A,SHA,"src/tasks.js",4,8))
            assert len(x["lineas"])==3 and y["lineas"][0]["oculta"]
            z=await gh.mapa(A,SHA,"src/tasks.js","save tasks",1,50)
            assert z["motor"]=="tree-sitter",z
            assert any(r["nombre"]=="saveTasks" and r["desde"]==6 for r in z["simbolos"]),z
            assert any(r["nombre"]=="filterTasks" and r["desde"]==5 for r in z["simbolos"]),z
            assert not any(r["desde"]==4 for r in z["simbolos"])
            loc=await gh.localizar(A,SHA,"src/tasks.js","localStorage",1,3)
            assert loc["coincidencia_linea"]==7 and loc["lineas"][-1]["linea"]==8
            assert "localStorage" in next(l["texto"] for l in loc["lineas"] if l["linea"]==7)
            absent=await gh.localizar(A,SHA,"src/tasks.js",TOKEN,1,3)
            assert "error" in absent
            assert TOKEN not in json.dumps([m,m2,x,y,z,loc,absent])
            assert len(calls)==3,calls  # two tree requests, one full redacted file
            assert scope.aciertos>=3 and len(clients)==1
            await gh.listar(A,SHA,"src",1,1);await gh.listar(A,SHA,"src",2,1)
            assert len(calls)==4
            n=len(calls)
            for path in (".env","private.key","../outside","src/"+TOKEN):
                try:await gh.mapa(A,SHA,path)
                except ValueError:pass
                else:raise AssertionError("Forbidden map path")
            assert len(calls)==n
            await gh.leer(B,SHA,"src/tasks.js",1,1)
            assert len(calls)==n+1  # repo isolation, even same synthetic sha
            try:await gh._get("/quota")
            except gh.Interrumpida:pass
            else:raise AssertionError("Expected rate limit")
            n=len(calls)
            try:await gh._get("/never")
            except gh.Interrumpida:pass
            else:raise AssertionError("Expected shared stop")
            assert len(calls)==n
        assert clients[0].is_closed
        async with gh.recursos() as next_scope:
            await gh.leer(A,SHA,"src/tasks.js",1,1)
            assert next_scope.aciertos==0
        assert len(clients)==2 and clients[1].is_closed
        async def cancellable():
            async with gh.recursos():
                started.set()
                await asyncio.sleep(60)
        started=asyncio.Event();task=asyncio.create_task(cancellable())
        await started.wait();task.cancel()
        try:await task
        except asyncio.CancelledError:pass
        assert clients[-1].is_closed
    print("PASS pooled HTTP: disjoint reads + symbol map share one fetch, paginated trees/directories reuse, no credentials, isolation, cancellation, rate stop")

async def parsers():
    cases=[(".py","def create_task(title):\n    return title\n","create_task"),
           (".tsx","export function Board() { return <div />; }","Board"),
           (".ts","export class TaskStore { add(title: string) {} }","TaskStore"),
           (".js","export const createTask = x => x;","createTask")]
    for ext,code,name in cases:
        r=await gh._simbolos(code,ext,"task board")
        assert r["motor"]=="tree-sitter" and any(x["nombre"]==name for x in r["simbolos"]),r
    unknown=await gh._simbolos("fn save_task() {}\n",".rs","save_task")
    assert unknown["motor"]=="lexico" and unknown["simbolos"]
    print("PASS real Tree-sitter Python, TSX, TypeScript, JS + lexical fallback")

async def integration():
    calls,clients,factory=fixture();state=inv.nuevo_estado()
    steps=[
        inv.Decision(accion="buscar",consulta="tasks"),
        inv.Decision(accion="lote",operaciones=[inv.Operacion(accion="mapa",repo=A,consulta="tasks"),
                                              inv.Operacion(accion="mapa",repo="unknown/repo")]),
        inv.Decision(accion="mapa",repo=A,ruta="src/tasks.js",consulta="filter tasks"),
        inv.Decision(accion="clasificar",repo=A,pertinente=True,referencias=["invented-map-reference"]),
        inv.Decision(accion="localizar",repo=A,ruta="src/tasks.js",consulta="localStorage",cantidad=4),
        None,inv.Decision(accion="finalizar",motivo="Fixture coverage")
    ]
    async def model(task,system,prompt,schema,max_tokens):
        assert TOKEN not in prompt
        step=steps.pop(0)
        if step and step.accion=="mapa" and step.ruta:
            assert not state["evidencias"] and "error" in state["ultimo"]["resultado"]["operaciones"][1]["resultado"]
        if step and step.accion=="localizar":
            assert not state["evidencias"] and not state["clasificacion"]
        if step is None:
            refs=list(state["evidencias"]);assert len(refs)==1
            return inv.Decision(accion="clasificar",repo=A,pertinente=True,motivo="Observed code",referencias=refs)
        return step
    with patch.object(gh.httpx,"AsyncClient",side_effect=factory),patch.object(gh,"buscar",AsyncMock(return_value={"repos":[{"repo":A,"rama":"main"}]})),patch.object(ia,"estructurado",side_effect=model):
        r=await inv.investigar({"objetivo":"Tasks"},None,estado=state)
    assert len(r["repos"])==1 and r["repos"][0]["pertinente"] and not r["repos"][0]["verificada"]
    assert r["estadisticas"]["mapas"]==2 and r["estadisticas"]["peticiones_http"]==4
    assert len(r["repos"][0]["evidencia_inspeccion"])==1 and TOKEN not in json.dumps(state)
    assert len(clients)==1 and clients[0].is_closed
    print("PASS model-directed maps: unknown repo blocked, map cannot cite evidence, exact read required, original handoff")

async def providers():
    # Actual manager, controlled catalogue/identity/inference fixtures for each
    # existing CLI; proves the same decision schema, telemetry, no fallback.
    for name,provider in CLIS.items():
        use=ia.uso_nuevo()
        conn={"proveedor":name,"sesion":"synthetic-session","modelo":"fixture-model","revision":"fixture-revision"}
        async def reply(sid,system,prompt,schema,max_tokens,modelo=None):
            assert modelo=="fixture-model" and schema is inv.TurnoIA
            return schema.model_validate({"accion":"lote","operaciones":[{"accion":"mapa","repo":A}]}),15,12
        with patch.object(md,"validar",AsyncMock(return_value="fixture-model")) as validate,patch.object(provider,"revision_conexion",AsyncMock(return_value="fixture-revision")),patch.object(provider,"estructurado",AsyncMock(side_effect=reply)) as run:
            with ia.conexion(conn),ia.presupuesto(use):
                r=await ia.estructurado("investigacion","fixture","fixture",inv.TurnoIA,100)
            assert r.operaciones[0].accion=="mapa" and use["llamadas"]==1
            assert validate.call_args.kwargs["revision_esperada"]=="fixture-revision" and run.await_count==1
            assert use["tiempos_ia"]["investigacion"][name]["total"]["llamadas"]==1
            assert use["por_motor"][0]["proveedor"]==name
        with patch.object(md,"validar",AsyncMock(return_value="fixture-model")),patch.object(provider,"revision_conexion",AsyncMock(return_value="changed")),patch.object(provider,"estructurado",AsyncMock()) as run:
            with ia.conexion(conn),ia.presupuesto(use):
                try:await ia.estructurado("investigacion","fixture","fixture",inv.TurnoIA,100)
                except ia.IAConexionInterrumpida:pass
                else:raise AssertionError("Changed authorization accepted")
            assert run.await_count==0
    print("PASS same V3 contract for registered CLI adapters (controlled inference); revision change blocks")

async def main():
    await tools();await parsers();await integration();await providers()

if __name__=="__main__":
    try:asyncio.run(main())
    finally:isolation.cleanup()
