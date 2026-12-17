"""AI Provider Manager: conecta proveedores de IA y elige cuál usa cada agente.

- Cada tarea (entrevista, investigación, evaluación, adaptación, pruebas) puede ir a un proveedor
  distinto: OPENFORGE_IA_<TAREA>=claude|openai|gemini (por defecto OPENFORGE_IA, y si no, claude).
- Si el proyecto trae una conexión CLI (Codex / Gemini / Claude suscripción), esa tiene prioridad.
- Consumo registrado por proyecto; presupuesto opcional elegido por su propietario.
  Sin presupuesto elegido, no se impone un límite acumulado de tokens.
- Sin proveedor conectado (o con OPENFORGE_MOCK=1 y sin conexión CLI) todo corre en modo de prueba.

Las credenciales viven solo en variables de entorno del backend o en HOMEs efímeros de sesión:
nunca se envían a la web ni a Supabase.
"""
import asyncio
import contextvars
import os
from contextlib import contextmanager
from dataclasses import replace
from typing import TypeVar

from pydantic import BaseModel

from . import claude, otros, claves, llm_locales, telemetria, diagnostico
from .proveedores import CLIS
from .proveedores.base import ErrorEjecucionCLI
from .proveedores import canal

T = TypeVar("T", bound=BaseModel)

TOPE_POR_PROYECTO = None  # No mandatory project token ceiling.
# The default output request is not a global ceiling. Only an explicit
# deployment configuration may impose one; model/API limits still apply.
TOKENS_RESPUESTA_DEFAULT = 8000

def _tope_configurado():
    valor=os.getenv("OPENFORGE_TOKENS_POR_LLAMADA", "").strip()
    if not valor:return None
    tope=int(valor)
    if tope<=0:raise ValueError("OPENFORGE_TOKENS_POR_LLAMADA debe ser positivo o quedar vacio.")
    return tope

TOPE_POR_LLAMADA = _tope_configurado()

def tokens_respuesta(max_tokens):
    if not isinstance(max_tokens,int) or isinstance(max_tokens,bool) or max_tokens<=0:
        raise ValueError("max_tokens debe ser un entero positivo.")
    return min(max_tokens,TOPE_POR_LLAMADA) if TOPE_POR_LLAMADA is not None else max_tokens
TAREAS = ("entrevista", "investigacion", "evaluacion", "adaptacion", "pruebas")


PROVEEDORES = {"claude": claude, "openai": otros.OpenAI(), "gemini": otros.Gemini()}

_uso: contextvars.ContextVar[dict | None] = contextvars.ContextVar("openforge_uso", default=None)
_conexion: contextvars.ContextVar[dict | None] = contextvars.ContextVar("openforge_conexion", default=None)
_candado_uso: contextvars.ContextVar[asyncio.Lock | None] = contextvars.ContextVar("openforge_candado_uso",default=None)
_id_tarea: contextvars.ContextVar[str | None] = contextvars.ContextVar("openmeld_tarea",default=None)

@contextmanager
def alcance_tarea(id_tarea):
    token=_id_tarea.set(id_tarea)
    try: yield
    finally: _id_tarea.reset(token)

_ROL_TAREA={"orquestacion":"orquestador","planificacion":"planificador","adaptacion":"ejecutores","pruebas":"validador"}


class IANoDisponible(Exception):
    """No hubo respuesta utilizable del modelo: el agente debe usar su respaldo."""


class IAConexionInterrumpida(RuntimeError):
    """An explicitly selected connection failed; stop instead of changing motor."""


def proveedor_para(tarea: str) -> str:
    return os.getenv(f"OPENFORGE_IA_{tarea.upper()}") or os.getenv("OPENFORGE_IA") or "claude"


def conexion_activa() -> dict | None:
    return _conexion.get()


def mock_mode() -> bool:
    if conexion_activa():
        return conexion_activa().get("proveedor") == "prueba"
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
                "capacidades_transporte": canal.capacidades(p),
            }
            for k, p in CLIS.items()
        ],  # solo cursor + gemini
        "tareas": {t: proveedor_para(t) for t in TAREAS},
        "tope_tokens_por_proyecto": TOPE_POR_PROYECTO,
    }


def uso_nuevo(tope=None) -> dict:
    return {"entrada":0,"salida":0,"llamadas":0,"tope":tope,"presupuesto_usuario":True,"agotado":False}

def normalizar_uso(uso):
    # Before this version no user-selected budget existed. Old automatic
    # ceilings are not user consent, and must not prevent resuming.
    if not uso.get("presupuesto_usuario"):
        uso.update(tope=None,presupuesto_usuario=True,agotado=False)
    elif uso.get("tope") is None:
        uso["agotado"]=False
    return uso

