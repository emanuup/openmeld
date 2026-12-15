"""Probe the installed Antigravity ACP protocol without sending a model prompt."""
import asyncio
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import sesiones
from app.ia.proveedores.antigravity_local import AntigravityLocal

async def main():
    p=AntigravityLocal()
    if not p.disponible():
        print("Antigravity not installed"); return
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, patch.object(sesiones,"RAIZ",Path(d)):
        t=time.monotonic()
        try:
            result=await p._sondear("diagnostico_local_12345678")
            print("ACP session/new accepted:",result,"elapsed seconds:",round(time.monotonic()-t,2))
        except Exception as e:
            print("ACP probe failed:",type(e).__name__,"elapsed seconds:",round(time.monotonic()-t,2))
asyncio.run(main())
