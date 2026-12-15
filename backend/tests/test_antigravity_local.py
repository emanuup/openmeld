"""Antigravity adapter: safe argv, authorization opt-in, structured result, disconnect."""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia import sesiones, claves
from app.ia.proveedores.antigravity_local import AntigravityLocal
from app.models import NuevoProyecto

async def main():
    with tempfile.TemporaryDirectory() as d:
        with patch.object(sesiones,"RAIZ",Path(d)):
            p=AntigravityLocal()
            sid="test_session_123456789"
            with patch.object(p,"disponible",return_value=True), patch.object(p,"binario",return_value="agy.exe"), patch.object(p,"_sondear",new=AsyncMock(return_value=True)) as probe, patch("app.ia.proveedores.identidad_agy.consultar",new=AsyncMock(return_value={"correo":"fixture@example.com","tipo":"Antigravity"})):
                assert not await p.conectado(sid)
                probe.assert_not_awaited()
                assert await p.iniciar(sid)=={"conectado":True}
                assert await p.conectado(sid)
                assert probe.await_count==1
                assert not await p.conectado("other_session_123456789")
                argv,_=p.comando("system","prompt",claves.Prueba,256)
                settings=json.loads(argv[argv.index("--settings")+1])
                assert "command(*)" in settings["permissions"]["deny"]
                assert "read_file(*)" in settings["permissions"]["deny"]
                assert "--dangerously-skip-permissions" not in argv
                assert "--json-schema" in argv and "--sandbox" in argv
                obj,i,o=p.extraer(json.dumps({"status":"SUCCESS","response":'{"ok":true}',"usage":{"input_tokens":5,"output_tokens":3,"thinking_tokens":2}}),claves.Prueba)
                assert obj.ok and (i,o)==(5,5)
                await p.desconectar(sid)
                assert not await p.conectado(sid)
                assert not p._permiso(sid).exists()
                assert NuevoProyecto(descripcion="Una tienda para mi negocio",conexion="antigravity").conexion=="antigravity"
            denied="test_session_no_native"
            with patch.object(p,"disponible",return_value=True),patch.object(p,"_sondear",new=AsyncMock(return_value=False)),patch("app.ia.proveedores.antigravity_local.subprocess.Popen") as login:
                try:await p.iniciar(denied,solo_existente=True)
                except PermissionError:pass
                else:raise AssertionError("Native-only probe opened an authorization")
                login.assert_not_called()
                await p.desconectar(denied)
    print("Antigravity: opt-in, isolated browser session, authorized state, restricted argv, structured response, disconnect, no-login probe OK")

asyncio.run(main())
