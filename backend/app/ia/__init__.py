"""AI Provider Manager: conecta proveedores de IA y elige cuál usa cada agente.

- Cada tarea (entrevista, investigación, evaluación, adaptación, pruebas) puede ir a un proveedor
  distinto: OPENFORGE_IA_<TAREA>=claude|openai|gemini (por defecto OPENFORGE_IA, y si no, claude).
- Si el proyecto trae una conexión CLI (Codex / Gemini / Claude suscripción), esa tiene prioridad.
- Presupuesto de tokens por proyecto (OPENFORGE_TOKENS_POR_PROYECTO) y por llamada. Al llegar al
  tope, el agente usa su respaldo sin modelo y el flujo sigue.
- Sin proveedor conectado (o con OPENFORGE_MOCK=1 y sin conexión CLI) todo corre en modo de prueba.

Las credenciales viven solo en variables de entorno del backend o en HOMEs efímeros de sesión:
nunca se envían a la web ni a Supabase.
"""
import contextvars
import os
from contextlib import contextmanager
from typing import TypeVar

from pydantic import BaseModel

from . import claude, otros
from .proveedores import CLIS

T = TypeVar("T", bound=BaseModel)

TOPE_POR_PROYECTO = int(os.getenv("OPENFORGE_TOKENS_POR_PROYECTO", "80000"))
TOPE_POR_LLAMADA = int(os.getenv("OPENFORGE_TOKENS_POR_LLAMADA", "8000"))
TAREAS = ("entrevista", "investigacion", "evaluacion", "adaptacion", "pruebas")


PROVEEDORES = {"claude": claude, "openai": otros.OpenAI(), "gemini": otros.Gemini()}

_uso: contextvars.ContextVar[dict | None] = contextvars.ContextVar("openforge_uso", default=None)
_conexion: contextvars.ContextVar[dict | None] = contextvars.ContextVar("openforge_conexion", default=None)


class IANoDisponible(Exception):
    """No hubo respuesta utilizable del modelo: el agente debe usar su respaldo."""


def proveedor_para(tarea: str) -> str:
    return os.getenv(f"OPENFORGE_IA_{tarea.upper()}") or os.getenv("OPENFORGE_IA") or "claude"


def conexion_activa() -> dict | None:
    return _conexion.get()


def mock_mode() -> bool:
    if conexion_activa():
        return False
    return os.getenv("OPENFORGE_MOCK") == "1" or not any(p.conectado() for p in PROVEEDORES.values())


def estado() -> dict:
    return {
        "modo_prueba": mock_mode(),
        "proveedores": [{"id": k, "nombre": p.NOMBRE, "conectado": p.conectado(), "modelo": p.MODELO} for k, p in PROVEEDORES.items()],
        "conexiones": [
            {
                "id": k,
                "nombre": p.NOMBRE,
                "riesgo": p.RIESGO,
                "disponible": p.disponible(),
                "aviso": p.AVISO,
                "login_publico": getattr(p, "LOGIN_PUBLICO", True),
            }
            for k, p in CLIS.items()
        ],  # solo cursor + gemini
        "tareas": {t: proveedor_para(t) for t in TAREAS},
        "tope_tokens_por_proyecto": TOPE_POR_PROYECTO,
    }


def uso_nuevo() -> dict:
    return {"entrada": 0, "salida": 0, "llamadas": 0, "tope": TOPE_POR_PROYECTO, "agotado": False}


@contextmanager
def presupuesto(uso: dict):
    """Todas las llamadas dentro del bloque cuentan contra `uso` (se modifica en sitio)."""
    token = _uso.set(uso)
    try:
        yield uso
    finally:
        _uso.reset(token)


@contextmanager
def conexion(c: dict | None):
    """Proveedor CLI elegido para este proyecto: {"proveedor": "codex", "sesion": "..."}."""
    token = _conexion.set(c)
    try:
        yield c
    finally:
        _conexion.reset(token)


async def estructurado(tarea: str, system: str, prompt: str, schema: type[T],
                       max_tokens: int = TOPE_POR_LLAMADA) -> T:
    c = _conexion.get()
    max_tokens = min(max_tokens, TOPE_POR_LLAMADA)
    uso = _uso.get()

    if c:
        prov = CLIS.get(c.get("proveedor", ""))
        if prov is None:
            raise IANoDisponible("proveedor de conexión desconocido")
        if uso is not None and uso["entrada"] + uso["salida"] + max_tokens > uso["tope"]:
            uso["agotado"] = True
            raise IANoDisponible("se alcanzó el tope de tokens del proyecto")
        try:
            obj, entrada, salida = await prov.estructurado(c["sesion"], system, prompt, schema, max_tokens)
        except RuntimeError as exc:
            raise IANoDisponible(str(exc)) from exc
        if uso is not None:
            uso["entrada"] += entrada
            uso["salida"] += salida
            uso["llamadas"] += 1
        return obj

    if mock_mode():
        raise IANoDisponible("modo de prueba")
    proveedor = PROVEEDORES.get(proveedor_para(tarea))
    if proveedor is None or not proveedor.conectado():
        raise IANoDisponible(f"el proveedor para «{tarea}» no está conectado")
    if uso is not None and uso["entrada"] + uso["salida"] + max_tokens > uso["tope"]:
        uso["agotado"] = True
        raise IANoDisponible("se alcanzó el tope de tokens del proyecto")
    try:
        obj, entrada, salida = await proveedor.estructurado(system, prompt, schema, max_tokens)
    except RuntimeError as exc:
        raise IANoDisponible(str(exc)) from exc
    if uso is not None:
        uso["entrada"] += entrada
        uso["salida"] += salida
        uso["llamadas"] += 1
    return obj
