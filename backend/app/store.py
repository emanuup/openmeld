"""Almacén de proyectos.

Siempre guarda en un archivo JSON local (rápido y suficiente para la demo). Si están definidas
SUPABASE_URL y SUPABASE_SERVICE_ROLE_KEY, además copia cada proyecto a la tabla `projects`
(documento completo en `documento`) y cada evento de los agentes a `project_events`, y al arrancar
recupera los proyectos desde Supabase. Así un servidor que se reinicia no pierde el historial.
Todas las lecturas y escrituras pasan por este módulo.
"""
import asyncio
import json
import logging
import os
from pathlib import Path
from typing import Any

import httpx

def _elige_data() -> Path:
    """Evita PermissionError si /app no es escribible (p. ej. USER 1000 en Docker).

    OPENFORGE_LOCAL=1 → datos en ~/.openmeld/ (cada PC su copia; sin servidor compartido).
    """
    if os.getenv("OPENFORGE_DATA"):
        return Path(os.environ["OPENFORGE_DATA"]).expanduser()
    if os.getenv("OPENFORGE_LOCAL") == "1":
        local = Path.home() / ".openmeld" / "db.json"
        local.parent.mkdir(parents=True, exist_ok=True)
        return local
    candidato = Path(__file__).resolve().parent.parent / "data" / "db.json"
    try:
        candidato.parent.mkdir(parents=True, exist_ok=True)
        prueba = candidato.parent / ".write_test"
        prueba.write_text("ok", encoding="utf-8")
        prueba.unlink(missing_ok=True)
        return candidato
    except OSError:
        respaldo = Path("/tmp/openforge-data/db.json")
        respaldo.parent.mkdir(parents=True, exist_ok=True)
        return respaldo


DATA_FILE = _elige_data()
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
log = logging.getLogger("openforge.store")

_lock = asyncio.Lock()
_db: dict[str, Any] = {"projects": {}, "slugs": {}}
_pendientes: set[asyncio.Task] = set()


def usa_supabase() -> bool:
    return bool(SUPABASE_URL and SUPABASE_KEY)


