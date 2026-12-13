"""Regression for audit: absent configured model must never be reintroduced."""
import asyncio,sys
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia import claves, modelos_disponibles as m
async def main():
    c=claves.Credencial("openai","retired-fixture","fixture-not-a-key")
    with patch.object(claves,"obtener",return_value=c),patch.object(m,"listar_api",new=AsyncMock(return_value=[{"id":"brand-new-fixture","nombre":"New"}])):
        d=await m.consultar("audit_fixture_session","api-openai")
        assert not any(f["id"]=="retired-fixture" for f in d["modelos"]), "Absent configured model reintroduced"
        try: await m.validar("audit_fixture_session","api-openai","retired-fixture")
        except ValueError: pass
        else: raise AssertionError("Absent configured model accepted")
    print("Audit regression: absent model rejected")
asyncio.run(main())
