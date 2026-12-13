"""Real Vite build and browser execution of two self-authored benign fixtures.

This does not test arbitrary GitHub repositories or the Docker pipeline.
Only the trusted Vite installation already belonging to OpenMeld is used.
"""
import asyncio, functools, io, json, os, subprocess, sys, tempfile, threading, zipfile
from pathlib import Path
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
REPO=Path(__file__).resolve().parents[2]
def archive(files):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for path,content in files.items(): z.writestr("root/"+path,content)
    return b.getvalue()
class Handler(SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
    def end_headers(self):
        self.send_header("Content-Security-Policy","sandbox allow-scripts; default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'none'")
        self.send_header("Access-Control-Allow-Origin","*")
        super().end_headers()
with tempfile.TemporaryDirectory() as tmp:
    os.environ["OPENFORGE_DATA"]=str(Path(tmp)/"db.json")
    os.environ["OPENFORGE_LOCAL"]="1"
    from app import ensamblaje,workspace
    from app.validacion import preflight,navegador
    workspace.inicializar()
    host=Path(tmp)/"host"
    source=archive({"package.json":json.dumps({"type":"module","devDependencies":{"vite":"fixture"}}),
                    "index.html":"<!doctype html><html><body><h1>Base de prueba</h1><script type=\"module\" src=\"/src/main.js\"></script></body></html>",
                    "src/main.js":"document.querySelector('h1').textContent='Base funcional';","LICENSE":"MIT fixture"})
    widget=archive({"package.json":"{}","openmeld-component.json":json.dumps({"entry":"src/widget.js","tag":"fixture-widget"}),
        "src/widget.js":"customElements.define('fixture-widget',class extends HTMLElement { connectedCallback(){const b=document.createElement('button');b.textContent='Contador: 0';let n=0;b.addEventListener('click',()=>{n++;b.textContent='Contador: '+n});this.append(b)} });","LICENSE":"MIT fixture"})
    preflight.extraer(source,host)
    module=Path(tmp)/"module";preflight.extraer(widget,module)
    tags,changes=ensamblaje.integrar(host,[({"repo":"fixture/widget","commit":"a"*40,"licencia":"MIT","evidencia":ensamblaje.inspeccionar(module)},widget)])
    assert tags==["fixture-widget"] and changes
    vite=REPO/"frontend"/"node_modules"/"vite"/"bin"/"vite.js"
    r=subprocess.run(["node",str(vite),"build",str(host)],cwd=host,capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=60)
    assert r.returncode==0,r.stdout+r.stderr
    server=ThreadingHTTPServer(("127.0.0.1",0),functools.partial(Handler,directory=str(host/"dist")))
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    url=f"http://127.0.0.1:{server.server_address[1]}/"
    async def browser():
        result=await navegador.probar_componentes(url,tags)
        assert result["estado"]=="ok",result
        historias=[
            {"criterio":"Mostrar título de la base","estado":"revisada","comprobacion":{"tipo":"texto_visible","texto":"Base funcional"}},
            {"criterio":"Incrementar contador del componente","estado":"revisada","comprobacion":{"tipo":"boton_y_texto","boton":"Contador: 0","texto":"Contador: 1"}},
            {"criterio":"Autenticación SSO","estado":"revisada","comprobacion":{"tipo":"texto_visible","texto":"Base funcional"}},
            {"criterio":"Comprobar que no se cuenta un texto previo como cambio","estado":"revisada","comprobacion":{"tipo":"boton_y_texto","boton":"Contador: 0","texto":"Base funcional"}}
        ]
        verificadas=await navegador.probar_historias(url,historias)
        assert [r["estado"] for r in verificadas]==["verificada","verificada","pendiente_revision","fallida"],verificadas
        from playwright.async_api import async_playwright
        async with async_playwright() as pw:
            b=await pw.chromium.launch()
            try:
                page=await b.new_page()
                await page.goto(url)
                await page.get_by_text("Base funcional",exact=True).wait_for()
                await page.get_by_role("button",name="Contador: 0").click()
                await page.get_by_role("button",name="Contador: 1").wait_for()
            finally: await b.close()
    try: asyncio.run(browser())
    finally: server.shutdown();server.server_close()
    print("Real Vite build + Chromium: base and second repository component run together; button interaction and V2 acceptance checks verified")