def _cabeceras(extra: dict | None = None) -> dict:
    return {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", **(extra or {})}


def load() -> None:
    global _db
    if DATA_FILE.exists():
        _db = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    if usa_supabase():
        try:
            r = httpx.get(f"{SUPABASE_URL}/rest/v1/projects", params={"select": "id,documento"},
                          headers=_cabeceras(), timeout=20)
            r.raise_for_status()
            for fila in r.json():
                if fila.get("documento"):
                    _db["projects"][fila["id"]] = fila["documento"]
        except httpx.HTTPError as exc:
            log.warning("No se pudieron leer los proyectos de Supabase: %s", exc)
    # In-memory schema migration: preserve recorded usage, remove historical
    # mandatory ceilings. Persist on the next normal project write.
    from .ia import normalizar_uso
    migrados = []
    from .agentes.evaluador import reconciliar_proyecto_politica
    for p in _db["projects"].values():
        if isinstance(p.get("uso"),dict):normalizar_uso(p["uso"])
        if (p.get("status") in ("esperando_aprobacion", "orquestacion")
                and not (p.get("plan_integracion") or {}).get("aprobado")):
            if reconciliar_proyecto_politica(p):
                migrados.append(p)
        # Historical blocking results remain historical; offer a fresh stage-4 review.
        if p.get("status")=="esperando_aprobacion" and p.get("proteccion_fuentes") and not (p.get("plan_integracion") or {}).get("aprobado") and (p.get("revision_evidencias") or {}).get("estado") != "completada" and any(r.get("nombre")=="GuardDog" and r.get("estado")=="bloqueado" for c in p.get("candidatos",[]) for r in (c.get("seguridad") or {}).get("pruebas",[])):
            p["proteccion_reintento"]=True
    if migrados:
        if not usa_supabase():
            _save()
        else:
            # Startup runs outside an event loop; persist only migrated project
            # documents synchronously, using the same public projection as _copiar.
            for project in migrados:
                doc = _documento_publico(project)
                fila = {"id": project["id"], "descripcion": project.get("descripcion", ""),
                        "categoria": project.get("categoria"), "status": project.get("status", "trabajando"),
                        "error": project.get("error"), "uso_tokens": project.get("uso") or {},
                        "documento": doc}
                try:
                    r = httpx.post(f"{SUPABASE_URL}/rest/v1/projects", json=fila,
                                   headers=_cabeceras({"Prefer": "resolution=merge-duplicates,return=minimal",
                                                      "Content-Type": "application/json"}), timeout=20)
                    r.raise_for_status()
                except httpx.HTTPError as exc:
                    log.warning("No se pudo persistir la politica migrada en Supabase para %s: %s",
                                project.get("id"), exc)


def _save() -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    with tmp.open("w",encoding="utf-8") as f:
        json.dump(_db,f,ensure_ascii=False,indent=1)
        f.flush()
        os.fsync(f.fileno())
    # Windows readers/antivirus can briefly deny an atomic replacement.
    # Keep the previous valid JSON intact and retry only sharing/access
    # conflicts, not arbitrary filesystem failures. Persistent denial fails.
    import time
    for intento in range(7):
        try:
            tmp.replace(DATA_FILE)
            break
        except PermissionError as exc:
            if os.name != "nt" or getattr(exc, "winerror", None) not in (5, 32, 33) or intento == 6:
                raise
            time.sleep(min(0.05 * (2 ** intento), 0.4))


async def _supabase(metodo: str, tabla: str, cuerpo: dict, preferir: str) -> None:
    try:
        async with httpx.AsyncClient(timeout=20) as c:
            r = await c.request(metodo, f"{SUPABASE_URL}/rest/v1/{tabla}", json=cuerpo,
                                headers=_cabeceras({"Prefer": preferir, "Content-Type": "application/json"}))
            r.raise_for_status()
    except httpx.HTTPError as exc:  # la copia en la nube nunca debe tumbar el flujo de los agentes
        log.warning("Supabase (%s): %s", tabla, exc)


def _en_segundo_plano(coro) -> None:
    tarea = asyncio.get_running_loop().create_task(coro)
    _pendientes.add(tarea)
    tarea.add_done_callback(_pendientes.discard)


def _documento_publico(project: dict) -> dict:
    """Copia sin la clave conexion (id de sesión): no debe ir a Supabase."""
    doc = json.loads(json.dumps(project, ensure_ascii=False))
    doc.pop("conexion", None)
    doc.pop("estado_investigacion",None) # Local checkpoint with remote excerpts.
    doc.pop("estado_calificacion",None)
    doc.pop("estado_planificacion",None)
    doc.pop("estado_edicion",None)
    doc.pop("auditoria_fuentes",None) # Local scanner checkpoint, not a public document.
    doc.pop("evaluaciones_piezas",None) # Private source fragments and evaluation checkpoints.
    return doc


def _copiar(project: dict) -> None:
    if not usa_supabase():
        return
    doc = _documento_publico(project)
    fila = {"id": project["id"], "descripcion": project.get("descripcion", ""), "categoria": project.get("categoria"),
            "status": project.get("status", "trabajando"),
            "error": project.get("error"), "uso_tokens": project.get("uso") or {},
            "documento": doc}
    _en_segundo_plano(_supabase("POST", "projects", fila, "resolution=merge-duplicates,return=minimal"))


def proyectos_interrumpidos():
    return [p for p in _db["projects"].values() if p.get("status")=="trabajando" and p.get("etapa_orquestacion") in ("plan","construccion","proteccion","entrevista","investigacion","recomendacion")]


def proyectos_sesion(sid: str) -> list[dict]:
    """Only local projects still bound to this exact browser session."""
    return [p for p in _db["projects"].values()
            if (p.get("conexion") or {}).get("sesion") == sid]


def get_project(project_id: str) -> dict | None:
    return _db["projects"].get(project_id)


def project_by_slug(slug: str) -> dict | None:
    pid = _db["slugs"].get(slug)
    return _db["projects"].get(pid) if pid else None


def slug_taken(slug: str) -> bool:
    return slug in _db["slugs"]


async def put_project(project: dict) -> None:
    async with _lock:
        _db["projects"][project["id"]] = project
        if project.get("slug"):
            _db["slugs"][project["slug"]] = project["id"]
        _save()
        _copiar(project)


async def update(project_id: str, **fields: Any) -> dict:
    async with _lock:
        project = _db["projects"][project_id]
        project.update(fields)
        if project.get("slug"):
            _db["slugs"][project["slug"]] = project_id
        _save()
        _copiar(project)
        return project


async def add_event(project_id: str, event: dict) -> None:
    async with _lock:
        project = _db["projects"][project_id]
        project["events"].append(event)
        _save()
        _copiar(project)
        if usa_supabase():
            _en_segundo_plano(_supabase("POST", "project_events", {
                "project_id": project_id, "agente": event["agente"], "estado": event["estado"],
                "mensaje": event["mensaje"], "datos": event.get("datos")}, "return=minimal"))


async def mutate(project_id: str, fn) -> Any:
    """Aplica fn(project) bajo el candado y guarda. Devuelve lo que devuelva fn."""
    async with _lock:
        result = fn(_db["projects"][project_id])
        _save()
        _copiar(_db["projects"][project_id])
        return result

class EliminacionOcupada(Exception):
    pass


async def eliminar_proyecto(pid: str, sid: str, despliegues_activos: set[str] | None = None) -> None:
    """Delete persistent record and managed artifacts; serialize against writers."""
    from . import workspace
    workspace._id(pid)
    async with _lock:
        p = _db["projects"].get(pid)
        if not p or (p.get("conexion") or {}).get("sesion") != sid:
            raise KeyError(pid)
        if p.get("status") in ("trabajando", "eliminando") or (despliegues_activos is not None and pid in despliegues_activos):
            raise EliminacionOcupada("El proyecto está en proceso. Actualiza el historial cuando termine.")
        anterior = p.get("status")
        p["status"] = "eliminando"
        slugs = {k:v for k,v in _db["slugs"].items() if v == pid}
        try:
            from . import runtime_local
            await asyncio.to_thread(runtime_local.detener,pid)
            from . import runtime_multiservicio,runtime_docker
            await asyncio.to_thread(runtime_multiservicio.detener,pid,eliminar=True)
            await asyncio.to_thread(runtime_docker.detener,pid,True)
            # Drain pending copies before deleting the row, otherwise a delayed
            # upsert could recreate the project. Foreign keys cascade its events.
            if usa_supabase():
                if _pendientes:
                    await asyncio.gather(*list(_pendientes), return_exceptions=True)
                async with httpx.AsyncClient(timeout=20) as c:
                    r = await c.delete(f"{SUPABASE_URL}/rest/v1/projects",
                                       params={"id": f"eq.{pid}"}, headers=_cabeceras({"Prefer":"return=minimal"}))
                    r.raise_for_status()
                    r = await c.get(f"{SUPABASE_URL}/rest/v1/projects",
                                    params={"id":f"eq.{pid}","select":"id"}, headers=_cabeceras())
                    r.raise_for_status()
                    if r.json():
                        raise OSError("No se confirmó el borrado de la copia remota.")
            await asyncio.to_thread(workspace.eliminar, pid)
            _db["projects"].pop(pid)
            for slug in slugs:
                _db["slugs"].pop(slug, None)
            _save()
        except BaseException:
            p["status"] = anterior
            _db["projects"][pid] = p
            _db["slugs"].update(slugs)
            raise
