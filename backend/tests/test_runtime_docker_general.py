"""Real Docker fixture in two stacks; no third-party repository, real IA or credentials."""
import asyncio,json,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-general-fixture-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import runtime_docker as d,workspace
    from pydantic import ValidationError
    import httpx
    from playwright.async_api import async_playwright
    workspace.inicializar()
    source=Path(tmp)/"source";source.mkdir()
    (source/"LICENSE").write_text("MIT fixture",encoding="utf-8")
    (source/"server.py").write_text("""from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import socket
def redis(*args):
    with socket.create_connection(('cache',6379),timeout=3) as s:
        s.sendall(('*'+str(len(args))+'\\r\\n'+''.join('$'+str(len(a))+'\\r\\n'+a+'\\r\\n' for a in args)).encode())
        f=s.makefile('rb')
        head=f.readline()
        if head.startswith(b'$'):
            n=int(head[1:])
            return f.read(n).decode() if n>=0 else ''
        return head.decode().strip()
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path=='/health': body=redis('PING').encode()
        elif self.path=='/': body=b'<html><body><h1>Python + Redis</h1></body></html>'
        elif self.path=='/api/count': body=redis('GET','count').encode()
        else: self.send_error(404);return
        self.send_response(200);self.send_header('Content-Type','text/html' if self.path=='/' else 'text/plain');self.end_headers();self.wfile.write(body)
    def do_POST(self):
        redis('SET','count','42')
        self.send_response(200);self.end_headers();self.wfile.write(b'ok')
ThreadingHTTPServer(('0.0.0.0',8081),Handler).serve_forever()
""",encoding="utf-8")
    (source/"server.js").write_text("""const http=require('node:http');http.createServer((req,res)=>{res.setHeader('content-type','text/html');res.end('<h1>Node runtime</h1>')}).listen(8082,'0.0.0.0');""",encoding="utf-8")
    base={"servicios":[{"nombre":"web","imagen":"python:3.12-alpine","comando":["python","server.py"],"depende":["cache"]},{"nombre":"cache","imagen":"redis:7-alpine","usuario":"999:1000","codigo":False,"comando":["redis-server","--appendonly","yes"],"volumenes":{"data":"/data"},"salud":["redis-cli","ping"]}],"entrada":"web","puerto":8081,"salud_http":"/health","build":[{"servicio":"web","comando":["python","-m","py_compile","server.py"]}]}
    for bad in ({"privileged":True},{"volumenes":{"a":"/var/run/docker.sock"}},{"imagen":"evil.example.com/image:latest"},{"usuario":"0:0"},{"nombre":"proxy"}):
        x={**base,"servicios":[{**base["servicios"][0],**bad},base["servicios"][1]]}
        try:d.ContratoGeneral.model_validate(x)
        except ValidationError:pass
        else:raise AssertionError("Unsafe declaration admitted: "+str(bad))
    async def run():
        pid="general-python";version="g"*16
        runtime=await asyncio.to_thread(d.planificar,base)
        # Fixture runtime test isolates container behavior; no claim that image scanners passed.
        h=await d.preparar(pid,version,runtime,source)
        try:
            url=await d.iniciar(pid,version,True,h)
            async with httpx.AsyncClient(trust_env=False) as c:
                assert (await c.get(url+"/health")).text=="+PONG"
                assert (await c.post(url+"/api/count",json={})).status_code==200
                assert (await c.get(url+"/api/count")).text=="42"
            d.detener_prueba(pid,version)
            url=await d.iniciar(pid,version,False,h)
            async with httpx.AsyncClient(trust_env=False) as c:
                assert (await c.get(url+"/api/count")).text==""
                assert (await c.post(url+"/api/count",json={})).status_code==200
            d.detener(pid)
            url=await d.iniciar(pid,version,False,h)
            async with httpx.AsyncClient(trust_env=False) as c:
                assert (await c.get(url+"/api/count")).text=="42"
            async with async_playwright() as p:
                browser=await p.chromium.launch()
                page=await browser.new_page()
                await page.goto(url);await page.get_by_role("heading",name="Python + Redis").wait_for()
                await browser.close()
            print("Python + Redis: actual Docker build, HTTP, Chromium, isolated test volume and persisted user data",flush=True)
            out=Path(tmp)/"portable";out.mkdir()
            d.exportar(out,runtime,pid,version)
            compose=json.loads((out/"openmeld-runtime"/"compose.yaml").read_text())
            assert compose["services"]["web"]["image"].startswith("python@sha256:") and compose["networks"]["private"]["internal"]
            assert "state.json" not in [f.name for f in out.rglob("*")]
        finally:await asyncio.to_thread(d.detener,pid,True)
        pid="general-node";version="n"*16
        runtime=await asyncio.to_thread(d.planificar,{"servicios":[{"nombre":"site","imagen":"node:22-alpine","comando":["node","server.js"]}],"entrada":"site","puerto":8082,"build":[{"servicio":"site","comando":["node","--check","server.js"]}]})
        h=await d.preparar(pid,version,runtime,source)
        try:
            url=await d.iniciar(pid,version,True,h)
            async with httpx.AsyncClient(trust_env=False) as c:assert "Node runtime" in (await c.get(url)).text
            print("Same engine, different Node stack and HTTP port; unsafe declarations rejected",flush=True)
        finally:await asyncio.to_thread(d.detener,pid,True)
    asyncio.run(run())
