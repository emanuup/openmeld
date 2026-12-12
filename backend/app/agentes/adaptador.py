"""Agente Adaptador: descarga el repositorio elegido y lo modifica según los requisitos.

Reglas de seguridad (el modelo propone, el código decide):
- Solo edita archivos de texto de `src/` e `index.html`; nunca package.json, lockfiles, configuración
  de compilación ni flujos de CI (ahí es donde un cambio malicioso se ejecutaría).
- Cada cambio es «buscar → reemplazar» sobre texto que existe; lo que no se encuentra se descarta.
- Se rechazan reemplazos que agreguen scripts, URLs, eval o acceso a cookies/almacenamiento.
- El .zip se extrae verificando que ninguna ruta salga de la carpeta de trabajo.
"""
import io
import re
import shutil
import zipfile
from pathlib import Path

import httpx

from pydantic import BaseModel, Field

from .. import ia

EXTENSIONES = {".tsx", ".ts", ".jsx", ".js", ".css", ".html", ".json", ".vue", ".svelte"}
PROHIBIDO = ("<script", "eval(", "new Function", "document.cookie", "localStorage", "sessionStorage",
             "http://", "https://", "XMLHttpRequest", "child_process", "process.env")


class Cambio(BaseModel):
    archivo: str = Field(description="ruta relativa tal como aparece en la lista")
    buscar: str = Field(description="texto exacto que existe en el archivo (corto, único)")
    reemplazar: str
    motivo: str = Field(description="qué requisito cumple, en pocas palabras")


class Plan(BaseModel):
    resumen: str
    cambios: list[Cambio] = Field(description="máximo 60 cambios")
    imagenes: list["Imagen"] = Field(default_factory=list,
                                     description="fotos a cambiar: archivo de la lista de imágenes y tema en inglés")


class Imagen(BaseModel):
    archivo: str = Field(description="ruta de la imagen tal como aparece en la lista de imágenes")
    busqueda: str = Field(description="2 a 4 palabras en inglés que describan la foto nueva, p. ej. 'cappuccino cup'")


Plan.model_rebuild()

IMAGENES = {".jpg", ".jpeg", ".png", ".webp"}
# Palabras inglesas típicas de plantillas: si quedan en textos visibles, la página no está adaptada.
INGLES = re.compile(r"\b(the|and|our|your|with|for|about|contact|order|now|view|more|sale|free|shop|best|"
                    r"welcome|delicious|menu|chef|chefs|story|book|table|reservation|home|copyright|rights|"
                    r"reserved|follow|us|discover|explore|taste|today|get|started|learn|read|subscribe|"
                    r"newsletter|privacy|policy|terms|hours|open|daily|monday|friday|sunday|cart|products?|"
                    r"trending|delivery|offer|deal|off|new|arrivals?|testimonials?|team|services?)\b", re.I)


def extraer(zip_bytes: bytes, destino: Path) -> None:
    """Extrae el zipball de GitHub quitando la carpeta raíz, sin permitir rutas fuera de `destino`."""
    if destino.exists():
        shutil.rmtree(destino)
    destino.mkdir(parents=True)
    raiz = destino.resolve()
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        for info in z.infolist():
            partes = Path(info.filename).parts[1:]
            if not partes or info.is_dir():
                continue
            objetivo = (destino.joinpath(*partes)).resolve()
            if not objetivo.is_relative_to(raiz):
                raise ValueError(f"ruta peligrosa en el .zip: {info.filename}")
            objetivo.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(objetivo, "wb") as dst:
                shutil.copyfileobj(src, dst)


def editables(repo: Path) -> list[str]:
    rutas = []
    for p in repo.rglob("*"):
        rel = p.relative_to(repo).as_posix()
        if not p.is_file() or p.suffix not in EXTENSIONES or p.stat().st_size > 20_000:
            continue
        if rel == "index.html" or (rel.startswith("src/") and not re.search(r"(\.test\.|\.spec\.|__tests__)", rel)
                                   and p.name not in {"package.json", "package-lock.json"}):
            rutas.append(rel)
    return sorted(rutas)


def _prioridad(rel: str, prioritarios: list[str]) -> int:
    nombre = rel.lower()
    for i, clave in enumerate(prioritarios):
        if clave in nombre:
            return i
    return len(prioritarios) + (0 if nombre.endswith((".tsx", ".jsx")) else 5)


