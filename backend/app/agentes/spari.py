"""OpenMeld adaptation of SPARI (Apache-2.0), pinned source revision below."""
from typing import Literal
from pydantic import BaseModel, Field

REVISION = "35c56e26e2f518678c4b98947c716449949cd5b7"
REUTILIZA = {"ADOPT", "ADAPT", "COMPOSE", "REFERENCE"}
INVESTIGACION = """\nSPARI: antes de buscar define capacidad literal confirmada, pregunta_decision y condicion_cierre. Reutiliza evidencia anterior, busca componentes y alternativas, no solo aplicaciones completas. En clasificar, asigna capacidades_encontradas literales del listado recibido; si es pertinente indica al menos una. Finaliza explicando cobertura y carencias; una coincidencia estatica es solo un indicio. Una cuota o error no prueba ausencia de alternativas. Sin cuotas artificiales."""
EVALUACION = """\nSPARI: registra decisiones_reuso por capacidad confirmada. ADOPT, ADAPT, COMPOSE, REFERENCE necesitan referencias reales de cada fuente; COMPOSE requiere varias fuentes. BUILD requiere evidencia de alternativas y delta_propio justificado; si falta evidencia usa BLOCKED. No son permisos ni pruebas funcionales."""
PLANIFICACION = """\nSPARI: registra referencias_reuso de lecturas P reales de todas las fuentes de cada criterio. Si hay registro_avance, reutiliza sus referencias verificadas y recupera solo los fragmentos necesarios; no confundas busquedas equivalentes con nueva evidencia. Para cambios justifica delta_propio, el minimo codigo completo que falta. Revisa las decisiones orientativas segun evidencia actual y fuentes seleccionadas. Declara pendientes, no amplias permisos."""
EJECUCION = """\nSPARI: inspecciona codigo vigente y fuentes aprobadas antes de escribir; usa el delta propio aprobado como guia y realiza el menor cambio completo. Si no basta el alcance, declara bloqueo."""
DIAGNOSTICO = """\nSPARI: identifica el primer fallo concreto, entrada/ruta ejecutada y evidencia que conecta el fallo con la historia. Si atribuyes una historia, devuelve control (id real fallido) y evidencia_literal (fragmento exacto del detalle observado); si no basta, historia nula. Repite el mismo control real; no cambies pruebas."""

REVISION_CAMBIO = """\nSPARI: revisa si el cambio satisface el criterio y el delta propio aprobado; exige atribucion cuando reutiliza codigo de una fuente complementaria. Si hay trabajo innecesario o sin evidencia, solicita cambios. No confundas revision con prueba funcional."""

def capacidades(req):
    return list(dict.fromkeys(x for x in [*(req.get("criterios_aceptacion") or []), *(req.get("funcionalidades") or [])] if isinstance(x,str) and x.strip()))

class DecisionReuso(BaseModel):
    capacidad: str = Field(min_length=1)
    decision: Literal["ADOPT","ADAPT","COMPOSE","REFERENCE","REJECT","BUILD","BLOCKED"]
    motivo: str = Field(min_length=1)
    repos: list[str] = Field(default_factory=list)
    referencias: list[str] = Field(default_factory=list)
    delta_propio: str = ""

def validar(decisiones, capacidades_validas, repos, evidencias, commits, candidato):
    vistas=set()
    for d in decisiones:
        if d.capacidad not in capacidades_validas or d.capacidad in vistas or not d.motivo.strip():
            raise ValueError("Capacidad desconocida, duplicada o sin motivo.")
        vistas.add(d.capacidad)
        if len(set(d.repos))!=len(d.repos) or set(d.repos)-repos.keys() or (d.repos and candidato not in d.repos):
            raise ValueError("Fuentes desconocidas o ajenas al candidato.")
        if len(set(d.referencias))!=len(d.referencias):
            raise ValueError("Referencias duplicadas.")
        respaldos=set()
        for ref in d.referencias:
            e=evidencias.get(ref)
            if not e or e["repo"] not in d.repos or not commits.get(e["repo"]) or e["commit"]!=commits[e["repo"]]:
                raise ValueError("Evidencia no observada en el commit declarado.")
            respaldos.add(e["repo"])
        if d.decision in REUTILIZA or d.decision=="BUILD":
            if not d.repos or respaldos!=set(d.repos):
                raise ValueError("Cada fuente requiere evidencia observada.")
        if d.decision=="COMPOSE" and len(d.repos)<2:
            raise ValueError("COMPOSE necesita varias fuentes.")
        if d.decision=="BUILD" and not d.delta_propio.strip():
            raise ValueError("BUILD requiere justificar el delta propio.")
