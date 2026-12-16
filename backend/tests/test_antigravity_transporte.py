"""Antigravity native transport arguments, workspace isolation and error classification.
No external calls or account access; subprocess is a controlled fixture.
"""
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.ia import claves, sesiones
from app.ia.proveedores.antigravity_local import AntigravityLocal
from app.ia.proveedores.base import ErrorEjecucionCLI

async def main():
    with tempfile.TemporaryDirectory() as d, patch.object(sesiones, "RAIZ", Path(d)):
        p=AntigravityLocal()
        sid="transport_test_123456789"
        model="gemini-4-hydrogen-medium"
        captured=[]
        async def spawn(*argv,**kw):
            cfg=Path(argv[argv.index("--settings")+1])
            sch=Path(argv[argv.index("--json-schema")+1])
            captured.extend([cfg,sch])
            settings=json.loads(cfg.read_text(encoding="utf-8"))
            assert settings["trustedWorkspaces"] == [str(p._workspace(sid))]
            assert settings["useG1Credits"] is False
            assert settings["allowNonWorkspaceAccess"] is False
            assert "command(*)" in settings["permissions"]["deny"]
            assert settings["permissions"]["allow"] == []
            assert json.loads(sch.read_text(encoding="utf-8")) == claves.Prueba.model_json_schema()
            assert argv[argv.index("--model")+1] == model
            assert kw["cwd"] == str(p._workspace(sid))
            assert "--sandbox" in argv and "--dangerously-skip-permissions" not in argv
            class Proc:
                returncode=0
                async def communicate(self):
                    return b'{"status":"SUCCESS","response":{"ok":true},"usage":{"input_tokens":3,"output_tokens":2}}',b""
            return Proc()
        with patch.object(p,"binario",return_value="agy.exe"), patch("asyncio.create_subprocess_exec",side_effect=spawn):
            argv,_=p.comando("s","p",claves.Prueba,512,modelo=model)
            obj,i,o=await p._inferir(sid,argv,claves.Prueba)
            assert obj.ok and (i,o)==(3,2)
            assert not any(x.exists() for x in captured)
        class Failed:
            returncode=1
            async def communicate(self):
                return b"", b"HTTP 429 quota exceeded PRIVATE_FIXTURE_TOKEN"
        with patch("asyncio.create_subprocess_exec",new=AsyncMock(return_value=Failed())):
            try: await p._inferir(sid,argv,claves.Prueba)
            except ErrorEjecucionCLI as exc:
                assert exc.categorias==("cuota",)
                assert "PRIVATE_FIXTURE_TOKEN" not in str(exc)
            else: raise AssertionError("failure accepted")
        # Regression: real agy output can include narrative/invalid JSON in response
        # even when structured_output contains the complete validated object.
        obj,i,o=p.extraer(json.dumps({"status":"SUCCESS","response":"Preparando la respuesta.\nNo es JSON.","structured_output":{"ok":True},"usage":{"input_tokens":13,"output_tokens":3,"thinking_tokens":4}}),claves.Prueba)
        assert obj.ok and (i,o)==(13,7)
        obj,_,_=p.extraer(json.dumps({"status":"SUCCESS","response":"```json\n{\"ok\":true}\n```"}),claves.Prueba)
        assert obj.ok
        from pydantic import ValidationError
        for payload in (
            {"status":"SUCCESS","response":"{\"ok\":true}","structured_output":{"incorrecto":True}},
            {"status":"SUCCESS","response":"texto sin JSON"},
            {"status":"SUCCESS","response":"{\"ok\":true}","denied_actions":["command"]},
        ):
            try:p.extraer(json.dumps(payload),claves.Prueba)
            except (ValidationError,ErrorEjecucionCLI):pass
            else:raise AssertionError("invalid or denied output accepted")
        try:p.extraer('{"status":"ERROR","error":"unauthenticated PRIVATE_FIXTURE_TOKEN"}',claves.Prueba)
        except ErrorEjecucionCLI as exc:
            assert exc.categorias==("autenticacion",)
            assert "PRIVATE_FIXTURE_TOKEN" not in str(exc)
        else: raise AssertionError("error envelope accepted")
    print("PASS Antigravity: documented file args, isolated trusted workspace, exact model, cleanup, safe process errors")

if __name__ == "__main__":
    asyncio.run(main())
