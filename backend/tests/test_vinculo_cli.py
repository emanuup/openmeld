"""Account consent generation, revocation and identity changes (no real account)."""
import asyncio,sys,tempfile
from pathlib import Path
from unittest.mock import AsyncMock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import ia
from app.ia import sesiones,claves,modelos_disponibles as md
from app.ia.proveedores import vinculo_cli,CLIS

async def main():
    with tempfile.TemporaryDirectory() as tmp,patch.object(sesiones,"RAIZ",Path(tmp)):
        path=Path(tmp)/"vinculo"
        a={"correo":"one@example.com","workspace":"workspace-a","plan":"Pro","tipo":"test"}
        b={**a,"correo":"two@example.com"}
        d=vinculo_cli.nueva(path)
        rev=vinculo_cli.comprobar(path,d,a,True)
        assert rev==d["revision"]
        assert "one@example.com" not in path.read_text()
        bound=vinculo_cli.leer(path)
        assert vinculo_cli.comprobar(path,bound,{**a,"plan":None})==rev
        assert vinculo_cli.comprobar(path,bound,b) is None
        assert vinculo_cli.comprobar(path,bound,{**a,"workspace":"workspace-b"}) is None
        path.unlink()
        assert vinculo_cli.comprobar(path,bound,a) is None
        new=vinculo_cli.nueva(path)
        assert new["revision"]!=rev
        assert vinculo_cli.comprobar(path,bound,a) is None
        assert vinculo_cli.comprobar(path,new,a,True)==new["revision"]
        p=CLIS["codex"]
        sid="vinculo_test_123456789"
        with patch.object(p,"conectado",new=AsyncMock(return_value=True)),patch.object(p,"revision_conexion",new=AsyncMock(side_effect=[rev,new["revision"]])),patch.object(p,"modelos",new=AsyncMock(return_value=[{"model":"gpt-5.1"}])),patch.object(p,"modelo_configurado",new=AsyncMock(return_value=None)):
            try: await md.consultar(sid,"codex",revision_esperada=rev)
            except PermissionError: pass
            else: raise AssertionError("Catalogue returned after consent rotation")
        with ia.conexion({"proveedor":"codex","sesion":sid,"modelo":"gpt-5.1","revision":rev}),patch.object(p,"conectado",new=AsyncMock(return_value=True)),patch.object(p,"revision_conexion",new=AsyncMock(return_value=new["revision"])),patch.object(p,"estructurado",new=AsyncMock()) as run:
            try: await ia.estructurado("entrevista","s","p",claves.Prueba)
            except ia.IAConexionInterrumpida: pass
            else: raise AssertionError("Project used a different authorization")
            run.assert_not_awaited()
    print("CLI account binding: mutable plan ignored, changed email/workspace rejected, consent rotation, catalogue race, no inference under a replacement authorization OK")
asyncio.run(main())
