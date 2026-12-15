"""Independent, real Level 1 OpenMeld QA. Run from repository root.

Uses an isolated DB/workspace/session, a real native Codex account only when
already authorized, real GitHub and security checks, a fresh Chromium context,
and the actual built UI/API. No mocked agent/scanner responses. No deploy.
The budget and wall-clock deadline apply only to this QA experiment.
"""
import argparse
import asyncio
import json
import os
import re
import secrets
import shutil
import socket
import sys
import tempfile
import time
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--budget", type=int, default=60000)
parser.add_argument("--seconds", type=int, default=900)
args = parser.parse_args()
assert args.budget > 0 and args.seconds > 0
REPORT = ROOT / "qa" / "reports" / "level1-real.json"
REPORT.parent.mkdir(parents=True, exist_ok=True)
IDEA = ("Quiero un gestor web de tareas llamado Tareas QA, en español, para una sola persona. "
        "Crear tareas con título obligatorio y descripción opcional, editar título, marcar como "
        "pendiente o completada, eliminar tareas y filtrar todas, pendientes o completadas. "
        "Persistencia de datos: guardar y conservar los datos al recargar y reiniciar la aplicación local, sin registro ni nube. "
        "Interfaz sencilla adaptable a móvil. Reutilizar software existente con licencia MIT.")
CRITERIA = ["Crear tarea con título", "Editar título", "Marcar pendiente o completada",
            "Eliminar tarea", "Filtrar todas/pendientes/completadas",
            "Persistencia después de recarga y reinicio", "Reutilización atribuible"]
state = {"case": "QA-L1-REAL", "mode": "real", "expected": CRITERIA,
         "budget_estimated": args.budget, "deadline_seconds": args.seconds,
         "started": datetime.now(timezone.utc).isoformat(), "events": [], "status": "running"}
started = time.monotonic()
sid = "qa_" + secrets.token_hex(12)
pid = None


def save():
    tmp = REPORT.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(REPORT)


def log(step, **evidence):
    row = {"seconds": round(time.monotonic() - started, 1), "step": step, **evidence}
    state["events"].append(row)
    save()
    print(json.dumps(row, ensure_ascii=True), flush=True)


def norm(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))


def brief_answer(question):
    q = norm(question)
    if "persist" in q or "guard" in q or "datos" in q or "base de datos" in q:
        return "Guardar en almacenamiento local persistente, incluso al recargar y reiniciar la app. Sin cuenta, nube ni datos de ejemplo obligatorios."
    if "campo" in q or "detalle" in q or "informacion" in q or "atributo" in q:
        return "Título obligatorio, descripción opcional y estado pendiente/completada. No necesito fechas, prioridades ni etiquetas."
    if "usuario" in q or "persona" in q or "cuenta" in q or "acceso" in q:
        return "Una sola persona en su PC, sin registro ni autenticación, sin compartir datos."
    if "estilo" in q or "color" in q or "diseno" in q or "vista" in q:
        return "Interfaz sencilla, clara, en español, accesible y adaptable a móvil, sin una paleta obligatoria."
    if "tecnolog" in q or "framework" in q or "repositorio" in q:
        return "Sin stack obligatorio; elige código abierto MIT compatible y reutiliza las funciones que ya existen."
    return "Todas las operaciones indicadas: crear, editar, completar o volver a pendiente, eliminar, filtrar los tres estados y persistencia local tras reiniciar. Sin funciones adicionales."


def coverage(p):
    r = p.get("requisitos") or {}
    t = norm(" ".join(r.get("funcionalidades", []) + r.get("criterios_aceptacion", []) + r.get("restricciones", []) + [r.get("objetivo", "")]))
    patterns = [r"cre[ae]|agreg|anad", r"edit|modific", r"complet", r"elimin|borr",
                r"filtr", r"pendient", r"persist|guard|almacen|conserv|manten|reten|record|no perd", r"reinici|recarg|reabr|recuper"]
    return [pat for pat in patterns if not re.search(pat, t)]