def _seguro(cambio: Cambio) -> str | None:
    for marca in PROHIBIDO:
        if marca.lower() in cambio.reemplazar.lower() and marca.lower() not in cambio.buscar.lower():
            return f"agrega «{marca}», que no está permitido"
    return None


def _marca_original(repo: Path) -> str | None:
    index = repo / "index.html"
    if index.exists():
        m = re.search(r"<title>\s*([^<]+?)\s*</title>", index.read_text(encoding="utf-8", errors="replace"))
        if m:
            palabra = re.split(r"[\s\-|·:]+", m.group(1))[0]
            if len(palabra) >= 3 and palabra.lower() not in {"react", "vite", "app", "home"}:
                return palabra
    return None


def _traducir(rel: str, texto: str, traducciones: dict[str, str]) -> list[Cambio]:
    """Traduce textos visibles exactos (nodos de texto y placeholder/title) con el diccionario de la categoría."""
    tabla = {k.lower(): v for k, v in traducciones.items()}
    cambios, vistos = [], set()

    def traducido(original: str) -> str | None:
        limpio = " ".join(original.split())
        destino = tabla.get(limpio.lower())
        if destino is None:
            return None
        return destino.upper() if limpio.isupper() and len(limpio) > 3 else destino

    for m in re.finditer(r">(\s*)([A-Za-z][^<>{}]{1,60}?)(\s*)<", texto):
        if (t := traducido(m.group(2))) and m.group(0) not in vistos:
            vistos.add(m.group(0))
            cambios.append(Cambio(archivo=rel, buscar=m.group(0), reemplazar=f">{m.group(1)}{t}{m.group(3)}<",
                                  motivo="texto en español"))
    # Cadenas entre comillas que coinciden EXACTO con una frase del diccionario (p. ej. listas de beneficios).
    # Solo frases de 2+ palabras: una palabra suelta entre comillas puede ser una clave o una ruta.
    for m in re.finditer(r'(?<![\w.=])"([A-Z][^"\n]{3,60})"', texto):
        if len(m.group(1).split()) >= 2 and (t := traducido(m.group(1))) and m.group(0) not in vistos:
            vistos.add(m.group(0))
            cambios.append(Cambio(archivo=rel, buscar=m.group(0), reemplazar=f'"{t}"', motivo="texto en español"))
    for m in re.finditer(r'\b(placeholder|title|aria-label)="([^"]+)"', texto):
        if (t := traducido(m.group(2))) and m.group(0) not in vistos:
            vistos.add(m.group(0))
            cambios.append(Cambio(archivo=rel, buscar=m.group(0), reemplazar=f'{m.group(1)}="{t}"',
                                  motivo="texto en español"))
    return cambios


def _plan_respaldo(repo: Path, archivos: list[str], req: dict, traducciones: dict[str, str]) -> Plan:
    """Sin modelo: marca, título, portada y textos comunes en español, con reglas fijas."""
    cambios: list[Cambio] = []
    nombre, textos = req["nombre_negocio"], req["textos"]
    marca = _marca_original(repo)
    index = (repo / "index.html").read_text(encoding="utf-8", errors="replace") if (repo / "index.html").exists() else ""
    if m := re.search(r"<title>[^<]*</title>", index):
        cambios.append(Cambio(archivo="index.html", buscar=m.group(0),
                              reemplazar=f"<title>{nombre} · {textos['eslogan']}</title>", motivo="título de la pestaña"))
    for rel in archivos:
        texto = (repo / rel).read_text(encoding="utf-8", errors="replace")
        if marca and rel != "index.html":
            for m in set(re.findall(rf">\s*{re.escape(marca)}\s*<", texto)):
                cambios.append(Cambio(archivo=rel, buscar=m, reemplazar=f">{nombre}<", motivo="nombre de la tienda"))
        if "hero" in rel.lower():
            reglas = [(r"(<h[12][^>]*>)([^<{]{6,}?)(</h[12]>)", textos["titular_portada"], "titular de la portada"),
                      (r"(<h3[^>]*>)([\s\S]*?)(</h3>)", textos["subtitulo_portada"], "subtítulo de la portada"),
                      (r"(<p[^>]*>)([\s\S]*?)(</p>)", textos["eslogan"], "eslogan"),
                      (r"(<(?:Link|button|a)\b[^>]*>)([^<{]{3,}?)(</(?:Link|button|a)>)", textos["boton_portada"],
                       "botón de la portada")]
            for patron, nuevo, motivo in reglas:
                if m := re.search(patron, texto):
                    cambios.append(Cambio(archivo=rel, buscar=m.group(0), reemplazar=f"{m.group(1)}{nuevo}{m.group(3)}",
                                          motivo=motivo))
        if req.get("idioma", "").lower().startswith("espa"):
            cambios += _traducir(rel, texto, traducciones)
    return Plan(resumen=f"Cambié la marca{f' «{marca}»' if marca else ''} por «{nombre}» y los textos principales.",
                cambios=cambios)


