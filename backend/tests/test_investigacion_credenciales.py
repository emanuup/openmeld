"""Synthetic credentials: keep useful discovery without leaking detected values."""
import asyncio
import base64
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.herramientas import github_investigacion as gh
from app.agentes import investigador as inv
from app import ia

async def run():
    token = "ghp_" + "X" * 30
    payload = "SYNTHETIC_PRIVATE_KEY_BODY"
    raw = ("function Board() {}\nconst token = '" + token +
           "'\n-----BEGIN PRIVATE KEY-----\n" + payload +
           "\n-----END PRIVATE KEY-----\nfunction moveTask() {}").encode()
    response = {"type":"file","encoding":"base64","size":len(raw),
                "content":base64.b64encode(raw).decode()}
    repo = "fixture/board"
    sha = "a" * 40
    with patch.object(gh, "_get", AsyncMock(return_value=response)) as transport:
        r = await gh.leer(repo, sha, "src/board.js", 1, 6)
        assert r["posibles_credenciales"] and len(r["lineas"]) == 6
        assert r["lineas"][0]["texto"] == "function Board() {}"
        assert r["lineas"][5]["texto"] == "function moveTask() {}"
        assert all(x["oculta"] for x in r["lineas"][1:5])
        assert token not in json.dumps(r) and payload not in json.dumps(r)
        mid = await gh.leer(repo, sha, "src/board.js", 4, 4)
        assert mid["lineas"][0]["oculta"] and payload not in json.dumps(mid)
        n = transport.await_count
        try:
            await gh.leer(repo, sha, ".env", 1, 1)
        except ValueError:
            pass
        else:
            raise AssertionError("credential path must remain blocked")
        assert transport.await_count == n
        state = inv.nuevo_estado()
        decisions = [
            inv.Decision(accion="buscar", consulta="kanban"),
            inv.Decision(accion="leer", repo=repo, ruta="src/board.js", desde=4, hasta=4),
            inv.Decision(accion="leer", repo=repo, ruta="src/board.js", desde=1, hasta=6),
            inv.Decision(accion="clasificar", repo=repo, pertinente=True, motivo="Board and task movement"),
            inv.Decision(accion="finalizar", motivo="Candidate retained for evaluation"),
        ]
        async def model(task, system, prompt, schema, max_tokens):
            assert token not in prompt and payload not in prompt
            d = decisions.pop(0)
            if d.accion == "leer" and d.desde == 1:
                assert not state["evidencias"]
            if d.accion == "clasificar":
                d.referencias = list(state["evidencias"])
            return d
        with patch.object(gh,"buscar",AsyncMock(return_value={"repos":[{"repo":repo,"rama":"main"}]})), patch.object(gh,"fijar",AsyncMock(return_value={"commit":sha})), patch.object(ia,"estructurado",side_effect=model):
            result = await inv.investigar({"objetivo":"Task board"}, {}, estado=state)
        assert len(result["repos"]) == 1 and result["repos"][0]["pertinente"]
        evidence = result["repos"][0]["evidencia_inspeccion"]
        assert len(evidence) == 1 and evidence[0]["posibles_credenciales"]
        assert evidence[0]["lineas_ocultas"] == [2,3,4,5]
        assert not result["repos"][0]["verificada"]
        assert token not in json.dumps(state) and payload not in json.dumps(state)
    print("OK: useful code preserved, detected secrets hidden, candidate retained, hidden-only reading not evidence, credential paths blocked")

if __name__ == "__main__":
    asyncio.run(run())
