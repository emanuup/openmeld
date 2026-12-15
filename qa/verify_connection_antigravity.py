"""Single bounded native Antigravity QA call; run only with owner's authorization."""
import asyncio
import json
import os
from pathlib import Path
import secrets
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

async def run(model):
    from app import ia
    from app.ia import modelos_disponibles as md
    from app.ia.proveedores import CLIS
    from app.agentes.entrevistador import Entrevista
    p = CLIS["antigravity"]
    sid = "qa_" + secrets.token_hex(12)
    try:
        assert p.disponible(), "CLI not available"
        print("CHECK_NATIVE_AUTH", flush=True)
        await asyncio.wait_for(p.iniciar(sid, solo_existente=True), 40)
        print("CHECK_IDENTITY", flush=True)
        rev = await asyncio.wait_for(p.revision_conexion(sid), 25)
        assert rev, "native identity unverified"
        cat = await asyncio.wait_for(md.consultar(sid, "antigravity", revision_esperada=rev), 40)
        if not any(x["id"] == model and not x.get("bloqueo") for x in cat.get("modelos", [])):
            print("MODEL_NOT_AVAILABLE", flush=True)
            return 2
        print("EXACT_MODEL_AUTHORIZED", model, flush=True)
        use = ia.uso_nuevo(12000)
        with ia.conexion({"proveedor": "antigravity", "sesion": sid, "modelo": model, "revision": rev}), ia.presupuesto(use):
            obj = await asyncio.wait_for(ia.estructurado("entrevista",
                "Eres el entrevistador de OpenMeld. Responde en español sin usar herramientas.",
                "Una prueba sintética: el usuario quiere organizar libros. Devuelve un resumen y exactamente una pregunta con id, pregunta y ejemplo.",
                Entrevista, 256), 210)
        assert obj.resumen and len(obj.preguntas) == 1 and obj.preguntas[0].pregunta
        print("REAL_STRUCTURED_RESPONSE_OK", json.dumps({k: use[k] for k in ("llamadas", "entrada", "salida")}), flush=True)
        return 0
    except ia.IAConexionInterrumpida as exc:
        print("INFERENCE_FAILED", str(exc), flush=True)
        return 1
    except Exception as exc:
        print("BLOCKED", type(exc).__name__, str(exc) if isinstance(exc, RuntimeError) and str(exc).startswith("Antigravity") else "", flush=True)
        return 2
    finally:
        await p.desconectar(sid)

if __name__ == "__main__":
    if len(sys.argv) != 3 or sys.argv[1] != "--real":
        sys.exit("Explicit native QA authorization required: --real MODEL")
    with tempfile.TemporaryDirectory(prefix="qa-connection-", dir=ROOT) as d:
        os.environ.update(OPENFORGE_LOCAL="1", OPENFORGE_MOCK="0",
                          OPENFORGE_DATA=str(Path(d)/"db.json"),
                          OPENFORGE_SESIONES=str(Path(d)/"sessions"),
                          SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="")
        sys.exit(asyncio.run(run(sys.argv[2])))