def _oscurecer(hexa: str, factor: float = 0.8) -> str:
    h = hexa.lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        return hexa
    return "#" + "".join(f"{int(int(h[i:i + 2], 16) * factor):02x}" for i in (0, 2, 4))


def _aplicar_tema(repo: Path, archivos: list[str], req: dict) -> list[dict]:
    """Color de marca: una hoja de estilo nueva que reemplaza los azules de Tailwind y se importa en la entrada."""
    colores = [c for c in req.get("colores", []) if re.fullmatch(r"#[0-9a-fA-F]{6}", c)]
    entrada = next((r for r in ("src/main.tsx", "src/main.jsx", "src/index.tsx", "src/index.jsx", "src/main.ts",
                                "src/main.js") if r in archivos), None)
    if not colores or not entrada:
        return []
    claro = next((c for c in colores if int(c[1:3], 16) + int(c[3:5], 16) + int(c[5:7], 16) < 600), colores[0])
    principal, oscuro = claro, _oscurecer(claro)
    reglas = [":root { --openforge-principal: %s; --openforge-oscuro: %s; }" % (principal, oscuro)]
    for tono in ("sky", "blue", "indigo"):
        for n in (400, 500, 600):
            reglas.append(f".bg-{tono}-{n}, .hover\\:bg-{tono}-{n}:hover {{ background-color: var(--openforge-principal) !important; }}")
            reglas.append(f".text-{tono}-{n}, .hover\\:text-{tono}-{n}:hover {{ color: var(--openforge-principal) !important; }}")
            reglas.append(f".border-{tono}-{n} {{ border-color: var(--openforge-principal) !important; }}")
        for n in (700, 800):
            reglas.append(f".bg-{tono}-{n}, .hover\\:bg-{tono}-{n}:hover {{ background-color: var(--openforge-oscuro) !important; }}")
    (repo / "src" / "openforge-tema.css").write_text(
        "/* Generado por OpenForge: color de marca de %s */\n%s\n" % (req["nombre_negocio"], "\n".join(reglas)),
        encoding="utf-8")
    p = repo / entrada
    texto = p.read_text(encoding="utf-8")
    imports = list(re.finditer(r"^import .*$", texto, re.M))
    if imports and "openforge-tema.css" not in texto:
        fin = imports[-1].end()
        p.write_text(texto[:fin] + '\nimport "./openforge-tema.css";' + texto[fin:], encoding="utf-8")
    return [{"archivo": "src/openforge-tema.css", "motivo": f"color de marca {principal}", "aplicado": True,
             "veces": 1, "origen": "reglas"}]


def _preparar_vista_previa(repo: Path, archivos: list[str]) -> list[dict]:
    """La vista previa vive en /preview/<id>/: el enrutador y las imágenes deben respetar esa base."""
    hechos = []
    for rel in archivos:
        p = repo / rel
        texto = p.read_text(encoding="utf-8", errors="replace")
        nuevo = texto.replace("<BrowserRouter>", "<BrowserRouter basename={import.meta.env.BASE_URL}>")
        if rel.endswith((".tsx", ".jsx")):
            nuevo = re.sub(r'src="/([^"/][^"]*)"', r'src={import.meta.env.BASE_URL + "\1"}', nuevo)
        if nuevo != texto:
            p.write_text(nuevo, encoding="utf-8")
            hechos.append({"archivo": rel, "motivo": "rutas relativas a la base (funciona en / y en subcarpetas)",
                           "aplicado": True, "veces": 1, "origen": "reglas"})
    return hechos


def imagenes_editables(repo: Path) -> list[str]:
    """Fotos del proyecto que se pueden cambiar (no íconos ni favicons)."""
    rutas = []
    for p in repo.rglob("*"):
        rel = p.relative_to(repo).as_posix()
        if (p.is_file() and p.suffix.lower() in IMAGENES and rel.startswith(("src/", "public/"))
                and not re.search(r"favicon|icon|logo|manifest", rel, re.I) and p.stat().st_size > 5_000):
            rutas.append(rel)
    return sorted(rutas)


