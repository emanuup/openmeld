"""Installed Codex: real synthetic sandbox, authorized catalogue.
No prompt/inference, no printed account metadata, no changes to global CLI.
"""
import asyncio,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia.proveedores import CLIS, codex_seguro as seguro, codex_protocolo as c
from app.ia import sesiones
async def main():
    p=CLIS["codex"]
    exe=p.binario()
    if not exe or not await asyncio.to_thread(seguro.moderno,exe):
        print("SKIP: PATH Codex uses the legacy protocol.");return
    print("Synthetic sandbox qualification passed.")
    p=CLIS["codex"];sid="codex_native_diagnostic_123456"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d,patch.object(sesiones,"RAIZ",Path(d)):
        if not await p.sesion_nativa(sid):
            print("No existing native authorization.");return
        try:
            if not (await p.iniciar(sid)).get("conectado"):
                print("Native authorization not confirmed.");return
            old=await p._identidad_nativa(sid)
            r=await c.consultar(exe,p.entorno(sid,nativa=True),sesiones.home(sid,p.ID),cuenta=True)
            current=r["cuenta"]
            assert old and current and old["correo"]==current["email"] and old["plan"]==current["planType"],"Account identity differs"
            print("Same authorized account confirmed. Models:",[m["model"] for m in r["modelos"] if not m.get("hidden")])
        finally:await p.desconectar(sid)
asyncio.run(main())
