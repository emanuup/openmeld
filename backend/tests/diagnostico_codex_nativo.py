"""Check actual account using native CLI; redact all identity values."""
import asyncio, os, sys, tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import sesiones
from app.ia.proveedores.codex_local import CodexLocal
from app.ia.proveedores.identidad_codex import consultar
async def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d, patch.object(sesiones,"RAIZ",Path(d)):
        p=CodexLocal(); sid="diagnostico_local_12345678"
        try:
            r=await p.iniciar(sid)
            print("Native reuse:",r.get("conectado") is True,"shared:",p.cuenta_compartida(sid))
            if not r.get("conectado"): raise SystemExit(1)
            data=await consultar(p,sid)
            print("Email verified:",bool(data and data.get("correo")),"Workspace returned:",bool(data and data.get("workspace")),"Plan returned:",bool(data and data.get("plan")))
            assert await p.conectado(sid)
            await p.desconectar(sid)
            assert not await p.conectado(sid)
            print("Local consent revoked; native account remains authorized:",await p.sesion_nativa(sid))
        except RuntimeError as e:
            print("Blocked:",str(e)); raise SystemExit(1)
asyncio.run(main())
