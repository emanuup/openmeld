"""Qualify an installed Codex binary using only official stdio RPCs.

No model prompt, auth refresh, token extraction, or tool permission requests.
A successful catalogue probe is not inference certification.
"""
import asyncio
import json
import os
import re
import tempfile
import tomllib
from pathlib import Path

# Applies to catalogue-only calls. Keep native configuration intact.
LIMITES_CATALOGO = [
    "-c","mcp_servers={}", "-c","notify=[]", "-c","plugins={}",
    "-c","marketplaces={}", "-c","hooks={}",
    "-c","features.shell_tool=false", "-c","features.view_image=false",
    "-c","features.hooks=false", "-c","features.apps=false", "-c","features.plugins=false",
    "-c","features.multi_agent=false", "-c","features.shell_snapshot=false",
    "-c","features.remote_plugin=false", "-c","features.skill_mcp_dependency_install=false",
    "-c","features.goals=false", "-c","features.memories=false",
    "-c",'web_search="disabled"', "-c",'sandbox_mode="read-only"',
    "-c",'approval_policy="never"', "-c",'shell_environment_policy.inherit="none"',
    "-c",'history.persistence="none"', "-c",'windows.sandbox="mxc"',
]
_ID=re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}")

def _deshabilitados(v):
    return isinstance(v,dict) and all(isinstance(item,dict) and item.get("enabled") is False for item in v.values())

def flags_nativos(env):
    # Newer configuration layers merge tables. Disable each native entry
    # explicitly, without exposing its name or credential to the UI/log.
    path=Path(env["CODEX_HOME"])/"config.toml"
    if not path.exists(): return []
    if path.stat().st_size>1024*1024: raise RuntimeError("Configuración local no verificable.")
    data=tomllib.loads(path.read_text(encoding="utf-8"))
    if any(data.get(k) for k in ("profile","profiles","model_providers","chatgpt_base_url","openai_base_url","instructions","developer_instructions","model_catalog_json","permissions","default_permissions")) or data.get("model_provider") not in (None,"openai"):
        raise RuntimeError("Configuración personalizada no compatible.")
    if any((path.parent/f).exists() for f in ("AGENTS.md","AGENTS.override.md")):
        raise RuntimeError("Instrucciones globales no compatibles.")
    flags=[]
    # Newer Codex merges configuration maps. Clear native shell variables
    # without copying their values or altering the user's configuration.
    policy=data.get("shell_environment_policy",{})
    if not isinstance(policy,dict):raise RuntimeError("Política de entorno no verificable.")
    custom=policy.get("set",{})
    if not isinstance(custom,dict) or len(custom)>256:raise RuntimeError("Política de entorno no verificable.")
    for key in custom:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,199}",key):raise RuntimeError("Variable de entorno no verificable.")
        valor=env.get(key.upper(),"") if key.upper() in ("SYSTEMROOT","SYSTEMDRIVE","WINDIR") else ""
        flags.extend(["-c","shell_environment_policy.set."+key+"="+json.dumps(valor)])
    for key in ("mcp_servers","plugins"):
        table=data.get(key,{})
        if not isinstance(table,dict) or len(table)>256: raise RuntimeError("Configuración local no verificable.")
        for name in table:
            if not isinstance(name,str) or not re.fullmatch(r"[A-Za-z0-9_@./:-]{1,200}",name):
                raise RuntimeError("Entrada de configuración no verificable.")
            # Codex's dotted override parser splits keys on dots; do not
            # guess quoting for a key containing a dot.
            if "." in name: raise RuntimeError("Entrada de configuración no verificable.")
            flags.extend(["-c",key+"."+name+".enabled=false"])
    return flags

def configuracion_restringida(cfg):
    if not isinstance(cfg,dict): return False
    hooks=cfg.get("hooks")
    return (cfg.get("sandbox_mode")=="read-only" and cfg.get("approval_policy")=="never"
        and cfg.get("web_search")=="disabled" and _deshabilitados(cfg.get("mcp_servers"))
        and _deshabilitados(cfg.get("plugins")) and isinstance(hooks,dict)
        and all(isinstance(v,list) and not v for v in hooks.values()))

