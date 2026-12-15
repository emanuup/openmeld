import asyncio, sys
from pathlib import Path
from unittest.mock import AsyncMock, Mock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia.proveedores import identidad
from app.ia.proveedores.identidad_agy import resumir
from app.ia.proveedores.catalogo_cli import CATALOGO_CLI
async def main():
    for id in CATALOGO_CLI:
        assert (await identidad.consultar(id,None,"test_session_123456789"))["estado_identidad"]=="no_integrada"
    p=Mock(disponible=Mock(return_value=True),conectado=AsyncMock(return_value=False))
    reader=AsyncMock(return_value={"correo":"test@example.com","workspace":None,"access_token":"fake-secret"})
    with patch.dict(identidad.LECTORES,{"antigravity":reader}):
        r=await identidad.consultar("antigravity",p,"test_session_123456789")
        assert r["estado_identidad"]=="sin_conexion"
        reader.assert_not_awaited()
        p.conectado.return_value=True
        r=await identidad.consultar("antigravity",p,"test_session_123456789")
        assert r["estado_identidad"]=="verificada" and r["correo"]=="test@example.com"
        assert r["workspace"] is None and "access_token" not in r
        reader.return_value=None
        r=await identidad.consultar("antigravity",p,"test_session_123456789")
        assert r["estado_identidad"]=="no_disponible"
        reader.side_effect=RuntimeError("fake-secret")
        r=await identidad.consultar("antigravity",p,"test_session_123456789")
        assert r["estado_identidad"]=="error" and "fake-secret" not in str(r)
    assert (await identidad.consultar("gemini",p,"test_session_123456789"))["estado_identidad"]=="no_expuesta"
    assert resumir({"correo":"test@example.com","plan":"Pro","modelo":"Model","token":"secret"})["correo"]=="test@example.com"
    assert resumir({"correo":"not-an-email"}) is None
    print("Common identity: all catalog entries, authorization gate, source, metadata allowlist and explicit unavailable/error states OK")
asyncio.run(main())
