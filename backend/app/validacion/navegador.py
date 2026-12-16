"""Real browser smoke, component checks and explicitly approved acceptance tests."""
import time
from pathlib import Path
from . import interacciones


def disponible() -> bool:
    try:
        import playwright.async_api
        return True
    except ImportError:
        return False


async def probar(url: str, nombre_negocio: str, captura: Path) -> dict:
    """Neutral smoke test. Business journeys belong to the confirmed requirements."""
    from playwright.async_api import async_playwright
    inicio=time.monotonic()
    estado="fallo"
    detalle="La vista previa no se pudo comprobar."
    try:
        async with async_playwright() as pw:
            browser=await pw.chromium.launch()
            try:
                ctx=await interacciones.contexto(browser,url)
                page,errores=await interacciones.abrir(ctx,url)
                await page.locator("body").wait_for(state="visible",timeout=8000)
                captura.parent.mkdir(parents=True,exist_ok=True)
                await page.screenshot(path=str(captura))
                if not errores:
                    estado="ok"
                    detalle="La página abre y su cuerpo es visible; no se observaron errores de JavaScript durante esta prueba de humo."
                else:detalle="Se observaron errores de JavaScript durante la apertura."
            finally:await browser.close()
    except Exception:
        pass
    return {"id":"navegador","nombre":"Apertura en navegador","categoria":"Pruebas","herramienta":"Playwright (Chromium)",
            "estado":estado,"detalle":detalle,"segundos":round(time.monotonic()-inicio)}


async def probar_componentes(url: str, tags: list[str]) -> dict:
    """Verify the declared DOM integration, not the user's entire business logic."""
    import asyncio
    from urllib.parse import urlsplit
    inicio=time.monotonic()
    estado="fallo"
    detalle="No se pudo comprobar la integración en el navegador."
    if disponible():
        from playwright.async_api import async_playwright
        ejecutada=False
        try:
            async with async_playwright() as pw:
                browser=await pw.chromium.launch()
                try:
                    ctx=await interacciones.contexto(browser,url)
                    page=await ctx.new_page()
                    errores=[]
                    page.on("pageerror",lambda _:errores.append(True))
                    r=await page.goto(url,wait_until="domcontentloaded",timeout=30000)
                    await page.wait_for_function(
                        "(tags) => tags.every(t => customElements.get(t) && document.querySelector(t)?.getBoundingClientRect().height > 0)",
                        arg=tags,timeout=12000)
                    if r and r.ok and not errores:
                        estado="ok"
                        detalle=f"{len(tags)} componentes registrados y visibles en la misma página."
                finally:
                    await browser.close()
        except Exception:
            pass
    return {"id":"integracion","nombre":"Integración de componentes","categoria":"Pruebas",
        "herramienta":"Playwright","estado":estado,"detalle":detalle,"segundos":round(time.monotonic()-inicio)}

def requiere_prueba_especifica(criterio):
    import re,unicodedata
    criterio=unicodedata.normalize("NFKD",criterio.lower()).encode("ascii","ignore").decode()
    return bool(re.search(r"\b(api|sso|oauth|oidc|jwt|token|tokens|autenticacion|autenticar|login|sesion|sesiones|seguridad|seguro|privacidad|permisos|roles|contrasena|base de datos|persistencia|persistir|guardar|guardado|reiniciar|reinicio|recargar|recarga|pago|pagos|backend|servidor|cifrado|integracion externa|sincronizacion|disponibilidad|tiempo real|chatbot|inteligencia artificial)\b",criterio))


