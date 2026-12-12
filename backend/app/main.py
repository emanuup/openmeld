"""API de OpenForge AI."""
import asyncio
import json
import os
import secrets
import time

import httpx
from collections import defaultdict, deque
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()

from pathlib import Path  # noqa: E402

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import FileResponse, StreamingResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from . import categorias, conexiones, despliegue, ia, orquestador, store  # noqa: E402
from .herramientas import github, licencias  # noqa: E402
from .ia import sesiones as sesiones_ia  # noqa: E402
from .ia.proveedores import CLIS  # noqa: E402
from .models import Despliegue, Eleccion, NuevoProyecto, Respuestas  # noqa: E402
from .validacion import sandbox  # noqa: E402


API_URL = os.getenv("API_URL", f"http://127.0.0.1:{os.getenv('PORT', '8000')}")  # cómo se llama la API a sí misma
PROYECTOS_POR_HORA = int(os.getenv("OPENFORGE_PROYECTOS_POR_HORA", "10"))

DESCRIPCION = """
Agentes de IA que convierten la descripción de un negocio en una aplicación funcionando, a partir de un
proyecto open source **completo** de GitHub.

**Flujo** (cada paso devuelve rápido; el trabajo sigue en segundo plano):

1. `POST /api/projects` → `{id}`. Estado `trabajando` → `entrevista`.
2. `GET /api/projects/{id}` → lee `preguntas`. `POST /api/projects/{id}/answers` → `esperando_aprobacion`.
3. Lee `candidatos` y `recomendado`. `POST /api/projects/{id}/approve` con el repo → `listo` (o `error`).
4. Resultado: `vista_previa`, `validacion`, `informe`, `/entrega.zip`, `/captura.png`, `/deploy`.

Para seguir el progreso en vivo usa `GET /api/projects/{id}/events` (Server-Sent Events) o consulta
`GET /api/projects/{id}` cada 2 s. Sin cuentas: el `id` aleatorio es la llave del proyecto.
Guía completa: `docs/API.md` del repositorio.
"""

ETIQUETAS = [
    {"name": "Estado", "description": "Salud del servidor, proveedores de IA y de hosting."},
    {"name": "Proyectos", "description": "El flujo principal: entrevista → investigación → elección → construcción."},
    {"name": "Resultados", "description": "Lo que entrega un proyecto terminado."},
    {"name": "GitHub", "description": "Herramientas sueltas (las mismas que usa el servidor MCP para Deska)."},
]

app = FastAPI(title="OpenForge AI", version="0.3.0", description=DESCRIPCION, openapi_tags=ETIQUETAS)
# Sin cookies de autenticación: el id del proyecto (aleatorio) es la llave. Abrir CORS no expone nada más.
# Las conexiones de IA usan el header X-Sesion (id en localStorage del navegador).
app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in os.getenv("CORS_ORIGINS", "*").split(",")],
                   allow_methods=["*"], allow_headers=["*"])
app.include_router(conexiones.router)
store.load()


@app.on_event("startup")
async def _al_arrancar():
    sesiones_ia.limpiar_viejas()
    asyncio.create_task(conexiones.limpiar_periodico())


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat()


def _proyecto(pid: str) -> dict:
    p = store.get_project(pid)
    if not p:
        raise HTTPException(404, "Proyecto no encontrado")
    return p


_creados: dict[str, deque] = defaultdict(deque)


def _limitar(request: Request) -> None:
    """Cada proyecto gasta IA y construye código: tope por visitante y por hora."""
    ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (request.client.host if request.client else "?")
    ahora, cola = time.monotonic(), _creados[ip]
    while cola and ahora - cola[0] > 3600:
        cola.popleft()
    if len(cola) >= PROYECTOS_POR_HORA:
        raise HTTPException(429, "Llegaste al límite de proyectos por hora. Intenta más tarde.")
    cola.append(ahora)


