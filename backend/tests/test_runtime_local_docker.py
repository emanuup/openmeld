"""Real isolated fixed gateway: HTTP, data schema, persistence, browser interaction and cleanup."""
import asyncio,os,sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-data-fixture-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import workspace,datos_locales,runtime_local
    import httpx
    from playwright.async_api import async_playwright
    workspace.inicializar()
    dist=Path(tmp)/"dist";dist.mkdir()
    (dist/"index.html").write_text('<!doctype html><html><body><main><h1>Panel</h1><button id="set">Actualizar</button><output id="value"></output></main><script type="module" src="/app.js"></script></body></html>',encoding="utf-8")
    (dist/"app.js").write_text("const r='/api/openmeld/precio';const out=document.querySelector('#value');async function show(){out.textContent=(await (await fetch(r)).json()).valor};document.querySelector('#set').onclick=async()=>{await fetch(r,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({valor:42})});await show()};show();",encoding="utf-8")
    contrato={"perfil":"registro-local-v1","colecciones":{"precio":{"campos":{"valor":"numero"},"inicial":{"valor":10}}}}
    pid="fixture-local-data";version="v"*16
    image=runtime_local.imagen()
    runtime_local.preparar(pid,version,dist,contrato)
    async def run():
        try:
            assert await runtime_local.verificar_datos(pid,version,image,contrato)==["precio"]
            url=await runtime_local.iniciar(pid,version,image)
            assert (await runtime_local.estado(pid,version))["url"]==url
            async with async_playwright() as pw:
                browser=await pw.chromium.launch()
                try:
                    page=await browser.new_page()
                    await page.goto(url)
                    await page.get_by_text("10",exact=True).wait_for()
                    await page.get_by_role("button",name="Actualizar").click()
                    await page.get_by_text("42",exact=True).wait_for()
                    await page.reload()
                    await page.get_by_text("42",exact=True).wait_for()
                finally:await browser.close()
            await asyncio.to_thread(runtime_local.detener,pid)
            assert (await runtime_local.estado(pid,version))["estado"]=="detenido"
            url2=await runtime_local.iniciar(pid,version,image)
            async with httpx.AsyncClient(trust_env=False) as c:
                assert (await c.get(url2+"/api/openmeld/precio")).json()=={"valor":42}
                assert (await c.get(url2+"/api/other")).status_code==404
                assert (await c.get(url2,headers={"Host":"example.invalid"})).status_code==400
            print("Real Docker runtime: health, HTTP read/write, schema, origin, Chromium interaction, restart persistence and stop verified")
        finally:await asyncio.to_thread(runtime_local.detener,pid)
    asyncio.run(run())
