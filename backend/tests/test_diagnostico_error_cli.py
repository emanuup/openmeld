"""Synthetic CLI failures preserve safe categories and never expose raw errors."""
import asyncio
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from pydantic import BaseModel

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import ia
from app.ia import modelos_disponibles
from app.ia.proveedores.base import ErrorEjecucionCLI

class Result(BaseModel):
    ok: bool

async def run():
    secret = "SYNTHETIC_PRIVATE_DIAGNOSTIC"
    selected = {"proveedor": "codex", "modelo": "fixture", "revision": "fixture-revision", "sesion": "fixture-session"}
    for exc, expected in [(ErrorEjecucionCLI(["cuota", secret, "red"]), "cuota, red"),
                          (ErrorEjecucionCLI([secret]), "sin clasificar"),
                          (asyncio.TimeoutError(secret), "timeout"),
                          (RuntimeError(secret), "Revisa la conexi")]:
        provider = SimpleNamespace(revision_conexion=AsyncMock(return_value="fixture-revision"),
                                   estructurado=AsyncMock(side_effect=exc))
        usage = {"entrada": 0, "salida": 0, "llamadas": 0, "tope": 60000, "agotado": False}
        with patch.dict(ia.CLIS, {"codex": provider}), patch.object(modelos_disponibles, "validar", AsyncMock()):
            with ia.presupuesto(usage):
                try:
                    await ia._estructurado(selected, "investigacion", "system", "prompt", Result, 100)
                except ia.IAConexionInterrumpida as err:
                    msg = str(err)
                    assert expected in msg and secret not in msg, msg
                    assert "motor" in msg
                    assert usage["llamadas"] == 0
                    assert provider.estructurado.await_count == 1
                else:
                    raise AssertionError("Failed CLI must stop, not fall back")
    print("OK: safe classified CLI failures, timeout, unknown error redaction, no fallback")

if __name__ == "__main__":
    asyncio.run(run())
