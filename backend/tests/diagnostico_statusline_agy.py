"""Verify official statusLine metadata without displaying the user's identity."""
import asyncio,os,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import sesiones
from app.ia.proveedores.antigravity_local import AntigravityLocal
from app.ia.proveedores.identidad_agy import consultar
async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, patch.object(sesiones,"RAIZ",Path(d)):
        p=AntigravityLocal(); sid="diagnostico_local_12345678"
        p._permiso(sid).touch()
        t=time.monotonic()
        data=await consultar(p,sid)
        print("email returned:",bool(data and data.get("correo")),"plan returned:",bool(data and data.get("plan")),"model returned:",bool(data and data.get("modelo")),"seconds:",round(time.monotonic()-t,2))
        if not data: raise SystemExit(1)
asyncio.run(main())
