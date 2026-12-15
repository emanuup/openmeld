"""PATH is the source of truth; local commands only, no download or public fallback."""
import asyncio,os,sys,tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia.proveedores import modelos_locales_cli as m,versiones_cli as v,catalogo_cli as c
from app.ia.proveedores import codex_seguro as s
from app.ia.proveedores.codex_local import CodexLocal

async def main():
    with patch.object(m,"ejecutable",return_value=None),patch.object(m,"_consultar",new=AsyncMock()) as run:
        for id in c.CATALOGO_CLI:
            assert (await m.consultar(id))["estado"]=="no_instalada"
        run.assert_not_awaited()
    with patch.object(m,"ejecutable",return_value="fixture.exe"),patch.object(m,"_consultar",new=AsyncMock(return_value=([{"id":"provider/new-model","nombre":"New"}],"ACP"))) as run:
        r=await m.consultar("opencode")
        assert r["estado"]=="listado" and r["seleccionable"] is False and r["modelos"][0]["id"]=="provider/new-model"
        assert (await m.consultar("claude"))["estado"]=="no_expuesto"
        assert (await m.consultar("codex"))["estado"]=="conectar"
        assert run.await_count==1
    assert m._parse("opencode",b"provider/~new-model\nprovider/model")[-1]["id"]=="provider/model"
    assert m._parse("kiro",b'{"models":[{"id":"future-model","name":"Future"}]}')[0]["id"]=="future-model"
    assert m._parse("auggie",b'[{"id":"future-model"}]')[0]["id"]=="future-model"
    assert m._parse("aider",b'Models which match "":\n- new-provider/model')[0]["id"]=="new-provider/model"
    for id,body in (("opencode",b"unexpected output"),("kiro",b'{"error":"unknown"}'),("cursor",b"Usage: agent")):
        try:m._parse(id,body)
        except ValueError:pass
        else:raise AssertionError("Invalid output accepted")
    with patch.object(c,"ejecutable",return_value="C:/native/codex.exe"):
        if os.name=="nt":assert CodexLocal().binario()=="C:/native/codex.exe"

asyncio.run(main())
print("PATH detection, native catalogue adapters, future IDs, absent CLI and malformed result handling OK")
