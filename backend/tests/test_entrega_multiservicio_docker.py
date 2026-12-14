"""Real Docker Compose integration with benign local fixture; no model or user data."""
import asyncio,json,os,shutil,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-compose-fixture-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import runtime_multiservicio as ms,workspace,store,orquestador as o,orquestacion,ensamblaje,ia,orquestacion_v2 as v2,entrega_local,runtime_local
    from app.agentes import tester,tester_e2e
    from app.validacion import preflight
    from unittest.mock import patch,AsyncMock
    import hashlib,io,zipfile
    from app.validacion import sandbox
    from playwright.async_api import async_playwright
    workspace.inicializar()
    pid="fixture-compose-pipeline";version="c"*16
    source=Path(tmp)/"source";source.mkdir();(source/"src").mkdir()
    (source/"package.json").write_text(json.dumps({"name":"fixture-compose","version":"1.0.0","type":"module","scripts":{"build":"vite build"},"devDependencies":{"vite":"6.4.6"}}))
    (source/"LICENSE").write_text("MIT test fixture")
    (source/"src"/"server.js").write_text("""import http from 'node:http';
import fs from 'node:fs';
import postgres from 'postgres';
const sql=postgres({host:process.env.PGHOST,port:Number(process.env.PGPORT),database:process.env.PGDATABASE,username:process.env.PGUSER,password:process.env.PGPASSWORD});
const pool={query:async(text,args=[])=>{const rows=await sql.unsafe(text,args);return {rows,rowCount:rows.count}}};
await pool.query('CREATE TABLE IF NOT EXISTS tasks (id serial primary key, title text not null)');
http.createServer(async (req,res)=>{
  const send=(status,data)=>{res.writeHead(status,{'Content-Type':'application/json'});res.end(JSON.stringify(data))};
  const read=async()=>{let s='';for await(const x of req)s+=x;return JSON.parse(s)};
  try{
    if(req.url==='/api/health'){await pool.query('SELECT 1');return send(200,{ok:true})}
    if(req.url==='/'){res.writeHead(200,{'Content-Type':'text/html'});return res.end(fs.readFileSync('dist/index.html'))}
    if(/^\\/assets\\/[A-Za-z0-9_.-]+\\.js$/.test(req.url)){res.writeHead(200,{'Content-Type':'application/javascript'});return res.end(fs.readFileSync('dist'+req.url))}
    if(req.url==='/api/tasks' && req.method==='POST'){const d=await read();return send(201,(await pool.query('INSERT INTO tasks(title) VALUES($1) RETURNING *',[d.title])).rows[0])}
    if(req.url==='/api/tasks' && req.method==='GET')return send(200,(await pool.query('SELECT * FROM tasks ORDER BY id')).rows);
    const id=Number(req.url.split('/').pop());
    if(!Number.isInteger(id))return send(404,{});
    if(req.method==='PUT'){const d=await read();const r=await pool.query('UPDATE tasks SET title=$1 WHERE id=$2 RETURNING *',[d.title,id]);return send(r.rowCount?200:404,r.rows[0]||{})}
    if(req.method==='DELETE'){const r=await pool.query('DELETE FROM tasks WHERE id=$1',[id]);return send(r.rowCount?200:404,{})}
    const r=await pool.query('SELECT * FROM tasks WHERE id=$1',[id]);return send(r.rowCount?200:404,r.rows[0]||{});
  }catch(e){send(500,{error:'fixture error'})}
}).listen(8080,'0.0.0.0');
""",encoding="utf-8")
    (source/"index.html").write_text('<!doctype html><html><body><h1>Tasks</h1><button>Refresh</button><ul></ul><script type="module" src="/src/main.js"></script></body></html>',encoding="utf-8")
    (source/"src/main.js").write_text("document.querySelector('button').onclick=async()=>{let d=await (await fetch('/api/tasks')).json();document.querySelector('ul').textContent=d.length+' tasks'}",encoding="utf-8")
    async def run():
        runtime=ms.planificar({"entrada":"src/server.js","dependencias":{"postgres":"3.4.7"},"crud":{"ruta":"/api/tasks","crear":{"title":"QA inicial"},"actualizar":{"title":"QA editado"}}})
        with sandbox.imagen_fijada(runtime["imagen"]):
            r=await sandbox.ejecutar(["npm","install","--package-lock-only","--ignore-scripts","--no-audit","--no-fund","--fetch-retries=0"],source,timeout=120,red=True)
            assert r["codigo"]==0,r
        stream=io.BytesIO()
        with zipfile.ZipFile(stream,"w") as z:
            for f in source.rglob("*"):
                if f.is_file():z.write(f,"root/"+f.relative_to(source).as_posix())
        archivo=stream.getvalue();sha="a"*40;workspace.original(pid,sha,archivo)
        seg={"estado":"sin_hallazgos","pruebas":[]}
        componentes=[{"repo":"fixture/base","commit":sha,"sha256":hashlib.sha256(archivo).hexdigest(),"licencia":"MIT","constructor":"Vite","seguridad":seg,"evidencia":ensamblaje.inspeccionar(source),"estrategia":"base"}]
        roles={r:{"proveedor":"codex","modelo":"fixture"} for r in orquestacion.ROLES}
        criterios=["CRUD y persistencia de tareas tras reiniciar"]
        cobertura=[{"requisito":criterios[0],"repos":["fixture/base"],"enfoque":"CRUD HTTP","archivos":[],"comprobacion":{"tipo":"crud_api","texto":"/api/tasks"}}]
        hs=v2.construir_historias(criterios,cobertura,componentes,roles)
        for h in hs:h["metodologia"]="skills-v1";h["infraestructura"]=runtime["contrato"]
        req={"nombre_negocio":"Tasks","funcionalidades":criterios,"criterios_aceptacion":criterios,"fuera_de_alcance":[]}
        pl={"esquema":2,"version":version,"aprobado":True,"bloqueos":[],"componentes":componentes,"tareas":orquestacion.tareas(componentes),"criterios":criterios,"ciclos":3,"historias":hs,"roles":roles,"runtime":runtime,"imagen_build":runtime["imagen"],"metodologia":"skills-v1","metodologia_pruebas":"tester-v3","propuesta":{"resumen":"fixture","cobertura":cobertura,"pendientes":[]}}
        await store.put_project({"id":pid,"status":"trabajando","etapa_orquestacion":"construccion","conexion":{"proveedor":"codex","modelo":"fixture","sesion":"sesion_fixture_00000001"},"categoria":"general","requisitos":req,"uso":ia.uso_nuevo(),"events":[],"correcciones":0,"plan_integracion":pl,"seleccion":["fixture/base"],"candidatos":[{"repo":"fixture/base","url":"https://github.com/fixture/base","estrellas":1,"ultimo_cambio":"2026-12-01","licencia":"MIT","constructor":"Vite"}]})
        async def structured(tarea,system,prompt,schema,max_tokens):
            if schema==tester.Informe:return tester.Informe(resumen="Fixture comprobado",problemas=[])
            if schema==tester_e2e.Cobertura:return tester_e2e.Cobertura(suficiente=True,escenarios_cubiertos=["crud"],motivo="Fixture criterio CRUD cubierto.")
            raise AssertionError(schema)
        try:
            with patch.object(preflight,"archivo",new=AsyncMock(return_value=seg)),patch.object(preflight,"revisar",new=AsyncMock(return_value=seg)),patch.object(preflight,"antivirus",new=AsyncMock(return_value={"estado":"ok","detalle":"scanner fixture"})),patch.object(ia,"estructurado",side_effect=structured):
                await o.construir(pid,"fixture/base","http://127.0.0.1:8000")
            p=store.get_project(pid)
            assert p["status"]=="listo",(p.get("error"),p.get("validacion"),p.get("aceptacion"))
            assert p["resultado_funcional"]=="verificado" and p["runtime_version"]==version
            assert all(tester_e2e.resultado_completo(h,r) for h,r in zip(p["plan_integracion"]["historias"],p["aceptacion"]))
            snapshot=entrega_local.ruta(pid,p["version_entrega"])
            for n in ("compose.openmeld.yaml","Dockerfile.openmeld",".env.openmeld.example","README.md","openmeld-proxy.cjs"):
                assert (snapshot/n).is_file(),n
            assert "postgres" in json.loads((snapshot/"package.json").read_text())["dependencies"]
            assert (await runtime_local.estado(pid,version))["estado"]=="activo"
            with zipfile.ZipFile(workspace.entrega(pid)) as z:assert any(n.endswith("/compose.openmeld.yaml") for n in z.namelist())
            print("V2 integrated pipeline: dependency resolution, Docker npm/build, Node/PostgreSQL real CRUD, final acceptance, source snapshot + ZIP",flush=True)
        finally:
            await asyncio.to_thread(runtime_local.detener,pid)
            await asyncio.to_thread(ms.detener,pid,eliminar=True)
    asyncio.run(run())
