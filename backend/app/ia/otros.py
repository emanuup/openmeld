"""Conectores de OpenAI y Gemini por HTTP (sin SDK), con la misma interfaz que el de Claude.

Piden JSON y lo validan con el esquema Pydantic del agente; si no valida, el agente usa su respaldo.
El modelo se elige por variable de entorno (OPENFORGE_MODELO_OPENAI / OPENFORGE_MODELO_GEMINI): sin
modelo configurado el proveedor cuenta como no conectado. Estado: escritos, sin probar con claves reales.
"""
import json
import os

import httpx
from pydantic import ValidationError
from . import diagnostico


def _instruccion(schema) -> str:
    return ("\n\nResponde SOLO con un objeto JSON válido que cumpla este esquema JSON:\n"
            + json.dumps(schema.model_json_schema(), ensure_ascii=False))


def _validar(schema, texto: str):
    try:
        return schema.model_validate_json(texto)
    except ValidationError as exc:
        raise diagnostico.ErrorConexion(("esquema",)) from None


class OpenAI:
    ID, NOMBRE = "openai", "OpenAI"

    @property
    def MODELO(self):
        return os.getenv("OPENFORGE_MODELO_OPENAI")

    def conectado(self) -> bool:
        return bool(os.getenv("OPENAI_API_KEY") and self.MODELO)

    async def estructurado(self, system: str, prompt: str, schema, max_tokens: int, *, clave: str | None = None, modelo: str | None = None):
        cuerpo = {"model": modelo or self.MODELO, "max_completion_tokens": max_tokens,
                  "response_format": {"type": "json_object"},
                  "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt + _instruccion(schema)}]}
        async with httpx.AsyncClient(timeout=120) as c:
            r = await c.post("https://api.openai.com/v1/chat/completions", json=cuerpo,
                             headers={"Authorization": f"Bearer {(clave or os.environ['OPENAI_API_KEY'])}"})
        if r.status_code >= 400:
            raise diagnostico.ErrorConexion(diagnostico.desde_status(r.status_code))
        d = r.json()
        uso = d.get("usage", {})
        return (_validar(schema, d["choices"][0]["message"]["content"]),
                uso.get("prompt_tokens", 0), uso.get("completion_tokens", 0))


class Gemini:
    ID, NOMBRE = "gemini", "Gemini (Google)"

    @property
    def MODELO(self):
        return os.getenv("OPENFORGE_MODELO_GEMINI")

    def conectado(self) -> bool:
        return bool(os.getenv("GEMINI_API_KEY") and self.MODELO)

    async def estructurado(self, system: str, prompt: str, schema, max_tokens: int, *, clave: str | None = None, modelo: str | None = None):
        cuerpo = {"systemInstruction": {"parts": [{"text": system}]},
                  "contents": [{"role": "user", "parts": [{"text": prompt + _instruccion(schema)}]}],
                  "generationConfig": {"responseMimeType": "application/json", "maxOutputTokens": max_tokens}}
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo or self.MODELO}:generateContent"
        async with httpx.AsyncClient(timeout=120) as c:
            r = await c.post(url, json=cuerpo, headers={"x-goog-api-key": clave or os.environ["GEMINI_API_KEY"]})
        if r.status_code >= 400:
            raise diagnostico.ErrorConexion(diagnostico.desde_status(r.status_code))
        d = r.json()
        try:
            texto = d["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError) as exc:
            raise diagnostico.ErrorConexion(("esquema",)) from None
        uso = d.get("usageMetadata", {})
        return _validar(schema, texto), uso.get("promptTokenCount", 0), uso.get("candidatesTokenCount", 0)
