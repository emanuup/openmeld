"""Same-call catalogue delegation must never authorize a later or different call."""
import asyncio
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia.proveedores import canal

class Provider:
    ID="fixture"
    revision_conexion=AsyncMock(return_value="r1")

def rejects(fn):
    try:fn()
    except PermissionError:return
    raise AssertionError("Unexpected transport authorization")

async def main():
    with tempfile.TemporaryDirectory() as temp:
        exe=Path(temp)/"cli.exe";exe.write_bytes(b"fixture")
        p=Provider();other=Provider()
        assert canal.actual(p,"session","model",exe) is None
        release=asyncio.Event()
        async def delayed():
            await release.wait()
            rejects(lambda:canal.actual(p,"session","model",exe))
        with canal.validado(p,"session","model","r1",canal.marca_ejecutable(exe)):
            assert canal.actual(p,"session","model",exe).revision=="r1"
            assert await canal.confirmar(p,"session","model",exe)
            rejects(lambda:canal.actual(other,"session","model",exe))
            rejects(lambda:canal.actual(p,"other","model",exe))
            rejects(lambda:canal.actual(p,"session","other",exe))
            with patch.object(p,"revision_conexion",AsyncMock(return_value="r2")):
                try:await canal.confirmar(p,"session","model",exe)
                except PermissionError:pass
                else:raise AssertionError("Revoked identity accepted")
            task=asyncio.create_task(delayed())
        release.set();await task
        assert canal.actual(p,"session","model",exe) is None
        with canal.validado(p,"session","model","r1",canal.marca_ejecutable(exe)):
            exe.write_bytes(b"replacement")
            rejects(lambda:canal.actual(p,"session","model",exe))
        assert not canal.capacidades(p)["inferencia_persistente"]
    print("PASS exact adapter, session, model, fresh revision, executable, expired copied context, no persistent claim")
if __name__=="__main__":asyncio.run(main())
