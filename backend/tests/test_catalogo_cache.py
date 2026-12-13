"""Catalog lifecycle regression; only synthetic credentials and HTTP fixtures."""
import asyncio, os, sys, tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"]="1"
from app import ia
from app.ia import claves, modelos_disponibles as md

async def main():
    with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ,{"OPENFORGE_CREDENTIAL_DIR":tmp}):
        sid="cache_test_123456789"
        c=claves.Credencial("openai","old","fixture-not-a-secret")
        claves.guardar(sid,c)
        original_revision=c.revision
        started=asyncio.Event()
        release=asyncio.Event()
        async def listar(cred):
            started.set()
            await release.wait()
            return [{"id":"old","nombre":"Old"},{"id":"future-unseen-family","nombre":"New"}]
        with patch.object(md,"listar_api",new=AsyncMock(side_effect=listar)) as api:
            task=asyncio.create_task(md.consultar(sid,"api-openai"))
            await started.wait()
            second=asyncio.create_task(md.consultar(sid,"api-openai"))
            await asyncio.sleep(0)
            release.set()
            a,b=await asyncio.gather(task,second)
            assert a==b and api.await_count==1
            assert {r["id"] for r in a["modelos"]}=={"old","future-unseen-family"}
            assert (await md.consultar(sid,"api-openai",forzar=False))==a
            assert api.await_count==1
        with patch.object(md,"listar_api",new=AsyncMock(side_effect=md.CatalogoError("limite_consultas",60))) as api:
            stale=await md.consultar(sid,"api-openai")
            assert stale["estado"]=="no_disponible"
            assert stale["ultima_respuesta_correcta"]==a["consultado_en"]
            assert all(r["bloqueo"] for r in stale["modelos"])
            assert (await md.consultar(sid,"api-openai"))==stale and api.await_count==1
            with ia.conexion({"proveedor":"api-openai","sesion":sid,"modelo":"old","revision":original_revision}),patch.object(claves,"ejecutar",new=AsyncMock()) as run:
                try: await ia.estructurado("entrevista","s","p",claves.Prueba)
                except ia.IAConexionInterrumpida: pass
                else: raise AssertionError("Stale model executed or silently fell back")
                run.assert_not_awaited()
        claves.borrar(sid,"openai")
        c2=claves.Credencial("openai","new","fixture-new-secret")
        claves.guardar(sid,c2)
        assert c2.revision!=original_revision
        with patch.object(md,"listar_api",new=AsyncMock(return_value=[{"id":"new","nombre":"New"}])):
            data=await md.consultar(sid,"api-openai")
            assert [r["id"] for r in data["modelos"]]==["new"]
            with ia.conexion({"proveedor":"api-openai","sesion":sid,"modelo":"old","revision":original_revision}),patch.object(claves,"ejecutar",new=AsyncMock()) as run:
                try: await ia.estructurado("entrevista","s","p",claves.Prueba)
                except ia.IAConexionInterrumpida: pass
                else: raise AssertionError("Different credential used")
                run.assert_not_awaited()
            with ia.conexion({"proveedor":"api-openai","sesion":sid,"modelo":"new","revision":c2.revision}),patch.object(claves,"ejecutar",new=AsyncMock(side_effect=RuntimeError("fixture-new-secret"))):
                try: await ia.estructurado("entrevista","s","p",claves.Prueba)
                except ia.IAConexionInterrumpida as exc: assert "fixture-new-secret" not in str(exc)
                else: raise AssertionError("Provider failure silently swallowed")
        # Revocation during a listing cannot publish a snapshot.
        started.clear();release.clear()
        with patch.object(md,"listar_api",new=AsyncMock(side_effect=listar)):
            task=asyncio.create_task(md.consultar(sid,"api-openai"))
            await started.wait()
            claves.borrar(sid,"openai")
            release.set()
            try: await task
            except PermissionError: pass
            else: raise AssertionError("Revoked credential published")
        # Repeated pagination cursor is an incomplete response, not an empty list.
        original=httpx.AsyncClient
        def handler(req):
            return httpx.Response(200,json={"models":[{"name":"models/fixture","supportedGenerationMethods":["generateContent"]}],"nextPageToken":"same"})
        with patch.object(md.httpx,"AsyncClient",side_effect=lambda **kw:original(transport=httpx.MockTransport(handler),**kw)):
            try: await md.listar_api(claves.Credencial("gemini","fixture","fake"))
            except md.CatalogoError as exc: assert exc.codigo=="catalogo_incompleto"
            else: raise AssertionError("Pagination loop accepted")
    print("Cache: singleflight, TTL, 429 backoff, stale rejection, credential revision, revocation race, pagination and no silent fallback OK")
asyncio.run(main())
