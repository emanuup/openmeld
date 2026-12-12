"""Orquestador: coordina a los agentes en tres fases, con el usuario decidiendo entre ellas.

1. entrevistar  · Entrevistador hace preguntas            → status «entrevista» (el usuario responde)
2. investigar   · Entrevistador escribe los requisitos,
                  Investigador busca en GitHub, Evaluador compara → «esperando_aprobacion» (el usuario elige la base)
3. construir    · Adaptador modifica una copia del repo, el motor de validación la instala, construye y
                  revisa, y el Tester interpreta → «listo», con vista previa, informe y .zip

Si la construcción falla después de los cambios del modelo, el Tester los revierte y reconstruye con
cambios por reglas (gestión de correcciones). Todo el uso de IA cuenta contra el tope del proyecto.
"""
import io
import shutil
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from . import categorias, ia, store
from .agentes import adaptador, entrevistador, evaluador, investigador, tester
from .herramientas import github
from .validacion import motor, sandbox

DATOS = store.DATA_FILE.parent
TRABAJO, PREVIAS, ENTREGAS = DATOS / "trabajo", DATOS / "previas", DATOS / "entregas"


def ruta_entrega(pid: str) -> Path:
    return ENTREGAS / f"{pid}.zip"


def ruta_despliegue(pid: str) -> Path:
    return DATOS / "despliegues" / pid


def ruta_captura(pid: str) -> Path:
    return DATOS / "capturas" / f"{pid}.png"


def ruta_previa(pid: str) -> Path:
    return PREVIAS / pid


def _ahora() -> str:
    return datetime.now(timezone.utc).isoformat()


async def _evento(pid: str, agente: str, estado: str, mensaje: str, datos: dict | None = None) -> None:
    await store.add_event(pid, {"t": _ahora(), "agente": agente, "estado": estado, "mensaje": mensaje, "datos": datos})


async def _fallo(pid: str, agente: str, exc: Exception) -> None:
    await _evento(pid, agente, "error", str(exc) or exc.__class__.__name__)
    await store.update(pid, status="error", error=str(exc))


def _prueba(con_modelo: bool) -> str:
    return "" if con_modelo else " (sin modelo: respaldo por reglas)"


async def entrevistar(pid: str) -> None:
    p = store.get_project(pid)
    uso = p["uso"]
    try:
        with ia.conexion(p.get("conexion")), ia.presupuesto(uso):
            await _evento(pid, "Entrevistador", "trabajando", "Leyendo lo que necesitas…")
            cat = categorias.elegir(p["descripcion"])
            if cat is None:
                sabe = "; ".join(c["que_arma"] for c in categorias.CATEGORIAS.values())
                raise ValueError(f"Por ahora OpenForge arma: {sabe}. Cuéntanos qué vendes y lo armamos.")
            ent, con_modelo = await entrevistador.entrevistar(p["descripcion"], cat)
            await _evento(pid, "Entrevistador", "pregunta", ent.resumen + _prueba(con_modelo),
                          {"preguntas": [q.model_dump() for q in ent.preguntas]})
        await store.update(pid, status="entrevista", categoria=cat["id"], uso=uso,
                           preguntas=[q.model_dump() for q in ent.preguntas])
    except Exception as exc:  # noqa: BLE001 — cualquier fallo se muestra al usuario
        await _fallo(pid, "Entrevistador", exc)


