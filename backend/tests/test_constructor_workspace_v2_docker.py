"""Native V2 multi-source, multi-service delivery regression.
Real Python/Redis containers, browser and ZIP reconstruction. Model and scanner
responses are controlled; this is NOT a real-provider public repository pilot.
"""
import asyncio
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import sys
import tempfile
from unittest.mock import AsyncMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from test_ensamblaje_v4 import archive

SERVER = """from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import socket,json

def redis(*args):
    with socket.create_connection(('cache',6379),timeout=3) as s:
        s.sendall(('*'+str(len(args))+'\\r\\n'+''.join('$'+str(len(a.encode()))+'\\r\\n'+a+'\\r\\n' for a in args)).encode())
        f=s.makefile('rb');head=f.readline()
        if head.startswith(b'$'):
            n=int(head[1:]);return f.read(n).decode() if n>=0 else None
        return head.decode().strip()

class Handler(BaseHTTPRequestHandler):
    def send(self,status,data):
        self.send_response(status);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(json.dumps(data).encode())
    def body(self):return json.loads(self.rfile.read(int(self.headers['Content-Length'])))
    def asset(self,file,mime):
        self.send_response(200);self.send_header('Content-Type',mime);self.end_headers();self.wfile.write(Path(file).read_bytes())
    def do_GET(self):
        if self.path=='/':return self.asset('index.html','text/html')
        if self.path=='/ui.js':return self.asset('ui.js','application/javascript')
        if self.path=='/health':return self.send(200,{'ok':redis('PING')=='+PONG'})
        if self.path=='/api/quote':return self.send(200,{'total':0})
        if self.path=='/api/reservations/1':
            v=redis('GET','reservation');return self.send(200,json.loads(v)) if v else self.send(404,{})
        return self.send(404,{})
    def do_POST(self):
        if self.path!='/api/reservations':return self.send(404,{})
        data={'id':1,**self.body()};redis('SET','reservation',json.dumps(data));return self.send(201,data)
    def do_PUT(self):
        if self.path!='/api/reservations/1' or not redis('GET','reservation'):return self.send(404,{})
        data={'id':1,**self.body()};redis('SET','reservation',json.dumps(data));return self.send(200,data)
    def do_DELETE(self):
        if self.path!='/api/reservations/1':return self.send(404,{})
        redis('DEL','reservation');self.send_response(204);self.end_headers()

ThreadingHTTPServer(('0.0.0.0',8081),Handler).serve_forever()
"""
HTML='<!doctype html><html lang="es"><head><meta charset="utf-8"><title>Hotel reservas</title></head><body><main><h1>Hotel reservas</h1><button>Calcular reserva</button><p id="total">Sin calcular</p></main><script src="/ui.js"></script></body></html>'
UI="""document.querySelector('button').addEventListener('click',async()=>{
  const r=await fetch('/api/quote');
  const value=await r.json();
  document.querySelector('#total').textContent='Total: '+value.total;
});
"""
DONOR="def total(noches):\n    return noches * 125\n"


