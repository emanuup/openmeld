"""Audit the current real UI against the real backend in an isolated fixture.
No user's records, accounts, inference or third-party project code are used.
The browser's API requests for this fixture are forwarded to FastAPI TestClient,
not replaced with fabricated JSON. OS Explorer launch is intercepted.
"""
if __name__ != "__main__":
    import pytest
    pytest.skip("Smoke de navegador ejecutado por su harness dedicado, no durante collection", allow_module_level=True)

import asyncio,os,sys,tempfile,zipfile,io,hashlib
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlsplit
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright,expect
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-audit-delivery-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app.main import app
    from app import store,workspace,runtime_local,entrega_local,ia
    from app.validacion import navegador
    # Isolate all workspace paths under this test's temporary directory.
    workspace.RAIZ=Path(tmp)/"workspace"
    workspace.REPOSITORIOS=workspace.RAIZ/"repositories"
    workspace.PROYECTOS=workspace.RAIZ/"projects"
    workspace.CUARENTENA=workspace.RAIZ/"quarantine"
    workspace.EXPORTACIONES=workspace.RAIZ/"exports"
    workspace.inicializar()
    import uuid
    pid="fixture-audit-entrega-"+uuid.uuid4().hex[:12]
    sid="sesion_fixture_audit_00001"
    version=uuid.uuid4().hex[:16]
    contract={"perfil":"registro-local-v1","colecciones":{"precio":{"campos":{"valor":"numero"},"inicial":{"valor":10}}}}
    source=Path(tmp)/"source";source.mkdir();(source/"index.html").write_text("<h1>Editable</h1>",encoding="utf-8")
    import json
    (source/"openmeld-data.json").write_text(json.dumps(contract),encoding="utf-8")
    image=runtime_local.imagen()
    runtime={"perfil":"registro-local-v1","imagen":image,"contrato":contract}
    snapshot=entrega_local.crear(pid,version,source,"Audit fixture",runtime)
    dist=Path(tmp)/"dist";dist.mkdir()
    (dist/"index.html").write_text('<!doctype html><html><body><h1>Panel integrado</h1><button id="update">Actualizar</button><output id="value"></output><script type="module" src="/app.js"></script></body></html>',encoding="utf-8")
    (dist/"app.js").write_text("const r='/api/openmeld/precio';const out=document.querySelector('#value');async function show(){out.textContent=(await(await fetch(r)).json()).valor};document.querySelector('#update').onclick=async()=>{await fetch(r,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({valor:42})});await show()};show();",encoding="utf-8")
    runtime_local.preparar(pid,version,dist,contract)
    digest=runtime_local.huella(pid,version)
    archivo=workspace.entrega(pid);archivo.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(archivo,"w") as z:z.write(snapshot/"index.html","project/index.html")
    async def seed():
        await store.put_project({"id":pid,"status":"listo","descripcion":"Auditoría panel integrado","conexion":{"sesion":sid,"proveedor":"codex","modelo":"fixture"},"uso":ia.uso_nuevo(),"events":[],"veredicto":"funciona","resultado_funcional":"verificado","version_entrega":version,"runtime_version":version,"runtime_huella":digest,"plan_integracion":{"version":version,"aprobado":True,"esquema":2,"runtime":runtime,"historias":[],"tareas":[]},"aceptacion":[{"criterio":"Guardar precio","estado":"verificada"}]})
        await runtime_local.iniciar(pid,version,image,huella_esperada=digest)
    try:
        asyncio.run(seed())
        with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
            # A different session or missing session must never receive the ZIP.
            foreign=client.get(f"/api/projects/{pid}/entrega.zip",headers={"X-Sesion":"sesion_fixture_ajena_0001"})
            assert foreign.status_code==404,foreign.text
            assert client.get(f"/api/projects/{pid}/entrega.zip").status_code in (400,401,403,422)
            owner=client.get(f"/api/projects/{pid}/entrega.zip",headers={"X-Sesion":sid})
            assert owner.status_code==200 and owner.content==archivo.read_bytes()
            assert owner.headers["cache-control"]=="no-store"
            print("REGRESSION: owner-only ZIP and no-store OK",flush=True)
            assert client.get(f"/api/projects/{pid}/folder",headers={"X-Sesion":"sesion_fixture_ajena_0001"}).status_code==404
            # Probe whether a generic persistence check proves the named business criterion.
            async def weak():
                return await navegador.probar_historias("http://127.0.0.1:1/",[{"criterio":"Guardar todas las reservas de los clientes con sus destinos","estado":"revisada","comprobacion":{"tipo":"dato_persistente","coleccion":"precio","texto":"precio"}}],["precio"])
            r=asyncio.run(weak())
            assert r[0]["estado"]=="pendiente_revision",r
            async def exact():
                return await navegador.probar_historias("http://127.0.0.1:1/",[{"criterio":c,"estado":"revisada","comprobacion":{"tipo":"dato_persistente","coleccion":"precio","texto":"precio"}} for c in ("Guardar el registro precio tras reiniciar","Guardar el registro precio tras reiniciar y todas las reservas")],["precio"])
            assert [x["estado"] for x in asyncio.run(exact())]==["verificada","pendiente_revision"]
            print("REGRESSION: exact technical claim only; unrelated and compound requirements remain pending",flush=True)
            import httpx
            live=client.get(f"/api/projects/{pid}/runtime",headers={"X-Sesion":sid}).json()["url"]
            cross={"Sec-Fetch-Site":"cross-site","Sec-Fetch-Mode":"navigate","Sec-Fetch-Dest":"document"}
            with httpx.Client(trust_env=False) as probe:
                assert probe.get(live+"/api/openmeld/precio",headers=cross).status_code==403
                assert probe.get(live+"/",headers={**cross,"Sec-Fetch-Dest":"iframe"}).status_code==403
                assert probe.get(live+"/app.js",headers={**cross,"Sec-Fetch-Mode":"no-cors","Sec-Fetch-Dest":"script"}).status_code==403
                assert probe.put(live+"/api/openmeld/precio",json={"valor":99},headers={**cross,"Origin":"http://example.invalid"}).status_code==403
            print("REGRESSION: cross-origin API, iframe, script and write blocked",flush=True)
            with sync_playwright() as pw, patch.object(os,"startfile") as explorer:
                browser=pw.chromium.launch()
                for w,h in [(1440,900),(390,844)]:
                    ctx=browser.new_context(viewport={"width":w,"height":h},permissions=["clipboard-read","clipboard-write"],accept_downloads=True)
                    ctx.add_init_script("localStorage.setItem('openforge_sesion',"+json.dumps(sid)+")")
                    page=ctx.new_page()
                    def forward(route):
                        req=route.request;u=urlsplit(req.url)
                        if not u.path.startswith("/api/projects/"+pid):
                            route.abort();return
                        if u.path.endswith("/events"):
                            # Terminal stream; audit focuses on delivery, not SSE.
                            route.fulfill(status=200,content_type="text/event-stream",body="event: fin\ndata: {}\n\n");return
                        headers={k:v for k,v in req.headers.items() if k.lower() in ("x-sesion","content-type","origin")}
                        response=client.request(req.method,u.path+("?" +u.query if u.query else ""),headers=headers,content=req.post_data_buffer)
                        route.fulfill(status=response.status_code,headers=dict(response.headers),body=response.content)
                    page.route("**/api/projects/**",forward)
                    frontend_url=os.getenv("OPENMELD_FRONTEND_URL","http://localhost:5173")
                    page.goto(frontend_url.rstrip("/")+"/proyecto/"+pid)
                    expect(page.get_by_role("heading",name="¡Tu proyecto está listo!")).to_be_visible()
                    link=page.get_by_role("link",name="Probar mi aplicación")
                    expect(link).to_be_visible()
                    with page.expect_popup() as pop:
                        link.click()
                    product=pop.value
                    product.wait_for_load_state("domcontentloaded")
                    expect(product.get_by_role("heading",name="Panel integrado")).to_be_visible()
                    # On the first viewport user data starts at 10; later test confirms 42 persists.
                    expect(product.get_by_text("10" if w==1440 else "42",exact=True)).to_be_visible()
                    product.get_by_role("button",name="Actualizar").click()
                    expect(product.get_by_text("42",exact=True)).to_be_visible()
                    product.close()
                    page.get_by_role("button",name="Ver ubicación").click()
                    expect(page.get_by_text(str(snapshot),exact=True)).to_be_visible()
                    page.get_by_role("button",name="Copiar ruta").click()
                    expect(page.get_by_text("Ruta copiada.",exact=True)).to_be_visible()
                    assert page.evaluate("navigator.clipboard.readText()")==str(snapshot)
                    page.get_by_role("button",name="Abrir carpeta").click()
                    expect(page.get_by_role("button",name="Abrir carpeta")).to_be_enabled()
                    with page.expect_download() as dl:
                        page.get_by_role("button",name="Descargar código fuente").click()
                    with zipfile.ZipFile(dl.value.path()) as z:
                        assert z.read("project/index.html")==b"<h1>Editable</h1>"
                    page.get_by_role("button",name="Detener aplicación").click()
                    expect(page.get_by_role("button",name="Iniciar aplicación")).to_be_enabled(timeout=60000)
                    expect(link).to_have_count(0)
                    page.get_by_role("button",name="Iniciar aplicación").click()
                    expect(link).to_be_visible(timeout=60000)
                    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
                    print(f"REGRESSION {w}x{h}: direct click, real FastAPI responses, live app, data edit, folder, clipboard, authenticated ZIP, stop/start",flush=True)
                    ctx.close()
                assert explorer.call_count==2
                browser.close()
            asyncio.run(store.update(pid,resultado_funcional="revision"))
            assert client.get(f"/api/projects/{pid}/entrega.zip",headers={"X-Sesion":sid}).status_code==409
            assert client.get(f"/api/projects/{pid}/folder",headers={"X-Sesion":sid}).status_code==409
            print("REGRESSION: partial result cannot download final delivery or folder",flush=True)
    finally:runtime_local.detener(pid)
