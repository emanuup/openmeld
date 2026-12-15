"""API keys de sesión local: nunca se persisten ni se devuelven al cliente."""
import os
import time
import uuid
from dataclasses import dataclass, field

from pydantic import BaseModel
from . import claude, otros, boveda

@dataclass
class Credencial:
    proveedor: str
    modelo: str
    clave: str = field(repr=False)
    vence: float = 0
    persistente: bool = False
    revision: str = field(default_factory=lambda: uuid.uuid4().hex, repr=False)

_CLAVES: dict[tuple[str, str], Credencial] = {}
TTL = 7200
from .catalogo import PROVEEDORES, COMPATIBLES
from . import compatibles

def habilitado() -> bool:
    return os.getenv("OPENFORGE_LOCAL") == "1"

def limpiar():
    for k, c in list(_CLAVES.items()):
        if c.vence <= time.monotonic():
            _CLAVES.pop(k, None)

def obtener(sid: str, proveedor: str):
    limpiar()
    c = _CLAVES.get((sid, proveedor))
    if not c and habilitado():
        try:
            datos = boveda.leer(sid, proveedor)
            if datos:
                c = Credencial(proveedor, datos["modelo"], datos["clave"], persistente=True)
                revision = datos.get("revision")
                if isinstance(revision,str) and len(revision)==32 and all(x in "0123456789abcdef" for x in revision):
                    c.revision = revision
                _CLAVES[(sid, proveedor)] = c
        except (OSError, RuntimeError, ValueError, KeyError):
            return None
    if c:
        c.vence = time.monotonic() + TTL
    return c

def borrar(sid: str, proveedor: str):
    from . import modelos_disponibles
    boveda.borrar(sid, proveedor)
    _CLAVES.pop((sid, proveedor), None)
    modelos_disponibles.invalidar(sid, "api-"+proveedor)

def guardar(sid: str, c: Credencial):
    limpiar()
    if len(_CLAVES) >= 75 and (sid, c.proveedor) not in _CLAVES:
        raise RuntimeError("Demasiadas conexiones activas.")
    c.revision = uuid.uuid4().hex
    if c.persistente:
        boveda.guardar(sid, c.proveedor, c.modelo, c.clave, revision=c.revision)
    else:
        boveda.borrar(sid, c.proveedor)
    c.vence = time.monotonic() + TTL
    from . import modelos_disponibles
    _CLAVES[(sid, c.proveedor)] = c
    modelos_disponibles.invalidar(sid, "api-"+c.proveedor)

async def ejecutar(c: Credencial, system, prompt, schema, max_tokens):
    if c.proveedor == "claude":
        return await claude.estructurado(system, prompt, schema, max_tokens, clave=c.clave, modelo=c.modelo)
    if c.proveedor in COMPATIBLES:
        return await compatibles.estructurado(c.proveedor, c.clave, c.modelo, system, prompt, schema, max_tokens)
    if c.proveedor not in ("openai", "gemini"):
        raise RuntimeError("Proveedor desconocido")
    p = otros.OpenAI() if c.proveedor == "openai" else otros.Gemini()
    return await p.estructurado(system, prompt, schema, max_tokens, clave=c.clave, modelo=c.modelo)

class Prueba(BaseModel):
    ok: bool

async def probar(c: Credencial):
    obj, _, _ = await ejecutar(c, "Responde JSON válido.", 'Responde {"ok":true}.', Prueba, 256)
    if not obj.ok:
        raise RuntimeError("El modelo no devolvió la respuesta esperada.")