def supera_presupuesto(uso, reserva=0):
    return bool(uso is not None and uso.get("tope") is not None
                and uso["entrada"]+uso["salida"]+reserva>uso["tope"])

def fijar_presupuesto(uso,tope):
    normalizar_uso(uso)
    uso.update(tope=tope,agotado=tope is not None and uso["entrada"]+uso["salida"]>=tope)

def actualizar_agotado(uso):
    if uso is not None and uso.get("tope") is not None and uso["entrada"]+uso["salida"]>=uso["tope"]:
        uso["agotado"]=True



@contextmanager
def presupuesto(uso: dict):
    """Todas las llamadas dentro del bloque cuentan contra `uso` (se modifica en sitio)."""
    normalizar_uso(uso)
    token = _uso.set(uso)
    candado = _candado_uso.set(asyncio.Lock())
    try:
        yield uso
    finally:
        _candado_uso.reset(candado)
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
                       max_tokens: int = TOKENS_RESPUESTA_DEFAULT) -> T:
    rol=_ROL_TAREA.get(tarea)
    principal=_conexion.get()
    c=(principal.get("roles",{}).get(rol,principal) if principal else None)
    uso=_uso.get()
    async def ejecutar():
        antes={k:uso[k] for k in ("entrada","salida","llamadas")} if uso is not None else None
        identificador=_id_tarea.get()
        if uso is not None and uso.get("tope") is not None:
            # Conservative input estimate (UTF-8 bytes + schema/framing), not a provider guarantee.
            import json
            reserva=len((system+prompt+json.dumps(schema.model_json_schema())).encode("utf-8"))+1024+tokens_respuesta(max_tokens)
            if supera_presupuesto(uso,reserva):
                uso["agotado"]=True
                raise IAConexionInterrumpida("No queda presupuesto estimado para esta tarea.")
            uso["reserva_actual"]=reserva
        try:
            with telemetria.traza(uso,tarea,c.get("proveedor") if c else proveedor_para(tarea)), telemetria.medir("total"):
                return await _estructurado(c,tarea,system,prompt,schema,max_tokens)
        finally:
            if uso is not None:
                uso.pop("reserva_actual",None)
                actualizar_agotado(uso)
            if uso is not None and identificador:
                cuenta=uso.setdefault("por_tarea",{}).setdefault(identificador,{"entrada":0,"salida":0,"llamadas":0})
                for k in antes: cuenta[k]+=uso[k]-antes[k]
            if antes is not None and rol and principal and "roles" in principal:
                cuenta=uso.setdefault("por_rol",{}).setdefault(rol,{"entrada":0,"salida":0,"llamadas":0})
                for k in antes: cuenta[k]+=uso[k]-antes[k]
    lock=_candado_uso.get()
    if lock is not None:
        async with lock:
            return await ejecutar()
    return await ejecutar()


def _registrar_motor(uso,tarea,proveedor,modelo,entrada,salida):
    if uso is None:return
    # Only usable completed responses; no credentials, prompts or session IDs.
    filas=uso.setdefault("por_motor",[])
    fila=next((r for r in filas if (r["tarea"],r["proveedor"],r["modelo"])==(tarea,proveedor,modelo)),None)
    if fila is None:
        fila={"tarea":tarea,"proveedor":proveedor,"modelo":modelo,"entrada":0,"salida":0,"llamadas":0}
        filas.append(fila)
    fila["entrada"]+=entrada
    fila["salida"]+=salida
    fila["llamadas"]+=1

