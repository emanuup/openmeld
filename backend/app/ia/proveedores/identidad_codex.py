"""Read-only account metadata using the documented Codex app-server protocol."""
import asyncio
import json
from .subprocesos import ejecutar

def texto(valor, limite=200):
    return valor.strip()[:limite] if isinstance(valor, str) and valor.strip() else None

def resumir(cuenta, sesiones=None):
    cuenta = cuenta if isinstance(cuenta, dict) else {}
    correo = texto(cuenta.get("email"))
    espacio = None
    if correo and isinstance(sesiones, dict):
        for sesion in sesiones.get("sessions", []):
            if not isinstance(sesion, dict) or not sesion.get("isActive") or sesion.get("email") != correo:
                continue
            seleccionado = sesion.get("selectedWorkspaceAccountId")
            for workspace in sesion.get("workspaces", []):
                if isinstance(workspace, dict) and seleccionado and workspace.get("accountId") == seleccionado:
                    espacio = texto(workspace.get("name"))
                    break
    return {"correo": correo, "workspace": espacio, "plan": texto(cuenta.get("planType"), 50), "tipo": texto(cuenta.get("type"), 50)}

async def consultar(proveedor, sid, nativa=None):
    return await ejecutar(lambda: _consultar(proveedor, sid, nativa))

async def modelos(proveedor, sid):
    return await ejecutar(lambda: _consultar(proveedor, sid, modelos=True))

async def _consultar(proveedor, sid, nativa=None, modelos=False):
    # Use the same isolated environment as inference, not the user's regular CLI home.
    from .. import sesiones
    from .codex_seguro import LIMITES
    if nativa is None:
        nativa = proveedor.cuenta_compartida(sid)
    from .codex_seguro import moderno
    exe=proveedor.binario()
    env=proveedor.entorno(sid,nativa=nativa)
    es_moderno=await asyncio.to_thread(moderno,exe)
    flags = LIMITES if nativa else ["-c", 'cli_auth_credentials_store="file"']
    if es_moderno:
        from .codex_protocolo import flags_restringidos
        flags=flags_restringidos(env,True)
        if not nativa:flags.extend(["-c",'cli_auth_credentials_store="file"'])
    p = await asyncio.create_subprocess_exec(
        exe, *flags, "app-server", *(["--stdio"] if es_moderno else []),
        env=env, cwd=str(sesiones.home(sid, proveedor.ID)),
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL, limit=262144)
    async def enviar(m):
        p.stdin.write((json.dumps(m) + "\n").encode())
        await p.stdin.drain()
    async def rpc(id, metodo, params):
        await enviar({"id": id, "method": metodo, "params": params})
        for _ in range(100):
            linea = await p.stdout.readline()
            if not linea:
                return None
            try:
                msg = json.loads(linea)
            except ValueError:
                continue
            if isinstance(msg, dict) and msg.get("id") == id:
                if "error" in msg:
                    return None
                return msg.get("result")
        return None
    try:
        init = await asyncio.wait_for(rpc(1, "initialize", {"clientInfo": {"name":"openmeld","version":"0.1.0"}, "capabilities":{"experimentalApi":True}}), 7 if es_moderno else 4)
        if init is None:
            if modelos: raise RuntimeError("Codex no confirmó el protocolo.")
            return None
        await enviar({"method":"initialized"})
        if modelos:
            filas, vistos = [], set()
            params = {"limit":100}
            for pagina in range(10):
                resultado = await asyncio.wait_for(rpc(10+pagina, "model/list", params), 8)
                if not isinstance(resultado,dict) or not isinstance(resultado.get("data"),list):
                    raise RuntimeError("Codex no devolvió un catálogo válido.")
                filas.extend(resultado["data"])
                cursor = resultado.get("nextCursor")
                if not cursor: return filas
                if not isinstance(cursor,str) or cursor in vistos or len(cursor)>4096:
                    raise RuntimeError("Catálogo Codex incompleto.")
                vistos.add(cursor)
                params = {"limit":100,"cursor":cursor}
            raise RuntimeError("Catálogo Codex incompleto.")
        respuesta = await asyncio.wait_for(rpc(2, "account/read", {"refreshToken":False}), 7 if es_moderno else 4)
        if not isinstance(respuesta, dict) or not isinstance(respuesta.get("account"), dict):
            return None
        cuenta = respuesta["account"]
        workspaces = None
        if cuenta.get("type") == "chatgpt":
            try:
                workspaces = await asyncio.wait_for(rpc(3, "accountSession/list", {"refreshWorkspaceMetadata":False}), 2)
            except (asyncio.TimeoutError, OSError, ValueError):
                pass
        return resumir(cuenta, workspaces)
    finally:
        if p.returncode is None:
            try:
                p.kill()
            except ProcessLookupError:
                pass
        await p.wait()
