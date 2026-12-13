"""Opt-in live test: one tiny synthetic inference; uses the local Codex account."""
import asyncio,os,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from pydantic import BaseModel
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app.ia import sesiones
from app.ia.proveedores import CLIS,versiones_cli as v
from app.ia import modelos_disponibles

class Respuesta(BaseModel):
    resultado:str

async def main():
    assert os.getenv("OPENMELD_TEST_INFERENCIA")=="1","Explicit opt-in required"
    version,_,_=v.version_instalada('codex');assert version
    p=CLIS["codex"];sid="codex_real_inference_test_123456789"
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d,patch.object(sesiones,"RAIZ",Path(d)):
        assert await p.sesion_nativa(sid),"No local account"
        try:
            assert (await p.iniciar(sid)).get("conectado")
            datos=await modelos_disponibles.consultar(sid,"codex")
            assert datos["estado"]=="listado"
            model=os.getenv("OPENMELD_TEST_MODELO")
            assert model, "Specify OPENMELD_TEST_MODELO explicitly"
            assert any(r["id"]==model and not r.get("bloqueo") for r in datos["modelos"])
            await modelos_disponibles.validar(sid,"codex",model)
            result,_,_=await p.estructurado(sid,"Responde un objeto JSON.","Devuelve exactamente resultado igual a OK.",Respuesta,64,modelo=model)
            assert result.resultado=="OK",result
            print("Live structured inference OK:",version,model)
        finally:await p.desconectar(sid)
asyncio.run(main())
