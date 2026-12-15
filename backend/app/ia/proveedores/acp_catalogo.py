"""Read-only ACP v1 session discovery; no prompt, no tool approval.

An adapter must audit its binary, environment and native session policies before
using this transport. ACP negotiation alone is not a sandbox certification.
"""
import asyncio
import json
import re

_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}")

async def sesion(argv,env,cwd):
    p=await asyncio.create_subprocess_exec(*argv,env=env,cwd=str(cwd),
        stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,limit=262144)
    async def enviar(m):
        p.stdin.write((json.dumps(m)+"\n").encode())
        await p.stdin.drain()
    async def rpc(i,method,params):
        await enviar({"jsonrpc":"2.0","id":i,"method":method,"params":params})
        for _ in range(100):
            line=await p.stdout.readline()
            if not line: return None
            try: m=json.loads(line)
            except ValueError: continue
            if not isinstance(m,dict): continue
            if m.get("id")==i and ("result" in m or "error" in m):
                return m.get("result")
            if "method" in m and "id" in m:
                # Do not grant files, terminal, auth, or any agent request.
                await enviar({"jsonrpc":"2.0","id":m["id"],"error":{"code":-32601,"message":"Not supported"}})
        return None
    try:
        init=await asyncio.wait_for(rpc(1,"initialize",{"protocolVersion":1,"clientCapabilities":{},"clientInfo":{"name":"openmeld","version":"0.1.0"}}),4)
        if not isinstance(init,dict) or init.get("protocolVersion")!=1: return None
        r=await asyncio.wait_for(rpc(2,"session/new",{"cwd":str(cwd),"mcpServers":[]}),6)
        if not isinstance(r,dict) or not isinstance(r.get("sessionId"),str) or not r["sessionId"]: return None
        # Caller consumes only allowlisted model state; never log raw session.
        return {k:r[k] for k in ("models","configOptions") if k in r}
    finally:
        if p.returncode is None:
            try: p.kill()
            except ProcessLookupError: pass
        await p.wait()

def normalizar(datos, *, preferir_variantes_legacy=False, permitir_alias=False):
    if not isinstance(datos,dict): raise ValueError("ACP no confirmó la sesión.")
    modelos=datos.get("models")
    config=datos.get("configOptions")
    # ACP v1 configOptions is preferred normally. Antigravity's audited
    # version exposes base model here but actual --model variant in models.
    if preferir_variantes_legacy and isinstance(modelos,dict):
        rows=modelos.get("availableModels")
        actual=modelos.get("currentModelId")
        key="modelId"
    else:
        opciones=[x for x in config or [] if isinstance(x,dict) and x.get("category")=="model" and x.get("type")=="select"] if isinstance(config,list) else []
        if len(opciones)>1: raise ValueError("Selector de modelo ACP ambiguo.")
        if opciones:
            selector=opciones[0]
            actual=selector.get("currentValue")
            rows=selector.get("options")
            if not isinstance(rows,list): raise ValueError("Opciones ACP inválidas.")
            flat=[]
            for row in rows:
                if isinstance(row,dict) and isinstance(row.get("options"),list):
                    flat.extend(row["options"])
                else: flat.append(row)
            rows=flat
            key="value"
        elif isinstance(modelos,dict):
            rows=modelos.get("availableModels")
            actual=modelos.get("currentModelId")
            key="modelId"
        else: return None
    if not isinstance(rows,list) or len(rows)>3000: raise ValueError("Catálogo ACP inválido.")
    resultado=[]
    ids=set()
    for row in rows:
        if not isinstance(row,dict): raise ValueError("Fila ACP inválida.")
        id=row.get(key)
        patron=r"[A-Za-z0-9][A-Za-z0-9._:/~@+#-]{0,199}" if permitir_alias else _ID
        if not isinstance(id,str) or not re.fullmatch(patron,id) or id in ids:
            raise ValueError("Identificador ACP inválido o duplicado.")
        ids.add(id)
        name=row.get("name")
        name="".join(c for c in name if c.isprintable())[:200] if isinstance(name,str) else id
        resultado.append({"id":id,"nombre":name or id,"isConfigured":id==actual})
    return resultado
