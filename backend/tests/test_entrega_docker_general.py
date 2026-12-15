"""Integrated V2 delivery through generic Docker, with real services and HTTP.
Scanner transports and model responses are controlled fixtures, not an external pilot.
"""
import asyncio,hashlib,io,json,os,sys,tempfile,zipfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-general-delivery-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import store,workspace,orquestador as o,orquestacion,ensamblaje,ia,orquestacion_v2 as v2,runtime_docker as d,runtime_local,entrega_local
    from app.agentes import tester,tester_e2e
    from app.validacion import preflight,fuentes_docker
    from fastapi.testclient import TestClient
    from app.main import app
    workspace.inicializar()
    source=Path(tmp)/"source";source.mkdir()
    (source/"LICENSE").write_text("MIT fixture",encoding="utf-8")
    (source/"server.py").write_text("""from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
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
    def do_GET(self):
        if self.path=='/':
            self.send_response(200);self.send_header('Content-Type','text/html');self.end_headers();self.wfile.write(b'<h1>Tasks</h1>');return
        if self.path=='/health':return self.send(200,{'ok':redis('PING')=='+PONG'})
        if self.path=='/api/tasks/1':
            v=redis('GET','task');return self.send(200,json.loads(v)) if v else self.send(404,{})
        return self.send(404,{})
    def do_POST(self):
        data={'id':1,**self.body()};redis('SET','task',json.dumps(data));return self.send(201,data)
    def do_PUT(self):
        if not redis('GET','task'):return self.send(404,{})
        data={'id':1,**self.body()};redis('SET','task',json.dumps(data));return self.send(200,data)
    def do_DELETE(self):
        redis('DEL','task');self.send_response(204);self.end_headers()
ThreadingHTTPServer(('0.0.0.0',8081),Handler).serve_forever()
""",encoding="utf-8")
    pid="general-delivery";version="g"*16;sid="sesion_fixture_00000001"
    async def run():
        runtime=await asyncio.to_thread(d.planificar,{"servicios":[{"nombre":"web","imagen":"python:3.12-alpine","comando":["python","server.py"],"depende":["cache"]},{"nombre":"cache","imagen":"redis:7-alpine","usuario":"999:1000","codigo":False,"comando":["redis-server","--appendonly","yes"],"volumenes":{"data":"/data"},"salud":["redis-cli","ping"]}],"entrada":"web","puerto":8081,"salud_http":"/health","build":[{"servicio":"web","comando":["python","-m","py_compile","server.py"]}],"crud":{"ruta":"/api/tasks","crear":{"title":"QA inicial"},"actualizar":{"title":"QA editado"}}})
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as z:
            for f in source.rglob("*"):
                if f.is_file():z.write(f,"root/"+f.relative_to(source).as_posix())
        archivo=stream.getvalue();sha="a"*40;workspace.original(pid,sha,archivo)
        seg={"estado":"sin_hallazgos","pruebas":[]}
        componentes=[{"repo":"fixture/base","commit":sha,"sha256":hashlib.sha256(archivo).hexdigest(),"licencia":"MIT","constructor":"Docker","seguridad":seg,"evidencia":ensamblaje.inspeccionar(source),"estrategia":"base"}]
        roles={r:{"proveedor":"codex","modelo":"fixture"} for r in orquestacion.ROLES}
        criterios=["CRUD y persistencia de tareas tras reiniciar"]
        cobertura=[{"requisito":criterios[0],"repos":["fixture/base"],"enfoque":"CRUD HTTP","archivos":[],"comprobacion":{"tipo":"crud_api","texto":"/api/tasks"}}]
        hs=v2.construir_historias(criterios,cobertura,componentes,roles)
        for h in hs:h["metodologia"]="skills-v1";h["infraestructura"]=runtime["contrato"]
        req={"nombre_negocio":"Tasks","funcionalidades":criterios,"criterios_aceptacion":criterios,"fuera_de_alcance":[]}
        pl={"esquema":2,"version":version,"aprobado":True,"bloqueos":[],"componentes":componentes,"tareas":orquestacion.tareas(componentes),"criterios":criterios,"ciclos":3,"historias":hs,"roles":roles,"runtime":runtime,"metodologia":"skills-v1","metodologia_pruebas":"tester-v3","propuesta":{"resumen":"fixture","cobertura":cobertura,"pendientes":[]}}
        await store.put_project({"id":pid,"status":"trabajando","etapa_orquestacion":"construccion","conexion":{"proveedor":"codex","modelo":"fixture","sesion":sid},"categoria":"general","requisitos":req,"uso":ia.uso_nuevo(),"events":[],"correcciones":0,"plan_integracion":pl,"seleccion":["fixture/base"],"candidatos":[{"repo":"fixture/base","url":"https://github.com/fixture/base","estrellas":1,"ultimo_cambio":"2026-12-01","licencia":"MIT","constructor":"Docker"}]})
        async def structured(tarea,system,prompt,schema,max_tokens):
            if schema==tester.Informe:return tester.Informe(resumen="Fixture comprobado",problemas=[])
            if schema==tester_e2e.Cobertura:return tester_e2e.Cobertura(suficiente=True,escenarios_cubiertos=["crud"],motivo="Fixture criterio CRUD cubierto.")
            raise AssertionError(schema)
        try:
            with patch.object(preflight,"archivo",new=AsyncMock(return_value=seg)),patch.object(preflight,"revisar",new=AsyncMock(return_value=seg)),patch.object(preflight,"antivirus",new=AsyncMock(return_value={"estado":"ok","detalle":"scanner fixture"})),patch.object(d,"auditar_imagenes",new=AsyncMock()),patch.object(fuentes_docker,"inventario",new=AsyncMock(return_value=({"estado":"ok","detalle":"fixture"},[]))),patch.object(fuentes_docker,"osv_purls",new=AsyncMock(return_value=set())),patch.object(ia,"estructurado",side_effect=structured):
                await o.construir(pid,"fixture/base","http://127.0.0.1:8000")
            p=store.get_project(pid)
            assert p["status"]=="listo",(p.get("error"),p.get("validacion"),p.get("aceptacion"))
            assert p["resultado_funcional"]=="verificado" and p["runtime_version"]==version
            assert all(tester_e2e.resultado_completo(h,r) for h,r in zip(p["plan_integracion"]["historias"],p["aceptacion"]))
            snap=entrega_local.ruta(pid,p["version_entrega"])
            assert (snap/"openmeld-runtime"/"compose.yaml").is_file()
            assert (snap/"openmeld-runtime"/"app"/"server.py").is_file()
            assert (await runtime_local.estado(pid,version))["estado"]=="activo"
            with zipfile.ZipFile(workspace.entrega(pid)) as z:
                assert any(n.endswith("/openmeld-runtime/compose.yaml") for n in z.namelist())
                assert not any(n.endswith("/state.json") for n in z.namelist())
            print("V2 generic pipeline: real Python + Redis CRUD persistence, protected acceptance, source + Compose ZIP",flush=True)
            with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
                # HTTP runtime ownership/lifecycle tested in the direct runtime regression.
                r=client.get(f"/api/projects/{pid}/runtime",headers={"X-Sesion":sid})
                assert r.status_code==200,r.text
            print("Owner-only runtime API responds",flush=True)
        finally:await asyncio.to_thread(d.detener,pid,True)
    asyncio.run(run())
