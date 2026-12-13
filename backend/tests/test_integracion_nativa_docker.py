"""Real Docker npm install/build + Chromium of self-authored compatible sources.

No real user project, third-party repository execution or provider inference.
The fixture creates locks from the public npm registry; the composed lock is
then installed exactly. Full product preflight is not mocked as a pass here.
"""
import asyncio,functools,io,json,os,sys,tempfile,threading,zipfile
from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args):pass
    def end_headers(self):
        self.send_header("Content-Security-Policy","default-src 'self'; connect-src 'none'; object-src 'none'")
        super().end_headers()

def save(p,v):p.write_text(json.dumps(v,indent=2),encoding="utf-8")

with tempfile.TemporaryDirectory(prefix="openmeld-native-fixture-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import workspace,ensamblaje,dependencias_integracion as deps
    from app.validacion import sandbox,preflight,navegador
    import subprocess
    sandbox.IMAGEN=subprocess.check_output(["docker","image","inspect","node:22-alpine","--format","{{.Id}}"],text=True).strip()
    assert sandbox.modo()=="docker"
    workspace.inicializar()
    host=Path(tmp)/"host";mod=Path(tmp)/"mod"
    host.mkdir();mod.mkdir();(host/"src").mkdir();(mod/"src").mkdir()
    save(host/"package.json",{"name":"fixture-host","version":"1.0.0","type":"module","scripts":{"build":"vite build"},"devDependencies":{"vite":"6.4.1"}})
    save(mod/"package.json",{"name":"fixture-module","version":"1.0.0","type":"module","scripts":{"build":"node --check src/widget.js"},"dependencies":{"escape-html":"1.0.3"}})
    save(mod/"openmeld-component.json",{"perfil":"modulo-nativo-v1","entry":"src/widget.js","tag":"fixture-native"})
    (host/"index.html").write_text('<!doctype html><html><body><main><h1>Mi panel</h1><button id="update">Actualizar</button><!-- openmeld:fixture-native --></main><script type="module" src="/src/main.js"></script></body></html>',encoding="utf-8")
    (host/"src/main.js").write_text("document.querySelector('#update').addEventListener('click',()=>document.dispatchEvent(new CustomEvent('fixture:update',{detail:'Dato compartido'})));",encoding="utf-8")
    (mod/"src/widget.js").write_text("import escape from 'escape-html'; customElements.define('fixture-native',class extends HTMLElement {connectedCallback(){this.textContent='Esperando';document.addEventListener('fixture:update',e=>{this.textContent=escape(e.detail)})}});",encoding="utf-8")
    for p in (host,mod):(p/"LICENSE").write_text("MIT fixture",encoding="utf-8")
    def archive(p):
        b=io.BytesIO()
        with zipfile.ZipFile(b,"w") as z:
            for f in p.rglob("*"):
                if f.is_file():z.write(f,"root/"+f.relative_to(p).as_posix())
        return b.getvalue()
    async def run():
        for p in (host,mod):
            result=await sandbox.ejecutar(["npm","install","--package-lock-only","--ignore-scripts","--no-audit","--no-fund","--fetch-retries=0","--fetch-timeout=20000"],p,timeout=75,red=True)
            assert result["codigo"]==0,result["salida"]
        def c(repo,p):
            return {"repo":repo,"commit":"a"*40,"licencia":"MIT","constructor":"Vite","seguridad":{"estado":"sin_hallazgos"},"evidencia":ensamblaje.inspeccionar(p)}
        base,component=c("fixture/base",host),c("fixture/module",mod)
        assert component["evidencia"]["componente"]["perfil"]=="modulo-nativo-v1",component
        assert not ensamblaje.contrato([base,component]),ensamblaje.contrato([base,component])
        import copy
        conflict=copy.deepcopy(base)
        conflict["evidencia"]["dependencias_base"]["escape-html"]="2.0.0"
        assert ensamblaje.contrato([conflict,component])
        missing=copy.deepcopy(base);missing["evidencia"]["slots"]=[]
        assert ensamblaje.contrato([missing,component])
        tags,changes=ensamblaje.integrar(host,[(component,archive(mod))])
        assert tags==["fixture-native"] and changes
        assert "<main><h1>Mi panel</h1><button" in (host/"index.html").read_text()
        assert "<fixture-native></fixture-native></main>" in (host/"index.html").read_text()
        assert json.loads((host/"package.json").read_text())["dependencies"]["escape-html"]=="1.0.3"
        assert preflight.manifiesto(host)["estado"]=="ok"
        installed=await sandbox.ejecutar(["npm","ci","--ignore-scripts","--no-audit","--no-fund","--fetch-retries=0","--fetch-timeout=20000"],host,timeout=100,red=True)
        assert installed["codigo"]==0,installed["salida"]
        filas=deps.inventariar(host,Path(tmp)/"licencias")
        assert any(x["nombre"]=="escape-html" and x["licencia"]=="MIT" for x in filas)
        print("Actual npm ci and license inventory:",len(filas),"packages",flush=True)
        built=await sandbox.ejecutar(["npm","--ignore-scripts","run","build"],host,timeout=90)
        assert built["codigo"]==0,built["salida"]
        server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Handler,directory=str(host/"dist")))
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            url=f"http://127.0.0.1:{server.server_address[1]}/"
            h=[{"criterio":"El panel comparte el dato con el módulo","estado":"revisada","comprobacion":{"tipo":"boton_y_texto","boton":"Actualizar","texto":"Dato compartido"}}]
            r=await navegador.probar_historias(url,h)
            assert r[0]["estado"]=="verificada",r
        finally:server.shutdown();server.server_close()
        print("Real Docker Vite build, native slot and shared interaction in Chromium OK",flush=True)
    asyncio.run(run())