async def _estructurado(c,tarea,system,prompt,schema,max_tokens):
    max_tokens = tokens_respuesta(max_tokens)
    uso = _uso.get()

    if c and c.get("proveedor") == "prueba":
        raise IANoDisponible("modo de prueba")
    if c and c.get("proveedor", "").startswith("api-"):
        cred = claves.obtener(c["sesion"], c["proveedor"][4:])
        if not cred:
            raise IAConexionInterrumpida("La conexión API expiró. Revisa la cuenta y vuelve a elegir el modelo.")
        if c.get("revision") and cred.revision != c["revision"]:
            raise IAConexionInterrumpida("La cuenta API vinculada al proyecto cambió. No se utilizará otra credencial automáticamente.")
        if supera_presupuesto(uso,max_tokens):
            uso["agotado"] = True
            raise IAConexionInterrumpida("Se alcanzó el tope de tokens del proyecto; no se cambiará de motor automáticamente.")
        from . import modelos_disponibles
        modelo = c.get("modelo") or cred.modelo
        revision = cred.revision
        try:
            await modelos_disponibles.validar(c["sesion"],c["proveedor"],modelo,forzar=False)
        except Exception:
            raise IAConexionInterrumpida("No se pudo confirmar el modelo API elegido. Actualiza el catálogo y revisa la conexión.") from None
        if claves.obtener(c["sesion"],cred.proveedor) is not cred or cred.revision != revision:
            raise IAConexionInterrumpida("La conexión API cambió. No se ejecutó la llamada.")
        try:
            obj, entrada, salida = await claves.ejecutar(replace(cred,modelo=modelo), system, prompt, schema, max_tokens)
        except Exception as exc:
            raise IAConexionInterrumpida(diagnostico.mensaje(diagnostico.clasificar(exc), "API")) from None
        if uso is not None:
            uso["entrada"] += entrada
            uso["salida"] += salida
            uso["llamadas"] += 1
        _registrar_motor(uso,tarea,c["proveedor"],modelo,entrada,salida)
        return obj
    if c and c.get("proveedor") in llm_locales.MOTORES:
        if supera_presupuesto(uso,max_tokens):
            uso["agotado"] = True
            raise IAConexionInterrumpida("Se alcanzó el tope de tokens del proyecto; no se cambiará de motor automáticamente.")
        try:
            obj, entrada, salida = await llm_locales.estructurado(c["proveedor"], c.get("modelo"), system, prompt, schema, max_tokens)
        except Exception as exc:
            raise IAConexionInterrumpida(diagnostico.mensaje(diagnostico.clasificar(exc), "IA local")) from None
        if uso is not None:
            uso["entrada"] += entrada
            uso["salida"] += salida
            uso["llamadas"] += 1
        _registrar_motor(uso,tarea,c["proveedor"],c.get("modelo"),entrada,salida)
        return obj
    if c:
        prov = CLIS.get(c.get("proveedor", ""))
        if prov is None:
            raise IAConexionInterrumpida("El proveedor CLI ya no está disponible.")
        if supera_presupuesto(uso,max_tokens):
            uso["agotado"] = True
            raise IAConexionInterrumpida("Se alcanzó el tope de tokens del proyecto; no se cambiará de motor automáticamente.")
        from . import modelos_disponibles
        from .proveedores.catalogo_cli import huella_binario
        try:
            with telemetria.medir("validacion_modelo_identidad"):
                firma=huella_binario(c["proveedor"])
                modelo = c.get("modelo") or await prov.modelo_configurado(c["sesion"])
                revision = c.get("revision")
                if not revision:
                    raise ValueError("Autorización sin vínculo")
                try:
                    await modelos_disponibles.validar(c["sesion"],c["proveedor"],modelo,revision_esperada=revision)
                except ValueError:
                    await asyncio.sleep(1)
                    await modelos_disponibles.validar(c["sesion"],c["proveedor"],modelo,revision_esperada=revision)
                rev_actual = await prov.revision_conexion(c["sesion"])
                if rev_actual is None:
                    await asyncio.sleep(1)
                    rev_actual = await prov.revision_conexion(c["sesion"])
                if rev_actual != revision:
                    raise ValueError("Autorización distinta")
                if huella_binario(c["proveedor"])!=firma:
                    raise PermissionError("Cambio el ejecutable durante la validacion.")
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("validacion_modelo_identidad fallo: %s", type(exc).__name__)
            raise IAConexionInterrumpida("No se pudo confirmar el modelo CLI elegido. Actualiza el catálogo y revisa la conexión.") from None
        try:
            with telemetria.medir("adaptador"), canal.validado(prov,c["sesion"],modelo,revision,firma):
                obj, entrada, salida = await prov.estructurado(c["sesion"], system, prompt, schema, max_tokens, modelo=modelo)
        except Exception as exc:
            categorias = diagnostico.clasificar(exc)
            indicio = ", ".join(categorias) or "sin clasificar"
            raise IAConexionInterrumpida(diagnostico.mensaje(categorias, "CLI") + " Indicio de diagnóstico: " + indicio + ".") from None
        if uso is not None:
            uso["entrada"] += entrada
            uso["salida"] += salida
            uso["llamadas"] += 1
        _registrar_motor(uso,tarea,c["proveedor"],modelo,entrada,salida)
        return obj

    if mock_mode():
        raise IANoDisponible("modo de prueba")
    proveedor = PROVEEDORES.get(proveedor_para(tarea))
    if proveedor is None or not proveedor.conectado():
        raise IANoDisponible(f"el proveedor para «{tarea}» no está conectado")
    if supera_presupuesto(uso,max_tokens):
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
    _registrar_motor(uso,tarea,proveedor_para(tarea),getattr(proveedor,"MODELO",None),entrada,salida)
    return obj
