"""Test adapters with an intercepted HTTP transport; no API keys or external traffic."""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ["OPENFORGE_LOCAL"] = "1"
from app.ia import claves, boveda, compatibles
from app.ia.catalogo import PROVEEDORES, COMPATIBLES
from app.models import NuevoProyecto

async def main():
    real_client = httpx.AsyncClient
    for proveedor, url in COMPATIBLES.items():
        def handler(request):
            assert str(request.url) == url
            assert request.headers["Authorization"] == "Bearer fake-test-key"
            body = json.loads(request.content)
            assert body["model"] == "org/model:variant"
            assert body["response_format"] == {"type":"json_object"}
            assert body["max_tokens"] == 256
            return httpx.Response(200, json={"choices":[{"message":{"content":'{"ok":true}'}}],"usage":{"prompt_tokens":12,"completion_tokens":4}})
        with patch.object(compatibles.httpx, "AsyncClient", side_effect=lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw)):
            c = claves.Credencial(proveedor, "org/model:variant", "fake-test-key")
            obj, entrada, salida = await claves.ejecutar(c, "system", "prompt", claves.Prueba, 256)
            assert obj.ok and (entrada,salida)==(12,4)
        assert NuevoProyecto(descripcion="Una tienda para mi negocio", conexion="api-"+proveedor).conexion == "api-"+proveedor
        print(proveedor, "HTTP request, validated JSON, token accounting, project selection OK")
    with tempfile.TemporaryDirectory() as d:
        os.environ["OPENFORGE_CREDENTIAL_DIR"] = d
        if boveda.disponible():
            for proveedor in PROVEEDORES:
                boveda.guardar("test_session_123456789", proveedor, "example", "fake-test-key")
                assert boveda.leer("test_session_123456789", proveedor)["clave"] == "fake-test-key"
                boveda.borrar("test_session_123456789", proveedor)
            print("Encrypted persistence for all providers OK")

asyncio.run(main())
