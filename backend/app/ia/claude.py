"""Proveedor Claude (Anthropic): el conector principal.

Usa salidas estructuradas (`messages.parse` con un esquema Pydantic) y el respaldo del servidor: si
el modelo declina una petición, la API la reintenta con otro modelo (`fallbacks: "default"`).
"""
import os
from typing import TypeVar

from pydantic import BaseModel
from . import diagnostico

T = TypeVar("T", bound=BaseModel)

ID = "claude"
NOMBRE = "Claude (Anthropic)"
MODELO = os.getenv("OPENFORGE_MODELO_CLAUDE", "claude-opus-5-5")

_client = None


def conectado() -> bool:
    # El SDK también acepta el inicio de sesión de `ant auth login`; la clave es la forma más común.
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


def _get_client():
    global _client
    if _client is None:
        import anthropic

        _client = anthropic.AsyncAnthropic()
    return _client


async def estructurado(system: str, prompt: str, schema: type[T], max_tokens: int, *, clave: str | None = None, modelo: str | None = None):
    """Devuelve (objeto, tokens_entrada, tokens_salida). Lanza RuntimeError si no hay respuesta útil."""
    import anthropic

    extra = {}
    if clave is None and os.getenv("OPENFORGE_RESPALDO_SERVIDOR", "1") == "1":
        extra = {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
    try:
        client = anthropic.AsyncAnthropic(api_key=clave, auth_token=None, timeout=30, max_retries=0) if clave else _get_client()
        r = await client.beta.messages.parse(
            model=modelo or MODELO,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": prompt}],
            output_format=schema,
            **extra,
        )
    except anthropic.APIStatusError as exc:
        raise diagnostico.ErrorConexion(diagnostico.desde_status(exc.status_code)) from None
    except anthropic.APIConnectionError as exc:
        raise diagnostico.ErrorConexion(("timeout",) if isinstance(exc, anthropic.APITimeoutError) else ("red",)) from None
    if r.stop_reason == "refusal" or r.parsed_output is None:
        raise diagnostico.ErrorConexion(("esquema",))
    return r.parsed_output, r.usage.input_tokens, r.usage.output_tokens