def _buscar_foto(cliente: httpx.Client, consulta: str, usadas: set[str]) -> tuple[bytes, dict] | None:
    """Busca una foto con licencia abierta (Openverse, sin clave) y la descarga para servirla localmente."""
    resultados = []
    for extra in ({"aspect_ratio": "wide", "size": "large", "category": "photograph"}, {"category": "photograph"}, {"q": " ".join(consulta.split()[-1:])}):
        try:
            r = cliente.get("https://api.openverse.org/v1/images/",
                            params={"q": consulta, "page_size": 12, "license_type": "commercial", **extra})
            resultados = r.json().get("results", []) if r.status_code == 200 else []
        except (httpx.HTTPError, ValueError):
            resultados = []
        if resultados:
            break
    for res in resultados[:8]:
        url = res.get("url") or ""
        if url in usadas or url.lower().endswith((".svg", ".gif")):
            continue
        img = None
        for fuente in (url, res.get("thumbnail")):  # la miniatura de Openverse es el respaldo si el original falla
            if not fuente:
                continue
            try:
                r = cliente.get(fuente)
            except httpx.HTTPError:
                continue
            if r.status_code == 200 and r.headers.get("content-type", "").startswith("image/") \
                    and 10_000 < len(r.content) < 3_000_000:
                img = r
                break
        if img is not None:
            usadas.add(url)
            return img.content, {"titulo": res.get("title"), "autor": res.get("creator"),
                                 "licencia": f"CC {res.get('license', '').upper()}", "fuente": res.get("foreign_landing_url") or url}
    return None


def _reemplazar_imagenes(repo: Path, pedidas: list["Imagen"], fotos: list[str], tipo: str) -> list[dict]:
    """Cambia las fotos de la plantilla por fotos que encajen con el negocio (descargadas, no enlazadas)."""
    disponibles = imagenes_editables(repo)
    plan = [(i.archivo, i.busqueda) for i in pedidas if i.archivo in disponibles]
    if not plan:  # sin modelo: los temas de foto de la entrevista, en orden
        temas = fotos or [tipo]
        plan = [(rel, temas[n % len(temas)]) for n, rel in enumerate(disponibles)]
    hechos, usadas, creditos = [], set(), []
    with httpx.Client(timeout=15, follow_redirects=True, headers={"User-Agent": "OpenMeld/0.1 (https://github.com/felipevillamil200/openmeld)"}) as cliente:
        for rel, consulta in plan[:8]:
            encontrado = _buscar_foto(cliente, consulta, usadas)
            if not encontrado:
                hechos.append({"archivo": rel, "motivo": f"foto «{consulta}»", "aplicado": False,
                               "razon": "no se encontró una foto libre", "origen": "imagenes"})
                continue
            datos, credito = encontrado
            (repo / rel).write_bytes(datos)  # mismo nombre: el código que la importa no cambia
            creditos.append(f"- {rel}: «{credito['titulo']}» de {credito['autor']} ({credito['licencia']}) {credito['fuente']}")
            hechos.append({"archivo": rel, "motivo": f"foto «{consulta}»", "aplicado": True, "veces": 1,
                           "origen": "imagenes", **credito})
    if creditos:
        (repo / "CREDITOS-IMAGENES.md").write_text("# Créditos de imágenes (Openverse)\n\n" + "\n".join(creditos) + "\n",
                                                  encoding="utf-8")
    return hechos