async def investigar(pid: str, respuestas: dict[str, str]) -> None:
    p = store.get_project(pid)
    cat, uso = categorias.CATEGORIAS[p["categoria"]], p["uso"]
    agente = "Entrevistador"
    try:
        with ia.conexion(p.get("conexion")), ia.presupuesto(uso):
            # Las respuestas de la primera ronda se suman a las de seguimiento.
            respuestas = {**(p.get("respuestas_previas") or {}), **respuestas}
            if (p.get("ronda") or 1) < 2:
                await _evento(pid, agente, "trabajando", "Revisando si falta algún dato…")
                seg, con_modelo = await entrevistador.seguimiento(p["descripcion"], respuestas,
                                                                  p.get("preguntas") or [], cat)
                nuevas = [q for q in seg.preguntas if q.id not in respuestas][:4]
                if not seg.suficiente and nuevas:
                    preguntas = [q.model_dump() for q in nuevas]
                    await _evento(pid, agente, "pregunta", seg.resumen + _prueba(con_modelo), {"preguntas": preguntas})
                    await store.update(pid, status="entrevista", ronda=2, uso=uso, preguntas=preguntas,
                                       respuestas_previas=respuestas,
                                       preguntas_previas=(p.get("preguntas") or []))
                    return
            await _evento(pid, agente, "trabajando", "Convirtiendo tus respuestas en requisitos…")
            req, con_modelo = await entrevistador.requisitos(p["descripcion"], respuestas, cat)
            req = req.model_dump()
            await _evento(pid, agente, "listo", f"Requisitos de «{req['nombre_negocio']}» listos{_prueba(con_modelo)}",
                          {"requisitos": req})

            agente = "Investigador"
            await _evento(pid, agente, "trabajando", "Buscando proyectos completos en GitHub…")
            inv = await investigador.investigar(req, cat)
            if not inv["repos"]:
                raise ValueError("GitHub no devolvió proyectos (¿sin red o límite de consultas?).")
            await _evento(pid, agente, "listo",
                          f"{len(inv['repos'])} proyectos encontrados con {len(inv['consultas'])} búsquedas reales"
                          + (f" ({len(inv['fallidas'])} fallaron)" if inv["fallidas"] else "") + _prueba(inv["con_modelo"]),
                          {"consultas": inv["consultas"]})

            agente = "Evaluador"
            await _evento(pid, agente, "trabajando", "Comparando licencia, mantenimiento, tecnología y riesgos…")
            ev = await evaluador.evaluar(inv["repos"], req, cat, p["modo"])
            aptos = [c for c in ev["candidatos"] if not c["excluido"]]
            if not aptos:
                raise ValueError("Ningún candidato cumple licencia y construcción. Prueba con otra descripción.")
            await _evento(pid, agente, "listo",
                          f"{len(aptos)} de {len(ev['candidatos'])} se pueden usar. Recomiendo {ev['recomendado']}"
                          + _prueba(ev["con_modelo"]), {"por_que": ev["por_que"]})
        await _evento(pid, "Tú", "esperando", "Elige qué proyecto adaptar")
        await store.update(pid, status="esperando_aprobacion", respuestas=respuestas, requisitos=req, uso=uso,
                           candidatos=ev["candidatos"], recomendado=ev["recomendado"], por_que=ev["por_que"])
    except Exception as exc:  # noqa: BLE001
        await _fallo(pid, agente, exc)


def _empaquetar(repo: Path, reporte: str) -> bytes:
    buf = io.BytesIO()
    fuera = {"node_modules", "dist", "build", "out", ".git", "dist-openforge"}
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in repo.rglob("*"):
            rel = f.relative_to(repo)
            if f.is_file() and not (set(rel.parts) & fuera):
                z.write(f, Path(repo.name) / rel)
        z.writestr(f"{repo.name}/OPENFORGE_REPORTE.md", reporte)
    return buf.getvalue()


def _reporte(p: dict, base: dict, adapt: dict, resultados: list[dict], informe: dict, v: str) -> str:
    req = p["requisitos"]
    filas = "\n".join(f"| {r['nombre']} | {r['herramienta']} | {r['estado']} | {r['detalle']} |" for r in resultados)
    cambios = "\n".join(f"- `{c['archivo']}`: {c['motivo']}" + ("" if c["aplicado"] else f" — descartado: {c['razon']}")
                        for c in adapt["cambios"] + adapt["vista_previa"])
    return f"""# {req['nombre_negocio']} · hecho con OpenForge AI

## Base open source
- Proyecto: [{base['repo']}]({base['url']}) · licencia **{base['licencia']}** (se conserva su archivo de licencia).
- {base['estrellas']} estrellas · último cambio {base['ultimo_cambio']}.

## Cambios del Adaptador
{cambios or '- (sin cambios)'}

## Validación ({sandbox.descripcion()})
| Comprobación | Herramienta | Estado | Detalle |
|---|---|---|---|
{filas}

**Veredicto:** {v}. {informe['resumen']}

Fuera de este MVP: {', '.join(req.get('fuera_de_alcance', [])) or '—'}.
"""


