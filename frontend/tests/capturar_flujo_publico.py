"""Regenerate public screenshots from current React pages using synthetic project data.
No backend writes, inference, real repository checks, or personal project data.
"""
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE = "http://localhost:5173"
OUT = Path(__file__).resolve().parents[1] / "public" / "shots"
PID = "demo-visual"
USO = {"entrada": 0, "salida": 0, "llamadas": 0, "tope": None, "agotado": False}

def evento(agente, estado, mensaje, datos=None):
    return {"agente": agente, "estado": estado, "mensaje": mensaje, "t": "2026-12-13T15:00:00", "datos": datos}

def candidato(nombre, descripcion, puntos):
    return {
        "repo": "ejemplo/" + nombre, "url": "https://github.com/example/" + nombre,
        "descripcion": descripcion, "estrellas": 0, "licencia": "MIT",
        "licencia_veredicto": "aprobada", "ultimo_cambio": "2026-12-01",
        "constructor": "Vite", "stack": ["React", "TypeScript"], "riesgos": [],
        "criterios": [{"nombre": "Licencia", "ok": True, "detalle": "Conservar avisos de licencia."}],
        "puntos": puntos, "excluido": False, "verificada": False,
        "recomendado": True, "sugerida": True, "pertinente": True,
        "seguridad": {"estado": "sin_hallazgos", "pruebas": []},
        "calificacion": {"estado":"evaluada", "puntos": puntos, "cobertura":"Tablero de tareas",
            "calidad_arquitectura":"Interfaz modular", "reutilizacion":"Componentes reutilizables",
            "esfuerzo_adaptacion":"Por comprobar", "compatibilidad":"Vite", "licencias":"MIT",
            "priorizar":True,"complementos":[]}
    }

def capture(page, filename):
    page.evaluate("document.fonts.ready")
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    page.screenshot(path=str(OUT / filename), type="jpeg", quality=92, animations="disabled")
    print(filename, (OUT / filename).stat().st_size, "bytes")

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=1.5, reduced_motion="reduce")
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route("**/api/**", lambda r: r.abort())
    state = {"id": PID, "descripcion":"Quiero organizar las tareas de mi equipo.", "status":"entrevista",
             "events":[evento("Entrevistador","pregunta","Aclaremos las funciones de tu tablero.")],
             "uso": USO, "entrega": False, "ronda":2,
             "preguntas":[{"id":"acciones","pregunta":"¿Qué acciones debe permitir el tablero?","ejemplo":"Crear tareas, asignar responsables y moverlas entre columnas."}],
             "preguntas_previas":[{"id":"objetivo","pregunta":"¿Qué quieres crear?","ejemplo":""}],
             "respuestas_previas":{"objetivo":"Un tablero para organizar las tareas de mi equipo."}}
    page.route("**/api/projects/"+PID+"/events", lambda r:r.fulfill(content_type="text/event-stream",body="event: fin\ndata: {}\n\n"))
    page.route("**/api/projects/"+PID, lambda r:r.fulfill(json=state))
    page.goto(BASE+"/proyecto/"+PID)
    expect(page.get_by_role("heading",name="Definamos tu proyecto")).to_be_visible()
    expect(page.get_by_role("textbox",name="¿Qué acciones debe permitir el tablero?")).to_be_visible()
    expect(page.get_by_role("group",name="Pasos de tu proyecto").locator("li")).to_have_count(8)
    page.get_by_role("textbox",name="¿Qué acciones debe permitir el tablero?").fill("Crear tareas, definir prioridades y moverlas entre columnas.")
    capture(page, "sistema-entrevista-actual.jpg")

    repos=[candidato("tablero-tareas", "Tablero Kanban con componentes para organizar tareas.", 93),
           candidato("gestor-tareas", "Listas de tareas y prioridades para equipos.", 89),
           candidato("componentes-ui", "Componentes de interfaz reutilizables.", 86)]
    controles=[{"id":id,"nombre":nombre,"estado":"ok","detalle":"Ejemplo ilustrativo"} for id,nombre in [
        ("manifiesto","Manifiesto npm"),("antivirus","Antivirus"),("semgrep","Semgrep"),("trivy","Trivy"),
        ("guarddog","GuardDog"),("openssf","OpenSSF Malicious Packages")]]
    proteccion={"estado":"finalizada","total":3,"repositorios":[{"repo":repo["repo"],"estado":"sin_hallazgos","controles":controles,"commit":"a"*40} for repo in repos],"sugeridas":3}
    state.update(status="esperando_aprobacion",descripcion="Tablero de tareas",preguntas=[],recomendado=repos[0]["repo"],
                 candidatos=repos,seleccion=[],events=[
                     evento("Entrevistador","listo","Requisitos confirmados."),
                     evento("Investigador","listo","Fuentes encontradas."),
                     evento("Evaluador","listo","Comparación de fuentes."),
                     evento("Protección","listo","Revisión inicial de ejemplo.",{"proteccion":proteccion}),
                     evento("Tú","esperando","Elige qué reutilizar.")])
    page.set_viewport_size({"width":1280,"height":1450})
    page.reload()
    expect(page.get_by_role("button",name="Sugerencias (3)")).to_be_visible()
    expect(page.get_by_role("checkbox",name="Seleccionar ejemplo/tablero-tareas")).to_be_enabled()
    expect(page.get_by_role("group",name="Pasos de tu proyecto").locator("li")).to_have_count(8)
    for card in page.locator(".om-r-carta").all():
        rect=card.bounding_box()
        assert rect and rect["y"]+rect["height"] <= 1450, rect
    print("Three complete repository cards visible.")
    capture(page, "sistema-buscar-actual.jpg")
    assert not errors,errors
    browser.close()
