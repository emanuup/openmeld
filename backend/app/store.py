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


def _save() -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = DATA_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(_db, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(DATA_FILE)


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
    return doc


def _copiar(project: dict) -> None:
    if not usa_supabase():
        return
    doc = _documento_publico(project)
    fila = {"id": project["id"], "descripcion": project.get("descripcion", ""), "categoria": project.get("categoria"),
            "modo": project.get("modo", "comercial"), "status": project.get("status", "trabajando"),
            "error": project.get("error"), "uso_tokens": project.get("uso") or {},
            "documento": doc}
    _en_segundo_plano(_supabase("POST", "projects", fila, "resolution=merge-duplicates,return=minimal"))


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