@app.get("/api/health", tags=["Estado"], summary="Salud del servidor", description="""Modo de prueba o IA real, proveedores conectados, aislamiento de la construcción, hosting y categorías.""")
def health():
    return {"ok": True, "ia": ia.estado(), "aislamiento": sandbox.descripcion(), "hosting": despliegue.estado(),
            "categorias": [{"id": c["id"], "nombre": c["nombre"]} for c in categorias.CATEGORIAS.values()]}


# --- Flujo del proyecto ----------------------------------------------------------------------------

@app.post("/api/projects", tags=["Proyectos"], summary="Crear un proyecto", description="""Arranca el Entrevistador. Responde `{"id"}` al instante. Límite por visitante: `OPENFORGE_PROYECTOS_POR_HORA` (429 si se pasa).""")
async def crear(body: NuevoProyecto, request: Request, tasks: BackgroundTasks):
    _limitar(request)
    pid = secrets.token_urlsafe(12)
    conexion = None
    if body.conexion:
        sid = request.headers.get("x-sesion") or request.headers.get("X-Sesion")
        try:
            sid = sesiones_ia.validar_id(sid or "")
        except ValueError as exc:
            raise HTTPException(400, "Para usar una conexión de IA envía el header X-Sesion") from exc
        prov = CLIS.get(body.conexion)
        if prov is None or not await prov.conectado(sid):
            raise HTTPException(409, f"La conexión «{body.conexion}» no está lista. Conéctala antes o usa modo de prueba.")
        conexion = {"proveedor": body.conexion, "sesion": sid}
    doc = {"id": pid, "descripcion": body.descripcion, "modo": body.modo, "status": "trabajando",
           "creado": _ahora(), "uso": ia.uso_nuevo(), "events": []}
    if conexion:
        doc["conexion"] = conexion
        doc["proveedor_ia"] = body.conexion
    await store.put_project(doc)
    tasks.add_task(orquestador.entrevistar, pid)
    return {"id": pid}


@app.get("/api/projects/{pid}", tags=["Proyectos"], summary="Ver un proyecto", description="""Documento completo: `status`, `events`, `preguntas`, `requisitos`, `candidatos`, `validacion`, `informe`, `uso` de tokens…""")
def ver(pid: str):
    p = _proyecto(pid)
    publico = {k: v for k, v in p.items() if k not in ("events", "conexion")}
    if p.get("conexion"):
        publico["proveedor_ia"] = p["conexion"].get("proveedor")
    return {**publico, "events": p["events"], "entrega": orquestador.ruta_entrega(pid).exists()}


@app.post("/api/projects/{pid}/answers", tags=["Proyectos"], summary="Responder la entrevista", description="""Solo con `status = entrevista` (si no, 409). Claves = `id` de cada pregunta. Lanza Investigador y Evaluador.""")
async def responder(pid: str, body: Respuestas, tasks: BackgroundTasks):
    p = _proyecto(pid)
    if p["status"] != "entrevista":
        raise HTTPException(409, "Este proyecto no está esperando respuestas.")
    await store.update(pid, status="trabajando")
    tasks.add_task(orquestador.investigar, pid, {k[:40]: v[:500] for k, v in body.respuestas.items()})
    return {"ok": True}


@app.post("/api/projects/{pid}/approve", tags=["Proyectos"], summary="Aprobar la base", description="""Solo con `status = esperando_aprobacion`. El repo debe estar entre `candidatos` y no estar excluido (422). Lanza Adaptador, validación y Tester.""")
async def aprobar(pid: str, body: Eleccion, request: Request, tasks: BackgroundTasks):
    p = _proyecto(pid)
    if p["status"] != "esperando_aprobacion":
        raise HTTPException(409, "Este proyecto no está esperando tu elección.")
    cand = next((c for c in p["candidatos"] if c["repo"] == body.repo), None)
    if cand is None:
        raise HTTPException(422, "Ese repositorio no está entre los candidatos evaluados.")
    if cand["excluido"]:
        raise HTTPException(422, f"{body.repo} no se puede usar: {cand['razon_exclusion']}")
    await store.update(pid, status="trabajando", elegido=body.repo)
    await store.add_event(pid, {"t": _ahora(), "agente": "Tú", "estado": "listo",
                                "mensaje": f"Elegiste {body.repo}", "datos": None})
    # Preferir la URL real del request (proxy/puerto) sobre API_URL estático
    base = str(request.base_url).rstrip("/")
    api_url = os.getenv("API_URL") or base or API_URL
    tasks.add_task(orquestador.construir, pid, body.repo, api_url)
    return {"ok": True}


