"""Private validation access is usable by trusted HTTP and Chromium, not by the public preview."""
import asyncio,os,socket,sys,tempfile,threading,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    import httpx,uvicorn
    from app import main,store,workspace
    from app.validacion import acceso_previa as a,motor,interacciones
    from playwright.async_api import async_playwright
    workspace.inicializar()
    pid="fixture-previa-privada"
    carpeta=workspace.previa(pid,escribir=True)
    carpeta.mkdir(parents=True,exist_ok=True)
    (carpeta/"index.html").write_text('<html><body><h1>Prueba</h1><script src="app.js"></script></body></html>',encoding="utf-8")
    (carpeta/"app.js").write_text('const p=document.createElement("p");p.textContent="Cargado";document.body.append(p)',encoding="utf-8")
    captura=workspace.captura(pid,escribir=True)
    captura.parent.mkdir(parents=True,exist_ok=True);captura.write_bytes(b"fixture")
    sock=socket.socket()
    sock.bind(("127.0.0.1",0))
    sock.listen(128)
    url=f"http://127.0.0.1:{sock.getsockname()[1]}/preview/{pid}/"
    servidor=uvicorn.Server(uvicorn.Config(main.app,log_level="error",lifespan="off"))
    hilo=threading.Thread(target=servidor.run,kwargs={"sockets":[sock]},daemon=True)
    hilo.start()
    for _ in range(100):
        if servidor.started:break
        time.sleep(.05)
    assert servidor.started
    async def run():
        await store.put_project({"id":pid,"status":"trabajando","plan_integracion":{"metodologia_pruebas":"tester-v3"},"events":[]})
        async with httpx.AsyncClient() as c:
            assert (await c.get(url)).status_code==404
            assert (await c.get(url+"app.js")).status_code==404
            assert (await c.get(url,headers={a.HEADER:"incorrecta"})).status_code==404
            acceso=a.abrir(pid,url)
            try:
                assert (await c.get(url)).status_code==404
                assert a.cabeceras("http://127.0.0.1:1/")=={}
                assert (await motor._humo(url))["estado"]=="ok"
                async with async_playwright() as pw:
                    b=await pw.chromium.launch()
                    try:
                        ctx=await interacciones.contexto(b,url)
                        page,_=await interacciones.abrir(ctx,url)
                        await page.get_by_text("Cargado",exact=True).wait_for(timeout=5000)
                        await ctx.close()
                    finally:await b.close()
                token=a.cabeceras(url)
            finally:a.cerrar(acceso)
            await store.update(pid,status="error",resultado_funcional="revision")
            assert (await c.get(url,headers=token)).status_code==404
            assert (await c.get(url)).status_code==404
            capurl=url.split("/preview/")[0]+f"/api/projects/{pid}/captura.png"
            assert (await c.get(capurl)).status_code==404
            await store.update(pid,status="listo",resultado_funcional="verificado",version_entrega="fixture")
            r=await c.get(url)
            assert r.status_code==200 and r.headers["cache-control"]=="no-store"
            await store.update(pid,status="esperando_aprobacion",plan_integracion=None,politica_entrega="e2e",resultado_funcional="revision")
            assert (await c.get(url)).status_code==404
    try:asyncio.run(run())
    finally:
        servidor.should_exit=True
        hilo.join(timeout=10)
        sock.close()
    print("Preview: private during build, HTTP smoke and Chromium authorized, token revoked, failed delivery inaccessible, verified delivery opens.")
