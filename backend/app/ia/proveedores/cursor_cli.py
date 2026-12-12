"""Cursor CLI (`agent` / `cursor-agent`) — cada persona puede conectar su cuenta.

Login headless: NO_OPEN_BROWSER=1 agent login → imprime URL.
Alternativa CI: CURSOR_API_KEY (no la pedimos al jurado; es para el equipo).
"""
from __future__ import annotations

import json
import os
import shutil

from pydantic import BaseModel, ValidationError

from .. import sesiones
from .base import ProveedorCLI, instruccion_esquema


def _binario() -> str:
    for nombre in ("agent", "cursor-agent"):
        if shutil.which(nombre):
            return nombre
    return "agent"


class CursorCLI(ProveedorCLI):
    ID = "cursor"
    NOMBRE = "Cursor"
    RIESGO = "medio"
    AVISO = ("Recomendado: cada persona del jurado conecta su propia cuenta de Cursor. "
             "Es la suscripción más completa para el demo.")
    LOGIN_PUBLICO = True
    BIN = "agent"
    PIDE_CODIGO = False

    def __init__(self) -> None:
        self.BIN = _binario()
        self.CMD_LOGIN = [self.BIN, "login"]
        self.CMD_ESTADO = [self.BIN, "status"]
        self.CMD_LOGOUT = [self.BIN, "logout"]

    def disponible(self) -> bool:
        self.BIN = _binario()
        self.CMD_LOGIN = [self.BIN, "login"]
        self.CMD_ESTADO = [self.BIN, "status"]
        self.CMD_LOGOUT = [self.BIN, "logout"]
        return bool(shutil.which(self.BIN))

    def entorno(self, sid: str) -> dict:
        env = super().entorno(sid)
        h = sesiones.home(sid, self.ID)
        env["NO_OPEN_BROWSER"] = "1"
        env["CURSOR_CONFIG_DIR"] = str(h / ".cursor")
        # Si el servidor tiene clave de equipo, no la hereda el hijo (sesiones.entorno ya limpia).
        # Solo si alguien conectó vía archivo local en este HOME.
        return env

    async def _hay_credenciales(self, sid: str) -> bool:
        """Solo auth.json real de la CLI (accessToken).

        Importante: NO escanear todo `.cursor/*.json`. Al hacer `agent login`, Cursor
        escribe `statsig-cache.json` / `cli-config.json` con la subcadena
        «access_token» / «email» / «auth» y la UI marcaba «Conectado» sin autorizar.
        Reproducido contra openforge-api.onrender.com (sesión nueva → iniciar →
        estado=conectado al instante).
        """
        h = sesiones.home(sid, self.ID)
        # Rutas oficiales Linux: $XDG_CONFIG_HOME/cursor/auth.json o ~/.cursor/auth.json
        candidatos = (
            h / ".config" / "cursor" / "auth.json",
            h / ".cursor" / "auth.json",
        )
        for p in candidatos:
            if not p.is_file() or p.stat().st_size < 20:
                continue
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError, UnicodeError):
                continue
            if not isinstance(data, dict):
                continue
            token = data.get("accessToken") or data.get("access_token")
            if isinstance(token, str) and len(token.strip()) >= 20:
                return True
        return False

    def comando(self, system: str, prompt: str, schema: type[BaseModel], max_tokens: int):
        texto = f"{system}\n\n{prompt}{instruccion_esquema(schema)}\n\nNo uses herramientas ni edites archivos; solo responde el JSON."
        # Sin --force: no queremos que escriba en el servidor
        # --trust: sin él la CLI pide confirmar la confianza del directorio y falla en modo no interactivo
        return ([self.BIN, "-p", texto, "--output-format", "json", "--trust"], None)

    def extraer(self, salida: str, schema: type[BaseModel]):
        salida = salida.strip()
        try:
            d = json.loads(salida)
        except json.JSONDecodeError:
            # a veces hay logs antes del JSON
            ini, fin = salida.find("{"), salida.rfind("}")
            if ini < 0 or fin <= ini:
                raise
            d = json.loads(salida[ini : fin + 1])

        for clave in ("result", "response", "text", "output", "content", "message"):
            val = d.get(clave) if isinstance(d, dict) else None
            if isinstance(val, str) and val.strip():
                try:
                    obj = schema.model_validate_json(val) if val.lstrip().startswith("{") else schema.model_validate(json.loads(val))
                except (ValidationError, ValueError, json.JSONDecodeError):
                    i, j = val.find("{"), val.rfind("}")
                    if i >= 0 and j > i:
                        obj = schema.model_validate_json(val[i : j + 1])
                    else:
                        continue
                tokens = max(1, len(val) // 4)
                return obj, tokens, tokens
            if isinstance(val, dict):
                obj = schema.model_validate(val)
                return obj, max(1, len(json.dumps(val)) // 4), max(1, len(json.dumps(val)) // 4)

        if isinstance(d, dict):
            try:
                obj = schema.model_validate(d)
                return obj, max(1, len(salida) // 4), max(1, len(salida) // 4)
            except ValidationError:
                pass
        raise RuntimeError("Cursor CLI no devolvió JSON usable")
