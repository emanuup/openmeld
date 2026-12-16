"""Regression of the actual Antigravity response envelope across agent wire schemas.

Only the subprocess is simulated. The actual adapter, its settings, schema file,
response parsing and Pydantic validation are exercised. No external requests,
project writes, or account access. These are transport tests, not full stage QA.
"""
import asyncio
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pydantic import ValidationError
from app.ia import sesiones
from app.ia.proveedores.antigravity_local import AntigravityLocal
from app.ia.proveedores.base import ErrorEjecucionCLI
from app.agentes import (
    entrevistador as e, investigador as inv, calificacion as cal,
    planificador as plan, constructor_workspace_v2 as ctor,
    construccion_autonoma as ca, tester_e2e as te, tester_autonomo as ta,
)
from app.orquestacion_v2 import Revision

MODEL = "gemini-4-hydrogen-medium"
SID = "qa_transport_stages_123456789"
PREGUNTA = {"id": "objetivo", "pregunta": "¿Qué necesitas guardar?", "ejemplo": "Libros"}
DYNAMIC = plan.schema_workspace(
    {"P1": {"repo": "demo/base", "editable": True}},
    "demo/base", ["Guardar libros"], ["demo/base"],
)
FIXTURES = [
    ("1 entrevista", e.Entrevista, {"resumen": "Catálogo de libros", "preguntas": [PREGUNTA]}),
    ("1 seguimiento", e.Seguimiento, {"suficiente": False, "resumen": "Falta un dato", "preguntas": [PREGUNTA]}),
    ("1 contexto", e.ContextoResumido, {"turnos": [{"id": "objetivo", "acuerdos": "Guardar libros"}]}),
    ("1 requisitos", e.Requisitos, {"nombre_negocio": "Libros", "tipo": "Catálogo", "productos": [], "publico": "Lector", "colores": [], "tono": "Claro", "idioma": "es", "funcionalidades": ["Guardar libros"], "textos": {"eslogan": "Libros", "titular_portada": "Catálogo", "subtitulo_portada": "Organiza libros", "boton_portada": "Añadir"}, "fuera_de_alcance": []}),
    ("2 investigacion", inv.TurnoIA, {"accion": "lote", "operaciones": [{"accion": "buscar", "consulta": "book catalog"}]}),
    ("3 evaluacion", cal.TurnoIA, {"accion": "lote", "operaciones": [{"accion": "calificar", "repo": "demo/base", "valoracion": {"puntos": 80, "cobertura": "Catálogo", "calidad_arquitectura": "Clara", "reutilizacion": "CRUD", "esfuerzo_adaptacion": "Bajo", "compatibilidad": "Web", "licencias": "Revisar"}}]}),
    ("6 coordinacion", plan.Coordinacion, {"resumen": "Orden de trabajo"}),
    ("6 plan original", plan.Decision, {"accion": "finalizar", "resumen": "Plan"}),
    ("6 trasplante", plan.DecisionTrasplante, {"accion": "finalizar", "resumen": "Plan"}),
    ("6 workspace", plan.DecisionWorkspace, {"accion": "finalizar", "resumen": "Plan"}),
    ("6 workspace dinamico", DYNAMIC, {"accion": "definir", "cobertura": {"requisito": "Guardar libros", "repos": ["demo/base"], "enfoque": "Persistencia", "subtareas": [{"enfoque": "Adaptar formulario", "referencias": ["P1"]}]}}),
    ("7 constructor v2", ctor.Accion, {"accion": "leer", "archivo": "src/App.jsx"}),
    ("7 revision", Revision, {"decision": "aprobar", "evidencia": "Fixture de transporte"}),
    ("7 diagnostico", ca.Diagnostico, {"motivo": "Comprobar el formulario"}),
    ("7 lote", ca.LoteHistoria, {"decision": "cambiar", "motivo": "Adaptar", "cambios": [{"archivo": "src/App.jsx", "reemplazar": "fixture", "motivo": "Prueba"}]}),
    ("7 constructor anterior", ca.Accion, {"accion": "leer", "archivo": "src/App.jsx"}),
    ("8 plan E2E", te.PlanPruebas, {"accion": "planificar", "escenarios": [{"id": "guardar", "objetivo": "Guardar un libro", "resultado": "Visible", "modo": "flujo"}]}),
    ("8 generacion E2E", te.Generacion, {"casos": [{"escenario": "guardar", "pasos": []}]}),
    ("8 cobertura", te.Cobertura, {"suficiente": True, "escenarios_cubiertos": ["guardar"], "motivo": "Fixture"}),
    ("8 decision", ta.Decision, {"accion": "observar"}),
    ("8 revision", ta.RevisionHallazgo, {"pertinente": True, "motivo": "Fixture"}),
]

async def main():
    with tempfile.TemporaryDirectory() as d, patch.object(sesiones, "RAIZ", Path(d)):
        p = AntigravityLocal()
        for name, schema, data in FIXTURES:
            expected = schema.model_validate(data)
            envelope = {"status": "SUCCESS",
                        "response": "Analizando el contexto...\nEsta respuesta narrativa no es JSON.",
                        "structured_output": data, "json_schema": schema.model_json_schema(),
                        "usage": {"input_tokens": 100, "output_tokens": 8, "thinking_tokens": 2}}
            async def spawn(*argv, **kwargs):
                assert argv[argv.index("--model")+1] == MODEL
                assert json.loads(Path(argv[argv.index("--json-schema")+1]).read_text(encoding="utf-8")) == schema.model_json_schema()
                assert "--sandbox" in argv and "--dangerously-skip-permissions" not in argv
                class Proc:
                    returncode = 0
                    async def communicate(self):
                        return json.dumps(envelope, ensure_ascii=False).encode("utf-8"), b""
                return Proc()
            with patch.object(p, "binario", return_value="agy.exe"), patch("asyncio.create_subprocess_exec", side_effect=spawn):
                argv, _ = p.comando("sistema de prueba", "mensaje de prueba", schema, 512, modelo=MODEL)
                obj, entrada, salida = await p._inferir(SID, argv, schema)
                assert obj.model_dump() == expected.model_dump(), name
                assert (entrada, salida) == (100, 10), name
            # The authoritative result cannot be rescued by a plausible free-text
            # response if structured_output fails actual schema validation.
            invalid = dict(envelope, structured_output={}, response=json.dumps(data))
            try:
                p.extraer(json.dumps(invalid), schema)
            except (ValidationError, ErrorEjecucionCLI):
                pass
            else:
                raise AssertionError(f"{name}: invalid authoritative result accepted")
            print(f"PASS {name}: {schema.__name__}", flush=True)
        print(f"PASS {len(FIXTURES)} agent schema contracts; no inference quota consumed", flush=True)

if __name__ == "__main__":
    asyncio.run(main())
