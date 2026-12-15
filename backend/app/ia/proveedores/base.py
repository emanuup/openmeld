"""Base común para proveedores que hablan con una CLI de suscripción."""
from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import subprocess
from typing import ClassVar

from pydantic import BaseModel, ValidationError

from .. import sesiones, diagnostico
from .subprocesos import ejecutar

TIMEOUT_LLAMADA = int(os.getenv("OPENFORGE_CLI_TIMEOUT", "120"))
_CUPO = asyncio.Semaphore(int(os.getenv("OPENFORGE_CLI_CONCURRENCIA", "1")))
_LOGINS: dict[tuple[str, str], object] = {}


def instruccion_esquema(schema: type[BaseModel]) -> str:
    return ("\n\nResponde SOLO con un objeto JSON válido que cumpla este esquema JSON:\n"
            + json.dumps(schema.model_json_schema(), ensure_ascii=False))


_RE_OSC8 = re.compile(r"\x1b\]8;;(https://[^\x07\x1b]+(?:\x07|\x1b\\)?)")
_RE_CSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
_RE_OSC = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)")
_RE_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _limpiar_ansi(texto: str) -> str:
    texto = _RE_OSC.sub("", texto)
    texto = _RE_CSI.sub("", texto)
    return _RE_CTRL.sub("", texto)


def _extraer_url(texto: str) -> str | None:
    """Saca la URL real del pty (incluye hipervínculos OSC 8 de las CLIs)."""
    m = _RE_OSC8.search(texto)
    if m:
        return m.group(1).rstrip("\x07").rstrip("\\").rstrip(".")
    limpio = _limpiar_ansi(texto)
    # Preferir URLs de OAuth conocidas con query string (evita capturar basura)
    for pat in (
        r"https://claude\.ai/oauth/authorize\?[^\s\"'<>]+",
        r"https://auth\.openai\.com/[^\s\"'<>]+",
        r"https://chatgpt\.com/[^\s\"'<>]+",
        r"https://accounts\.google\.com/[^\s\"'<>]+",
        r"https://authenticator\.cursor\.sh/[^\s\"'<>]+",
        r"https://www\.cursor\.com/[^\s\"'<>]+",
        r"https://cursor\.com/[^\s\"'<>]+",
        r"https://[^\s\"'<>]+",
    ):
        m = re.search(pat, limpio)
        if m:
            url = m.group(0).rstrip(".,);]\"'")
            # Descartar URLs rotas (sin client_id en Claude, o con controles colados)
            if "claude.ai/oauth" in url and "client_id=" not in url:
                continue
            if any(ord(ch) < 32 for ch in url):
                continue
            return url
    return None


class ErrorEjecucionCLI(diagnostico.ErrorConexion):
    """Only allowlisted diagnostic categories, never process output or credentials."""
    CATEGORIAS = diagnostico.CATEGORIAS

    def __init__(self, categorias=()):
        super().__init__(categorias)


