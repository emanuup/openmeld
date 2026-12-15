"""Chat Completions connector for allowlisted providers; no secret in errors."""
import httpx
from .catalogo import COMPATIBLES
from . import diagnostico
from .otros import _instruccion, _validar

async def estructurado(proveedor, clave, modelo, system, prompt, schema, max_tokens):
    url = COMPATIBLES[proveedor]
    cuerpo = {
        "model": modelo,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": prompt + _instruccion(schema)},
        ],
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
        "stream": False,
    }
    if proveedor == "openrouter":
        cuerpo["provider"] = {"require_parameters": True}
    try:
        async with httpx.AsyncClient(timeout=120, follow_redirects=False) as client:
            r = await client.post(url, json=cuerpo, headers={"Authorization": "Bearer " + clave})
        if r.status_code != 200:
            raise diagnostico.ErrorConexion(diagnostico.desde_status(r.status_code))
        d = r.json()
        texto = d["choices"][0]["message"]["content"]
        uso = d.get("usage") or {}
        return _validar(schema, texto), int(uso.get("prompt_tokens") or 0), int(uso.get("completion_tokens") or 0)
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise diagnostico.ErrorConexion(diagnostico.clasificar(exc)) from None
