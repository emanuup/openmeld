"""Datos vivos de GitHub: licencia, estrellas, último cambio y el texto completo de la licencia.

Si GitHub no responde (sin red o límite de consultas), se usa lo que el catálogo ya tiene registrado y
se marca `fuente: "catalogo"`, para que nadie confunda un dato guardado con uno vivo.
Con GITHUB_TOKEN el límite sube de 60 a 5 000 consultas por hora.
"""
import asyncio
import base64
import os

import httpx

API = "https://api.github.com"


def _cliente() -> httpx.AsyncClient:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "openforge"}
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    return httpx.AsyncClient(timeout=8.0, headers=headers)


async def _datos(client: httpx.AsyncClient, pieza: dict) -> dict:
    try:
        r = await client.get(f"{API}/repos/{pieza['repo']}")
        r.raise_for_status()
        d = r.json()
        return {
            **pieza,
            "licencia": (d.get("license") or {}).get("spdx_id") or "NOASSERTION",
            "estrellas": d.get("stargazers_count"),
            "ultimo_cambio": (d.get("pushed_at") or "")[:10],
            "descripcion_repo": d.get("description"),
            "url": d.get("html_url"),
            "fuente": "github",
        }
    except (httpx.HTTPError, ValueError):
        return {**pieza, "licencia": pieza.get("licencia_conocida") or "NOASSERTION", "estrellas": None,
                "ultimo_cambio": None, "descripcion_repo": None,
                "url": f"https://github.com/{pieza['repo']}", "fuente": "catalogo"}


async def consultar(piezas: list[dict]) -> list[dict]:
    """Completa cada pieza del catálogo con sus datos vivos de GitHub."""
    async with _cliente() as client:
        return list(await asyncio.gather(*(_datos(client, p) for p in piezas)))


async def _licencia(client: httpx.AsyncClient, repo: str) -> str | None:
    try:
        r = await client.get(f"{API}/repos/{repo}/license")
        r.raise_for_status()
        return base64.b64decode(r.json()["content"]).decode("utf-8", errors="replace")
    except (httpx.HTTPError, ValueError, KeyError):
        return None


async def textos_de_licencia(repos: list[str]) -> dict[str, str | None]:
    """Descarga el archivo LICENSE de cada repo; None si no se pudo."""
    async with _cliente() as client:
        textos = await asyncio.gather(*(_licencia(client, r) for r in repos))
    return dict(zip(repos, textos))


# --- Investigación de repositorios completos (OpenForge) -----------------------------------------

def _resumen_repo(d: dict) -> dict:
    return {
        "repo": d["full_name"],
        "url": d.get("html_url"),
        "descripcion": d.get("description") or "",
        "estrellas": d.get("stargazers_count") or 0,
        "licencia": (d.get("license") or {}).get("spdx_id") or "NOASSERTION",
        "ultimo_cambio": (d.get("pushed_at") or "")[:10],
        "tamano_kb": d.get("size") or 0,
        "rama": d.get("default_branch") or "main",
        "archivado": bool(d.get("archived")),
        "lenguaje": d.get("language"),
        "temas": d.get("topics") or [],
    }


async def buscar_repos(consultas: list[str], por_consulta: int = 6, relevancia: bool = False) -> tuple[list[dict], list[str]]:
    """Busca en GitHub con cada consulta. Devuelve (repos sin duplicar, consultas que fallaron)."""
    vistos: dict[str, dict] = {}
    fallidas: list[str] = []
    async with _cliente() as client:
        for q in consultas:
            try:
                r = await client.get(f"{API}/search/repositories",
                                     params={"q": q, "per_page": por_consulta, **({} if relevancia else {"sort":"stars","order":"desc"})})
                r.raise_for_status()
                for d in r.json().get("items", []):
                    vistos.setdefault(d["full_name"], _resumen_repo(d))
            except (httpx.HTTPError, ValueError, KeyError):
                fallidas.append(q)
    return list(vistos.values()), fallidas


async def repo(nombre: str) -> dict | None:
    async with _cliente() as client:
        try:
            r = await client.get(f"{API}/repos/{nombre}")
            r.raise_for_status()
            return _resumen_repo(r.json())
        except (httpx.HTTPError, ValueError, KeyError):
            return None


async def archivo_json(nombre: str, ruta: str,ref=None) -> dict | None:
    """Lee un archivo JSON del repo (p. ej. package.json) sin descargarlo entero."""
    import json

    async with _cliente() as client:
        try:
            r = await client.get(f"{API}/repos/{nombre}/contents/{ruta}",params={"ref":ref} if ref else None)
            if r.status_code == 404:
                return None
            r.raise_for_status()
            return json.loads(base64.b64decode(r.json()["content"]))
        except (httpx.HTTPError, ValueError, KeyError):
            return None


async def commit(nombre: str, rama: str) -> str:
    """Resolve once; scan and build the same immutable GitHub revision."""
    import re
    from urllib.parse import quote
    async with _cliente() as client:
        r = await client.get(f"{API}/repos/{nombre}/commits/{quote(rama, safe='')}")
        r.raise_for_status()
        sha = r.json().get("sha", "")
        if not re.fullmatch(r"[a-f0-9]{40}", sha):
            raise ValueError("GitHub no devolvió un commit verificable.")
        return sha


async def descargar(nombre: str, rama: str, limite_mb: int = 80) -> bytes:
    """Descarga el repositorio completo como .zip (con tope de tamaño)."""
    async with _cliente() as client:
        client.timeout = httpx.Timeout(120.0)
        async with client.stream("GET", f"{API}/repos/{nombre}/zipball/{rama}", follow_redirects=True) as r:
            r.raise_for_status()
            partes, total = [], 0
            async for trozo in r.aiter_bytes():
                total += len(trozo)
                if total > limite_mb * 1024 * 1024:
                    raise ValueError(f"el repositorio pesa más de {limite_mb} MB")
                partes.append(trozo)
    return b"".join(partes)
