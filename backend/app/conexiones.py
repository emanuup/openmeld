"""Endpoints para conectar Cursor / Gemini (header X-Sesion)."""
from __future__ import annotations

import asyncio
import os

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from .ia import sesiones, claves
from fastapi import Request, Response
from urllib.parse import urlsplit
from pydantic import SecretStr
from .ia.proveedores import CLIS
from .ia.proveedores.catalogo_cli import CATALOGO_CLI, instalado as detectar_cli

router = APIRouter(prefix="/api/conexiones", tags=["Conexiones IA"])


def _sid(x_sesion: str | None) -> str:
    try:
        return sesiones.validar_id(x_sesion or "")
    except ValueError as exc:
        raise HTTPException(400, "Falta o es inválido el header X-Sesion") from exc


def _prov(nombre: str, request: Request):
    _local(request)
    p = CLIS.get(nombre)
    if p is None:
        raise HTTPException(404, f"Proveedor «{nombre}» no disponible")
    if not p.compatible_local():
        raise HTTPException(409, "El adaptador aún no está habilitado en este sistema operativo.")
    return p


class CodigoBody(BaseModel):
    codigo: str = Field(min_length=4, max_length=64)


@router.get("", summary="Listar proveedores de conexión")
async def listar(request: Request, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    sid = _sid(x_sesion)
    # No bloquear la UI: comprobaciones en paralelo y con tope corto
    async def _consultar_item(id, info):
        p = CLIS.get(id)
        # All CLI integrations obey the same local boundary.
        local = False
        try:
            _local(request)
            local = True
        except HTTPException:
            pass
        ejecutable = bool(local and p and p.disponible())
        instalado = bool(local and (detectar_cli(id) or ejecutable))
        compatible = bool(local and p and p.compatible_local())
        disponible = bool(ejecutable and compatible)
        conectado = False
        if disponible:
            try:
                conectado = await asyncio.wait_for(p.conectado(sid), timeout=15)
            except Exception:
                raise RuntimeError("CLI sin verificar") from None
        bloqueo_ejecucion = await asyncio.wait_for(p.bloqueo_ejecucion(sid), timeout=15) if conectado else None
        return {
            "id": id, **info,
            "estado_consulta": "verificado" if local else "no_verificado",
            "bloqueo_ejecucion": bloqueo_ejecucion,
            "riesgo": p.RIESGO if p else "medio",
            "conectado": conectado, "instalado": instalado,
            "disponible": disponible, "compatible": compatible,
            "proximamente": p is None,
            "login_publico": disponible and getattr(p, "LOGIN_PUBLICO", True),
            "cuenta_compartida": bool(disponible and p.cuenta_compartida(sid)),
        }

    async def _item(id, info):
        try:
            return await _consultar_item(id, info)
        except Exception:
            return {"id": id, **info, "estado_consulta": "no_verificado",
                    "riesgo": "medio", "conectado": False, "instalado": False,
                    "disponible": False, "compatible": False, "login_publico": False}
    return list(await asyncio.gather(*[_item(id, info) for id, info in CATALOGO_CLI.items()]))


@router.post("/{proveedor}/iniciar", summary="Iniciar login de la CLI")
async def iniciar(proveedor: str, request: Request, x_sesion: str | None = Header(default=None, alias="X-Sesion"), dispositivo: bool = False):
    sid = _sid(x_sesion)
    p = _prov(proveedor, request)
    try:
        if dispositivo and proveedor != "codex":
            raise HTTPException(400, "Este método de autorización no está habilitado para la CLI.")
        return await p.iniciar(sid, dispositivo=dispositivo) if proveedor == "codex" else await p.iniciar(sid)
    except RuntimeError as exc:
        status = 429 if "demasiadas" in str(exc) else 502
        raise HTTPException(status, str(exc)) from exc


@router.post("/{proveedor}/codigo", summary="Pegar código de autorización")
async def codigo(proveedor: str, body: CodigoBody, request: Request, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    sid = _sid(x_sesion)
    p = _prov(proveedor, request)
    try:
        await p.enviar_codigo(sid, body.codigo)
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"ok": True}


@router.get("/{proveedor}/estado", summary="Estado de la conexión")
async def estado(proveedor: str, request: Request, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    sid = _sid(x_sesion)
    p = _prov(proveedor, request)
    try:
        ok = await asyncio.wait_for(p.conectado(sid), timeout=15.0)
    except asyncio.TimeoutError:
        return {"estado": "error", "mensaje": "La CLI no respondió a tiempo. Comprueba de nuevo."}
    except Exception:
        return {"estado": "error", "mensaje": "No pudimos comprobar la sesión de la CLI. Reintenta."}
    if ok:
        return {"estado": "conectado"}
    if hasattr(p, "estado_login") and p.estado_login(sid) is not None:
        return {"estado": "finalizado", "mensaje": "La terminal de autorización terminó sin confirmar una sesión. Comprueba de nuevo o vuelve a abrirla."}
    return {"estado": "pendiente"}


@router.get("/versiones-cli", summary="Versiones estables y locales de las CLI")
async def versiones_cli(request: Request, response: Response, x_sesion: str | None = Header(default=None, alias="X-Sesion"), forzar: bool = False):
    _local(request)
    _sid(x_sesion)
    from .ia.proveedores import versiones_cli as versiones
    response.headers["Cache-Control"] = "no-store"
    return await asyncio.wait_for(versiones.consultar_catalogo(forzar),60)


@router.get("/modelos-locales-cli/{proveedor}", summary="Modelos reportados por la CLI instalada")
async def modelos_locales_cli(proveedor: str, request: Request, response: Response, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    _local(request)
    _sid(x_sesion)
    if proveedor not in CATALOGO_CLI:raise HTTPException(404,"CLI desconocida")
    from .ia.proveedores.modelos_locales_cli import consultar
    response.headers["Cache-Control"]="no-store"
    return await consultar(proveedor)


@router.get("/llm-locales", summary="Detectar Ollama y LM Studio en este PC")
async def listar_llm_locales(request: Request, response: Response, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    _local(request)
    _sid(x_sesion)
    from .ia import llm_locales
    response.headers["Cache-Control"] = "no-store"
    return await llm_locales.listar()


class ProbarConexionBody(BaseModel):
    modelo: str = Field(min_length=1, max_length=200, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")


@router.post("/{proveedor}/probar", summary="Comprobar respuesta real de la conexión y modelo elegidos")
async def probar_conexion(proveedor: str, body: ProbarConexionBody, request: Request, response: Response, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    # Explicit request only: this operation can consume provider quota.
    # Never run it on catalogue refresh, auto-login or page load.
    _local(request)
    sid = _sid(x_sesion)
    from . import ia
    from .ia import diagnostico
    conexion = {"proveedor": proveedor, "sesion": sid, "modelo": body.modelo}
    response.headers["Cache-Control"] = "no-store"
    if proveedor.startswith("api-"):
        nombre = proveedor[4:]
        if nombre not in claves.PROVEEDORES:
            raise HTTPException(404, "Proveedor no disponible.")
        cred = claves.obtener(sid, nombre)
        if not cred:
            raise HTTPException(409, "Conecta primero tu clave API.")
        conexion["revision"] = cred.revision
    elif proveedor not in ia.llm_locales.MOTORES:
        p = _prov(proveedor, request)
        try:
            if not await asyncio.wait_for(p.conectado(sid), 40):
                raise HTTPException(409, "La cuenta CLI no está conectada.")
            bloqueo = await p.bloqueo_ejecucion(sid, body.modelo)
            if bloqueo:
                raise HTTPException(409, bloqueo)
            revision = await asyncio.wait_for(p.revision_conexion(sid), 30)
            if not revision:
                raise HTTPException(409, "No se pudo verificar la cuenta CLI. Vuelve a autorizarla.")
            conexion["revision"] = revision
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(409, diagnostico.mensaje(diagnostico.clasificar(exc), "CLI")) from None
    uso = ia.uso_nuevo()
    try:
        with ia.conexion(conexion), ia.presupuesto(uso):
            resultado = await asyncio.wait_for(ia.estructurado("entrevista",
                "Comprobación de conexión de OpenMeld. No uses herramientas.",
                'Responde únicamente {"ok":true}.', claves.Prueba, 512), 240)
        if not resultado.ok:
            raise diagnostico.ErrorConexion(("esquema",))
    except ia.IAConexionInterrumpida as exc:
        raise HTTPException(409, str(exc)) from None
    except Exception as exc:
        raise HTTPException(409, diagnostico.mensaje(diagnostico.clasificar(exc), "IA")) from None
    return {"ok": True, "modelo": body.modelo, "entrada": uso["entrada"], "salida": uso["salida"]}


@router.get("/{proveedor}/modelos", summary="Catálogo oficial de modelos de una conexión")
async def modelos(proveedor: str, request: Request, response: Response, x_sesion: str | None = Header(default=None, alias="X-Sesion"), forzar: bool = True):
    _local(request)
    sid = _sid(x_sesion)
    if proveedor.startswith("api-"):
        if proveedor[4:] not in claves.PROVEEDORES:
            raise HTTPException(404, "Proveedor no disponible.")
    else:
        from .ia.llm_locales import MOTORES
        if proveedor not in MOTORES:
            _prov(proveedor, request)
    from .ia import modelos_disponibles
    response.headers["Cache-Control"] = "no-store"
    try:
        return await asyncio.wait_for(modelos_disponibles.consultar(sid, proveedor, forzar=forzar), 40)
    except PermissionError:
        raise HTTPException(409, "Conecta primero el proveedor.") from None
    except Exception:
        raise HTTPException(502, "No se pudo consultar el catálogo de modelos.") from None


@router.get("/api-key/{proveedor}/metadatos", summary="Metadatos públicos complementarios de modelos autorizados")
async def metadatos(proveedor: str, request: Request, response: Response, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    _local(request)
    sid = _sid(x_sesion)
    if proveedor not in claves.PROVEEDORES:
        raise HTTPException(404, "Proveedor no disponible.")
    from .ia import modelos_disponibles, metadatos_modelos
    response.headers["Cache-Control"] = "no-store"
    cred = claves.obtener(sid, proveedor)
    if not cred:
        raise HTTPException(409, "Conecta primero el proveedor.")
    # Only enrich IDs in the current authorized snapshot, never publish a
    # public catalogue as an account's catalogue.
    revision = cred.revision
    try:
        datos = await asyncio.wait_for(modelos_disponibles.consultar(sid, "api-"+proveedor, forzar=False), 25)
        if datos["estado"] != "listado":
            return {"fuente":"Models.dev","estado":"sin_coincidencias","modelos":{}}
        ids = [m["id"] for m in datos["modelos"]]
        resultado = await asyncio.wait_for(metadatos_modelos.consultar(proveedor,ids), 12)
        if claves.obtener(sid, proveedor) is not cred or cred.revision != revision:
            raise PermissionError()
        return resultado
    except PermissionError:
        raise HTTPException(409, "La conexión cambió.") from None
    except Exception:
        return {"fuente":"Models.dev","estado":"no_disponible","modelos":{}}


@router.get("/{proveedor}/identidad", summary="Identidad de la conexión CLI local")
async def identidad(proveedor: str, request: Request, response: Response, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    _local(request)
    sid = _sid(x_sesion)
    if proveedor not in CATALOGO_CLI:
        raise HTTPException(404, "Proveedor no disponible")
    from .ia.proveedores import identidad as ficha
    response.headers["Cache-Control"] = "no-store"
    p = CLIS.get(proveedor)
    if p is not None and not p.compatible_local():
        p = None
    return await ficha.consultar(proveedor, p, sid)


@router.delete("/{proveedor}", summary="Desconectar y borrar HOME de la sesión")
async def borrar(proveedor: str, request: Request, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    sid = _sid(x_sesion)
    p = _prov(proveedor, request)
    await p.desconectar(sid)
    return {"ok": True}


def _local(request: Request):
    origin = request.headers.get("origin")
    origenes = {f"http://{host}:{port}" for host in ("localhost", "127.0.0.1", "[::1]") for port in (5173, 8000)}
    if (not claves.habilitado() or not request.client or request.client.host not in ("127.0.0.1", "::1")
            or request.url.hostname not in ("localhost", "127.0.0.1", "::1")
            or (origin is not None and origin not in origenes
                # Electron binds an ephemeral loopback port. Its exact HTTP
                # origin is allowed, but arbitrary loopback origins are not.
                and not (request.url.scheme == "http" and origin == f"http://{request.url.netloc}"))):
        raise HTTPException(403, "Las claves personales solo están disponibles en OpenMeld local.")

class ClaveBody(BaseModel):
    clave: SecretStr
    recordar: bool = False
    modelo: str = Field(min_length=1, max_length=200, pattern=r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$")

@router.get("/api-key")
async def listar_claves(request: Request, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    _local(request)
    sid = _sid(x_sesion)
    filas = []
    for p, info in claves.PROVEEDORES.items():
        try:
            c = claves.obtener(sid, p)
            filas.append({"id": p, **info, "modelo": c.modelo if c else None,
                          "conectado": bool(c), "recordar": bool(c and c.persistente),
                          "guardado_disponible": claves.boveda.disponible(), "estado_consulta": "verificado"})
        except Exception:
            filas.append({"id": p, **info, "modelo": None, "conectado": False,
                          "guardado_disponible": False, "estado_consulta": "no_verificado"})
    return filas

class ConsultaModelosBody(BaseModel):
    clave: SecretStr

@router.post("/api-key/{proveedor}/modelos", summary="Consultar modelos antes de guardar una clave")
async def modelos_clave(proveedor: str, body: ConsultaModelosBody, request: Request, response: Response, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    _local(request)
    _sid(x_sesion)
    if proveedor not in claves.PROVEEDORES:
        raise HTTPException(404, "Proveedor no disponible")
    clave = body.clave.get_secret_value().strip()
    if not 8 <= len(clave) <= 4096 or any(ch.isspace() for ch in clave):
        raise HTTPException(400, "Introduce una clave API válida.")
    from .ia import modelos_disponibles
    response.headers["Cache-Control"] = "no-store"
    try:
        filas = await asyncio.wait_for(modelos_disponibles.listar_api(claves.Credencial(proveedor, "", clave)), 18)
        return {"modelos":list({f["id"]:f for f in filas}.values()),"actual":None,"fuente":"API oficial","estado":"listado"}
    except Exception:
        raise HTTPException(422, "No se pudo consultar el catálogo. Revisa la clave y los permisos de listado.") from None

@router.post("/api-key/{proveedor}")
async def conectar_clave(proveedor: str, body: ClaveBody, request: Request, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    _local(request)
    sid = _sid(x_sesion)
    if proveedor not in claves.PROVEEDORES:
        raise HTTPException(404, "Proveedor no disponible")
    if proveedor == "gemini" and "/" in body.modelo:
        raise HTTPException(400, "Introduce solo el identificador de Gemini, sin models/.")
    clave = body.clave.get_secret_value().strip()
    if not 8 <= len(clave) <= 4096 or any(ch.isspace() for ch in clave):
        raise HTTPException(400, "Introduce una clave API válida.")
    if body.recordar and not claves.boveda.disponible():
        raise HTTPException(400, "El guardado cifrado no está disponible en este equipo.")
    c = claves.Credencial(proveedor, body.modelo, clave, persistente=body.recordar)
    try:
        await asyncio.wait_for(claves.probar(c), 45)
        claves.guardar(sid, c)
    except Exception:
        raise HTTPException(422, "No se pudo validar la clave y el modelo. Revisa permisos, cuota y nombre del modelo.") from None
    return {"conectado": True, "modelo": c.modelo}

@router.delete("/api-key/{proveedor}")
async def borrar_clave(proveedor: str, request: Request, x_sesion: str | None = Header(default=None, alias="X-Sesion")):
    _local(request)
    if proveedor not in claves.PROVEEDORES:
        raise HTTPException(404, "Proveedor no disponible")
    claves.borrar(_sid(x_sesion), proveedor)
    return {"ok": True}

async def limpiar_periodico() -> None:
    while True:
        await asyncio.sleep(600)
        sesiones.limpiar_viejas()
        claves.limpiar()
