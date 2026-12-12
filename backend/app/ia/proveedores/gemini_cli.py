"""Gemini CLI — login con cuenta de Google (riesgo medio según ToS; solo cuentas del equipo)."""
from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .. import sesiones
from .base import ProveedorCLI, instruccion_esquema


class GeminiCLI(ProveedorCLI):
    ID = "gemini"
    NOMBRE = "Gemini (cuenta de Google)"
    RIESGO = "medio"
    AVISO = ("Puedes conectar tu cuenta de Google. Usa poco volumen: Google ha sancionado proxies; "
             "si falla, prueba Cursor o ChatGPT (Codex).")
    BIN = "gemini"
    CMD_LOGIN = ["gemini"]
    # TODO: confirmar ruta exacta de credenciales en la versión instalada
    CMD_ESTADO = ["sh", "-c", "test -s \"$HOME/.gemini/oauth_creds.json\" -o -s \"$HOME/.gemini/google_accounts.json\""]
    CMD_LOGOUT = []
    PIDE_CODIGO = True  # con NO_BROWSER puede pedir pegar un código
    RE_CODIGO = __import__("re").compile(r"\b[0-9]{4}[- ]?[0-9]{4}\b|\b[A-Z0-9]{4}-[A-Z0-9]{4,6}\b")

    async def _hay_credenciales(self, sid: str) -> bool:
        # Solo archivos (rápido). No lanzar CLI status: suma segundos al listar conexiones.
        h = sesiones.home(sid, self.ID)
        for rel in (".gemini/oauth_creds.json", ".gemini/google_accounts.json", ".config/gemini/oauth_creds.json"):
            p = h / rel
            if p.is_file() and p.stat().st_size > 0:
                return True
        return False

    def comando(self, system: str, prompt: str, schema: type[BaseModel], max_tokens: int):
        texto = f"{system}\n\n{prompt}{instruccion_esquema(schema)}"
        return (["gemini", "-p", texto, "--output-format", "json"], None)

    def extraer(self, salida: str, schema: type[BaseModel]):
        salida = salida.strip()
        try:
            d = json.loads(salida)
        except json.JSONDecodeError:
            ini, fin = salida.find("{"), salida.rfind("}")
            if ini < 0 or fin <= ini:
                raise
            d = json.loads(salida[ini : fin + 1])

        # Campo "response" no verificado al 100% en todas las versiones
        for clave in ("response", "text", "output", "content", "result"):
            val = d.get(clave) if isinstance(d, dict) else None
            if isinstance(val, str) and val.strip():
                try:
                    obj = schema.model_validate_json(val) if val.lstrip().startswith("{") else schema.model_validate(json.loads(val))
                except (ValidationError, ValueError, json.JSONDecodeError):
                    ini, fin = val.find("{"), val.rfind("}")
                    if ini >= 0 and fin > ini:
                        obj = schema.model_validate_json(val[ini : fin + 1])
                    else:
                        continue
                tokens = max(1, len(val) // 4)
                return obj, tokens, tokens
            if isinstance(val, dict):
                obj = schema.model_validate(val)
                tokens = max(1, len(json.dumps(val)) // 4)
                return obj, tokens, tokens

        if isinstance(d, dict):
            try:
                obj = schema.model_validate(d)
                tokens = max(1, len(salida) // 4)
                return obj, tokens, tokens
            except ValidationError:
                pass
        raise RuntimeError("Gemini CLI no devolvió JSON usable")
