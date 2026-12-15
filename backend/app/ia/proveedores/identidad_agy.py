"""Read account identity through Antigravity's documented statusLine JSON.

Only an explicitly authorized local session may call this adapter. No model
prompt, credential file, token extraction, or raw terminal output is used.
"""
import asyncio
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from .antigravity_local import _SETTINGS

_EMAIL = re.compile(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+")
_CALLBACK = r'''import json, os, re, sys
from pathlib import Path
try:
    d=json.load(sys.stdin)
    email=d.get("email")
    if isinstance(email,str) and len(email)<=254 and re.fullmatch(r"[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+",email):
        plan=d.get("plan_tier")
        model=d.get("model")
        model=model.get("display_name") if isinstance(model,dict) else None
        data={"correo":email,"plan":plan if isinstance(plan,str) else None,"modelo":model if isinstance(model,str) else None}
        p=Path(os.environ["OPENMELD_IDENTITY_OUTPUT"])
        tmp=p.with_suffix(".tmp")
        tmp.write_text(json.dumps(data),encoding="utf-8")
        os.replace(tmp,p)
except Exception:
    pass
print("OpenMeld")
'''

def resumir(datos):
    if not isinstance(datos,dict):
        return None
    correo=datos.get("correo")
    if not isinstance(correo,str) or len(correo)>254 or not _EMAIL.fullmatch(correo):
        return None
    def texto(k, limite):
        v=datos.get(k)
        return v.strip()[:limite] if isinstance(v,str) and v.strip() else None
    return {"correo":correo,"workspace":None,"plan":texto("plan",80),
            "modelo":texto("modelo",200),"tipo":"Cuenta de Antigravity",
            "fuente":"Antigravity statusLine","estado_identidad":"parcial"}

def _consultar(proveedor,sid):
    from winpty import PtyProcess
    # The helper and its sanitized metadata are ephemeral and never stored in Git.
    with tempfile.TemporaryDirectory(prefix="identidad-",dir=proveedor._raiz(sid),ignore_cleanup_errors=True) as d:
        tmp=Path(d)
        script=tmp/"statusline.py"
        salida=tmp/"identidad.json"
        script.write_text(_CALLBACK,encoding="utf-8")
        env=proveedor.entorno(sid)
        env["OPENMELD_IDENTITY_OUTPUT"]=str(salida)
        command=subprocess.list2cmdline([getattr(sys,"_base_executable",sys.executable),str(script)])
        cwd=str(proveedor._workspace(sid))
        settings={**_SETTINGS,"trustedWorkspaces":[cwd],
                  "statusLine":{"type":"command","enabled":True,"command":command}}
        p=PtyProcess.spawn([proveedor.binario(),"--mode","plan","--sandbox",
                            "--settings",json.dumps(settings)],cwd=cwd,env=env,dimensions=(32,110))
        def drenar():
            try:
                while p.isalive():
                    p.read(4096)
            except (EOFError,OSError,RuntimeError):
                pass
        t=threading.Thread(target=drenar,daemon=True)
        t.start()
        try:
            hasta=time.monotonic()+10
            primero=None
            mejor=None
            while time.monotonic()<hasta and p.isalive():
                try:
                    if salida.is_file():
                        datos=resumir(json.loads(salida.read_text(encoding="utf-8")))
                        if datos:
                            mejor=datos
                            if primero is None:
                                primero=time.monotonic()
                            if datos["plan"] and datos["modelo"]:
                                return datos
                except (OSError,ValueError):
                    pass
                if primero is not None and time.monotonic()-primero >= 1.0:
                    return mejor
                time.sleep(.15)
            return mejor
        finally:
            try:
                try:
                    p.close(force=True)
                except PermissionError:
                    # Windows may report access denied when the child exits
                    # between winpty's liveness check and its terminate call.
                    if p.isalive():
                        raise
            finally:
                t.join(timeout=1)
                # Remove personal metadata explicitly even if an updater
                # briefly holds an unrelated file in the temporary folder.
                salida.unlink(missing_ok=True)
                salida.with_suffix(".tmp").unlink(missing_ok=True)

async def consultar(proveedor,sid):
    if not proveedor.disponible() or not proveedor._permiso(sid).is_file():
        return None
    return await asyncio.to_thread(_consultar,proveedor,sid)
