"""Exercise the real catalogue transport and parsing for every API provider, offline."""
import asyncio, sys
from pathlib import Path
from unittest.mock import patch
import httpx
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.ia import claves, modelos_disponibles as md

async def main():
    original=httpx.AsyncClient
    for provider,url in md.URLS.items():
        calls=[]
        cred=claves.Credencial(provider,"fixture-model","fixture-key-not-real")
        def handle(request):
            calls.append(request)
            assert request.method=="GET"
            assert str(request.url).split("?")[0]==url
            if provider=="claude":
                assert request.headers["x-api-key"]==cred.clave
                assert request.headers["anthropic-version"]=="2023-06-01"
                assert "authorization" not in request.headers
                if "after_id" not in request.url.params:
                    data={"data":[{"id":"fixture-model","display_name":"Fixture model"}],"has_more":True,"last_id":"fixture-model"}
                else:
                    assert request.url.params["after_id"]=="fixture-model"
                    data={"data":[{"id":"fixture-next"}],"has_more":False}
            elif provider=="gemini":
                assert request.headers["x-goog-api-key"]==cred.clave
                assert "authorization" not in request.headers
                assert cred.clave not in str(request.url)
                if "pageToken" not in request.url.params:
                    data={"models":[{"name":"models/fixture-model","supportedGenerationMethods":["generateContent"]}],"nextPageToken":"next"}
                else:
                    assert request.url.params["pageToken"]=="next"
                    data={"models":[{"name":"models/fixture-next","supportedGenerationMethods":["generateContent"]}]}
            else:
                assert request.headers["authorization"]=="Bearer "+cred.clave
                row={"id":"fixture-model","name":"Fixture model"}
                if provider=="openrouter": row.update(supported_parameters=["response_format"],architecture={"output_modalities":["text"]})
                if provider=="together": row["type"]="chat"
                data=[row] if provider=="together" else {"data":[row]}
            return httpx.Response(200,json=data)
        with patch.object(md.httpx,"AsyncClient",side_effect=lambda **kwargs:original(transport=httpx.MockTransport(handle),**kwargs)):
            models=await md.listar_api(cred)
        assert len(models)==(2 if provider in ("claude","gemini") else 1)
        assert models[0]["id"]=="fixture-model"
        assert len(calls)==len(models)
        assert cred.clave not in str(models)
        print(provider, "HTTP endpoint, auth header, response parser OK (mock transport)")
asyncio.run(main())