async def run(root):
    global pid
    import httpx
    import uvicorn
    from playwright.async_api import async_playwright, expect
    from app import workspace, store, runtime_local
    from app.main import app
    from app.ia.proveedores import CLIS
    from app.validacion import preflight

    workspace.inicializar()
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(128)
    url = f"http://127.0.0.1:{sock.getsockname()[1]}"
    server = uvicorn.Server(uvicorn.Config(app, log_level="error", access_log=False,
                                          lifespan="off", timeout_graceful_shutdown=10))
    serving = asyncio.create_task(server.serve(sockets=[sock]))
    headers = {"X-Sesion": sid, "Origin": url}
    provider = CLIS["codex"]
    last = None
    linked = False

    try:
        while not server.started:
            if serving.done():
                raise RuntimeError("isolated API could not start")
            await asyncio.sleep(.1)
        async with httpx.AsyncClient(base_url=url, headers=headers, timeout=80, trust_env=False) as c:
            async def request(method, route, **kwargs):
                r = await c.request(method, route, **kwargs)
                if r.status_code >= 400:
                    log("http_rejected", method=method, route=route.replace(pid or "no-id", "[qa-project]"), code=r.status_code)
                    raise RuntimeError(f"HTTP {r.status_code}: {route.replace(pid or 'no-id', '[qa-project]')}")
                return r.json()
            async def get_project():
                nonlocal last
                p = await request("GET", f"/api/projects/{pid}")
                use = p.get("uso", {})
                events = p.get("events", [])
                last_event = events[-1] if events else {}
                snapshot = (p.get("status"), p.get("etapa_orquestacion"), last_event.get("agente"),
                            len(events), use.get("llamadas", 0))
                if snapshot != last:
                    last = snapshot
                    log("project_state", status=snapshot[0], stage=snapshot[1],
                        agent=snapshot[2], events=snapshot[3], calls=snapshot[4],
                        tokens=use.get("entrada", 0) + use.get("salida", 0),
                        budget_exhausted=bool(use.get("agotado")))
                return p
            async def wait_project(predicate):
                while True:
                    p = await get_project()
                    if p.get("status") == "error" or predicate(p):
                        return p
                    await asyncio.sleep(2)

            if not await provider.sesion_nativa(sid):
                raise RuntimeError("No previously authorized native Codex account")
            result = await request("POST", "/api/conexiones/codex/iniciar")
            if not result.get("conectado"):
                raise RuntimeError("Native Codex authorization was not confirmed")
            linked = True
            cat = await request("GET", "/api/conexiones/codex/modelos")
            models = [m for m in cat.get("modelos", []) if not m.get("bloqueo")]
            if cat.get("estado") != "listado" or not models:
                raise RuntimeError("No authorized model catalog")
            current = cat.get("actual")
            model = next((m["id"] for m in models if m["id"] == current), None)
            model = model or next((m["id"] for m in models if "mini" in m["id"]), models[0]["id"])
            state["model"] = model
            log("connection_verified", provider="codex", model=model, catalog=cat.get("estado"))

            async with async_playwright() as pw:
                browser = await pw.chromium.launch()
                ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
                await ctx.add_init_script("localStorage.setItem('openforge_sesion', " + json.dumps(sid) + ")")
                page = await ctx.new_page()
                errors = []
                page.on("pageerror", lambda error: errors.append(type(error).__name__))
                await page.goto(url + "/inicio", wait_until="domcontentloaded")
                await expect(page.get_by_role("heading", name="¿Qué quieres crear?")).to_be_visible()
                await expect(page.get_by_role("button", name="Buscar soluciones")).to_be_disabled()
                await page.get_by_role("textbox", name="Describe tu idea").fill(IDEA)
                await page.get_by_role("button", name=re.compile("Motor de IA:")).click()
                dialog = page.get_by_role("dialog", name="Motor de IA")
                await dialog.get_by_role("button", name=re.compile("Codex.*CLI", re.I | re.S)).click(timeout=60000)
                model_section = dialog.get_by_role("region", name="Modelos disponibles")
                if current == model:
                    choice = model_section.get_by_role("button", name=re.compile("Predeterminado"))
                else:
                    choice = model_section.get_by_role("button", name=re.compile(re.escape(model), re.I))
                await choice.first.click(timeout=65000)
                await dialog.get_by_role("button", name="Listo", exact=True).click()
                await page.get_by_text("Presupuesto de IA (opcional)", exact=True).click()
                await page.get_by_label("Límite estimado de tokens del proyecto").fill(str(args.budget))
                await page.get_by_role("button", name="Aplicar presupuesto").click()
                await expect(page.get_by_role("checkbox", name=re.compile("^Reutilizaci.n inteligente"))).to_be_checked()
                await expect(page.get_by_role("checkbox", name=re.compile("Trasplante de funcionalidades"))).to_be_checked()
                async with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/api/projects"), timeout=90000) as pending:
                    await page.get_by_role("button", name="Buscar soluciones").click()
                response = await pending.value
                if not response.ok:
                    raise RuntimeError(f"UI creation HTTP {response.status}")
                pid = (await response.json())["id"]
                await page.wait_for_url("**/proyecto/*")
                log("ui_project_created", spari=True, transplant=True, budget=args.budget)
                previous_questions = set()
                adjustments = 0
                while True:
                    p = await wait_project(lambda p: p.get("status") != "trabajando")
                    if p.get("status") != "entrevista":
                        break
                    assert p.get("modelo_ia") == model, "Pinned model differs"
                    assert p.get("spari") and p.get("trasplante"), "Profile not persisted"
                    assert p["uso"]["tope"] == args.budget, "Budget not persisted"
                    if p.get("revision_requisitos"):
                        missing = coverage(p)
                        state.setdefault("drafts", []).append({k: p["requisitos"].get(k) for k in ("objetivo", "funcionalidades", "criterios_aceptacion", "restricciones", "fuera_de_alcance", "compatible_mvp")})
                        save()
                        if missing or not p["requisitos"].get("compatible_mvp", True):
                            log("requirements_incomplete", missing=missing,
                                compatible=p["requisitos"].get("compatible_mvp", True))
                            if adjustments:
                                raise RuntimeError("Requirements still do not cover the original brief")
                            adjustments += 1
                            await page.get_by_role("button", name="Ajustar requisitos").click(timeout=15000)
                            await page.locator(".om-chat textarea").fill(IDEA)
                            await page.get_by_role("button", name="Enviar ajuste").click()
                        else:
                            state["requirements"] = {k: p["requisitos"].get(k) for k in
                                ("funcionalidades", "criterios_aceptacion", "fuera_de_alcance")}
                            log("requirements_confirmed", count=len(p["requisitos"].get("criterios_aceptacion", [])))
                            await page.get_by_role("button", name="Confirmar y buscar").click(timeout=20000)
                        await asyncio.sleep(1)
                        continue
                    qs = p.get("preguntas") or []
                    assert len(qs) <= 1, "Interviewer asked multiple questions"
                    if qs:
                        q = qs[0]
                        key = norm(q["pregunta"])
                        if key in previous_questions:
                            raise RuntimeError("Repeated interview question")
                        previous_questions.add(key)
                        answer = brief_answer(q["pregunta"])
                        state.setdefault("interview", []).append({"question": q["pregunta"], "answer": answer})
                        save()
                        await page.get_by_role("textbox", name=q["pregunta"], exact=True).fill(answer, timeout=20000)
                        await page.get_by_role("button", name="Continuar", exact=True).click()
                    else:
                        await page.get_by_role("button", name="Revisar requisitos").click(timeout=20000)
                    await asyncio.sleep(1)
                # Only one bounded recovery in this experiment, using the real UI,
                # same connection and persisted project budget. Never switch engines.
                if (p.get("status") == "error" and p.get("etapa_orquestacion") == "investigacion"
                        and p.get("investigacion_reintento") and not p.get("uso", {}).get("agotado")):
                    error = str(p.get("error", ""))
                    diagnostic = re.search(r"Indicio de diagn.stico: ([a-z, ]+)\.", error)
                    tags = set(diagnostic.group(1).split(", ")) if diagnostic else set()
                    if (error.startswith("La CLI no pudo completar la llamada")
                            and tags <= {"red", "timeout", "sin clasificar"}):
                        state["first_investigation_error"] = error.replace(pid, "[qa-project]").replace(sid, "[qa-session]")[:500]
                        log("investigation_retry", previous_calls=p.get("uso", {}).get("llamadas", 0))
                        await page.get_by_role("button", name=re.compile("Retomar investigaci")).click(timeout=20000)
                        await asyncio.sleep(1)
                        p = await wait_project(lambda p: p.get("status") != "trabajando")
                if p.get("status") == "error":
                    state["terminal_error"] = p.get("error", "error").replace(pid, "[qa-project]").replace(sid, "[qa-session]")[:500]
                    raise RuntimeError("Product stopped before selection")
                if p.get("status") != "esperando_aprobacion":
                    raise RuntimeError("Unexpected project status before selection")
                candidates = p.get("candidatos", [])
                state["candidates"] = [{"repo": x.get("repo"), "commit": x.get("commit"),
                                         "license": x.get("licencia"), "constructor": x.get("constructor"),
                                         "suggested": bool(x.get("sugerida")),
                                         "security": (x.get("seguridad") or {}).get("estado")}
                                        for x in candidates]
                eligible = [x for x in candidates if x.get("sugerida") and not x.get("excluido")
                            and x.get("licencia") == "MIT" and preflight.apta((x.get("seguridad") or {}).get("estado"))
                            and x.get("commit") and x.get("constructor")]
                if not eligible:
                    log("no_eligible_source", candidates=len(candidates))
                    raise RuntimeError("No relevant MIT source passed mandatory gates")
                chosen = next((x for x in eligible if x["repo"] == p.get("recomendado")), eligible[0])
                state["selected"] = [{"repo": chosen["repo"], "commit": chosen["commit"]}]
                await page.get_by_role("checkbox", name="Seleccionar " + chosen["repo"], exact=True).check(timeout=30000)
                await page.get_by_role("button", name=re.compile("Continuar a Orquestaci")).click()
                await wait_project(lambda p: p.get("status") == "orquestacion")
                await page.get_by_role("button", name="Preparar plan").click(timeout=30000)
                log("planning_started", source=chosen["repo"], commit=chosen["commit"])
                await asyncio.sleep(1)
                p = await wait_project(lambda p: p.get("status") != "trabajando")
                plan = p.get("plan_integracion") or {}
                state["plan"] = {"criteria": plan.get("criterios", []),
                                 "histories": len(plan.get("historias", [])),
                                 "blockers": plan.get("bloqueos", []),
                                 "error_plan": bool(p.get("error_plan")),
                                 "transplant_contract": bool(plan.get("trasplante_hash"))}
                if p.get("status") != "orquestacion" or not plan or plan.get("bloqueos"):
                    log("plan_not_approvable", status=p.get("status"), blocked=bool(plan.get("bloqueos")),
                        history_count=len(plan.get("historias", [])))
                    raise RuntimeError("No valid approved-scope plan produced")
                expected = set((p.get("requisitos") or {}).get("criterios_aceptacion") or [])
                actual = {h.get("criterio") for h in plan.get("historias", [])}
                if not expected or expected != actual or not plan.get("trasplante_hash"):
                    raise RuntimeError("Plan omitted acceptance criteria or transplant seal")
                await page.get_by_role("button", name="Confirmar plan y construir").click(timeout=30000)
                log("approved_plan", histories=len(actual))
                await asyncio.sleep(1)
                p = await wait_project(lambda p: p.get("status") in ("listo", "pausado"))
                state["final"] = {"status": p.get("status"), "functional_result": p.get("resultado_funcional"),
                                  "acceptance": [{"criterion": a.get("criterio"), "state": a.get("estado")}
                                                 for a in p.get("aceptacion", [])],
                                  "validations": [{"id": v.get("id"), "state": v.get("estado")} for v in p.get("validacion", [])]}
                if p.get("status") != "listo" or p.get("resultado_funcional") != "verificado":
                    state["terminal_error"] = str(p.get("error", "")).replace(pid, "[qa-project]").replace(sid, "[qa-session]")[:500]
                    raise RuntimeError("Product did not deliver a verified application")
                # A product verdict alone never certifies this independent QA.
                # Preserve only the generated synthetic QA ZIP for a separate functional run.
                zip_result = await c.get(f"/api/projects/{pid}/entrega.zip")
                if zip_result.status_code != 200:
                    raise RuntimeError("Verified result cannot download its ZIP")
                import hashlib
                state["zip_sha256"] = hashlib.sha256(zip_result.content).hexdigest()
                (root / "level1-delivery.zip").write_bytes(zip_result.content)
                state["status"] = "delivered_pending_independent_test"
                log("delivery_reached", sha256=state["zip_sha256"], page_errors=len(errors))
                await browser.close()
    finally:
        if pid:
            p = store.get_project(pid) or {}
            use = p.get("uso", {})
            state["usage"] = {k: use.get(k) for k in ("entrada", "salida", "llamadas", "tope", "agotado")}
            state["last_product_state"] = {"status": p.get("status"), "stage": p.get("etapa_orquestacion")}
            # Stop only this isolated project's own runtime.
            try:
                await asyncio.to_thread(runtime_local.detener, pid)
            except Exception:
                state["runtime_cleanup"] = "not_confirmed"
        if linked:
            try:
                await provider.desconectar(sid)
            except Exception:
                state["session_cleanup"] = "not_confirmed"
        server.should_exit = True
        try:
            await asyncio.wait_for(serving, 20)
        except asyncio.TimeoutError:
            serving.cancel()
            await asyncio.gather(serving, return_exceptions=True)
        sock.close()