@app.get("/api/projects/{pid}/events", tags=["Proyectos"], summary="Progreso en vivo (SSE)", description="""Un evento `data:` por cada paso de un agente y un evento `fin` cuando el proyecto deja de estar `trabajando`.""")
async def eventos(pid: str, request: Request):
    """Progreso de los agentes en vivo (Server-Sent Events)."""
    _proyecto(pid)

    async def stream():
        enviados = 0
        while not await request.is_disconnected():
            p = store.get_project(pid)
            for ev in p["events"][enviados:]:
                yield f"data: {json.dumps(ev, ensure_ascii=False)}\n\n"
            enviados = len(p["events"])
            if p["status"] != "trabajando":
                yield f"event: fin\ndata: {json.dumps({'status': p['status']})}\n\n"
                return
            await asyncio.sleep(0.4)

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/api/projects/{pid}/report", tags=["Resultados"], summary="Informe de validación", description="""Veredicto, resultados de cada herramienta y correcciones que propone el Tester.""")
def informe(pid: str):
    p = _proyecto(pid)
    if p["status"] != "listo":
        raise HTTPException(409, "El informe aún no está listo.")
    return {k: p.get(k) for k in ("veredicto", "informe", "validacion", "adaptacion", "aislamiento", "base", "uso")}


@app.get("/api/projects/{pid}/entrega.zip", tags=["Resultados"], summary="Descargar el proyecto adaptado", description="""Código fuente con `OPENFORGE_REPORTE.md` y la licencia original.""")
def entrega(pid: str):
    _proyecto(pid)
    ruta = orquestador.ruta_entrega(pid)
    if not ruta.exists():
        raise HTTPException(404, "El proyecto todavía no está listo.")
    return FileResponse(ruta, media_type="application/zip", filename=f"openforge-{pid[:8]}.zip")


@app.get("/api/projects/{pid}/captura.png", tags=["Resultados"], summary="Captura de Playwright", description="""Lo que vio el navegador al abrir la tienda.""")
def captura(pid: str):
    _proyecto(pid)
    ruta = orquestador.ruta_captura(pid)
    if not ruta.exists():
        raise HTTPException(404, "Sin captura")
    return FileResponse(ruta, media_type="image/png")


@app.post("/api/projects/{pid}/deploy", tags=["Resultados"], summary="Desplegar", description="""Vercel (necesita `VERCEL_TOKEN` en el servidor: si falta, 412). Render y Netlify: 501.""")
async def desplegar(pid: str, body: Despliegue):
    p = _proyecto(pid)
    prov = despliegue.PROVEEDORES[body.proveedor]
    if not prov.implementado:
        raise HTTPException(501, f"El conector de {prov.nombre} está en camino.")
    if not prov.conectado():
        raise HTTPException(412, f"Conecta tu cuenta de {prov.nombre} (token en el servidor) para desplegar.")
    carpeta = orquestador.ruta_despliegue(pid)
    if p["status"] != "listo" or not (carpeta / "index.html").exists():
        raise HTTPException(409, "No hay una construcción lista para desplegar.")
    verif = await prov.verificar()
    if not verif["ok"]:
        raise HTTPException(401, f"{prov.nombre}: {verif['detalle']}")
    nombre = "openforge-" + "".join(ch for ch in p["requisitos"]["nombre_negocio"].lower() if ch.isalnum())[:30]
    try:
        resultado = await prov.desplegar(carpeta, nombre)
    except (RuntimeError, httpx.HTTPError) as exc:
        raise HTTPException(502, str(exc)) from exc
    await store.update(pid, despliegue={"proveedor": body.proveedor, **resultado})
    return resultado


@app.get("/api/projects/{pid}/deploy", tags=["Resultados"], summary="Estado del despliegue", description="""Consulta al proveedor y devuelve `estado` y `url`.""")
async def estado_despliegue(pid: str):
    d = _proyecto(pid).get("despliegue")
    if not d:
        raise HTTPException(404, "Sin despliegue")
    actual = await despliegue.PROVEEDORES[d["proveedor"]].estado(d["id"])
    await store.update(pid, despliegue={**d, **actual})
    return actual


@app.get("/preview/{pid}/{ruta:path}", include_in_schema=True, tags=["Resultados"], summary="Vista previa servida", description="""La aplicación construida, lista para un iframe.""")
def vista_previa(pid: str, ruta: str = ""):
    """Sirve la aplicación construida. Rutas desconocidas → index.html (aplicaciones de una página)."""
    raiz = orquestador.ruta_previa(pid).resolve()
    if not (raiz / "index.html").exists():
        raise HTTPException(404, "Sin vista previa")
    archivo = (raiz / ruta).resolve()
    if not archivo.is_relative_to(raiz) or not archivo.is_file():
        archivo = raiz / "index.html"
    return FileResponse(archivo)


# --- Herramientas sueltas (las usa también el servidor MCP) ----------------------------------------

@app.get("/api/github/search", tags=["GitHub"], summary="Buscar proyectos", description="""Búsqueda real de repositorios en GitHub.""")
async def buscar(q: str):
    repos, fallidas = await github.buscar_repos([q[:200]], por_consulta=10)
    return {"repos": repos, "fallo": bool(fallidas)}


@app.get("/api/github/repo/{owner}/{name}", tags=["GitHub"], summary="Analizar un repositorio", description="""Licencia, constructor, mantenimiento y puntaje del Evaluador.""")
async def analizar(owner: str, name: str, modo: str = "comercial"):
    datos = await github.repo(f"{owner}/{name}")
    if not datos:
        raise HTTPException(404, "Repositorio no encontrado")
    cat = categorias.CATEGORIAS["tiendas"]
    from .agentes import evaluador

    return (await evaluador.evaluar([datos], {}, cat, modo))["candidatos"][0]


@app.get("/api/github/license/{owner}/{name}", tags=["GitHub"], summary="Consultar licencia", description="""Si se puede usar en modo `comercial` o `personal`.""")
async def licencia(owner: str, name: str, modo: str = "comercial"):
    datos = await github.repo(f"{owner}/{name}")
    if not datos:
        raise HTTPException(404, "Repositorio no encontrado")
    return {"repo": datos["repo"], **licencias.revisar({"licencia": datos["licencia"]}, modo)}


# --- Modo PC: servir el frontend desde el mismo proceso (sin Render) -------------------------------

def _frontend_dist() -> Path | None:
    env = os.getenv("OPENFORGE_FRONTEND", "").strip()
    candidatos = []
    if env:
        candidatos.append(Path(env).expanduser())
    # repo_root/frontend/dist (backend/app/main.py → parents[2] = repo)
    candidatos.append(Path(__file__).resolve().parents[2] / "frontend" / "dist")
    for c in candidatos:
        if (c / "index.html").is_file():
            return c.resolve()
    return None


_DIST = _frontend_dist()
if _DIST is not None:
    _assets = _DIST / "assets"
    if _assets.is_dir():
        app.mount("/assets", StaticFiles(directory=_assets), name="assets")

    @app.get("/", include_in_schema=False)
    def _spa_raiz():
        return FileResponse(_DIST / "index.html")

    @app.get("/{ruta:path}", include_in_schema=False)
    def _spa(ruta: str):
        cabeza = ruta.split("/", 1)[0]
        if cabeza in {"api", "preview", "docs", "redoc", "openapi.json"}:
            raise HTTPException(404)
        archivo = (_DIST / ruta).resolve()
        try:
            ok = archivo.is_relative_to(_DIST) and archivo.is_file()
        except (ValueError, OSError):
            ok = False
        if ok:
            return FileResponse(archivo)
        return FileResponse(_DIST / "index.html")
