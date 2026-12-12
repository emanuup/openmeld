"""Prueba funcional en un navegador real (Playwright + Chromium, sin ventana).

Abre la vista previa como lo haría un cliente: la página carga sin errores de JavaScript, se ve el
nombre del negocio, se puede entrar a un producto y se intenta agregarlo al carrito. Guarda una captura.
Si Playwright no está instalado, la prueba sale como «omitida».
"""
import re
import time
from pathlib import Path

CARRITO = re.compile(r"agregar al carrito|añadir al carrito|add to cart|comprar", re.I)


def disponible() -> bool:
    try:
        import playwright.async_api  # noqa: F401
        return True
    except ImportError:
        return False


_JS_CERRAR = """() => {
  // Capa fija que tapa el centro de la pantalla = anuncio emergente o diálogo
  const centro = document.elementFromPoint(innerWidth / 2, innerHeight / 2);
  const capa = centro && centro.closest('[role=dialog], [aria-modal=true], .fixed, [style*="position: fixed"]');
  if (!capa || capa.getBoundingClientRect().width < innerWidth * 0.5) return 'sin emergente';
  // 1) su botón de cerrar: pequeño, clicable y con icono o «×»
  const candidatos = [...capa.querySelectorAll('button, [role=button], [aria-label], svg, span, div')].filter(el => {
    const r = el.getBoundingClientRect(), t = (el.getAttribute('aria-label') || el.textContent || '').trim();
    return r.width > 0 && r.width < 64 && r.height < 64 &&
      (/^(×|x|✕|cerrar|close)$/i.test(t) || getComputedStyle(el).cursor === 'pointer' || el.tagName === 'svg');
  });
  const boton = candidatos.find(el => getComputedStyle(el).cursor === 'pointer') || candidatos[0];
  if (boton) { (boton.closest('button,[role=button]') || boton).dispatchEvent(new MouseEvent('click', {bubbles: true})); return 'botón'; }
  // 2) clic en el fondo oscuro, fuera del contenido
  capa.dispatchEvent(new MouseEvent('click', {bubbles: true}));
  return 'fondo';
}"""


async def _cerrar_emergentes(pagina) -> None:
    """Un cliente cierra el anuncio emergente antes de navegar: Escape y, si sigue, su botón de cerrar."""
    await pagina.keyboard.press("Escape")
    for _ in range(2):
        if await pagina.evaluate(_JS_CERRAR) == "sin emergente":
            return
        await pagina.wait_for_timeout(500)


async def probar(url: str, nombre_negocio: str, captura: Path) -> dict:
    from playwright.async_api import Error as PWError
    from playwright.async_api import async_playwright

    inicio = time.monotonic()
    pasos, errores = [], []
    try:
        async with async_playwright() as pw:
            navegador = await pw.chromium.launch()
            pagina = await navegador.new_page(viewport={"width": 1280, "height": 800})
            pagina.on("pageerror", lambda e: errores.append(str(e)[:160]))
            respuesta = await pagina.goto(url, wait_until="networkidle", timeout=30_000)
            texto = await pagina.inner_text("body")
            pasos.append(("abre la página", bool(respuesta and respuesta.ok)))
            pasos.append((f"se ve «{nombre_negocio}»", nombre_negocio.lower() in texto.lower()))
            await _cerrar_emergentes(pagina)
            captura.parent.mkdir(parents=True, exist_ok=True)
            await pagina.screenshot(path=str(captura))

            enlace = pagina.locator("a[href*='/product/'], a[href*='/products/']").first
            if await enlace.count():
                await enlace.click(timeout=8_000)
                await pagina.wait_for_load_state("networkidle", timeout=15_000)
                pasos.append(("abre un producto", "/product" in pagina.url))
                boton = None
                for _ in range(16):  # la página del producto carga sus datos después de navegar
                    for b in await pagina.locator("button:visible, [role=button]:visible").all():
                        etiqueta = " ".join(filter(None, [await b.get_attribute("title"),
                                                          await b.get_attribute("aria-label"), await b.inner_text()]))
                        if CARRITO.search(etiqueta):
                            boton = b
                            break
                    if boton is not None:
                        break
                    await pagina.wait_for_timeout(500)
                if boton is not None:
                    await _cerrar_emergentes(pagina)
                    antes = await pagina.inner_text("body")
                    await boton.click(timeout=8_000)
                    await pagina.wait_for_timeout(800)
                    pasos.append(("pulsa agregar al carrito y la página responde", await pagina.inner_text("body") != antes))
                else:
                    pasos.append(("encuentra el botón de carrito", False))
            else:
                # Página de negocio sin catálogo (cafetería, servicios…): se revisa que su menú lleve a secciones.
                internos = await pagina.locator("a[href^='#'], a[href^='/']").count()
                pasos.append(("página sin catálogo: el menú tiene enlaces a sus secciones", internos > 0))
            await navegador.close()
    except PWError as exc:
        pasos.append((f"navegador: {str(exc).splitlines()[0][:120]}", False))

    pasos.append(("sin errores de JavaScript", not errores))
    criticos_ok = all(ok for nombre, ok in pasos[:2]) and not errores
    estado = "ok" if all(ok for _, ok in pasos) else ("aviso" if criticos_ok else "fallo")
    detalle = " · ".join(f"{'✓' if ok else '✗'} {n}" for n, ok in pasos)
    if errores:
        detalle += f" ({errores[0]})"
    return {"id": "navegador", "nombre": "Recorrido de un cliente", "categoria": "Pruebas",
            "herramienta": "Playwright (Chromium)", "estado": estado, "detalle": detalle,
            "segundos": round(time.monotonic() - inicio)}
