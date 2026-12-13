"""Integrated V2 pipeline with real Docker npm/build/runtime/browser and local delivery.
GitHub/model responses and scanner transport are controlled fixtures, not a live external pilot.
"""
import asyncio,hashlib,io,json,os,sys,tempfile,zipfile,subprocess
from pathlib import Path
from unittest.mock import AsyncMock,patch
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

def save(p,v):p.write_text(json.dumps(v,indent=2),encoding="utf-8")
def archive(p):
    b=io.BytesIO()
    with zipfile.ZipFile(b,"w") as z:
        for f in p.rglob("*"):
            if f.is_file():z.write(f,"root/"+f.relative_to(p).as_posix())
    return b.getvalue()

with tempfile.TemporaryDirectory(prefix="openmeld-delivery-fixture-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import store,workspace,orquestador as o,orquestacion,ensamblaje,ia,orquestacion_v2 as v2,runtime_local,entrega_local
    from app.agentes import tester
    from app.validacion import preflight,sandbox
    from app.main import app
    sandbox.IMAGEN=runtime_local.imagen()
    workspace.inicializar()
    host=Path(tmp)/"host";mod=Path(tmp)/"mod";host.mkdir();mod.mkdir()
    (host/"src").mkdir();(mod/"src").mkdir()
    save(host/"package.json",{"name":"fixture-host","version":"1.0.0","type":"module","scripts":{"build":"vite build"},"devDependencies":{"vite":"6.4.6"}})
    save(mod/"package.json",{"name":"fixture-module","version":"1.0.0","type":"module","scripts":{"build":"node --check src/widget.js"},"dependencies":{"escape-html":"1.0.3"}})
    save(mod/"openmeld-component.json",{"perfil":"modulo-nativo-v1","entry":"src/widget.js","tag":"fixture-native"})
    contrato={"perfil":"registro-local-v1","colecciones":{"precio":{"campos":{"valor":"numero"},"inicial":{"valor":10}}}}
    save(host/"openmeld-data.json",contrato)
    (host/"index.html").write_text('<!doctype html><html><body><main><h1>Mi panel</h1><button id="update">Actualizar</button><!-- openmeld:fixture-native --></main><script type="module" src="/src/main.js"></script></body></html>',encoding="utf-8")
    (host/"src/main.js").write_text("document.querySelector('#update').addEventListener('click',()=>document.dispatchEvent(new CustomEvent('fixture:update')));",encoding="utf-8")
    (mod/"src/widget.js").write_text("import escape from 'escape-html'; customElements.define('fixture-native',class extends HTMLElement {connectedCallback(){const r='/api/openmeld/precio';this.textContent='Cargando';const show=async()=>{this.textContent=escape(String((await (await fetch(r)).json()).valor))};document.addEventListener('fixture:update',async()=>{await fetch(r,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({valor:42})});await show()});show()}});",encoding="utf-8")
    for p in (host,mod):(p/"LICENSE").write_text("MIT fixture",encoding="utf-8")
    (host/".env.example").write_text("EXAMPLE_NAME=\n",encoding="utf-8")
    (host/".env").write_text("FIXTURE_ONLY=not-a-secret\n",encoding="utf-8")
    pid="fixture-delivery";sid="sesion_fixture_00000001";version="z"*16
    seg={"estado":"sin_hallazgos","pruebas":[]}
    async def build():
        for p in (host,mod):
            r=await sandbox.ejecutar(["npm","install","--package-lock-only","--ignore-scripts","--no-audit","--no-fund","--fetch-retries=0"],p,timeout=90,red=True)
            assert r["codigo"]==0,r["salida"]
        cs=[]
        for i,(repo,raiz,sha) in enumerate([("fixture/base",host,"a"*40),("fixture/module",mod,"b"*40)]):
            original=archive(raiz);workspace.original(pid,sha,original)
            cs.append({"repo":repo,"commit":sha,"sha256":hashlib.sha256(original).hexdigest(),"licencia":"MIT","constructor":"Vite","seguridad":seg,"evidencia":ensamblaje.inspeccionar(raiz)})
        assert not ensamblaje.contrato(cs),ensamblaje.contrato(cs)
        roles={r:{"proveedor":"codex","modelo":"fixture"} for r in orquestacion.ROLES}
        criterios=["Guardar el registro precio tras reiniciar","Mostrar el precio actualizado al pulsar Actualizar"]
        cobertura=[{"requisito":criterios[0],"repos":["fixture/base"],"enfoque":"API local","archivos":[],"comprobacion":{"tipo":"dato_persistente","texto":"Persistencia de precio","coleccion":"precio"}},{"requisito":criterios[1],"repos":["fixture/module"],"enfoque":"Interacción de módulos","archivos":[],"comprobacion":{"tipo":"boton_y_texto","boton":"Actualizar","texto":"42"}}]
        hs=v2.construir_historias(criterios,cobertura,cs,roles)
        req={"nombre_negocio":"Mi panel","funcionalidades":criterios,"criterios_aceptacion":criterios,"fuera_de_alcance":[]}
        pl={"esquema":2,"version":version,"aprobado":True,"bloqueos":[],"componentes":cs,"tareas":orquestacion.tareas(cs),"criterios":criterios,"ciclos":3,"historias":hs,"roles":roles,"runtime":{"perfil":"registro-local-v1","imagen":sandbox.IMAGEN,"contrato":contrato}}
        await store.put_project({"id":pid,"status":"trabajando","etapa_orquestacion":"construccion","conexion":{"proveedor":"codex","modelo":"fixture","sesion":sid},"categoria":"general","requisitos":req,"uso":ia.uso_nuevo(),"events":[],"correcciones":0,"plan_integracion":pl,"seleccion":[x["repo"] for x in cs],"candidatos":[{"repo":"fixture/base","url":"https://github.com/fixture/base","estrellas":1,"ultimo_cambio":"2026-12-01","licencia":"MIT","constructor":"Vite"}]})
        async def structured(tarea,system,prompt,schema,max_tokens):
            assert schema==tester.Informe,schema
            return tester.Informe(resumen="Fixture comprobado",problemas=[])
        with patch.object(preflight,"archivo",new=AsyncMock(return_value=seg)),patch.object(preflight,"revisar",new=AsyncMock(return_value=seg)),patch.object(preflight,"antivirus",new=AsyncMock(return_value={"estado":"ok","detalle":"scanner fixture"})),patch.object(ia,"estructurado",side_effect=structured):
            await o.construir(pid,"fixture/base","http://127.0.0.1:8000")
        p=store.get_project(pid)
        assert p["status"]=="listo",p.get("error")
        assert p["resultado_funcional"]=="verificado",p.get("aceptacion")
        assert all(r["estado"]=="verificada" for r in p["aceptacion"])
        assert p["runtime_version"]==version and p["runtime_huella"]
        snapshot=entrega_local.ruta(pid,p["version_entrega"])
        assert not (snapshot/".env").exists() and (snapshot/".env.example").is_file()
        assert (snapshot/"openmeld-docs"/"dependencias"/"inventario.json").is_file()
        assert (snapshot/"src"/"openmeld-components"/"1"/"component.js").is_file()
        with zipfile.ZipFile(workspace.entrega(pid)) as z:
            assert all(not n.endswith("/.env") and "/node_modules/" not in n for n in z.namelist())
            assert any(n.endswith("/openmeld-data.json") for n in z.namelist())
        (snapshot/"my-changes.txt").write_text("user-owned edit")
        assert not (workspace.proyecto(pid)/"repo"/"my-changes.txt").exists()
        print("Actual V2 pipeline: two integrated sources, Docker npm/build, real API/persistence + browser, delivery snapshot and ZIP",flush=True)
    try:
        asyncio.run(build())
        h={"X-Sesion":sid}
        with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
            r=client.get(f"/api/projects/{pid}/folder",headers=h)
            assert r.status_code==200,r.text
            folder=Path(r.json()["ruta"])
            assert (folder/"my-changes.txt").is_file()
            assert client.get(f"/api/projects/{pid}/folder",headers={"X-Sesion":"sesion_fixture_00000002"}).status_code==404
            assert client.get(f"/api/projects/{pid}/folder",headers={**h,"Origin":"https://example.invalid"}).status_code==403
            with patch.object(os,"startfile") as open_folder:
                assert client.post(f"/api/projects/{pid}/folder/open",headers=h).status_code==200
                open_folder.assert_called_once_with(str(folder))
            r=client.get(f"/api/projects/{pid}/runtime",headers=h);assert r.json()["estado"]=="activo",r.text
            assert client.post(f"/api/projects/{pid}/runtime/stop",headers=h).json()["estado"]=="detenido"
            assert client.post(f"/api/projects/{pid}/runtime/start",headers=h).json()["estado"]=="activo"
            assert client.post(f"/api/projects/{pid}/runtime/stop",headers=h).json()["estado"]=="detenido"
            assert (folder/"my-changes.txt").is_file()
            print("Local owner-only folder/runtime API, open-folder boundary, stop/start and external edit preservation OK",flush=True)
    finally:runtime_local.detener(pid)