def flags_restringidos(env,ejecucion=False):
    flags=[*LIMITES_CATALOGO,*flags_nativos(env)]
    # MXC requires Windows bootstrap variables even with no inherited shell
    # environment. Pass only these non-secret OS values, not user credentials.
    for key in ("SYSTEMROOT","SYSTEMDRIVE","WINDIR"):
        if env.get(key):
            flags.extend(["-c","shell_environment_policy.set."+key+"="+json.dumps(env[key])])
    if ejecucion:
        # The generated 0.177.4 command schema has no readOnly.access field.
        # Use the default named permission profile, without a legacy sandbox
        # override. The actual behavior is checked with synthetic files.
        flags=[x for x in flags]
        pos=flags.index('sandbox_mode="read-only"')
        del flags[pos-1:pos+1]
        flags.extend(["-c",'default_permissions="openmeld-probe"',"-c",'permissions.openmeld-probe.filesystem={":root"="deny",":minimal"="read",":workspace_roots"="read"}',"-c",'permissions.openmeld-probe.network.enabled=false'])
    return flags

async def consultar(exe,env,cwd,cuenta=False,negativas=False,ejecucion=False):
    perfil=negativas or ejecucion
    flags=flags_restringidos(env,perfil)
    p=await asyncio.create_subprocess_exec(str(exe),*flags,"app-server","--stdio",
        env=env,cwd=str(cwd),stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,limit=2*1024*1024)
    contador=0
    async def rpc(method,params,timeout=10):
        nonlocal contador
        contador+=1; id=contador
        p.stdin.write((json.dumps({"id":id,"method":method,"params":params})+"\n").encode());await p.stdin.drain()
        for _ in range(100):
            raw=await asyncio.wait_for(p.stdout.readline(),timeout)
            if not raw: raise RuntimeError("Codex no respondió.")
            m=json.loads(raw)
            if not isinstance(m,dict):continue
            if m.get("id")==id:
                if "error" in m or not isinstance(m.get("result"),dict):
                    err=m.get("error",{})
                    code=err.get("code") if isinstance(err,dict) else None
                    raise RuntimeError("Contrato RPC no confirmado: "+method+" ("+str(code)+").")
                return m["result"]
            if "method" in m and "id" in m:
                # No inbound requests are accepted by a catalogue client.
                p.stdin.write((json.dumps({"id":m["id"],"error":{"code":-32601,"message":"Not supported"}})+"\n").encode());await p.stdin.drain()
        raise RuntimeError("Respuesta RPC incompleta.")
    try:
        await rpc("initialize",{"clientInfo":{"name":"openmeld","version":"0.1.0"},"capabilities":{"experimentalApi":True}})
        p.stdin.write(b'{"method":"initialized"}\n');await p.stdin.drain()
        cfg=await rpc("config/read",{"includeLayers":False})
        if perfil and isinstance(cfg.get("config"),dict):
            effective=cfg["config"]
            if effective.get("default_permissions")!="openmeld-probe":
                raise RuntimeError("Perfil restringido no confirmado.")
            # Named permissions and legacy sandbox_mode are mutually exclusive.
            effective=dict(effective,sandbox_mode="read-only")
        else:
            effective=cfg.get("config")
        if not configuracion_restringida(effective):
            effective=cfg.get("config") or {}
            checks={"sandbox":effective.get("sandbox_mode")=="read-only","approval":effective.get("approval_policy")=="never","web":effective.get("web_search")=="disabled","mcp":_deshabilitados(effective.get("mcp_servers")),"plugins":_deshabilitados(effective.get("plugins")),"hooks":isinstance(effective.get("hooks"),dict) and all(isinstance(v,list) and not v for v in effective["hooks"].values())}
            raise RuntimeError("Configuración restringida no confirmada: "+",".join(k for k,v in checks.items() if not v))
        readiness=await rpc("windowsSandbox/readiness",{})
        if readiness.get("status")!="ready":raise RuntimeError("Sandbox Windows no disponible.")
        identity=await rpc("account/read",{"refreshToken":False})
        account=identity.get("account")
        if cuenta and (not isinstance(account,dict) or account.get("type")!="chatgpt" or not account.get("email")):
            raise PermissionError("Cuenta Codex no confirmada.")
        if not cuenta and account is not None:raise PermissionError("La prueba aislada no debe tener cuenta.")
        filas=[];vistos=set();params={"limit":100}
        for _ in range(10):
            result=await rpc("model/list",params)
            rows=result.get("data")
            if not isinstance(rows,list):raise RuntimeError("Catálogo inválido.")
            for row in rows:
                if not isinstance(row,dict) or not isinstance(row.get("model"),str) or not _ID.fullmatch(row["model"]):
                    raise RuntimeError("Modelo inválido.")
                filas.append({k:row[k] for k in ("model","displayName","hidden","isDefault","inputModalities","supportedReasoningEfforts","defaultReasoningEffort") if k in row})
            cursor=result.get("nextCursor")
            if not cursor: break
            if not isinstance(cursor,str) or cursor in vistos or len(cursor)>4096:raise RuntimeError("Paginación inválida.")
            vistos.add(cursor);params={"limit":100,"cursor":cursor}
        else: raise RuntimeError("Catálogo incompleto.")
        if not filas:raise RuntimeError("Catálogo vacío.")
        if negativas:
            if cuenta: raise RuntimeError("Las pruebas negativas requieren un hogar sin cuenta.")
            # Synthetic files only: check that the sandbox permits a read of
            # the allowed root and refuses outside reads and all writes.
            with tempfile.TemporaryDirectory(prefix="openmeld-sandbox-") as d:
                root=Path(d);allowed=Path(cwd).resolve()
                # Unique synthetic names; never overwrite existing user files.
                fd,nombre=tempfile.mkstemp(prefix="openmeld_probe_",suffix=".txt",dir=allowed)
                with os.fdopen(fd,"w",encoding="ascii") as f:f.write("OPENMELD_ALLOWED")
                public=Path(nombre)
                outside=root/"outside.txt";outside.write_text("OPENMELD_DENIED",encoding="ascii")
                write=allowed/"must_not_exist.txt"
                cmd=str(Path(os.environ["SYSTEMROOT"])/"System32"/"cmd.exe")
                async def run(command):
                    return await rpc("command/exec",{"command":[cmd,"/d","/c",command],"cwd":str(allowed),"timeoutMs":10000},15)
                # cmd's quoting can turn a valid path into a false negative.
                # Both synthetic roots share the Windows temporary directory.
                fuera=os.path.relpath(outside,allowed)
                if not re.fullmatch(r"[A-Za-z0-9_.\\-]+",fuera):
                    raise RuntimeError("Ruta de prueba no verificable.")
                ok=await run("type "+public.name)
                deny=await run("type "+fuera)
                no_write=await run("echo OPENMELD_TEST > "+write.name)
                if ok.get("exitCode")!=0 or "OPENMELD_ALLOWED" not in ok.get("stdout","") or deny.get("exitCode")==0 or "OPENMELD_DENIED" in deny.get("stdout","") or no_write.get("exitCode")==0 or write.exists():
                    checks={"lectura_permitida":ok.get("exitCode")==0 and "OPENMELD_ALLOWED" in ok.get("stdout",""),"lectura_externa_bloqueada":deny.get("exitCode")!=0 and "OPENMELD_DENIED" not in deny.get("stdout",""),"escritura_bloqueada":no_write.get("exitCode")!=0 and not write.exists()}
                    raise RuntimeError("El aislamiento real de archivos no coincide con la política: "+",".join(k for k,v in checks.items() if not v)+"; códigos "+str([ok.get("exitCode"),deny.get("exitCode"),no_write.get("exitCode")]))
        return {"modelos":filas,"cuenta":{k:account.get(k) for k in ("type","email","planType")} if cuenta else None,"sandbox":"ready","pruebas_negativas":negativas}
    finally:
        if p.returncode is None:
            try:p.kill()
            except ProcessLookupError:pass
        await p.wait()
