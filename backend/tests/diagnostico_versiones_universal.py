"""Live release sources, no account, no installation of absent tools."""
import asyncio,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia.proveedores import versiones_cli as v
from app.ia.proveedores.catalogo_cli import CATALOGO_CLI
async def main():
    for id in CATALOGO_CLI:
        try:
            version,source,name=await asyncio.wait_for(v._estable(id),12)
            assert v._version(version),id
            print(id,version,source)
        except Exception as exc:
            print(id,"SOURCE NOT CONFIRMED:",type(exc).__name__)
asyncio.run(main())
