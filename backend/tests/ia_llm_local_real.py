"""Opt-in real inference against an already active local server. No downloads."""
import asyncio,os,sys
from pathlib import Path
from pydantic import BaseModel
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app import ia
from app.ia import llm_locales as l
class Respuesta(BaseModel):
    ok:bool
async def main():
    assert os.getenv("OPENMELD_TEST_INFERENCIA")=="1","Opt-in required"
    id=os.environ["OPENMELD_TEST_MOTOR"]
    modelo=os.environ["OPENMELD_TEST_MODELO"]
    d=await l.consultar(id)
    print("Model inventory:",d["activo"],[(m["id"],m["disponible"]) for m in d["modelos"]],flush=True)
    await l.validar(id,modelo)
    with ia.conexion({"proveedor":id,"modelo":modelo,"sesion":"local_smoke_123456789"}),ia.presupuesto(ia.uso_nuevo()):
        r=await ia.estructurado("entrevista","Responde JSON válido.","Devuelve exactamente {\"ok\":true}.",Respuesta,64)
        assert r.ok
    print("LIVE local inference OK:",id,modelo,flush=True)
asyncio.run(main())