async def probar_historias(url: str, historias: list[dict], datos_verificados=None) -> list[dict]:
    """Run only explicit, approved browser checks, never model-generated JS or selectors."""
    from urllib.parse import urlsplit
    resultados=[]
    for h in historias:
        r={"criterio":h["criterio"],"estado":"pendiente_revision","evidencia":"No hay comprobación automática aprobada para este requisito."}
        resultados.append(r)
        prueba=h.get("comprobacion")
        # A visible label cannot establish auth, persistence, privacy, or network integrations.
        import re,unicodedata
        criterio=unicodedata.normalize("NFKD",h["criterio"].lower()).encode("ascii","ignore").decode()
        if prueba and prueba.get("tipo")=="crud_api":
            evidencia=(datos_verificados or {}).get("crud_api") if isinstance(datos_verificados,dict) else None
            if evidencia and prueba.get("texto")==evidencia.get("ruta"):
                r["evidencia"]="CRUD HTTP real superado; falta verificar cobertura del criterio completo."
            continue
        if prueba and prueba.get("tipo")=="dato_persistente":
            coleccion=prueba.get("coleccion")
            # A generic persistence probe only proves this exact technical claim.
            # Never substitute it for a broader business requirement.
            esperado=f"guardar el registro {coleccion} tras reiniciar"
            if criterio.strip().rstrip(".")==esperado and h.get("estado") in ("revisada","verificada","pendiente_revision") and coleccion in (datos_verificados or []):
                r.update(estado="verificada",evidencia="API local: lectura, escritura, esquema inválido rechazado y dato conservado después de reiniciar Docker.")
            else:
                r["evidencia"]="El contrato de datos no demuestra este requisito completo."
            continue
        if requiere_prueba_especifica(criterio):
            r["evidencia"]="Este requisito necesita una prueba funcional específica; ver un texto no basta."
            continue
        if not prueba or h.get("estado") not in ("revisada","verificada","pendiente_revision"):
            continue
        if not disponible():
            r["evidencia"]="Navegador no disponible; no se ejecutó la comprobación."
            continue
        from playwright.async_api import async_playwright
        ejecutada=False
        try:
            async with async_playwright() as pw:
                browser=await pw.chromium.launch()
                try:
                    ctx=await interacciones.contexto(browser,url,datos_verificados or ())
                    page=await ctx.new_page()
                    errores=[]
                    page.on("pageerror",lambda _:errores.append(True))
                    respuesta=await page.goto(url,wait_until="domcontentloaded",timeout=30000)
                    if not respuesta or not respuesta.ok:
                        raise ValueError("Vista previa no disponible.")
                    ejecutada=True
                    if prueba["tipo"]=="recorrido":
                        pasos=interacciones.validar_recorrido([interacciones.Paso.model_validate(p) for p in prueba.get("pasos",[])])
                        await page.close()
                        ok,hechos=await interacciones.recorrido(ctx,url,pasos)
                        r["pasos"]=hechos
                        if not ok:
                            fallido=hechos[-1]
                            r.update(estado="fallida",evidencia=f"Playwright: paso {fallido['paso']} ({fallido['accion']} — {fallido['nombre']}) no superado.")
                        else:
                            r.update(estado="verificada",evidencia=f"Playwright: recorrido aprobado, {len(hechos)} pasos ejecutados y transición comprobada.")
                    else:
                        if prueba["tipo"] not in ("texto_visible","boton_y_texto"):
                            raise ValueError("Tipo de prueba desconocido.")
                        esperado=page.get_by_text(prueba["texto"],exact=True)
                        if prueba["tipo"]=="boton_y_texto":
                            if any([await e.is_visible() for e in await esperado.all()]):
                                raise ValueError("El texto ya estaba visible antes de la interacción.")
                            boton=page.get_by_role("button",name=prueba["boton"],exact=True)
                            await boton.click(timeout=8000)
                        await esperado.wait_for(state="visible",timeout=8000)
                        if not respuesta or not respuesta.ok or errores:
                            raise ValueError("La página tuvo errores.")
                        r.update(estado="verificada",evidencia="Playwright: comprobación aprobada ejecutada y texto esperado visible.")
                finally:
                    await browser.close()
        except Exception:
            r["estado"]="fallida" if ejecutada else "pendiente_revision"
            r["evidencia"]="La comprobación no pasó; revisa la interacción o el requisito." if ejecutada else "No se pudo abrir la vista previa para comprobar este requisito."
    return resultados
