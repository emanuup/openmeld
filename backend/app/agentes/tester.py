"""Agente Tester: interpreta los resultados de las herramientas y propone correcciones.

El veredicto sale de los resultados (reglas); el modelo solo los explica y sugiere qué hacer.
"""
from typing import Literal

from pydantic import BaseModel, Field

from .. import ia


class Problema(BaseModel):
    gravedad: Literal["alta", "media", "baja"]
    problema: str
    correccion: str = Field(description="qué hacer para resolverlo, en una frase")


class Informe(BaseModel):
    resumen: str = Field(description="2 frases para el dueño del negocio")
    problemas: list[Problema]


def veredicto(resultados: list[dict]) -> str:
    criticos = {"instalacion", "build", "humo", "licencia", "pila", "integracion"}
    if any(r["estado"] == "fallo" and r["id"] in criticos for r in resultados):
        return "no_funciona"
    if any(r["estado"] in ("fallo", "aviso") for r in resultados):
        return "funciona_con_avisos"
    return "funciona"


def _respaldo(resultados: list[dict], v: str) -> Informe:
    problemas = []
    for r in resultados:
        if r["estado"] == "fallo":
            problemas.append(Problema(gravedad="alta", problema=f"{r['nombre']}: {r['detalle']}",
                                      correccion="Revisar el registro de esta herramienta y corregir antes de desplegar."))
        elif r["estado"] == "aviso":
            problemas.append(Problema(gravedad="media", problema=f"{r['nombre']}: {r['detalle']}",
                                      correccion="Actualizar las dependencias señaladas (npm audit fix) o revisar el código marcado."
                                      if r["id"] == "npm_audit" else "Revisar y corregir lo que reporta la herramienta."))
    omitidas = [r["herramienta"] for r in resultados if r["estado"] == "omitida"]
    textos = {"funciona": "La aplicación se instaló, se construyó y la vista previa abre.",
              "funciona_con_avisos": "La aplicación funciona, pero hay avisos que conviene atender antes de publicarla.",
              "no_funciona": "La aplicación todavía no funciona: hay fallos que impiden construirla o abrirla."}
    return Informe(resumen=textos[v] + (f" No se ejecutaron: {', '.join(omitidas)}." if omitidas else ""),
                   problemas=problemas)


async def interpretar(resultados: list[dict], adaptacion: dict) -> tuple[Informe, str, bool]:
    v = veredicto(resultados)
    lineas = "\n".join(f"- [{r['estado']}] {r['nombre']} ({r['herramienta']}): {r['detalle']}" for r in resultados)
    try:
        informe = await ia.estructurado(
            "pruebas", "Eres el Tester de OpenMeld. Explicas resultados de herramientas sin exagerar ni inventar. "
            "Habla de la aplicación y distingue la apertura técnica de las funciones comprobadas: "
                       "una herramienta «omitida» no se ejecutó y no cuenta como superada. No certifiques requisitos de negocio, seguridad absoluta ni funciones que no aparecen en las pruebas. Tus recomendaciones son orientativas y no cambian el veredicto por reglas.",
            f"Resultados:\n{lineas}\n\nCambios del Adaptador: {len([c for c in adaptacion['cambios'] if c['aplicado']])} "
            f"aplicados.\nVeredicto por reglas: {v}.\nExplica y propone correcciones concretas.",
            Informe, max_tokens=1500)
        return informe, v, True
    except ia.IANoDisponible:
        return _respaldo(resultados, v), v, False
