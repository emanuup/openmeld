"""Diagnóstico seguro: categorías permitidas, nunca respuestas, prompts o secretos."""
import asyncio
import errno
import re
import httpx
from pydantic import ValidationError

CATEGORIAS = ("esquema", "autenticacion", "modelo", "cuota", "sandbox",
              "argumentos", "red", "timeout", "servicio", "memoria")

class ErrorConexion(RuntimeError):
    def __init__(self, categorias=()):
        self.categorias = tuple(c for c in CATEGORIAS if c in categorias)
        super().__init__("Conexión de IA interrumpida")

def desde_status(status):
    if status in (401, 403):
        return ("autenticacion",)
    if status in (402, 429):
        return ("cuota",)
    if status == 404:
        return ("modelo",)
    if status in (408, 504):
        return ("timeout",)
    if status in (400, 422):
        return ("argumentos",)
    if isinstance(status, int) and status >= 500:
        return ("servicio",)
    return ()

def cli_fallo(*salidas):
    # Only invoke for failed process results or explicit error envelopes.
    texto = " ".join(s.decode("utf-8", "replace") if isinstance(s, bytes) else str(s or "") for s in salidas).casefold()
    patrones = {
        "esquema": ("invalid schema", "additionalproperties", "response_format", "output schema", "json schema", "json_schema"),
        "autenticacion": ("unauthorized", "not logged in", "authentication failed", "unauthenticated", "permission denied", "invalid api key", "forbidden"),
        "modelo": ("model not found", "unsupported model", "model_not_found", "model is not available", "invalid model", "unknown model"),
        "cuota": ("rate limit", "quota exceeded", "quota exhausted", "usage limit", "resource_exhausted", "insufficient credits", "insufficient_quota", "too many requests"),
        "sandbox": ("sandbox failed", "sandbox error", "permission profile", "sandbox is unavailable"),
        "argumentos": ("unexpected argument", "invalid value", "unrecognized option", "unknown flag", "unknown option", "flag provided but not defined", "command line is too long"),
        "red": ("connection refused", "failed to connect", "network error", "dns lookup", "stream disconnected", "connection reset", "socket hang up", "no such host"),
        "timeout": ("timed out", "deadline exceeded", "timeout", "deadline_exceeded"),
        "servicio": ("service unavailable", "overloaded", "internal server error", "bad gateway", "temporarily unavailable"),
        "memoria": ("out of memory", "insufficient memory", "not enough memory", "cuda out of memory"),
    }
    tags = {tag for tag, frases in patrones.items() if any(f in texto for f in frases)}
    # A number alone could be part of a prompt or a file path. Require a status label.
    for m in re.finditer(r'(?:http(?: status)?|status(?:_code| code)?|error code)\s*["\']?\s*[:=]?\s*["\']?(401|402|403|404|408|429|500|502|503|504)\b', texto):
        tags.update(desde_status(int(m.group(1))))
    return tuple(c for c in CATEGORIAS if c in tags)

def clasificar(exc):
    # Never stringify or display an arbitrary exception. Only inspect its type,
    # allowlisted tags, HTTP status and explicit exception cause.
    vistos = set()
    while exc is not None and id(exc) not in vistos:
        vistos.add(id(exc))
        if isinstance(exc, ErrorConexion):
            return exc.categorias
        if isinstance(exc, (asyncio.TimeoutError, httpx.TimeoutException)):
            return ("timeout",)
        if isinstance(exc, httpx.HTTPStatusError):
            return desde_status(exc.response.status_code)
        status = getattr(exc, "status_code", None)
        if isinstance(status, int):
            return desde_status(status)
        if isinstance(exc, (httpx.NetworkError, httpx.ProxyError, httpx.RemoteProtocolError, ConnectionError)):
            return ("red",)
        if isinstance(exc, PermissionError):
            return ("autenticacion",)
        if isinstance(exc, MemoryError) or (isinstance(exc, OSError) and exc.errno == errno.ENOMEM):
            return ("memoria",)
        if isinstance(exc, OSError):
            if getattr(exc, "winerror", None) == 206 or exc.errno == errno.E2BIG:
                return ("argumentos",)
            if isinstance(exc, FileNotFoundError):
                return ("servicio",)
        if isinstance(exc, (ValidationError, KeyError, IndexError, TypeError, ValueError)):
            return ("esquema",)
        exc = exc.__cause__
    return ()

def mensaje(categorias, origen):
    tags = set(categorias)
    if "autenticacion" in tags:
        detalle = "La cuenta no está autorizada para responder. Vuelve a conectar la misma cuenta desde Configurar IA."
    elif "cuota" in tags:
        detalle = "Tu proveedor no tiene cuota disponible en este momento. Comprueba tu plan o espera a que se restablezca."
    elif "modelo" in tags:
        detalle = "El modelo seleccionado no está disponible para esta cuenta. Actualiza el catálogo de modelos."
    elif "memoria" in tags:
        detalle = "El equipo no tiene suficiente memoria para ejecutar este modelo. Libera memoria o elige otro modelo local."
    elif "timeout" in tags:
        detalle = "La IA tardó demasiado en responder. Puedes volver a intentarlo con la misma conexión."
    elif "red" in tags:
        detalle = "No se pudo comunicar con el motor de IA. Comprueba la conexión o que el servidor local esté activo."
    elif "servicio" in tags:
        detalle = "El motor de IA no está disponible temporalmente. Vuelve a intentarlo cuando esté activo."
    elif "sandbox" in tags:
        detalle = "El motor no pudo ejecutarse con los controles de seguridad requeridos. No se redujo la protección."
    elif "esquema" in tags or "argumentos" in tags:
        detalle = "Este modelo no pudo devolver una respuesta compatible con OpenMeld. Puedes reintentar o elegir otro modelo."
    else:
        detalle = "No se pudo completar la respuesta. Revisa la conexión desde Configurar IA o vuelve a intentarlo."
    return f"{origen}: {detalle} No se cambió de motor."
