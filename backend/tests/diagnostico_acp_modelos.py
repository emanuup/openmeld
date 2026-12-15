"""Inspect only model-related ACP response fields, no prompt or credentials."""
import asyncio,json,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import sesiones
from app.ia.proveedores import CLIS
from app.ia.proveedores.subprocesos import ejecutar

async def inspeccionar(p,sid):
    proc=await asyncio.create_subprocess_exec(p.binario(),"acp","--sandbox","--disable-telemetry",env=p.entorno(sid),cwd=str(p._workspace(sid)),
      stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,limit=262144)
    async def rpc(i,method,params):
        proc.stdin.write((json.dumps({"jsonrpc":"2.0","id":i,"method":method,"params":params})+"\n").encode())
        await proc.stdin.drain()
        for _ in range(100):
            line=await proc.stdout.readline()
            if not line: return None
            try: m=json.loads(line)
            except ValueError: continue
            if not isinstance(m,dict): continue
            if m.get("id")==i and ("result" in m or "error" in m): return m.get("result")
            if "method" in m and "id" in m:
                proc.stdin.write((json.dumps({"jsonrpc":"2.0","id":m["id"],"error":{"code":-32601,"message":"Not supported"}})+"\n").encode())
                await proc.stdin.drain()
        return None
    try:
        init=await asyncio.wait_for(rpc(1,"initialize",{"protocolVersion":1,"clientCapabilities":{},"clientInfo":{"name":"openmeld","version":"0.1.0"}}),4)
        assert isinstance(init,dict)
        data=await asyncio.wait_for(rpc(2,"session/new",{"cwd":str(p._workspace(sid)),"mcpServers":[]}),6)
        assert isinstance(data,dict) and data.get("sessionId")
        print("ACP session keys:", sorted(k for k in data if k in {"sessionId","models","configOptions","modes"}))
        models=data.get("models")
        print("Legacy model state:", isinstance(models,dict))
        if isinstance(models,dict):
            print("Available count:",len(models.get("availableModels",[])))
        cfg=data.get("configOptions",[])
        print("Model configuration options:",sum(isinstance(x,dict) and x.get("category")=="model" for x in cfg) if isinstance(cfg,list) else 0)
        for x in cfg if isinstance(cfg,list) else []:
            if isinstance(x,dict) and x.get("category")=="model":
                print("Current model:",x.get("currentValue"),"options:",[(o.get("value"),o.get("name")) for o in x.get("options",[]) if isinstance(o,dict) and isinstance(o.get("value"),str)])
        if isinstance(models,dict):
            print("Legacy current:",models.get("currentModelId"),"ids:",[x.get("modelId") for x in models.get("availableModels",[]) if isinstance(x,dict)])
    finally:
        if proc.returncode is None: proc.kill()
        await proc.wait()
async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d,patch.object(sesiones,"RAIZ",Path(d)):
        p=CLIS["antigravity"];sid="diagnostico_acp_modelos_12345"
        p._permiso(sid).touch()
        try: await ejecutar(lambda:inspeccionar(p,sid))
        finally: await p.desconectar(sid)
asyncio.run(main())