def restos(repo: Path, archivos: list[str], marca: str | None) -> list[dict]:
    """Textos visibles que siguen en inglés o con la marca de la plantilla."""
    hallados = []
    for rel in archivos:
        if not rel.endswith((".tsx", ".jsx", ".html", ".vue", ".svelte")) or "/ui/" in rel:
            continue
        texto = (repo / rel).read_text(encoding="utf-8", errors="replace")
        candidatos = [m.group(1) for m in re.finditer(r">\s*([^<>{}]*[A-Za-z][^<>{}]*?)\s*<", texto)]
        candidatos += [m.group(2) for m in re.finditer(
            r'\b(placeholder|title|alt|aria-label|content)="([^"]{3,})"', texto)]
        candidatos += [m.group(1) for m in re.finditer(r'(?<![\w.=(\[])["\']([A-Z][^"\'\n]{2,80})["\']', texto)]
        for c in candidatos:
            c = " ".join(c.split())
            if len(c) < 3 or re.fullmatch(r"[\w\-/.:#]+", c) and " " not in c and not c[0].isupper():
                continue
            if (marca and marca.lower() in c.lower()) or len(INGLES.findall(c)) >= (1 if len(c.split()) <= 5 else 2):
                hallados.append({"archivo": rel, "texto": c[:120]})
        # Logo en imagen: casi siempre trae la marca de la plantilla dibujada.
        for m in re.finditer(r"<img[^>]*src=\{\s*(\w*logo\w*)\s*\}[^>]*>", texto, re.I):
            hallados.append({"archivo": rel, "texto": f"logo de la plantilla en imagen: {m.group(0)[:80]}"})
    vistos, unicos = set(), []
    for h in hallados:
        if (h["archivo"], h["texto"]) not in vistos:
            vistos.add((h["archivo"], h["texto"]))
            unicos.append(h)
    return unicos


def _aplicar(carpeta: Path, archivos: list[str], cambios: list[Cambio], origen: str) -> list[dict]:
    aplicados = []
    for c in cambios[:80]:
        p = carpeta / c.archivo
        registro = {"archivo": c.archivo, "motivo": c.motivo, "buscar": c.buscar[:200], "reemplazar": c.reemplazar[:200],
                    "origen": origen}
        if c.archivo not in archivos:
            aplicados.append({**registro, "aplicado": False, "razon": "archivo no permitido"})
            continue
        if razon := _seguro(c):
            aplicados.append({**registro, "aplicado": False, "razon": razon})
            continue
        texto = p.read_text(encoding="utf-8", errors="replace")
        veces = texto.count(c.buscar) if c.buscar else 0
        if not veces:
            aplicados.append({**registro, "aplicado": False, "razon": "el texto a buscar no está en el archivo"})
            continue
        p.write_text(texto.replace(c.buscar, c.reemplazar), encoding="utf-8")
        aplicados.append({**registro, "aplicado": True, "veces": veces})
    return aplicados


SISTEMA_ADAPTADOR = (
    "Eres el Adaptador de OpenForge. Conviertes un proyecto open source existente en la página real de un "
    "pequeño negocio, con cambios seguros de buscar → reemplazar. Cambias TODO el texto visible, la marca, "
    "los productos o servicios de ejemplo, los precios, las promociones y los estilos; no cambias la lógica, "
    "las dependencias ni agregas URLs, scripts o imports nuevos."
)


