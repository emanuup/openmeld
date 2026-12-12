"""Endpoints para conectar Cursor / Gemini (header X-Sesion)."""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from .ia import sesiones
from .ia.proveedores import CLIS

router = APIRouter(prefix="/api/conexiones", tags=["Conexiones IA"])


def _sid(x_sesion: str | None) -> str:
    try:
        return sesiones.validar_id(x_sesion or "")
    except ValueError as exc:
        raise HTTPException(400, "Falta o es inválido el header X-Sesion") from exc


def _prov(nombre: str):
    p = CLIS.get(nombre)
    if p is None:
        raise HTTPException(404, f"Proveedor «{nombre}» no disponible (solo cursor y gemini)")
    return p


class CodigoBody(BaseModel):
    codigo: str = Field(min_length=4, max_length=64)


@router.get("", summary="Listar proveedores de conexión")
async def listar(x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    sid = _sid(x_sesion)
    # No bloquear la UI: comprobaciones en paralelo y con tope corto
    async def _item(p):
        try:
            conectado = await asyncio.wait_for(p.conectado(sid), timeout=2.5)
        except (asyncio.TimeoutError, Exception):
            conectado = False
        return {
            "id": p.ID,
            "nombre": p.NOMBRE,
            "riesgo": p.RIESGO,
            "conectado": conectado,
            "disponible": p.disponible(),
            "aviso": p.AVISO,
            "proximamente": False,
            "login_publico": getattr(p, "LOGIN_PUBLICO", True),
        }

    return list(await asyncio.gather(*[_item(p) for p in CLIS.values()]))


@router.post("/{proveedor}/iniciar", summary="Iniciar login de la CLI")
async def iniciar(proveedor: str, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    sid = _sid(x_sesion)
    p = _prov(proveedor)
    try:
        return await p.iniciar(sid)
    except RuntimeError as exc:
        status = 429 if "demasiadas" in str(exc) else 502
        raise HTTPException(status, str(exc)) from exc


@router.post("/{proveedor}/codigo", summary="Pegar código de autorización")
async def codigo(proveedor: str, body: CodigoBody, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    sid = _sid(x_sesion)
    p = _prov(proveedor)
    try:
        await p.enviar_codigo(sid, body.codigo)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"ok": True}


@router.get("/{proveedor}/estado", summary="Estado de la conexión")
async def estado(proveedor: str, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    sid = _sid(x_sesion)
    p = _prov(proveedor)
    try:
        ok = await asyncio.wait_for(p.conectado(sid), timeout=3.0)
    except (asyncio.TimeoutError, Exception):
        ok = False
    if ok:
        return {"estado": "conectado"}
    return {"estado": "pendiente"}


@router.delete("/{proveedor}", summary="Desconectar y borrar HOME de la sesión")
async def borrar(proveedor: str, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    sid = _sid(x_sesion)
    p = _prov(proveedor)
    await p.desconectar(sid)
    return {"ok": True}


async def limpiar_periodico() -> None:
    while True:
        await asyncio.sleep(600)
        sesiones.limpiar_viejas()
