"""A restartable, read-only HTTP server for verified static QA artifacts.

Trusted implementation; no source scripts, user data, host commands or network
outside loopback. The browser retains the same origin across an actual process
restart. Only the current in-process validation capability can read files.
"""
import asyncio
import json
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import urlsplit
from . import acceso_previa,interacciones,preflight,sandbox

@asynccontextmanager
async def servir(pid,root,original_url):
    preflight.arbol_seguro(root)
    prefijo=urlsplit(original_url).path
    if not prefijo.startswith("/") or not prefijo.endswith("/") or "%" in prefijo or ".." in prefijo or "\\" in prefijo:
        raise ValueError("Ruta de preview no verificable.")
    # The worker receives its capability over stdin, never a CLI argument.
    import secrets
    token=secrets.token_urlsafe(32)
    proc=None;puerto=0;acceso=None
    async def parar():
        nonlocal proc
        if proc is not None:
            if proc.returncode is None:proc.terminate()
            try:await asyncio.wait_for(proc.communicate(),8)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.communicate()
            proc=None
    async def iniciar():
        nonlocal proc,puerto
        proc=await asyncio.create_subprocess_exec(sys.executable,"-I",str(Path(__file__).with_name("preview_worker.py")),
            stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,env=sandbox._entorno())
        proc.stdin.write(json.dumps({"root":str(root.resolve()),"prefix":prefijo,"port":puerto,"token":token}).encode()+b"\n")
        await proc.stdin.drain()
        proc.stdin.close()
        p=int((await asyncio.wait_for(proc.stdout.readline(),10)).decode().strip())
        if not 1<=p<=65535 or puerto and p!=puerto:raise ValueError("No se conservo el origen del runtime de prueba.")
        puerto=p
    async def reiniciar():
        await parar()
        await iniciar()
    try:
        await iniciar()
        url=f"http://127.0.0.1:{puerto}{prefijo}"
        # Scope the same capability as the standard preview's browser routes.
        # This token belongs only to the static test server.
        ctx=acceso_previa._actual.set((urlsplit(url),token))
        acceso=ctx
        with interacciones.runtime_prueba(reiniciar):
            yield url
    finally:
        if acceso is not None:acceso_previa._actual.reset(acceso)
        await parar()
