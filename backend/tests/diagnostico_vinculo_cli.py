"""Native identity checks with temporary consent, no inference or printed identity."""
import asyncio,os,sys,tempfile,time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import sesiones
from app.ia.proveedores import CLIS,vinculo_cli,identidad_agy,identidad_codex
async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d,patch.object(sesiones,"RAIZ",Path(d)):
        p=CLIS["antigravity"];sid="diagnostico_vinculo_123456789"
        p._permiso(sid).touch()
        vinculo_cli.nueva(p._vinculo(sid))
        try:
            print("Initial connected:",await p.conectado(sid))
            v=vinculo_cli.leer(p._vinculo(sid))
            print("Sealed:",bool(v and v.get("huella")))
            for i in range(3):
                t=time.monotonic()
                data=await identidad_agy.consultar(p,sid)
                print("Probe",i,"identity:",bool(data),"plan:",bool(data and data.get("plan")),"matches:",bool(v and data and vinculo_cli.huella(v,data)==v.get("huella")),"elapsed",round(time.monotonic()-t,2))
        finally: await p.desconectar(sid)
asyncio.run(main())