async def adaptar(zip_bytes: bytes, req: dict, categoria: dict, carpeta: Path, constructor: str | None,
                  solo_reglas: bool = False) -> dict:
    extraer(zip_bytes, carpeta)
    archivos = editables(carpeta)
    elegidos = sorted(archivos, key=lambda r: _prioridad(r, categoria.get("archivos_prioritarios", [])))
    contexto, total = [], 0
    for rel in elegidos:
        texto = (carpeta / rel).read_text(encoding="utf-8", errors="replace")
        if total + len(texto) > 40_000:
            continue
        contexto.append(f'<archivo ruta="{rel}">\n{texto}\n</archivo>')
        total += len(texto)
        if len(contexto) >= 14:
            break

    fotos = imagenes_editables(carpeta)
    marca = _marca_original(carpeta)
    con_modelo = not solo_reglas
    try:
        if solo_reglas:
            raise ia.IANoDisponible("corrección: solo reglas")
        plan = await ia.estructurado(
            "adaptacion", SISTEMA_ADAPTADOR,
            f"Requisitos del negocio:\n{req}\n\nArchivos que puedes editar: {', '.join(archivos)}\n"
            f"Imágenes que puedes cambiar (se descargan fotos nuevas con el mismo nombre): {', '.join(fotos) or 'ninguna'}\n"
            f"Marca original de la plantilla: {marca or 'desconocida'}\n\n"
            + "\n\n".join(contexto)
            + "\n\nDevuelve cambios «buscar → reemplazar» para que el sitio sea del negocio de verdad:\n"
              "1. Todo texto visible en español (títulos, menús, botones, pie de página, alt, title y meta de "
              "index.html). No dejes palabras en inglés ni el nombre de la plantilla.\n"
              "2. Portada, «sobre nosotros» y descripciones reescritas con los datos de los requisitos "
              "(nombre, ubicación, horario, contacto, tono).\n"
              "3. Productos, platos o servicios de ejemplo reemplazados por la oferta de los requisitos con precios en "
              "quetzales (Q). Si la plantilla tiene tarjetas de equipo, chefs o testimonios que no sirven, "
              "reutilízalas para mostrar la oferta (nombre, descripción corta y precio).\n"
              "4. Promociones o avisos que no encajan (p. ej. «Cyber Monday Sale», descuentos inventados) "
              "reescritos para el negocio o vaciados.\n"
              "5. En «imagenes», elige de la lista las fotos a cambiar y un tema en inglés que encaje con lo "
              "que muestra esa parte del sitio (usa los temas de «fotos» de los requisitos). Usa palabras "
              "visuales genéricas que un fotógrafo usaría (p. ej. 'sweet bread pastries bakery', 'latte art "
              "cup'), nunca nombres locales sueltos como 'pan dulce' o 'chapín'.\n"
              "6. Si el logo es una imagen con la marca de la plantilla (p. ej. <img src={Logo} .../>), "
              "reemplaza esa etiqueta <img> por el nombre del negocio en texto con un <span> y clases de "
              "Tailwind existentes; no borres el import.\n"
              "«buscar» debe copiarse exacto del archivo y ser único; prefiere bloques cortos de una línea.",
            Plan, max_tokens=8000)
    except ia.IANoDisponible:
        plan, con_modelo = _plan_respaldo(carpeta, archivos, req, categoria.get("traducciones_es", {})), False

    aplicados = _aplicar(carpeta, archivos, plan.cambios, "modelo" if con_modelo else "reglas")

    # Revisión final: busca textos en inglés o con la marca de la plantilla y pide al modelo que los corrija.
    pendientes = restos(carpeta, archivos, marca)
    revision = {"encontrados": len(pendientes), "corregidos": 0, "pendientes": []}
    if pendientes and con_modelo:
        afectados = sorted({h["archivo"] for h in pendientes})
        cuerpo, total = [], 0
        for rel in afectados:
            texto = (carpeta / rel).read_text(encoding="utf-8", errors="replace")
            if total + len(texto) > 40_000:
                continue
            cuerpo.append(f'<archivo ruta="{rel}">\n{texto}\n</archivo>')
            total += len(texto)
        lista = "\n".join(f"- {h['archivo']}: {h['texto']}" for h in pendientes[:60])
        try:
            correccion = await ia.estructurado(
                "adaptacion", SISTEMA_ADAPTADOR,
                f"Requisitos del negocio:\n{req}\n\nRevisión final. Estos textos visibles siguen en inglés o con "
                f"la marca de la plantilla ({marca or 'desconocida'}):\n{lista}\n\n" + "\n\n".join(cuerpo)
                + "\n\nDevuelve cambios «buscar → reemplazar» que los pasen a español y al negocio. Ignora "
                  "nombres de clases CSS, rutas e identificadores de código. «buscar» debe copiarse exacto.",
                Plan, max_tokens=6000)
            hechos = _aplicar(carpeta, archivos, correccion.cambios, "revision")
            aplicados += hechos
            revision["corregidos"] = sum(1 for h in hechos if h.get("aplicado"))
        except ia.IANoDisponible:
            pass
    elif pendientes and req.get("idioma", "").lower().startswith("espa"):
        for rel in sorted({h["archivo"] for h in pendientes}):
            texto = (carpeta / rel).read_text(encoding="utf-8", errors="replace")
            aplicados += _aplicar(carpeta, archivos, _traducir(rel, texto, categoria.get("traducciones_es", {})), "revision")
    revision["pendientes"] = restos(carpeta, archivos, marca)[:30]

    imagenes = _reemplazar_imagenes(carpeta, plan.imagenes, req.get("fotos") or [], req.get("tipo", ""))
    aplicados += imagenes

    tema = _aplicar_tema(carpeta, archivos, req)
    vista_previa = tema + (_preparar_vista_previa(carpeta, archivos) if constructor == "Vite" else [])
    return {"resumen": plan.resumen, "cambios": aplicados, "vista_previa": vista_previa,
            "archivos_editables": len(archivos), "archivos_leidos": len(contexto), "con_modelo": con_modelo,
            "revision": revision, "imagenes": [i for i in imagenes if i.get("aplicado")]}