async def run(tmp):
    from app import store, workspace, orquestador as o, orquestacion, ensamblaje, ia, orquestacion_v2 as v2, runtime_docker as d, entrega_local, trasplante as tr
    from app.agentes import constructor_workspace_v2 as cv, constructor_universal as u, tester, tester_e2e as e2e, tester_playwright as pw4, tester_autonomo as explorer
    from app.validacion import preflight, fuentes_docker, interacciones
    from playwright.async_api import async_playwright, expect

    workspace.inicializar()
    run_id=secrets.token_hex(8)
    pid="qa-constructor-v2-"+run_id; independent=pid+"-zip"
    version=secrets.token_hex(8)
    seg={"estado":"sin_hallazgos","pruebas":[]}
    sources=[
        ("fixture/hotel-base",{"server.py":SERVER,"index.html":HTML,"ui.js":UI,"LICENSE":"MIT fixture base"}),
        ("fixture/hotel-pricing",{"reservation_price.py":DONOR,"LICENSE":"MIT fixture donor"}),
    ]
    cs=[];roots={};archives=[]
    for i,(repo,files) in enumerate(sources):
        raw=archive(files);root=tmp/("source-"+str(i));preflight.extraer(raw,root)
        sha=str(i+1)*40;workspace.original(pid,sha,raw)
        roots[repo]=root;archives.append(raw)
        cs.append({"repo":repo,"commit":sha,"sha256":hashlib.sha256(raw).hexdigest(),
            "licencia":"MIT","constructor":"Docker" if i==0 else None,"seguridad":seg,
            "estrategia":"base" if i==0 else "fuente","evidencia":ensamblaje.inspeccionar(root)})
    assert not ensamblaje.contrato(cs,permitir_fuentes=True)
    runtime=await asyncio.to_thread(d.planificar,{"servicios":[
        {"nombre":"web","imagen":"python:3.12-alpine","comando":["python","server.py"],"depende":["cache"]},
        {"nombre":"cache","imagen":"redis:7-alpine","usuario":"999:1000","codigo":False,"comando":["redis-server","--appendonly","yes"],"volumenes":{"data":"/data"},"salud":["redis-cli","ping"]}],
        "entrada":"web","puerto":8081,"salud_http":"/health",
        "build":[{"servicio":"web","comando":["python","-m","py_compile","server.py"]}],
        "crud":{"ruta":"/api/reservations","crear":{"guest":"QA inicial","nights":2},"actualizar":{"guest":"QA editado","nights":3}}})
    roles={r:{"proveedor":"codex","modelo":"fixture"} for r in orquestacion.ROLES}
    crud="CRUD y persistencia de reservas tras reiniciar"
    precio="Al pulsar Calcular reserva se muestra Total: 250 para dos noches"
    criterios=[crud,precio]
    refs=[{"repo":c["repo"],"commit":c["commit"],"ruta":r,"id":"P"+str(i)} for i,(c,r) in enumerate(zip(cs,("server.py","reservation_price.py")))]
    cobertura=[
        {"requisito":crud,"repos":[cs[0]["repo"]],"enfoque":"Reusar CRUD de la base","archivos":[],"nuevos":[],
         "evidencias_reuso":[refs[0]],"comprobacion":{"tipo":"crud_api","texto":"/api/reservations"}},
        {"requisito":precio,"repos":[c["repo"] for c in cs],"enfoque":"Integrar cotizacion donante en API",
         "archivos":["server.py"],"nuevos":["reservation_price.py"],"evidencias_reuso":refs,
         "delta_propio":"Conectar funcion de precios a la ruta existente","comprobacion":{"tipo":"boton_y_texto","boton":"Calcular reserva","texto":"Total: 250"}}]
    for c in cobertura:c["trasplante"]=tr.contrato_criterio(c,{x["repo"]:x for x in cs},roots,cs[0]["repo"])
    hs=v2.construir_historias(criterios,cobertura,cs,roles)
    for h in hs:h.update(metodologia="skills-v1",spari=True,infraestructura=runtime["contrato"])
    plan={"esquema":2,"version":version,"aprobado":True,"bloqueos":[],"componentes":cs,
          "tareas":orquestacion.tareas(cs),"criterios":criterios,"ciclos":None,"historias":hs,"roles":roles,
          "runtime":runtime,"metodologia":"skills-v1","metodologia_pruebas":"tester-v3",
          "trasplante_version":tr.VERSION,"trasplante_revision":tr.REVISION,
          "propuesta":{"resumen":"Fixture full-stack","cobertura":cobertura,"pendientes":[],"constructor_workspace":cv.VERSION}}
    plan["trasplante_hash"]=plan["trasplante_aprobado"]=tr.sello(plan)
    u.comprobar_plan(plan)
    req={"nombre_negocio":"Hotel reservas","funcionalidades":criterios,"criterios_aceptacion":criterios,"fuera_de_alcance":[]}
    await store.put_project({"id":pid,"spari":True,"trasplante":True,"status":"trabajando","etapa_orquestacion":"construccion",
        "conexion":{"proveedor":"codex","modelo":"fixture","sesion":"sesion_fixture_v2_00001"},"categoria":"general",
        "requisitos":req,"uso":ia.uso_nuevo(),"events":[],"correcciones":0,"plan_integracion":plan,
        "seleccion":[c["repo"] for c in cs],"candidatos":[{"repo":cs[0]["repo"],"url":"https://github.com/fixture/hotel-base",
            "estrellas":1,"ultimo_cambio":"2026-12-15","licencia":"MIT","constructor":"Docker"}]})
    steps=[
        {"accion":"cantidad","rol":"texto","nombre":"Total: 250","valor":"0"},
        {"accion":"visible","rol":"texto","nombre":"Sin calcular"},
        {"accion":"pulsar","rol":"button","nombre":"Calcular reserva"},
        {"accion":"cantidad","rol":"texto","nombre":"Total: 250","valor":"1"},
        {"accion":"ausente","rol":"texto","nombre":"Sin calcular"},
    ]
    calls=[];ops=[];observed=[]
    async def model(tarea,system,prompt,schema,max_tokens=8000):
        calls.append(schema.__name__)
        if schema==tester.Informe:return schema(resumen="Fixture comprobado",problemas=[])
        ctx=json.loads(prompt)
        if schema==cv.Accion:
            i=len(ops);last=ctx["ultimo_resultado"] or {};ops.append(i)
            if i==0:return schema(accion="leer_fuente",repo=cs[1]["repo"],archivo="reservation_price.py")
            if i==1:return schema(accion="copiar",archivo="reservation_price.py",referencia=last["referencia"],motivo="Reutilizar funcion de cotizacion")
            if i in (2,4,7):return schema(accion="leer",archivo="server.py")
            if i==3:return schema(accion="editar",archivo="server.py",referencia=last["referencia"],buscar="import socket,json",reemplazar="import socket,json\nfrom reservation_price import total as quote",motivo="Conectar modulo")
            if i==5:return schema(accion="editar",archivo="server.py",referencia=last["referencia"],buscar="return self.send(200,{'total':0})",reemplazar="return self.send(200,{'total':quote(2)}",motivo="Prueba de reparacion de sintaxis")
            if i==6:return schema(accion="probar")
            if i==7:raise AssertionError("unreachable")
            if i==8:return schema(accion="editar",archivo="server.py",referencia=last["referencia"],buscar="return self.send(200,{'total':quote(2)}",reemplazar="return self.send(200,{'total':quote(2)})",motivo="Corregir sintaxis observada")
            if i==9:return schema(accion="finalizar",motivo="Donante integrado y fallo corregido")
            raise AssertionError(("unexpected constructor step",i,last))
        if schema==v2.Revision:return schema(decision="aprobar",evidencia="Revision controlada de codigo")
        if schema==tester.Informe:return schema(resumen="Fixture comprobado",problemas=[])
        if schema==e2e.PlanPruebas:return schema(accion="planificar",escenarios=[{"id":"precio","objetivo":precio,"resultado":"Total: 250","modo":"flujo"}])
        if schema==pw4.GeneracionCompacta:
            assert ctx["escenario"]["id"]=="precio"
            ref=re.search(r'button "Calcular reserva".*?\[ref=(e[0-9]+)\]',ctx["vista_real"]).group(1)
            return schema(pasos=[{"a":x["accion"],"t":[ref] if x["accion"]=="pulsar" else [x["rol"],x["nombre"]],"v":x.get("valor","")} for x in steps])
        if schema==e2e.Cobertura:
            return schema(suficiente=True,escenarios_cubiertos=["crud"] if ctx.get("criterio")==crud else ["precio"],motivo="Cobertura fixture")
        if schema==explorer.Decision:
            n=ctx["acciones_ejecutadas"]
            if n<len(steps):return schema(accion="interactuar",paso=steps[n])
            return schema(accion="finalizar",motivo="Exploracion fixture")
        raise AssertionError(schema)
    async def structured(tarea,system,prompt,schema,max_tokens=8000):
        if schema==cv.Accion and len(ops)==7:
            ctx=json.loads(prompt);last=ctx["ultimo_resultado"]
            assert last["estado"]=="fallo" and any(r["id"]=="build" and r["estado"]=="fallo" for r in last["controles"]),last
            observed.append(last)
        return await model(tarea,system,prompt,schema,max_tokens)
    try:
        with patch.object(preflight,"archivo",new=AsyncMock(return_value=seg)),patch.object(preflight,"revisar",new=AsyncMock(return_value=seg)),patch.object(preflight,"antivirus",new=AsyncMock(return_value={"estado":"ok","detalle":"scanner fixture"})),patch.object(d,"auditar_imagenes",new=AsyncMock()),patch.object(fuentes_docker,"inventario",new=AsyncMock(return_value=({"estado":"ok","detalle":"fixture"},[]))),patch.object(fuentes_docker,"osv_purls",new=AsyncMock(return_value=set())),patch.object(ia,"estructurado",side_effect=structured):
            await o.construir(pid,cs[0]["repo"],"http://127.0.0.1:8000")
        p=store.get_project(pid)
        assert p["status"]=="listo",(p.get("error"),calls,p.get("validacion"),p.get("aceptacion"))
        assert p["resultado_funcional"]=="verificado" and len(observed)==1
        assert all(e2e.resultado_completo(h,r) for h,r in zip(p["plan_integracion"]["historias"],p["aceptacion"]))
        assert p["plan_integracion"]["historias"][1]["revision"]["constructor"]["perfil"]==cv.VERSION
        assert p["plan_integracion"]["historias"][1]["suite_e2e"] and "GeneracionCompacta" in calls and "Generacion" not in calls
        assert p["estado_edicion"] is None
        snapshot=entrega_local.ruta(pid,p["version_entrega"])
        prov=json.loads((snapshot/"openmeld-docs/trasplante/PROVENANCE.json").read_text(encoding="utf8"))
        atr=prov["historias"][1]["atribuciones"]
        assert len(atr)==1 and atr[0]["sha256_texto"]==hashlib.sha256(DONOR.encode()).hexdigest()
        raw=workspace.entrega(pid).read_bytes();digest=hashlib.sha256(raw).hexdigest()
        assert digest==p["entrega_sha256"]
        clean=tmp/"clean-zip";preflight.extraer(raw,clean)
        assert (clean/"reservation_price.py").read_text(encoding="utf8")==DONOR
        assert (clean/"openmeld-runtime/compose.yaml").is_file()
        print("PASS native V2: real Docker build failure repaired within continuous agent loop, Python/Redis CRUD restart, protected Playwright V4, provenance, ZIP",flush=True)

        # No AI or original workspace: build the source files from a clean ZIP
        # extraction and a fresh runtime identity derived from its own contract.
        source=tmp/"independent-source";source.mkdir()
        import shutil
        for name in ("server.py","reservation_price.py","index.html","ui.js","LICENSE"):
            shutil.copyfile(clean/name,source/name)
        contract=json.loads((clean/"openmeld-runtime/contrato.json").read_text(encoding="utf8"))
        fresh=await asyncio.to_thread(d.planificar,contract)
        exported=json.loads((clean/"openmeld-runtime/compose.yaml").read_text(encoding="utf8"))
        assert {n:x["image"] for n,x in exported["services"].items()}=={**{n:x["digest"] for n,x in fresh["imagenes"].items()},"proxy":fresh["proxy"]["digest"]}
        with patch.object(preflight,"revisar",new=AsyncMock(return_value=seg)),patch.object(preflight,"antivirus",new=AsyncMock(return_value={"estado":"ok","detalle":"scanner fixture"})),patch.object(d,"auditar_imagenes",new=AsyncMock()),patch.object(fuentes_docker,"inventario",new=AsyncMock(return_value=({"estado":"ok","detalle":"fixture"},[]))),patch.object(fuentes_docker,"osv_purls",new=AsyncMock(return_value=set())),patch.object(ia,"estructurado",side_effect=AssertionError("No AI in ZIP audit")):
            checks,hf,url,ev=await d.validar(independent,version,fresh,source,"Hotel reservas",tmp/"independent.png")
        assert {"build","runtime_multi","crud_multi","humo","av_runtime","artefacto_audit"}<={r["id"] for r in checks if r["estado"]=="ok"},checks
        assert ev["crud_api"]["operaciones"]==["crear","leer","actualizar","reiniciar","leer","eliminar","404"]
        async with async_playwright() as pw:
            browser=await pw.chromium.launch()
            try:
                ctx=await interacciones.contexto(browser,url)
                try:
                    page,errors=await interacciones.abrir(ctx,url)
                    await expect(page.get_by_text("Sin calcular",exact=True)).to_be_visible()
                    await page.get_by_role("button",name="Calcular reserva").click()
                    await expect(page.get_by_text("Total: 250",exact=True)).to_be_visible()
                    assert not errors
                finally:await ctx.close()
            finally:await browser.close()
        target=Path(".openmeld/qa-constructor-v2")/run_id;target.mkdir(parents=True,exist_ok=False)
        (target/"delivery.zip").write_bytes(raw)
        report={"scope":"controlled_fixture_real_docker_chromium_zip","run":run_id,"no_paid_ai":True,
            "model":"controlled","scanners":"controlled","constructor_operations":len(ops),
            "build_failure_repaired":True,"criteria":[{"id":h["id"],"state":r["estado"]} for h,r in zip(p["plan_integracion"]["historias"],p["aceptacion"])],
            "zip":str(target/"delivery.zip"),"zip_sha256":digest,"bytes":len(raw),
            "independent_rebuild":True,"independent_controls":[{"id":r["id"],"state":r["estado"]} for r in checks],
            "donor_provenance":"exact fixture source","runtime":"Python+Redis","public_pilot":False}
        out=Path("qa/reports")/("constructor-v2-fixture-"+run_id+".json")
        out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(report,indent=2),encoding="utf8")
        print("PASS independent ZIP rebuild, real CRUD restart and Chromium price; "+str(out),flush=True)
        print(json.dumps(report),flush=True)
    finally:
        for name in (independent,pid):
            await asyncio.to_thread(d.detener,name,True)


if __name__=="__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-constructor-v2-fixture-") as td:
        root=Path(td)
        os.environ.update(OPENFORGE_DATA=str(root/"db.json"),OPENFORGE_LOCAL="1",OPENFORGE_MOCK="1",
            OPENFORGE_SESIONES=str(root/"sessions"),SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
        asyncio.run(run(root))
