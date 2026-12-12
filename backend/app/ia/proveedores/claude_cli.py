"""Claude Code CLI — solo cuentas del equipo (Anthropic prohíbe ofrecer login a terceros).

Dos caminos:
1) Login OAuth de un integrante del equipo (botón con aviso).
2) Token de equipo `CLAUDE_CODE_OAUTH_TOKEN` (claude setup-token) en el servidor: sin login web.
"""
from __future__ import annotations

import json
import os

from pydantic import BaseModel

from .base import ProveedorCLI


class ClaudeCLI(ProveedorCLI):
    ID = "claude"
    NOMBRE = "Claude (suscripción)"
    RIESGO = "alto"
    # Anthropic: no ofrecer login de Claude.ai en apps de terceros ni intermediár credenciales.
    LOGIN_PUBLICO = False
    AVISO = ("Anthropic no permite que cada persona del jurado conecte su Claude aquí. "
             "Usa ChatGPT (Codex) con la cuenta de cada quien. Claude solo con token del equipo en el servidor.")
    BIN = "claude"
    CMD_LOGIN = ["claude", "auth", "login"]
    CMD_ESTADO = ["claude", "auth", "status", "--text"]
    CMD_LOGOUT = ["claude", "auth", "logout"]
    PIDE_CODIGO = True

    def entorno(self, sid: str) -> dict:
        env = super().entorno(sid)
        # Token de la cuenta del equipo (demo): no es login de terceros.
        token = os.getenv("CLAUDE_CODE_OAUTH_TOKEN", "").strip()
        if token:
            env["CLAUDE_CODE_OAUTH_TOKEN"] = token
        return env

    def token_equipo(self) -> bool:
        return bool(os.getenv("CLAUDE_CODE_OAUTH_TOKEN", "").strip())

    async def conectado(self, sid: str) -> bool:
        if self.token_equipo() and self.disponible():
            return True
        return await super().conectado(sid)

    def comando(self, system: str, prompt: str, schema: type[BaseModel], max_tokens: int):
        # Sin --bare: --bare exige API key y no usa la suscripción.
        return (
            [
                "claude",
                "-p", prompt,
                "--append-system-prompt", system,
                "--output-format", "json",
                "--json-schema", json.dumps(schema.model_json_schema()),
                "--allowedTools", "",
            ],
            None,
        )

    def extraer(self, salida: str, schema: type[BaseModel]):
        d = json.loads(salida)
        if "structured_output" in d:
            obj = schema.model_validate(d["structured_output"])
        else:
            # Algunas versiones ponen el JSON en result / content
            for clave in ("result", "content", "output"):
                val = d.get(clave)
                if isinstance(val, dict):
                    obj = schema.model_validate(val)
                    break
                if isinstance(val, str) and val.strip().startswith("{"):
                    obj = schema.model_validate_json(val)
                    break
            else:
                raise ValueError("sin structured_output")
        u = d.get("usage") or {}
        return obj, int(u.get("input_tokens") or 0), int(u.get("output_tokens") or 0)
