"""Common per-call transport authorization, never a cross-turn credential cache.

A live catalogue check may be handed to the exact adapter in the same call.
Identity/revocation and executable still must be checked immediately before
inference. Persistent inference is not enabled until an adapter qualifies its
actual protocol, permission profile, usage accounting and cancellation.
"""
import contextvars
import hashlib
import os
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

@dataclass
class TurnoValidado:
    proveedor: object
    sid: str
    modelo: str
    revision: str
    firma: str
    activa: bool=True

_TURNO=contextvars.ContextVar("openmeld_turno_validado",default=None)

def marca_ejecutable(exe):
    if not exe:return None
    try:
        stat=Path(exe).stat()
        return hashlib.sha256(repr((os.path.normcase(str(exe)),stat.st_size,stat.st_mtime_ns)).encode()).hexdigest()
    except OSError:return None

@contextmanager
def validado(proveedor,sid,modelo,revision,firma):
    turno=TurnoValidado(proveedor,sid,modelo,revision,firma) if firma else None
    token=_TURNO.set(turno)
    try:yield
    finally:
        if turno:turno.activa=False
        _TURNO.reset(token)

def actual(proveedor,sid,modelo,exe=None):
    t=_TURNO.get()
    if t is None:return None
    if not t.activa or t.proveedor is not proveedor or t.sid!=sid or t.modelo!=modelo:
        raise PermissionError("El turno CLI no corresponde a la conexion o modelo autorizados.")
    if exe is None:
        from .catalogo_cli import ejecutable
        exe=ejecutable(proveedor.ID)
    if marca_ejecutable(exe)!=t.firma:
        raise PermissionError("Cambio el ejecutable autorizado.")
    return t

async def confirmar(proveedor,sid,modelo,exe=None):
    t=actual(proveedor,sid,modelo,exe)
    if t:
        rev=await proveedor.revision_conexion(sid)
        if rev is None:
            rev=await proveedor.revision_conexion(sid)
        if rev!=t.revision:
            raise PermissionError("Cambio la autorizacion del turno.")
    if t:actual(proveedor,sid,modelo,exe)
    return t

def capacidades(proveedor):
    # Explicit fail-closed capability, not provider-name guesses from ACP.
    return {"transporte":"cli_por_llamada","inferencia_persistente":False,
            "catalogo_revalidado_por_turno":True,
            "persistencia_investigacion":"registro_local_openmeld",
            "permiso_herramientas":"politica_del_adaptador",
            "compatible_acp_catalogo":bool(getattr(proveedor,"ACP_CATALOGO",False))}