async def construir(pid: str, repo: str, api_url: str) -> None:
    p = store.get_project(pid)
    cat, uso, req = categorias.CATEGORIAS[p["categoria"]], p["uso"], p["requisitos"]
    base = next(c for c in p["candidatos"] if c["repo"] == repo)
    carpeta = TRABAJO / pid / "repo"
    agente = "Adaptador"
    try:
        with ia.conexion(p.get("conexion")), ia.presupuesto(uso):
            await _evento(pid, agente, "trabajando", f"Descargando {repo} y adaptándolo a {req['nombre_negocio']}…")
            zip_original = await github.descargar(repo, base["rama"])
            adapt = await adaptador.adaptar(zip_original, req, cat, carpeta, base["constructor"])
            hechos = [c for c in adapt["cambios"] if c["aplicado"]]
            await _evento(pid, agente, "listo",
                          f"{len(hechos)} cambios aplicados en {len({c['archivo'] for c in hechos})} archivos"
                          f" ({len(adapt['cambios']) - len(hechos)} descartados por seguridad o por no aplicar)"
                          + _prueba(adapt["con_modelo"]), {"resumen": adapt["resumen"]})

            agente = "Validación"
            base_url = f"/preview/{pid}/"
            await _evento(pid, agente, "trabajando", f"Instalando y construyendo en {sandbox.descripcion()}…")
            resultados = await motor.validar(carpeta, base_url, ruta_previa(pid), api_url.rstrip("/") + base_url,
                                              req["nombre_negocio"], ruta_captura(pid), ruta_despliegue(pid))
            await _evento(pid, agente, "listo",
                          f"{sum(r['estado'] == 'ok' for r in resultados)} bien, "
                          f"{sum(r['estado'] in ('aviso', 'fallo') for r in resultados)} con avisos o fallos, "
                          f"{sum(r['estado'] == 'omitida' for r in resultados)} omitidas")

            agente = "Tester"
            await _evento(pid, agente, "trabajando", "Interpretando los resultados…")
            if tester.veredicto(resultados) == "no_funciona" and adapt["con_modelo"] and hechos:
                await _evento(pid, agente, "trabajando",
                              "Falló después de los cambios del modelo: los revierto y reconstruyo solo con reglas…")
                adapt = await adaptador.adaptar(zip_original, req, cat, carpeta, base["constructor"], solo_reglas=True)
                resultados = await motor.validar(carpeta, base_url, ruta_previa(pid), api_url.rstrip("/") + base_url,
                                              req["nombre_negocio"], ruta_captura(pid), ruta_despliegue(pid))
                adapt["corregido"] = True
            informe, v, con_modelo = await tester.interpretar(resultados, adapt)
            informe = informe.model_dump()
            await _evento(pid, agente, "listo", informe["resumen"] + _prueba(con_modelo), {"veredicto": v})

        ENTREGAS.mkdir(parents=True, exist_ok=True)
        ruta_entrega(pid).write_bytes(_empaquetar(carpeta, _reporte(p, base, adapt, resultados, informe, v)))
        shutil.rmtree(carpeta / "node_modules", ignore_errors=True)  # libera disco; el .zip ya está
        await store.update(pid, status="listo", base=repo, adaptacion=adapt, validacion=resultados, informe=informe,
                           veredicto=v, uso=uso, aislamiento=sandbox.descripcion(),
                           vista_previa=base_url if (ruta_previa(pid) / "index.html").exists() else None,
                           captura=ruta_captura(pid).exists())
    except Exception as exc:  # noqa: BLE001
        await _fallo(pid, agente, exc)
