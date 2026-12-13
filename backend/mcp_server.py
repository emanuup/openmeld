"""Servidor MCP de OpenForge: deja que un agente de Deska (o cualquier cliente MCP) use OpenForge.

Es una capa delgada sobre la API HTTP: todo lo que hace pasa por las mismas reglas (licencias,
límites, aislamiento). Configura OPENFORGE_API con la URL del backend.

    python mcp_server.py                     # stdio (clientes locales)
    python mcp_server.py streamable-http     # HTTP en http://localhost:8001/mcp
"""
import os
import sys

import httpx
from mcp.server.mcpserver import MCPServer

API = os.getenv("OPENFORGE_API", "http://127.0.0.1:8000").rstrip("/")

servidor = MCPServer(
    "openforge",
    instructions=(
        "OpenForge convierte proyectos open source completos en aplicaciones personalizadas. Flujo: "
        "iniciar_construccion → responder_entrevista → (elegir con aprobar_repositorio) → consultar_estado "
        "hasta 'listo' → obtener_resultado_pruebas. Nunca afirmes que una prueba 'omitida' pasó."
    ),
)


def _llamar(metodo: str, ruta: str, **kw) -> dict:
    with httpx.Client(base_url=API, timeout=60) as c:
        r = c.request(metodo, ruta, **kw)
    if r.status_code >= 400:
        return {"error": r.status_code, "detalle": r.json().get("detail") if r.headers.get("content-type", "").startswith("application/json") else r.text}
    return r.json()


@servidor.tool()
def buscar_proyectos(consulta: str) -> dict:
    """Busca repositorios en GitHub (búsqueda real). Ej.: 'ecommerce react vite stars:>=20'."""
    return _llamar("GET", "/api/github/search", params={"q": consulta})


@servidor.tool()
def analizar_repositorio(repo: str) -> dict:
    """Evalúa un repositorio 'owner/nombre': licencia, si se puede construir, mantenimiento, tamaño y riesgos."""
    return _llamar("GET", f"/api/github/repo/{repo}")


@servidor.tool()
def consultar_licencia(repo: str) -> dict:
    """Licencia de un repositorio y sus obligaciones."""
    return _llamar("GET", f"/api/github/license/{repo}")


@servidor.tool()
def iniciar_construccion(descripcion: str, conexion: str, modelo: str, sesion: str) -> dict:
    """Crea un proyecto a partir de la idea con un motor y modelo ya autorizados para la sesión. Devuelve el id; luego consulta el estado
    para ver las preguntas del Entrevistador."""
    return _llamar("POST", "/api/projects", json={"descripcion": descripcion, "conexion": conexion, "modelo": modelo}, headers={"X-Sesion": sesion})


@servidor.tool()
def responder_entrevista(id: str, respuestas: dict[str, str]) -> dict:
    """Responde las preguntas del Entrevistador ({id_pregunta: respuesta}). Arranca la búsqueda y evaluación."""
    return _llamar("POST", f"/api/projects/{id}/answers", json={"respuestas": respuestas})


@servidor.tool()
def aprobar_repositorio(id: str, repo: str) -> dict:
    """Elige el repositorio base entre los candidatos evaluados (requiere aprobación del usuario)."""
    return _llamar("POST", f"/api/projects/{id}/approve", json={"repo": repo})


@servidor.tool()
def consultar_estado(id: str) -> dict:
    """Estado del proyecto: entrevista, trabajando, esperando_aprobacion, listo o error, con el último paso de cada agente."""
    p = _llamar("GET", f"/api/projects/{id}")
    if "error" in p:
        return p
    ultimos = {}
    for e in p["events"]:
        ultimos[e["agente"]] = e["mensaje"]
    return {"status": p["status"], "agentes": ultimos, "preguntas": p.get("preguntas"),
            "recomendado": p.get("recomendado"), "por_que": p.get("por_que"),
            "candidatos": [{k: c[k] for k in ("repo", "puntos", "licencia", "excluido", "razon_exclusion")}
                           for c in p.get("candidatos") or []],
            "vista_previa": f"{API}{p['vista_previa']}" if p.get("vista_previa") else None,
            "error": p.get("error")}


@servidor.tool()
def obtener_resultado_pruebas(id: str) -> dict:
    """Informe de validación: cada herramienta (ok / aviso / fallo / omitida), el veredicto y las correcciones
    propuestas por el Tester, y el enlace de descarga del proyecto."""
    r = _llamar("GET", f"/api/projects/{id}/report")
    if "error" not in r:
        r["descarga"] = f"{API}/api/projects/{id}/entrega.zip"
    return r


if __name__ == "__main__":
    transporte = sys.argv[1] if len(sys.argv) > 1 else "stdio"
    if transporte == "stdio":
        servidor.run("stdio")
    else:
        servidor.run(transporte, port=int(os.getenv("OPENFORGE_MCP_PORT", "8001")))
