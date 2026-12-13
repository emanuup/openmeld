"""Read official model catalogues with temporary consent; no inference."""
import asyncio,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import sesiones, modelos_disponibles
from app.ia.proveedores import CLIS
async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d,patch.object(sesiones,"RAIZ",Path(d)):
        for id in ("codex","antigravity"):
            sid="modelos_diagnostico_123456789"
            p=CLIS[id]
            if not p.disponible(): print(id,"not installed"); continue
            if id=="antigravity":
                from app.ia.proveedores import vinculo_cli
                p._permiso(sid).touch()
                vinculo_cli.nueva(p._vinculo(sid))
                if not await p.conectado(sid): print(id,"no account"); continue
            else:
                if not await p.sesion_nativa(sid): print(id,"no account"); continue
                r=await p.iniciar(sid)
                if not r.get("conectado"): print(id,"not connected"); continue
            try:
                data=await modelos_disponibles.consultar(sid,id)
                print(id,data["estado"],"count:",len(data["modelos"]),"selectable:",sum(not m.get("bloqueo") for m in data["modelos"]))
                print("Model ids:",", ".join(m["id"] for m in data["modelos"][:50]))
            finally: await p.desconectar(sid)
asyncio.run(main())
