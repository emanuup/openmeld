"""Real Docker Compose integration with benign local fixture; no model or user data."""
import asyncio,json,os,shutil,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="openmeld-compose-fixture-") as tmp:
    os.environ.update(OPENFORGE_DATA=str(Path(tmp)/"db.json"),OPENFORGE_LOCAL="1",SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import runtime_multiservicio as ms,workspace
    from app.validacion import sandbox
    from playwright.async_api import async_playwright
    workspace.inicializar()
    pid="fixture-compose";version="a"*16
    source=Path(tmp)/"source";source.mkdir();(source/"src").mkdir()
    (source/"package.json").write_text(json.dumps({"name":"fixture-compose","version":"1.0.0","type":"module","dependencies":{"pg":"8.16.3"}}))
    (source/"LICENSE").write_text("MIT test fixture")
    (source/"src"/"server.js").write_text("""import http from 'node:http';
import fs from 'node:fs';
import pg from 'pg';
const pool=new pg.Pool();
await pool.query('CREATE TABLE IF NOT EXISTS tasks (id serial primary key, title text not null)');
http.createServer(async (req,res)=>{
  const send=(status,data)=>{res.writeHead(status,{'Content-Type':'application/json'});res.end(JSON.stringify(data))};
  const read=async()=>{let s='';for await(const x of req)s+=x;return JSON.parse(s)};
  try{
    if(req.url==='/api/health'){await pool.query('SELECT 1');return send(200,{ok:true})}
    if(req.url==='/'){res.writeHead(200,{'Content-Type':'text/html'});return res.end(fs.readFileSync('dist/index.html'))}
    if(req.url==='/app.js'){res.writeHead(200,{'Content-Type':'application/javascript'});return res.end(fs.readFileSync('dist/app.js'))}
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
    async def run():
        runtime=ms.planificar({"entrada":"src/server.js","crud":{"ruta":"/api/tasks","crear":{"title":"QA inicial"},"actualizar":{"title":"QA editado"}}})
        with sandbox.imagen_fijada(runtime["imagen"]):
            r=await sandbox.ejecutar(["npm","install","--package-lock-only","--ignore-scripts","--no-audit","--no-fund"],source,timeout=120,red=True)
            assert r["codigo"]==0,r
            built=Path(tmp)/"built";shutil.copytree(source,built)
            r=await sandbox.ejecutar(["npm","ci","--ignore-scripts","--no-audit","--no-fund"],built,timeout=120,red=True)
            assert r["codigo"]==0,r
        (built/"dist").mkdir()
        (built/"dist"/"index.html").write_text('<h1>Tasks</h1><button>Refresh</button><ul></ul><script src="/app.js"></script>')
        (built/"dist"/"app.js").write_text("document.querySelector('button').onclick=async()=>{let d=await (await fetch('/api/tasks')).json();document.querySelector('ul').textContent=d.length+' tasks'}")
        h=ms.preparar(pid,version,runtime,source,built)
        try:
            result=await ms.verificar_crud(pid,version,h)
            assert result["operaciones"]==["crear","leer","actualizar","reiniciar","leer","eliminar","404"]
            print("Real PostgreSQL CRUD and persistence after container recreation OK",flush=True)
            url=await ms.iniciar(pid,version,False,h)
            async with async_playwright() as p:
                browser=await p.chromium.launch()
                page=await browser.new_page()
                await page.goto(url)
                await page.get_by_role("button",name="Refresh").click()
                await page.get_by_text("0 tasks",exact=True).wait_for()
                await browser.close()
            print("Real Chromium -> Node -> PostgreSQL, test data isolated from delivery",flush=True)
            import httpx
            async with httpx.AsyncClient(trust_env=False) as c:
                r=await c.post(url+"/api/tasks",json={"title":"User data"})
                assert r.status_code==201
                ident=r.json()["id"]
            await asyncio.to_thread(ms.detener,pid)
            url=await ms.iniciar(pid,version,False,h)
            async with httpx.AsyncClient(trust_env=False) as c:
                assert (await c.get(url+"/api/tasks/"+str(ident))).json()["title"]=="User data"
            print("Restart preserves user volume and no QA data is exported",flush=True)
        finally:await asyncio.to_thread(ms.detener,pid,eliminar=True)
    asyncio.run(run())
