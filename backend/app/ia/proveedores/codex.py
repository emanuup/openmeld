"""ChatGPT / Codex CLI — login por device-auth (recomendado para el demo)."""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

from pydantic import BaseModel, ValidationError

from .base import ProveedorCLI, instruccion_esquema


class Codex(ProveedorCLI):
    ID = "codex"
    NOMBRE = "ChatGPT (Codex)"
    RIESGO = "bajo"
    AVISO = "Recomendado para el jurado: cada persona conecta su propia cuenta de ChatGPT. Sin herramientas de escritura."
    BIN = "codex"
    CMD_LOGIN = ["codex", "login", "--device-auth"]
    CMD_ESTADO = ["codex", "login", "status"]
    CMD_LOGOUT = ["codex", "logout"]
    PIDE_CODIGO = False

    def comando(self, system: str, prompt: str, schema: type[BaseModel], max_tokens: int):
        fd, ruta = tempfile.mkstemp(suffix=".json", prefix="openforge-schema-")
        os.close(fd)
        Path(ruta).write_text(json.dumps(schema.model_json_schema()), encoding="utf-8")
        texto = f"{system}\n\n{prompt}"
        return (
            [
                "codex", "exec",
                "--json",
                "--ephemeral",
                "--skip-git-repo-check",
                "--sandbox", "read-only",
                "--output-schema", ruta,
                texto,
            ],
            None,
        )

    def extraer(self, salida: str, schema: type[BaseModel]):
        # --json emite JSONL de eventos; buscamos el último objeto usable.
        candidatos: list[str] = []
        for linea in salida.splitlines():
            linea = linea.strip()
            if not linea.startswith("{"):
                continue
            try:
                ev = json.loads(linea)
            except json.JSONDecodeError:
                continue
            for clave in ("output", "content", "message", "text", "structured_output"):
                val = ev.get(clave)
                if isinstance(val, str) and val.strip().startswith("{"):
                    candidatos.append(val)
                elif isinstance(val, dict):
                    candidatos.append(json.dumps(val))
            item = ev.get("item") or ev.get("msg") or {}
            if isinstance(item, dict):
                for clave in ("text", "content", "output"):
                    val = item.get(clave)
                    if isinstance(val, str) and "{" in val:
                        candidatos.append(val)
        # También aceptar un único JSON al final
        cuerpo = salida.strip()
        if cuerpo.startswith("{"):
            candidatos.append(cuerpo)

        ultimo_error: Exception | None = None
        for texto in reversed(candidatos):
            try:
                obj = schema.model_validate_json(texto) if texto.lstrip().startswith("{") else schema.model_validate(json.loads(texto))
                tokens = max(1, len(texto) // 4)
                return obj, tokens, tokens
            except (ValidationError, ValueError, json.JSONDecodeError) as exc:
                ultimo_error = exc
                # Intentar extraer el primer bloque {...}
                ini, fin = texto.find("{"), texto.rfind("}")
                if ini >= 0 and fin > ini:
                    try:
                        obj = schema.model_validate_json(texto[ini : fin + 1])
                        tokens = max(1, (fin - ini) // 4)
                        return obj, tokens, tokens
                    except (ValidationError, ValueError, json.JSONDecodeError) as exc2:
                        ultimo_error = exc2

        # Último recurso: pedir JSON vía instrucción embebida si la salida es texto plano
        ini, fin = salida.find("{"), salida.rfind("}")
        if ini >= 0 and fin > ini:
            obj = schema.model_validate_json(salida[ini : fin + 1])
            tokens = max(1, (fin - ini) // 4)
            return obj, tokens, tokens
        raise RuntimeError("Codex no devolvió JSON usable") from ultimo_error

    # Si exec --output-schema no existe en la versión instalada, el orquestador cae a respaldo.
    # Alternativa documentada: prompt + instrucción de esquema.
    def comando_fallback(self, system: str, prompt: str, schema: type[BaseModel], max_tokens: int):
        texto = f"{system}\n\n{prompt}{instruccion_esquema(schema)}"
        return (["codex", "exec", "--json", "--ephemeral", "--skip-git-repo-check", "--sandbox", "read-only", texto], None)