async def main(root):
    try:
        await asyncio.wait_for(run(root), args.seconds)
    except asyncio.TimeoutError:
        state["status"] = "blocked"
        state["reason"] = "QA experiment deadline; not a product timeout"
    except Exception as exc:
        state["status"] = "blocked"
        # Avoid copying arbitrary browser trace/credentials into the shared report.
        message = str(exc).splitlines()[0].replace(sid, "[qa-session]")
        if pid:
            message = message.replace(pid, "[qa-project]")
        state["reason"] = type(exc).__name__ + ": " + message[:300]
    finally:
        state["finished"] = datetime.now(timezone.utc).isoformat()
        log("pilot_finished", result=state["status"], reason=state.get("reason"))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="openmeld-qa-real-") as tmp:
        root = Path(tmp)
        shutil.copytree(ROOT / "frontend" / "dist", root / "ui")
        os.environ.update(OPENFORGE_FRONTEND=str(root / "ui"), OPENFORGE_DATA=str(root / "db.json"),
                          OPENFORGE_SESIONES=str(root / "sessions"),
                          OPENFORGE_LOCAL="1", SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="",
                          OPENFORGE_MOCK="0")
        asyncio.run(main(root))
        # A verified synthetic ZIP is retained outside the repo for independent QA.
        if (root / "level1-delivery.zip").is_file():
            export = Path(tempfile.mkdtemp(prefix="openmeld-qa-delivery-")) / "level1.zip"
            export.write_bytes((root / "level1-delivery.zip").read_bytes())
            print("QA_ONLY_DELIVERY_PATH=" + str(export), flush=True)
    sys.exit(0 if state["status"] == "delivered_pending_independent_test" else 2)