class ProveedorCLI:
    ID: ClassVar[str] = ""
    NOMBRE: ClassVar[str] = ""
    RIESGO: ClassVar[str] = "medio"  # bajo | medio | alto
    AVISO: ClassVar[str] = ""
    # False = no ofrecer login a terceros (Anthropic lo prohíbe para Claude)
    LOGIN_PUBLICO: ClassVar[bool] = True
    BIN: ClassVar[str] = ""
    SISTEMAS: ClassVar[tuple[str, ...]] = ("posix",)

    def compatible_local(self) -> bool:
        return os.name in self.SISTEMAS

    def cuenta_compartida(self, sid: str) -> bool:
        return False

    async def bloqueo_ejecucion(self, sid: str, modelo=None) -> str | None:
        return None

    async def revision_conexion(self, sid: str) -> str | None:
        """Opaque verified consent generation; None means identity not pinned."""
        return None

    CMD_LOGIN: ClassVar[list[str]] = []
    CMD_ESTADO: ClassVar[list[str]] = []
    CMD_LOGOUT: ClassVar[list[str]] = []
    PIDE_CODIGO: ClassVar[bool] = False
    RE_CODIGO = re.compile(r"\b[A-Z0-9]{4,5}-[A-Z0-9]{4,6}\b")

    def disponible(self) -> bool:
        from .catalogo_cli import localizar
        exe=localizar(self.ID)
        if not exe:
            return False
        if self.ID != "codex":
            return True
        # El wrapper de npm existe aunque falte el binario linux-x64
        try:
            r = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=15)
            return r.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            return False

    def entorno(self, sid: str) -> dict:
        return sesiones.entorno(sid, self.ID)

    async def iniciar(self, sid: str) -> dict:
        if not self.LOGIN_PUBLICO:
            raise RuntimeError(
                f"{self.NOMBRE}: no se ofrece login a terceros (términos del proveedor). "
                "Para el jurado usa ChatGPT (Codex) con la cuenta de cada quien."
            )
        if not self.disponible():
            raise RuntimeError(f"{self.NOMBRE}: la CLI no está instalada en este servidor")
        sesiones.limpiar_viejas()
        if sesiones.contar_sesiones() >= sesiones.MAX_SESIONES and not (sesiones.RAIZ / sesiones.validar_id(sid)).exists():
            raise RuntimeError("hay demasiadas sesiones activas; espera un momento o desconecta otra")

        try:
            import pexpect
        except ImportError as exc:
            raise RuntimeError("falta pexpect en el servidor") from exc

        self._matar_login(sid)
        # HOME limpio: evita «ya conectado» por restos de un intento anterior
        sesiones.borrar(sid, self.ID)
        sesiones.home(sid, self.ID)
        env = self.entorno(sid)
        # Texto plano; no poner CI=1: algunas CLIs omiten el flujo device-auth en CI.
        env = {**env, "TERM": "xterm-256color", "NO_COLOR": "1", "COLORTERM": ""}
        try:
            hijo = pexpect.spawn(
                self.CMD_LOGIN[0],
                self.CMD_LOGIN[1:],
                env=env,
                cwd=str(sesiones.home(sid, self.ID)),
                encoding="utf-8",
                codec_errors="replace",
                timeout=5,
                dimensions=(24, 200),
            )
        except Exception:
            sesiones.borrar(sid, self.ID)
            raise
        _LOGINS[(sid, self.ID)] = hijo
        buf, url, codigo = "", None, None
        for _ in range(50):
            try:
                trozo = hijo.read_nonblocking(size=4096, timeout=1)
                if trozo:
                    buf += trozo
            except pexpect.TIMEOUT:
                pass
            except pexpect.EOF:
                break
            if url is None:
                url = _extraer_url(buf)
            limpio = _limpiar_ansi(buf)
            if codigo is None:
                m = self.RE_CODIGO.search(limpio)
                if m:
                    codigo = m.group(0)
            # Si hay código de dispositivo pero no URL, armar la de OpenAI
            if url is None and codigo and self.ID == "codex":
                url = f"https://auth.openai.com/codex/device"
            if url and (codigo or not self.PIDE_CODIGO):
                break
            if url and self.PIDE_CODIGO:
                break
        if not url:
            self._matar_login(sid)
            sesiones.borrar(sid, self.ID)
            limpio = _limpiar_ansi(buf)[-400:]
            if "Missing optional dependency" in limpio or "codex-linux" in limpio:
                raise RuntimeError(f"{self.NOMBRE}: falta el binario nativo de Codex en la imagen; hay que redesplegar el Dockerfile")
            raise RuntimeError(
                f"{self.NOMBRE}: la CLI no mostró el link de login"
                + (f" (salida: {limpio!r})" if limpio.strip() else " (sin salida; ¿binario roto o sin TTY?)")
            )
        sesiones.tocar(sid, self.ID)
        return {"url": url, "codigo": codigo, "pide_codigo": self.PIDE_CODIGO}

    async def enviar_codigo(self, sid: str, codigo: str) -> None:
        hijo = _LOGINS.get((sid, self.ID))
        if hijo is None:
            raise RuntimeError("no hay un login en curso; inicia de nuevo")
        hijo.sendline(codigo.strip())  # type: ignore[attr-defined]

    async def conectado(self, sid: str) -> bool:
        if not self.disponible():
            return False
        if await self._hay_credenciales(sid):
            sesiones.tocar(sid, self.ID)
            self._matar_login(sid)
            return True
        return False

    async def _hay_credenciales(self, sid: str) -> bool:
        if not self.CMD_ESTADO:
            return False
        p = await asyncio.create_subprocess_exec(
            *self.CMD_ESTADO,
            env=self.entorno(sid),
            cwd=str(sesiones.home(sid, self.ID)),
            stdout=asyncio.subprocess.DEVNULL,
            stderr=asyncio.subprocess.DEVNULL,
        )
        try:
            return await asyncio.wait_for(p.wait(), 20) == 0
        except asyncio.TimeoutError:
            p.kill()
            return False

    async def desconectar(self, sid: str) -> None:
        self._matar_login(sid)
        if self.CMD_LOGOUT and self.disponible():
            p = await asyncio.create_subprocess_exec(
                *self.CMD_LOGOUT,
                env=self.entorno(sid),
                cwd=str(sesiones.home(sid, self.ID)),
                stdout=asyncio.subprocess.DEVNULL,
                stderr=asyncio.subprocess.DEVNULL,
            )
            try:
                await asyncio.wait_for(p.wait(), 15)
            except asyncio.TimeoutError:
                p.kill()
        sesiones.borrar(sid, self.ID)

    async def modelo_configurado(self, sid: str):
        """Exact effective default when the adapter can verify it."""
        return None

    async def modelos(self, sid: str):
        """Official model catalogue, or None when the adapter cannot expose one."""
        return None

    def bloqueo_modelo(self, modelo: str) -> str | None:
        """Optional provider-specific restriction, independent of catalogue discovery."""
        return None

    def comando(self, system: str, prompt: str, schema: type[BaseModel], max_tokens: int) -> tuple[list[str], str | None]:
        raise NotImplementedError

    def extraer(self, salida: str, schema: type[BaseModel]) -> tuple[BaseModel, int, int]:
        raise NotImplementedError

    async def estructurado(self, sid: str, system: str, prompt: str, schema: type[BaseModel], max_tokens: int, modelo=None):
        if not await self.conectado(sid):
            raise ErrorEjecucionCLI(("autenticacion",))
        argv, stdin = self.comando(system, prompt, schema, max_tokens, modelo=modelo) if modelo else self.comando(system, prompt, schema, max_tokens)
        async def invocar():
            p = await asyncio.create_subprocess_exec(
                *argv, env=self.entorno(sid), cwd=str(sesiones.home(sid, self.ID)),
                stdin=asyncio.subprocess.PIPE if stdin is not None else asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
            try:
                out, err = await asyncio.wait_for(p.communicate(stdin.encode("utf-8") if stdin is not None else None), TIMEOUT_LLAMADA)
                return p.returncode, out, err
            except asyncio.TimeoutError:
                raise ErrorEjecucionCLI(("timeout",)) from None
            finally:
                if p.returncode is None:
                    p.kill()
                    await p.wait()
        async with _CUPO:
            from . import canal
            await canal.confirmar(self,sid,modelo)
            from ..telemetria import medir
            with medir("proceso_inferencia"):
                codigo, out, err = await ejecutar(invocar)
        if codigo != 0:
            raise ErrorEjecucionCLI(diagnostico.cli_fallo(err, out))
        try:
            return self.extraer(out.decode("utf-8", "replace"), schema)
        except (ValidationError, ValueError, KeyError, TypeError, RuntimeError) as exc:
            if isinstance(exc, ErrorEjecucionCLI):
                raise
            raise ErrorEjecucionCLI(("esquema",)) from None

    def _matar_login(self, sid: str) -> None:
        hijo = _LOGINS.pop((sid, self.ID), None)
        if hijo is None:
            return
        try:
            hijo.close(force=True)  # type: ignore[attr-defined]
        except Exception:  # noqa: BLE001
            pass
