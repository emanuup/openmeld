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
from fastapi.responses import FileResponse, StreamingResponse, Response  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from . import categorias, conexiones, despliegue, ia, orquestador, store, orquestacion, entrega_local, runtime_local  # noqa: E402
from .herramientas import github, licencias  # noqa: E402
from .ia import sesiones as sesiones_ia  # noqa: E402
from .ia.proveedores import CLIS  # noqa: E402
from .models import Despliegue, Eleccion, NuevoProyecto, Respuestas, SeleccionRepos, SolicitudPlan, ConfirmacionPlan, PresupuestoProyecto, SolicitudAlternativas  # noqa: E402
from .validacion import sandbox  # noqa: E402


API_URL = os.getenv("API_URL", f"http://127.0.0.1:{os.getenv('PORT', '8000')}")  # cómo se llama la API a sí misma
PROYECTOS_POR_HORA = int(os.getenv("OPENFORGE_PROYECTOS_POR_HORA", "10"))

DESCRIPCION = """
Agentes de IA que convierten la descripción de un negocio en una aplicación funcionando, a partir de un
proyecto open source **completo** de GitHub.

**Flujo** (cada paso devuelve rápido; el trabajo sigue en segundo plano):

1. `POST /api/projects` → `{id}`. Estado `trabajando` → `entrevista`.
2. `GET /api/projects/{id}` → lee `preguntas`. `POST /api/projects/{id}/answers` → `esperando_aprobacion`.
3. Guarda la selección con `PUT /api/projects/{id}/selection`, genera un plan con `POST /api/projects/{id}/plan` y aprueba su versión con `POST /api/projects/{id}/confirm-plan`.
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
    from . import workspace
    workspace.inicializar()
    # A previous process cannot still own a local task after a normal restart.
    for p in store.proyectos_interrumpidos():
        if p.get("etapa_orquestacion")=="construccion":
            try:
                await asyncio.to_thread(runtime_local.detener,p["id"])
            except (OSError,ValueError,RuntimeError):
                await store.update(p["id"],status="pausado",pausa_solicitada=False,recuperacion_pendiente=True,
                    error="No se pudo confirmar la limpieza de Docker. Retoma cuando Docker esté disponible.")
            else:
                await store.update(p["id"],status="pausado",pausa_solicitada=False,recuperacion_pendiente=False)
        elif p.get("etapa_orquestacion")=="entrevista":
            await store.update(p["id"],status="error",reintento_entrevista=True,error="La entrevista se interrumpió. Tus respuestas guardadas siguen disponibles.")
            await orquestador._evento(p["id"],"Entrevistador","error","La entrevista se interrumpió. Puedes retomarla.")
        elif p.get("etapa_orquestacion")=="investigacion":
            await store.update(p["id"],status="error",investigacion_reintento=True,investigacion_detener=False,error="La investigación se interrumpió; puedes continuar desde los resultados guardados.")
            await orquestador._evento(p["id"],"Investigador","error","La investigación se interrumpió. Conservamos la evidencia.")
        elif p.get("etapa_orquestacion")=="proteccion" and p.get("proteccion_en_plan"):
            await store.update(p["id"],status="orquestacion",etapa_orquestacion="plan",proteccion_en_plan=False,error_plan="La auditoría de la fuente se interrumpió; vuelve a preparar el plan.")
        elif (p.get("etapa_orquestacion")=="proteccion"
              and (p.get("revision_evidencias") or {}).get("estado") in ("completada","desactualizada")
              and ((p.get("revision_evidencias") or {}).get("informe") or {}).get("validacion_ia",{}).get("estado")=="en_curso"):
            revision=p.get("revision_evidencias") or {}
            informe=dict(revision.get("informe") or {})
            informe["validacion_ia"]={
                "estado":"error","decision":"revisar","fuentes":[],
                "motivo":"El servidor se reinició durante el contraste IA. El informe se conserva y no se repetirá automáticamente.",
                "fecha":datetime.now(timezone.utc).isoformat(),
            }
            await store.update(p["id"],status="esperando_aprobacion",etapa_orquestacion=None,
                               proteccion_reintento=False,revision_evidencias={**revision,"informe":informe},error=None)
            await orquestador._evento(p["id"],"Evaluador","error","El contraste IA se interrumpió; el informe quedó guardado y no se repetirá automáticamente.")
        elif p.get("etapa_orquestacion")=="proteccion":
            campos={"status":"error","proteccion_reintento":True,
                    "error":"La protección se interrumpió; puedes volver a analizar."}
            revision=p.get("revision_evidencias") or {}
            if revision.get("estado")=="en_curso":
                from . import auditoria_evidencias as audit
                informe=audit.informe_revision(p,revision,error="El servidor se reinició durante la revisión; los checkpoints completados se conservaron.")
                campos["revision_evidencias"]={**revision,"estado":"interrumpida","huella":audit.huella_revision(p),"completada_en":None,
                                                "informe":informe,"error":"reinicio"}
            await store.update(p["id"],**campos)
            estado=p.get("estado_calificacion")
            agente="Evaluador" if estado and not estado.get("finalizada") else "Protección"
            await orquestador._evento(p["id"],agente,"error","La revisión se interrumpió. Ningún resultado incompleto se considera aprobado.")
        elif p.get("etapa_orquestacion")=="recomendacion":
            from .agentes import recomendacion
            await store.update(p["id"],status="esperando_aprobacion",etapa_orquestacion=None,
                               recomendacion_ia={"estado":"error","huella":recomendacion.huella(p),"motivo":"La recomendación se interrumpió. Los diagnósticos siguen guardados; puedes reintentar."})
            await orquestador._evento(p["id"],"Tú","esperando","Los diagnósticos siguen disponibles.")
        elif p.get("etapa_orquestacion")=="plan":
            await store.update(p["id"],status="orquestacion",error_plan="La planificación se interrumpió; puedes reintentar.")
    sesiones_ia.limpiar_viejas()
    asyncio.create_task(conexiones.limpiar_periodico())
def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat()


def _proyecto(pid: str) -> dict:
    p = store.get_project(pid)
    if not p:
        raise HTTPException(404, "Proyecto no encontrado")
    if p.get("status") == "eliminando":
        raise HTTPException(409, "El proyecto se está eliminando.")
    return p


def _proteger_clave(p: dict, request: Request):
    c = p.get("conexion") or {}
    if c.get("proveedor") in CLIS or c.get("proveedor") in ia.llm_locales.MOTORES:
        conexiones._local(request)
        if request.headers.get("x-sesion") != c.get("sesion"):
            raise HTTPException(403, "El proyecto pertenece a otra sesión.")
    if c.get("proveedor", "").startswith("api-"):
        conexiones._local(request)
        if request.headers.get("x-sesion") != c.get("sesion"):
            raise HTTPException(403, "El proyecto pertenece a otra sesión.")
        if not ia.claves.obtener(c["sesion"], c["proveedor"][4:]):
            raise HTTPException(409, "Reconecta la clave API antes de continuar.")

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
    # HTTP readiness is not evidence that isolated execution is available.
    construccion={"disponible":False,"motivo":"Docker Linux obligatorio para construir proyectos."}
    aislamiento="Construcción bloqueada: Docker Linux no disponible."
    if sandbox.modo()=="docker":
        from . import runtime_policy
        from .runtime_multiservicio import _docker
        try:
            construccion=runtime_policy.profile(_docker,timeout=3)
            aislamiento=sandbox.descripcion()
        except (OSError,ValueError,RuntimeError):
            pass
    return {"ok": True, "ia": ia.estado(), "aislamiento": aislamiento, "construccion":construccion,"hosting": despliegue.estado(),
            "categorias": [{"id": c["id"], "nombre": c["nombre"]} for c in categorias.CATEGORIAS.values()]}


# --- Flujo del proyecto ----------------------------------------------------------------------------

@app.post("/api/projects", tags=["Proyectos"], summary="Crear un proyecto", description="""Arranca el Entrevistador. Responde `{"id"}` al instante. Límite por visitante: `OPENFORGE_PROYECTOS_POR_HORA` (429 si se pasa).""")
async def crear(body: NuevoProyecto, request: Request, tasks: BackgroundTasks):
    if body.conexion in (None, "prueba"):
        raise HTTPException(400, "Selecciona un motor de IA: API Key, CLI o LLM local.")
    if not body.modelo:
        raise HTTPException(409, "Elige un modelo antes de crear el proyecto.")
    _limitar(request)
    pid = secrets.token_urlsafe(12)
    conexion = None
    if body.conexion:
        sid = request.headers.get("x-sesion") or request.headers.get("X-Sesion")
        try:
            sid = sesiones_ia.validar_id(sid or "")
        except ValueError as exc:
            raise HTTPException(400, "Para usar una conexión de IA envía el header X-Sesion") from exc
        if body.conexion in ia.llm_locales.MOTORES:
            conexiones._local(request)
            conexion = {"proveedor": body.conexion, "sesion": sid, "modelo": body.modelo}
        elif body.conexion.startswith("api-"):
            conexiones._local(request)
            proveedor = body.conexion[4:]
            cred = ia.claves.obtener(sid, proveedor)
            if not cred:
                raise HTTPException(409, "Conecta primero tu clave API.")
            conexion = {"proveedor": body.conexion, "sesion": sid, "modelo": body.modelo, "revision": cred.revision}
        else:
            prov = conexiones._prov(body.conexion, request)
            if prov is None or not await prov.conectado(sid):
                raise HTTPException(409, "La conexión CLI no está lista.")
            modelo_cli = body.modelo
            bloqueo = await prov.bloqueo_ejecucion(sid, modelo_cli)
            if bloqueo:
                raise HTTPException(409, bloqueo)
            try:
                revision_cli = await asyncio.wait_for(prov.revision_conexion(sid),25)
            except Exception:
                revision_cli = None
            if not revision_cli:
                raise HTTPException(409, "No se pudo vincular la cuenta CLI. Vuelve a autorizar la conexión en OpenMeld.")
            conexion = {"proveedor": body.conexion, "sesion": sid, "modelo": modelo_cli, "revision": revision_cli}

    modelo_elegido = conexion.get("modelo") if conexion else None
    modelo_elegido = body.modelo or modelo_elegido
    if modelo_elegido:
        from .ia import modelos_disponibles
        try:
            await asyncio.wait_for(modelos_disponibles.validar(sid, body.conexion, modelo_elegido, revision_esperada=conexion.get("revision")), 55)
        except (ValueError, PermissionError) as exc:
            raise HTTPException(409, str(exc)) from None
        except Exception:
            raise HTTPException(409, "No se pudo confirmar el modelo seleccionado.") from None
        conexion["modelo"] = modelo_elegido

    doc = {"id": pid, "descripcion": body.descripcion, "status": "trabajando",
           "creado": _ahora(), "uso": ia.uso_nuevo(body.presupuesto_tokens), "events": [], "etapa_orquestacion":"entrevista", "reintento_entrevista":True,"spari":body.spari,"trasplante":bool(body.spari and body.trasplante)}
    if body.spari:
        from .agentes import spari
        doc["spari_revision"]=spari.REVISION
    if conexion:
        doc["conexion"] = conexion
        doc["proveedor_ia"] = body.conexion
        doc["modelo_ia"] = conexion.get("modelo")
    await store.put_project(doc)
    tasks.add_task(orquestador.entrevistar, pid)
    return {"id": pid}


@app.get("/api/projects", tags=["Proyectos"], summary="Historial privado de la sesión")
def historial(request: Request):
    conexiones._local(request)
    sid = conexiones._sid(request.headers.get("x-sesion"))
    resumenes = []
    for p in store.proyectos_sesion(sid):
        eventos = p.get("events") or []
        actualizado = (eventos[-1].get("t") if eventos else None) or p.get("creado")
        resumenes.append({
            "id": p["id"], "descripcion": p.get("descripcion", ""),
            "nombre": (p.get("requisitos") or {}).get("nombre_negocio"),
            "status": p.get("status", "error"), "actualizado": actualizado,
            "revision_requisitos": bool(p.get("revision_requisitos")),
            "puede_retomar_entrevista": orquestador.puede_retomar_entrevista(p),
        })
    # Explicit allowlist: never return sessions, credentials, prompts or full documents.
    from fastapi.responses import JSONResponse
    return JSONResponse(sorted(resumenes, key=lambda p:p["actualizado"] or "", reverse=True),
                        headers={"Cache-Control":"no-store"})


_despliegues_activos: set[str] = set()


@app.delete("/api/projects/{pid}", tags=["Proyectos"], summary="Eliminar proyecto y archivos locales")
async def eliminar(pid: str, request: Request):
    conexiones._local(request)
    sid = conexiones._sid(request.headers.get("x-sesion"))
    p = _proyecto(pid)
    if (p.get("conexion") or {}).get("sesion") != sid:
        raise HTTPException(404, "Proyecto no encontrado")
    if pid in _despliegues_activos:
        raise HTTPException(409, "Hay una operación de despliegue en curso. Intenta cuando termine.")
    try:
        await store.eliminar_proyecto(pid, sid, _despliegues_activos)
    except KeyError:
        raise HTTPException(404, "Proyecto no encontrado") from None
    except store.EliminacionOcupada as exc:
        raise HTTPException(409, str(exc)) from None
    except (OSError, ValueError, RuntimeError, httpx.HTTPError):
        raise HTTPException(503, "No se completó el borrado. Es posible que se hayan eliminado algunos archivos; el registro se conserva para reintentar.") from None
    return {"ok": True}


@app.get("/api/projects/{pid}", tags=["Proyectos"], summary="Ver un proyecto", description="""Documento completo: `status`, `events`, `preguntas`, `requisitos`, `candidatos`, `validacion`, `informe`, `uso` de tokens…""")
def ver(pid: str):
    p = _proyecto(pid)
    publico = {k: v for k, v in p.items() if k not in ("events", "conexion", "planes_previos", "proteccion_fuentes","contexto_entrevista","ajuste_pendiente","ejecucion_informe","busqueda_informe","estado_investigacion","estado_calificacion","estado_planificacion","investigaciones_previas","estado_edicion","auditoria_fuentes","proteccion_forzar","evaluaciones_piezas","revision_evidencias")}
    from .agentes import evaluador, recomendacion
    publico.pop("recomendacion_ia",None)
    if p.get("status") in ("esperando_aprobacion","orquestacion") or p.get("etapa_orquestacion")=="recomendacion":
        from .validacion import preflight
        publico["candidatos"]=[{**c,"bloqueo_seleccion":preflight.bloqueo_seleccion(c)}
                               for c in p.get("candidatos") or []]
        publico["recomendacion_ia"]=recomendacion.vista(p)
        from .agentes import ampliacion
        publico["ampliacion_disponible"]=ampliacion.alcance(p)
        publico["calificaciones_pendientes"]=[c["repo"] for c in recomendacion.sin_calificar(p)]
        disponibles=recomendacion.elegibles(p)
        publico["fuentes_admisibles_recomendacion"]=list(disponibles)
        publico["solo_complementos"]=recomendacion.roles(disponibles)["solo_complementos"]
        publico["puede_generar_recomendacion"]=bool(p.get("status")=="esperando_aprobacion" and not (p.get("plan_integracion") or {}).get("aprobado") and not (p.get("uso") or {}).get("agotado") and recomendacion.puede_generar(p))
    publico["proteccion_repetible"]=False
    publico["revalidacion_selectiva_disponible"]=False
    if p.get("requisitos_confirmados") and (p.get("proteccion_fuentes") or p.get("candidatos")):
        from . import auditoria_evidencias
        estado_revision=auditoria_evidencias.estado_revision(p)
        dictamen=auditoria_evidencias.dictamen(p)
        publico["revision_evidencias"]=auditoria_evidencias.vista_revision(p)
        if not publico["revision_evidencias"] and p.get("status")=="esperando_aprobacion" and p.get("candidatos"):
            # Proyección de proyectos antiguos sin crear una nueva fecha de verificación.
            publico["revision_evidencias"]={"estado":"pendiente","tipo":"historico",
                "informe":auditoria_evidencias.informe_revision(p,{"consumo_inicial":p.get("uso")})}
        revision_guardada=p.get("revision_evidencias") or {}
        informe_guardado=revision_guardada.get("informe") or {}
        tiene_contraste=bool(informe_guardado.get("validacion_ia") or revision_guardada.get("validacion_ia_historica"))
        en_eleccion=bool(p.get("status")=="esperando_aprobacion"
                         and not (p.get("plan_integracion") or {}).get("aprobado"))
        publico["revalidacion_selectiva_disponible"]=bool(
            en_eleccion and p.get("proteccion_fuentes")
            and estado_revision in ("desactualizada","interrumpida")
            and tiene_contraste)
        if p.get("status")=="error" and p.get("etapa_orquestacion")=="proteccion":
            publico["proteccion_reintento"]=bool(p.get("proteccion_reintento"))
        elif estado_revision in ("completada","desactualizada"):
            publico["proteccion_reintento"]=bool(
                not informe_guardado.get("validacion_ia")
                and en_eleccion)
        elif estado_revision=="en_curso":
            publico["proteccion_reintento"]=False
        else:
            publico["proteccion_reintento"]=bool(
            p.get("proteccion_reintento") or evaluador.diagnostico_pendiente(p)
                or dictamen["por_contrastar"]>0 or estado_revision=="interrumpida" or (p.get("status")=="esperando_aprobacion" and not (p.get("plan_integracion") or {}).get("aprobado")))
        publico["dictamen_evidencias"]=dictamen
    else:
        publico["proteccion_reintento"]=bool(p.get("proteccion_reintento") or evaluador.diagnostico_pendiente(p))
        publico["revision_evidencias"]=None
    if p.get("conexion"):
        publico["proveedor_ia"] = p["conexion"].get("proveedor")
        publico["roles_ia"] = {r:{"proveedor":c["proveedor"],"modelo":c["modelo"]} for r,c in p["conexion"].get("roles",{}).items()}
    return {**publico, "carpeta_disponible":bool(p.get("version_entrega") and p["status"]=="listo" and p.get("resultado_funcional")!="revision"), "events": p["events"], "entrega": p["status"]=="listo" and p.get("resultado_funcional")!="revision" and orquestador.ruta_entrega(pid).exists(),
            "puede_retomar_entrevista": orquestador.puede_retomar_entrevista(p)}


@app.post("/api/projects/{pid}/answers", tags=["Proyectos"], summary="Responder la entrevista", description="""Solo con `status = entrevista` (si no, 409). Claves = `id` de cada pregunta. Lanza Investigador y Evaluador.""")
async def responder(pid: str, body: Respuestas, request: Request, tasks: BackgroundTasks):
    p = _proyecto(pid)
    _proteger_clave(p, request)
    reanudar = orquestador.puede_retomar_entrevista(p)
    if p["status"] != "entrevista" and not reanudar:
        raise HTTPException(409, "Este proyecto no está esperando respuestas.")
    ajuste = body.ajuste.strip()
    if ajuste and (reanudar or not p.get("revision_requisitos")):
        raise HTTPException(422, "Solo puedes ajustar un borrador de requisitos.")
    if not reanudar and p.get("revision_requisitos") and not ajuste and not p.get("requisitos", {}).get("compatible_mvp", True):
        raise HTTPException(422, "Ajusta el alcance antes de confirmar la búsqueda.")
    esperadas = set() if reanudar else {q["id"] for q in p.get("preguntas") or []}
    if set(body.respuestas) != esperadas or any(not v.strip() for v in body.respuestas.values()):
        raise HTTPException(422, "Responde las preguntas actuales antes de continuar.")
    if any(len(v) > 500 for v in body.respuestas.values()):
        raise HTTPException(422, "Cada respuesta puede tener hasta 500 caracteres.")
    def iniciar(p):
        if p["status"]!="entrevista" and not orquestador.puede_retomar_entrevista(p):
            raise HTTPException(409,"La entrevista ya está en curso.")
        if reanudar != orquestador.puede_retomar_entrevista(p) or (not reanudar and set(body.respuestas)!={q["id"] for q in p.get("preguntas") or []}):
            raise HTTPException(409,"La pregunta cambió. Recarga para continuar.")
        if ajuste and not p.get("revision_requisitos"):
            raise HTTPException(409,"El borrador de requisitos cambió.")
        if p["uso"].get("agotado"):
            raise HTTPException(409,"Amplía o elimina tu presupuesto opcional para continuar.")
        # Save incoming answers before scheduling inference, including a restart.
        if not reanudar:
            anteriores=p.get("respuestas_previas") or {}
            nuevas={k:v.strip() for k,v in body.respuestas.items()}
            if nuevas:
                p["respuestas_previas"]={**anteriores,**nuevas}
                p["preguntas_previas"]=list({q["id"]:q for q in [*(p.get("preguntas_previas") or []),*(p.get("preguntas") or [])] if q["id"] in p["respuestas_previas"]}.values())
        if ajuste:p["ajuste_pendiente"]=ajuste
        p.update(status="trabajando",error=None,etapa_orquestacion="entrevista",reintento_entrevista=True)
    await _mutar_orquestacion(pid,iniciar)
    tasks.add_task(orquestador.investigar, pid, {k: v.strip() for k, v in body.respuestas.items()}, ajuste, reanudar)
    return {"ok": True}


def _dueno_orquestacion(p, request):
    conexiones._local(request)
    sid=conexiones._sid(request.headers.get("x-sesion"))
    if (p.get("conexion") or {}).get("sesion") != sid:
        raise HTTPException(404,"Proyecto no encontrado")


async def _mutar_orquestacion(pid,fn):
    try:
        return await store.mutate(pid,fn)
    except KeyError:
        raise HTTPException(404,"Proyecto no encontrado") from None


def _validar_eleccion(p, repos, *, preparar_plan=False):
    try:
        orquestacion.seleccionar(p,repos,preparar_plan=preparar_plan)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None


def _guardar_seleccion(p, repos):
    revisable=(p.get("plan_integracion") or {}).get("esquema")==2 and (p["status"]=="error" or p["status"]=="listo" and p.get("resultado_funcional")=="revision")
    if p["status"] not in ("esperando_aprobacion","orquestacion") and not revisable:
        raise HTTPException(409,"No se puede cambiar la selección en esta etapa.")
    _validar_eleccion(p,repos)
    if p["id"] in _despliegues_activos:
        raise HTTPException(409,"Hay una operación de la aplicación en curso.")
    if revisable:
        try:runtime_local.detener(p["id"])
        except (OSError,ValueError,RuntimeError):
            raise HTTPException(409,"No se pudo detener la aplicación anterior; no se cambiará el plan.") from None
    from .validacion import acceso_previa
    if acceso_previa.estricto(p):p["politica_entrega"]="e2e"
    _archivar_plan(p)
    p.update(seleccion=repos,status="esperando_aprobacion",plan_integracion=None,error_plan=None)
    if revisable:
        p.update(vista_previa=None,runtime_version=None,runtime_huella=None,aceptacion=[],resultado_funcional="revision",error=None)


@app.put("/api/projects/{pid}/budget",tags=["Proyectos"])
async def presupuesto_proyecto(pid:str,body:PresupuestoProyecto,request:Request):
    _dueno_orquestacion(_proyecto(pid),request)
    def cambiar(p):
        if p["status"]=="trabajando":raise HTTPException(409,"Espera a que termine la operación actual.")
        ia.fijar_presupuesto(p["uso"],body.tokens)
        return dict(p["uso"])
    return await _mutar_orquestacion(pid,cambiar)

@app.get("/api/projects/{pid}/execution-report",tags=["Resultados"])
def informe_ejecucion_proyecto(pid:str,request:Request,formato:str="json"):
    p=_proyecto(pid)
    _dueno_orquestacion(p,request)
    from . import informe_ejecucion
    if not informe_ejecucion.disponible(p):
        raise HTTPException(409,"El informe de ejecución estará disponible al confirmar los requisitos o al terminar/interrumpir la ejecución.")
    informe=informe_ejecucion.crear(p)
    if formato=="md":
        return Response(informe_ejecucion.markdown(informe),media_type="text/markdown; charset=utf-8",
                        headers={"Content-Disposition":f'attachment; filename="informe-openmeld-{pid[:8]}.md"',"Cache-Control":"no-store"})
    if formato!="json":raise HTTPException(422,"Formato no admitido.")
    return Response(json.dumps(informe,ensure_ascii=False),media_type="application/json",headers={"Cache-Control":"no-store"})

@app.get("/api/projects/{pid}/requirements-report",tags=["Resultados"])
def informe_requisitos(pid:str,request:Request):
    p=_proyecto(pid)
    _dueno_orquestacion(p,request)
    from .agentes import entrevistador
    if not p.get("requisitos") or (not p.get("revision_requisitos") and not p.get("requisitos_confirmados")):
        raise HTTPException(409,"Todavía no hay un informe de requisitos preparado.")
    return Response(entrevistador.informe(p),media_type="text/markdown; charset=utf-8",
                    headers={"Content-Disposition":f'attachment; filename="requisitos-{pid[:8]}.md"',"Cache-Control":"no-store"})

@app.post("/api/projects/{pid}/investigation/retry",tags=["Proyectos"])
async def reintentar_investigacion(pid:str,request:Request,tasks:BackgroundTasks):
    _dueno_orquestacion(_proyecto(pid),request)
    def iniciar(p):
        if p["status"]!="error" or p.get("etapa_orquestacion")!="investigacion" or not p.get("investigacion_reintento"):
            raise HTTPException(409,"No hay una investigación interrumpida para retomar.")
        if p["uso"].get("agotado"):raise HTTPException(409,"Amplía o elimina tu presupuesto opcional para continuar.")
        p.update(status="trabajando",investigacion_reintento=False,investigacion_detener=False,error=None)
    await _mutar_orquestacion(pid,iniciar)
    tasks.add_task(orquestador.reintentar_investigacion,pid)
    return {"ok":True}

@app.post("/api/projects/{pid}/investigation/alternatives",tags=["Proyectos"])
async def buscar_alternativas(pid:str,body:SolicitudAlternativas,request:Request,tasks:BackgroundTasks):
    """Return to research without losing the confirmed brief or audit history."""
    _dueno_orquestacion(_proyecto(pid),request)
    def iniciar(p):
        if p["status"] not in ("esperando_aprobacion","orquestacion") or not p.get("requisitos_confirmados") or (p.get("plan_integracion") or {}).get("aprobado"):
            raise HTTPException(409,"No se puede iniciar otra investigacion en esta etapa.")
        if p.get("uso",{}).get("agotado"):
            raise HTTPException(409,"El presupuesto opcional no permite continuar.")
        from .agentes import investigador
        from copy import deepcopy
        campos=("estado_investigacion","estado_calificacion","proteccion_fuentes","candidatos",
                "busqueda_informe","cobertura_spari","motivo_calificacion","seleccion","plan_integracion","estado_planificacion","recomendacion_ia")
        anterior={k:deepcopy(p.get(k)) for k in campos}
        historial=p.setdefault("investigaciones_previas",[])
        historial.append(anterior)
        # Only status and control names from server-recorded audits, not raw
        # findings or instructions from external repositories.
        feedback={}
        for revision in historial:
            for c in revision.get("candidatos") or []:
                seg=c.get("seguridad") or {}
                if not seg.get("pruebas") or seg.get("estado") not in ("pendiente","bloqueado"):
                    continue
                if not c.get("commit"):continue
                feedback[(c["repo"],c["commit"])]={
                    "repo":c["repo"],"commit":c["commit"],"estado":seg["estado"],
                    "controles":[{"nombre":x["nombre"],"estado":x["estado"]} for x in seg["pruebas"] if x.get("estado") not in ("ok","aviso")]
                }
        estado=investigador.nuevo_estado()
        estado["revision_anterior"]=list(feedback.values())
        estado["orientacion_alternativas"]=body.orientacion
        p.update(status="trabajando",etapa_orquestacion="investigacion",estado_investigacion=estado,resultado_ampliacion=None,
                 estado_calificacion=None,estado_planificacion=None,estado_edicion=None,proteccion_fuentes=[],candidatos=[],revision_evidencias=None,
                 seleccion=[],plan_integracion=None,error_plan=None,busqueda_informe=None,cobertura_spari=None,
                 recomendado=None,por_que=None,motivo_calificacion=None,recomendacion_ia=None,proteccion_reintento=False,
                 investigacion_reintento=False,investigacion_detener=False,error=None)
    await _mutar_orquestacion(pid,iniciar)
    tasks.add_task(orquestador.reintentar_investigacion,pid)
    return {"ok":True}

@app.post("/api/projects/{pid}/investigation/stop",tags=["Proyectos"])
async def detener_investigacion(pid:str,request:Request):
    _dueno_orquestacion(_proyecto(pid),request)
    def detener(p):
        if p["status"]!="trabajando" or p.get("etapa_orquestacion")!="investigacion":
            raise HTTPException(409,"No hay una investigación activa.")
        p["investigacion_detener"]=True
    await _mutar_orquestacion(pid,detener)
    return {"ok":True}

@app.post("/api/projects/{pid}/protection/retry",tags=["Proyectos"])
async def reintentar_proteccion(pid:str,request:Request,tasks:BackgroundTasks,repetir:bool=False):
    _dueno_orquestacion(_proyecto(pid),request)
    validar_solo=False
    def iniciar(p):
        nonlocal validar_solo
        from .agentes import evaluador
        from . import auditoria_evidencias as audit
        estado_revision=audit.estado_revision(p)
        revision_previa=p.get("revision_evidencias") or {}
        if repetir and p.get("status")=="esperando_aprobacion":
            raise HTTPException(409,"Eliges permite un solo contraste del informe guardado.")
        # Proyectos anteriores al cierre automático. Conservar los datos existentes.
        if (not revision_previa and p.get("status")=="esperando_aprobacion"
                and p.get("requisitos_confirmados") and p.get("candidatos")):
            revision_previa=audit.cierre_verificador(p)
            estado_revision="completada"
        informe_previo=revision_previa.get("informe") or {}
        validacion_previa=informe_previo.get("validacion_ia")
        validacion_pendiente=p.get("status")=="esperando_aprobacion" and estado_revision in ("completada","desactualizada") and not validacion_previa
        if validacion_pendiente and not repetir:
            if (p.get("status")!="esperando_aprobacion"
                    or (p.get("plan_integracion") or {}).get("aprobado")):
                raise HTTPException(409,"El informe no puede validarse en esta etapa.")
            if (p.get("uso") or {}).get("agotado"):
                raise HTTPException(409,"Ajusta tu presupuesto de IA antes de validar el informe.")
            informe_en_curso={**informe_previo,"validacion_ia":{
                "estado":"en_curso","decision":"revisar",
                "motivo":"La IA está contrastando una sola vez el informe guardado.",
                "fuentes":[]}}
            p.update(status="trabajando",etapa_orquestacion="proteccion",
                     proteccion_reintento=False,
                     revision_evidencias={**revision_previa,"informe":informe_en_curso})
            validar_solo=True
            return
        reanudar_auditoria_completa=estado_revision=="interrumpida" and revision_previa.get("tipo")=="auditoria_completa"
        forzar=repetir or reanudar_auditoria_completa
        pendiente=bool((not p.get("revision_evidencias") and p.get("status")=="esperando_aprobacion"
                        and p.get("requisitos_confirmados") and p.get("proteccion_fuentes")
                        and not (p.get("plan_integracion") or {}).get("aprobado"))
                       or p.get("proteccion_reintento") or evaluador.diagnostico_pendiente(p)
                       or audit.dictamen(p)["por_contrastar"]>0
                       or estado_revision in ("interrumpida","desactualizada"))
        # A stale report with a saved IA decision may receive a scanner-only
        # refresh. The historical IA decision is preserved and never repeated.
        if (p.get("status")=="esperando_aprobacion" and not repetir
                and estado_revision in ("completada","desactualizada")
                and (estado_revision=="completada" or not validacion_previa)):
            raise HTTPException(409,"El informe ya tiene una validacion IA vigente o no hay contraste historico que preservar.")
        if estado_revision=="en_curso":
            raise HTTPException(409,"La revisión o validación ya está en curso.")
        permitido=evaluador.diagnostico_repetible(p) if repetir else pendiente
        if (p["status"] not in ("error","esperando_aprobacion")
                or (p["status"]=="error" and p.get("etapa_orquestacion")!="proteccion")
                or (p.get("plan_integracion") or {}).get("aprobado")
                or not permitido or not p.get("proteccion_fuentes")):
            raise HTTPException(409,"No hay una verificación disponible para repetir." if repetir else "No hay una revisión pendiente para reintentar.")
        if (p.get("estado_calificacion") or {}).get("finalizada") is False and (p.get("uso") or {}).get("agotado"):
            raise HTTPException(409,"Amplía o elimina tu presupuesto opcional para continuar la calificación.")
        if str(p.get("error") or "").startswith("GitHub ha limitado las consultas") and p.get("estado_calificacion"):
            p["estado_calificacion"]["retomar_cache"]=True
        revision=audit.nueva_revision(p,repetir=forzar)
        historica_previa=validacion_previa or revision_previa.get("validacion_ia_historica")
        if historica_previa and estado_revision in ("desactualizada","interrumpida") and not repetir:
            revision["tipo"]="reanudacion_selectiva_sin_ia"
            revision["validacion_ia_historica"]=historica_previa.copy()
            revision["revision_historica_id"]=revision_previa.get("revision_historica_id") or revision_previa.get("id")
            if validacion_previa:
                p.setdefault("revision_evidencias_historicas",[]).append(revision_previa.copy())
        p.update(status="trabajando",etapa_orquestacion="proteccion",proteccion_reintento=False,
                 proteccion_forzar=forzar,error=None,resultado_ampliacion=None,revision_evidencias=revision)
    await _mutar_orquestacion(pid,iniciar)
    if validar_solo:
        tasks.add_task(orquestador.validar_informe_guardado,pid)
    else:
        tasks.add_task(orquestador.reintentar_proteccion,pid)
    return {"ok":True,"validacion_solo":validar_solo}

@app.post("/api/projects/{pid}/assembly/explore",tags=["Proyectos"])
async def explorar_piezas(pid:str,request:Request,tasks:BackgroundTasks,solo_calificar:bool=False):
    _dueno_orquestacion(_proyecto(pid),request)
    from .agentes import ampliacion, recomendacion
    def iniciar(p):
        if not ampliacion.alcance(p) or (solo_calificar and not recomendacion.sin_calificar(p)):
            raise HTTPException(409,"No hay fuentes para ampliar en este momento. Revisa la etapa y el presupuesto.")
        p.update(status="trabajando",etapa_orquestacion="recomendacion",resultado_ampliacion=None,error=None)
    await _mutar_orquestacion(pid,iniciar)
    tasks.add_task(orquestador.ampliar_ensamblaje,pid,solo_calificar=solo_calificar)
    return {"ok":True}


@app.post("/api/projects/{pid}/recommendation",tags=["Proyectos"])
async def recomendar_fuentes(pid:str,request:Request,tasks:BackgroundTasks,forzar:bool=False):
    _dueno_orquestacion(_proyecto(pid),request)
    from .agentes import recomendacion
    def iniciar(p):
        if p["status"]!="esperando_aprobacion" or (p.get("plan_integracion") or {}).get("aprobado"):
            raise HTTPException(409,"No se puede generar una recomendación en esta etapa.")
        if not forzar and recomendacion.vista(p)["estado"] in ("lista","alternativas"):
            return False
        if (p.get("uso") or {}).get("agotado"):
            raise HTTPException(409,"El presupuesto opcional no permite generar la recomendación.")
        if not (recomendacion.puede_generar(p) or (forzar and p.get("requisitos_confirmados") and (p.get("estado_calificacion") or {}).get("finalizada") and (p.get("conexion") or {}).get("proveedor") not in (None,"","prueba") and (p.get("conexion") or {}).get("modelo") and recomendacion.elegibles(p))):
            raise HTTPException(409,"Todavía no hay fuentes admisibles o conexión vinculada para recomendar.")
        p.update(status="trabajando",etapa_orquestacion="recomendacion",error=None)
        return True
    if await _mutar_orquestacion(pid,iniciar):
        tasks.add_task(orquestador.actualizar_recomendacion,pid,True) if forzar else tasks.add_task(orquestador.actualizar_recomendacion,pid)
        return {"ok":True,"iniciada":True}
    return {"ok":True,"iniciada":False}


@app.put("/api/projects/{pid}/selection", tags=["Proyectos"])
async def guardar_seleccion(pid:str,body:SeleccionRepos,request:Request):
    _dueno_orquestacion(_proyecto(pid),request)
    def seleccionar(p):
        if body.recomendacion_version:
            from .agentes import recomendacion
            if p.get("status")!="esperando_aprobacion" or (p.get("plan_integracion") or {}).get("aprobado"):
                raise HTTPException(409,"La recomendación solo puede seleccionarse antes de planificar.")
            try:recomendacion.seleccion(p,body.recomendacion_version,body.repos)
            except ValueError as exc:raise HTTPException(409,str(exc)) from None
        _guardar_seleccion(p,body.repos)
    await _mutar_orquestacion(pid,seleccionar)
    return {"ok":True}


def _archivar_plan(p):
    import copy
    if p.get("plan_integracion"):
        anteriores=p.setdefault("planes_previos",[])
        anteriores.append(copy.deepcopy(p["plan_integracion"]))
        p["planes_previos"]=anteriores[-3:]


def _iniciar_plan(p):
    if p["status"] not in ("esperando_aprobacion","orquestacion"):
        raise HTTPException(409,"Hay una operación en curso.")
    if not p.get("seleccion"):
        raise HTTPException(422,"Selecciona al menos un repositorio.")
    _validar_eleccion(p,p["seleccion"],preparar_plan=True)
    _archivar_plan(p)
    p.update(status="trabajando",plan_integracion=None,error_plan=None,etapa_orquestacion="plan",proteccion_reintento=False)


@app.post("/api/projects/{pid}/orchestration",tags=["Proyectos"])
async def abrir_orquestacion(pid:str,request:Request):
    _dueno_orquestacion(_proyecto(pid),request)
    def abrir(p):
        if p["status"]!="esperando_aprobacion" or not p.get("seleccion"):
            raise HTTPException(409,"Selecciona al menos un repositorio.")
        _validar_eleccion(p,p["seleccion"])
        p.update(status="orquestacion",plan_integracion=None,error_plan=None)
    await _mutar_orquestacion(pid,abrir)
    return {"ok":True}


@app.post("/api/projects/{pid}/plan",tags=["Proyectos"])
async def generar_plan(pid:str,body:SolicitudPlan,request:Request,tasks:BackgroundTasks):
    _dueno_orquestacion(_proyecto(pid),request)
    await _mutar_orquestacion(pid,_iniciar_plan)
    tasks.add_task(orquestacion.preparar,pid,body.ajuste,
                   {r:c.model_dump() for r,c in body.roles.items()},body.ciclos)
    return {"ok":True}


@app.post("/api/projects/{pid}/approve",tags=["Proyectos"],summary="Elegir una base y preparar el plan (compatibilidad)")
async def aprobar(pid:str,body:Eleccion,request:Request,tasks:BackgroundTasks):
    # Legacy callers must also pass the new explicit plan approval.
    _dueno_orquestacion(_proyecto(pid),request)
    def elegir(p):
        _validar_eleccion(p,[body.repo],preparar_plan=True)
        _guardar_seleccion(p,[body.repo])
        _iniciar_plan(p)
    await _mutar_orquestacion(pid,elegir)
    tasks.add_task(orquestacion.preparar,pid)
    return {"ok":True}


@app.post("/api/projects/{pid}/confirm-plan",tags=["Proyectos"])
async def confirmar_plan(pid:str,body:ConfirmacionPlan,request:Request,tasks:BackgroundTasks):
    _dueno_orquestacion(_proyecto(pid),request)
    def confirmar(p):
        plan=p.get("plan_integracion")
        if p["status"]!="orquestacion" or not plan or plan["version"]!=body.version:
            raise HTTPException(409,"El plan cambió. Revisa la versión actual.")
        if plan["bloqueos"] or not plan["componentes"]:
            raise HTTPException(422,"Resuelve las incompatibilidades antes de construir.")
        if plan.get("trasplante_version"):
            from . import trasplante
            if plan.get("trasplante_hash")!=trasplante.sello(plan):
                raise HTTPException(409,"El contrato cambio. Genera un plan nuevo.")
            plan["trasplante_aprobado"]=plan["trasplante_hash"]
        plan["aprobado"]=True
        p.update(status="trabajando",etapa_orquestacion="construccion",elegido=plan["componentes"][0]["repo"],error=None,pausa_solicitada=False,checkpoint=None,correcciones=0,estado_edicion=None)
        return p["elegido"]
    repo=await _mutar_orquestacion(pid,confirmar)
    base=str(request.base_url).rstrip("/")
    tasks.add_task(orquestador.construir,pid,repo,os.getenv("API_URL") or base or API_URL)
    return {"ok":True}


@app.post("/api/projects/{pid}/pause",tags=["Proyectos"])
async def pausar_plan(pid:str,request:Request):
    _dueno_orquestacion(_proyecto(pid),request)
    def pausar(p):
        if p["status"]!="trabajando" or p.get("etapa_orquestacion")!="construccion":
            raise HTTPException(409,"No hay construcción en curso.")
        p["pausa_solicitada"]=True
    await _mutar_orquestacion(pid,pausar)
    return {"ok":True}


_lock_retomar=asyncio.Lock()


@app.post("/api/projects/{pid}/resume",tags=["Proyectos"])
async def retomar_plan(pid:str,request:Request,tasks:BackgroundTasks):
    # Serialize cleanup and transition: two resume requests must not stop
    # the new runtime that the first one just started.
    async with _lock_retomar:
        original=_proyecto(pid)
        _dueno_orquestacion(original,request)
        plan=original.get("plan_integracion")
        if original["status"] not in ("pausado","error") or not plan or not plan.get("aprobado"):
            raise HTTPException(409,"No hay un plan aprobado por retomar.")
        limpieza=False
        if original.get("recuperacion_pendiente"):
            try:await asyncio.to_thread(runtime_local.detener,pid)
            except (OSError,ValueError,RuntimeError):
                raise HTTPException(409,"No se pudo confirmar la limpieza de Docker. No se inició otra construcción.") from None
            limpieza=True
        def retomar(p):
            plan=p.get("plan_integracion")
            if p["status"] not in ("pausado","error") or not plan or not plan.get("aprobado"):
                raise HTTPException(409,"No hay un plan aprobado por retomar.")
            if p.get("recuperacion_pendiente") and not limpieza:
                raise HTTPException(409,"Falta confirmar la limpieza de Docker.")
            if p["uso"].get("agotado"):
                raise HTTPException(409,"El presupuesto de tokens está agotado.")
            if any(h["estado"]=="bloqueada" for h in plan.get("historias",[])):
                raise HTTPException(409,"Hay tareas bloqueadas. Revisa el plan para corregir su alcance.")
            p.update(status="trabajando",pausa_solicitada=False,error=None,recuperacion_pendiente=False)
            return plan["componentes"][0]["repo"]
        repo=await _mutar_orquestacion(pid,retomar)
        tasks.add_task(orquestador.construir,pid,repo,os.getenv("API_URL") or str(request.base_url).rstrip("/") or API_URL)
        return {"ok":True}


@app.get("/api/projects/{pid}/events", tags=["Proyectos"], summary="Progreso en vivo (SSE)", description="""Un evento `data:` por cada paso de un agente y un evento `fin` cuando el proyecto deja de estar `trabajando`.""")
async def eventos(pid: str, request: Request):
    """Progreso de los agentes en vivo (Server-Sent Events)."""
    _proyecto(pid)

    async def stream():
        enviados = 0
        while not await request.is_disconnected():
            p = store.get_project(pid)
            if not p or p.get("status") == "eliminando":
                return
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


def _runtime_entregado(pid,request):
    p=_proyecto(pid)
    _dueno_orquestacion(p,request)
    plan=p.get("plan_integracion") or {}
    if p["status"]!="listo" or not p.get("runtime_version") or p["runtime_version"]!=plan.get("version") or not plan.get("runtime") or not plan.get("aprobado"):
        raise HTTPException(409,"No hay una aplicación local preparada.")
    return p,plan

@app.get("/api/projects/{pid}/runtime",tags=["Resultados"])
async def runtime_estado(pid:str,request:Request):
    p,plan=_runtime_entregado(pid,request)
    try:return await runtime_local.estado(pid,plan["version"])
    except (OSError,ValueError,RuntimeError):return {"estado":"no_disponible"}

@app.post("/api/projects/{pid}/runtime/start",tags=["Resultados"])
async def runtime_iniciar(pid:str,request:Request):
    p,plan=_runtime_entregado(pid,request)
    if pid in _despliegues_activos:raise HTTPException(409,"Ya hay una operación en curso.")
    _despliegues_activos.add(pid)
    try:
        actual=await runtime_local.estado(pid,plan["version"])
        if actual["estado"]=="activo":return actual
        if not p.get("runtime_huella"):raise ValueError("Falta huella del runtime.")
        url=await runtime_local.iniciar(pid,plan["version"],plan["runtime"]["imagen"],huella_esperada=p["runtime_huella"])
        return {"estado":"activo","url":url}
    except (OSError,ValueError,RuntimeError):
        raise HTTPException(409,"No se pudo iniciar la aplicación local; verifica Docker.") from None
    finally:_despliegues_activos.discard(pid)

@app.post("/api/projects/{pid}/runtime/stop",tags=["Resultados"])
async def runtime_detener(pid:str,request:Request):
    _runtime_entregado(pid,request)
    if pid in _despliegues_activos:raise HTTPException(409,"Ya hay una operación en curso.")
    _despliegues_activos.add(pid)
    try:
        await asyncio.to_thread(runtime_local.detener,pid)
        return {"estado":"detenido"}
    except (OSError,ValueError,RuntimeError):
        raise HTTPException(409,"No se pudo detener la aplicación local.") from None
    finally:_despliegues_activos.discard(pid)

def _carpeta_entregada(pid,request):
    p=_proyecto(pid)
    _dueno_orquestacion(p,request)
    if p["status"]!="listo" or p.get("resultado_funcional")=="revision" or not p.get("version_entrega"):
        raise HTTPException(409,"Aún no hay una carpeta definitiva entregada.")
    try:
        return entrega_local.ruta(pid,p["version_entrega"])
    except (OSError,ValueError):
        raise HTTPException(404,"La carpeta entregada no está disponible.") from None

@app.get("/api/projects/{pid}/folder",tags=["Resultados"])
def carpeta_entregada(pid:str,request:Request):
    return {"ruta":str(_carpeta_entregada(pid,request).resolve())}

@app.post("/api/projects/{pid}/folder/open",tags=["Resultados"])
def abrir_carpeta_entregada(pid:str,request:Request):
    _carpeta_entregada(pid,request)
    try:
        entrega_local.abrir(pid,_proyecto(pid)["version_entrega"])
    except (OSError,ValueError):
        raise HTTPException(409,"No se pudo abrir la carpeta en este equipo.") from None
    return {"ok":True}

@app.get("/api/projects/{pid}/entrega.zip", tags=["Resultados"], summary="Descargar el proyecto adaptado", description="""Código fuente con `OPENFORGE_REPORTE.md` y la licencia original.""")
def entrega(pid: str, request: Request):
    p = _proyecto(pid)
    _dueno_orquestacion(p,request)
    if p["status"]!="listo" or p.get("resultado_funcional")=="revision":
        raise HTTPException(409,"La entrega definitiva todavía no está disponible.")
    ruta = orquestador.ruta_entrega(pid)
    if not ruta.exists():
        raise HTTPException(404, "El proyecto todavía no está listo.")
    return FileResponse(ruta, media_type="application/zip", filename=f"openmeld-{pid[:8]}.zip",headers={"Cache-Control":"no-store"})


@app.get("/api/projects/{pid}/captura.png", tags=["Resultados"], summary="Captura de Playwright", description="""Lo que vio el navegador al abrir la tienda.""")
def captura(pid: str):
    _proyecto(pid)
    from .validacion import acceso_previa
    p=_proyecto(pid)
    if acceso_previa.estricto(p) and not acceso_previa.lista(p):
        raise HTTPException(404,"Sin captura disponible")
    ruta = orquestador.ruta_captura(pid)
    if not ruta.exists():
        raise HTTPException(404, "Sin captura")
    return FileResponse(ruta, media_type="image/png")


@app.post("/api/projects/{pid}/deploy", tags=["Resultados"], summary="Desplegar", description="""Vercel (necesita `VERCEL_TOKEN` en el servidor: si falta, 412). Render y Netlify: 501.""")
async def desplegar(pid: str, body: Despliegue, request: Request):
    p = _proyecto(pid)
    _dueno_orquestacion(p, request)
    prov = despliegue.PROVEEDORES[body.proveedor]
    if not prov.implementado:
        raise HTTPException(501, f"El conector de {prov.nombre} está en camino.")
    if not prov.conectado():
        raise HTTPException(412, f"Conecta tu cuenta de {prov.nombre} (token en el servidor) para desplegar.")
    carpeta = orquestador.ruta_despliegue(pid)
    if p["status"] != "listo" or p.get("runtime_version") or p.get("resultado_funcional")=="revision" or not (carpeta / "index.html").exists():
        raise HTTPException(409, "No hay una construcción lista para desplegar.")
    if pid in _despliegues_activos:
        raise HTTPException(409, "Ya hay una operación de despliegue en curso.")
    _despliegues_activos.add(pid)
    try:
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
    finally:
        _despliegues_activos.discard(pid)


@app.get("/api/projects/{pid}/deploy", tags=["Resultados"], summary="Estado del despliegue", description="""Consulta al proveedor y devuelve `estado` y `url`.""")
async def estado_despliegue(pid: str, request: Request):
    p = _proyecto(pid)
    _dueno_orquestacion(p, request)
    d = p.get("despliegue")
    if not d:
        raise HTTPException(404, "Sin despliegue")
    if pid in _despliegues_activos:
        raise HTTPException(409, "Ya hay una operación de despliegue en curso.")
    _despliegues_activos.add(pid)
    try:
        actual = await despliegue.PROVEEDORES[d["proveedor"]].estado(d["id"])
        await store.update(pid, despliegue={**d, **actual})
        return actual
    finally:
        _despliegues_activos.discard(pid)


@app.get("/preview/{pid}/{ruta:path}", include_in_schema=True, tags=["Resultados"], summary="Vista previa servida", description="""La aplicación construida, lista para un iframe.""")
def vista_previa(pid: str, request: Request, ruta: str = ""):
    """Sirve la aplicación construida. Rutas desconocidas → index.html (aplicaciones de una página)."""
    _proyecto(pid)
    from .validacion import acceso_previa
    p=_proyecto(pid)
    if acceso_previa.estricto(p) and not acceso_previa.lista(p) and not acceso_previa.autorizado(pid,request.headers.get(acceso_previa.HEADER)):
        raise HTTPException(404,"Sin vista previa disponible")
    raiz = orquestador.ruta_previa(pid).resolve()
    if not (raiz / "index.html").exists():
        raise HTTPException(404, "Sin vista previa")
    archivo = (raiz / ruta).resolve()
    if not archivo.is_relative_to(raiz) or not archivo.is_file():
        archivo = raiz / "index.html"
    return FileResponse(archivo, headers={
        "Content-Security-Policy": "sandbox allow-scripts; default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self' data:; connect-src 'none'; form-action 'none'; object-src 'none'; base-uri 'none'",
        "Access-Control-Allow-Origin": "*",
        "X-Content-Type-Options": "nosniff",
        "Referrer-Policy": "no-referrer",
        "Cache-Control": "no-store",
    })


# --- Herramientas sueltas (las usa también el servidor MCP) ----------------------------------------

@app.get("/api/github/search", tags=["GitHub"], summary="Buscar proyectos", description="""Búsqueda real de repositorios en GitHub.""")
async def buscar(q: str):
    repos, fallidas = await github.buscar_repos([q[:200]], por_consulta=10)
    return {"repos": repos, "fallo": bool(fallidas)}


@app.get("/api/github/repo/{owner}/{name}", tags=["GitHub"], summary="Analizar un repositorio", description="""Licencia, constructor, mantenimiento y puntaje del Evaluador.""")
async def analizar(owner: str, name: str):
    datos = await github.repo(f"{owner}/{name}")
    if not datos:
        raise HTTPException(404, "Repositorio no encontrado")
    cat = categorias.CATEGORIAS["general"]
    from .agentes import evaluador

    return (await evaluador.evaluar([datos], {}, cat, usar_modelo=False))["candidatos"][0]


@app.get("/api/github/license/{owner}/{name}", tags=["GitHub"], summary="Consultar licencia", description="""Licencia y obligaciones de la base, sin clasificar el propósito del usuario.""")
async def licencia(owner: str, name: str):
    datos = await github.repo(f"{owner}/{name}")
    if not datos:
        raise HTTPException(404, "Repositorio no encontrado")
    return {"repo": datos["repo"], **licencias.revisar({"licencia": datos["licencia"]})}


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
