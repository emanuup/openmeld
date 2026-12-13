"""Codex isolated home must exist before login; device flow is explicit."""
import asyncio, os, sys, tempfile
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia import sesiones
from app.ia.proveedores.codex_local import CodexLocal

async def main():
    if os.name != "nt":
        print("SKIP: Windows-only adapter"); return
    with tempfile.TemporaryDirectory() as d, patch.object(sesiones,"RAIZ",Path(d)):
        p=CodexLocal()
        p._terminales={}
        sid="test_session_123456789"
        proc=Mock()
        proc.poll.return_value=1
        def spawn(argv,**kw):
            assert Path(kw["env"]["CODEX_HOME"]).is_dir()
            assert Path(kw["env"]["CODEX_HOME"]).is_relative_to(Path(d))
            assert "NO_BROWSER" not in kw["env"]
            assert "OPENAI_API_KEY" not in kw["env"]
            return proc
        with patch.object(p,"sesion_nativa",new=AsyncMock(return_value=False)),patch.object(p,"disponible",return_value=True),patch.object(p,"binario",return_value="codex.exe"),patch.object(p,"conectado",new=AsyncMock(return_value=False)),patch("app.ia.proveedores.codex_local.subprocess.Popen",side_effect=spawn) as start:
            assert (await p.iniciar(sid))["terminal"]
            assert "--device-auth" not in start.call_args.args[0]
            assert (await p.iniciar(sid,dispositivo=True))["terminal"]
            assert "--device-auth" in start.call_args.args[0]
            p.conectado.return_value=True
            assert await p.iniciar(sid)=={"conectado":True}
            assert start.call_count==2
    print("Codex: initialized isolated home, browser and device modes, already-connected short circuit OK")
asyncio.run(main())
