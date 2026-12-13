"""Motor de validación: herramientas convencionales, no IA.

Detecta la tecnología del proyecto y corre lo que aplica: instalación, ESLint, construcción, npm audit,
Semgrep y Trivy (si están instalados), pruebas del proyecto y una prueba de humo sobre la vista previa.
Una herramienta que no está instalada aparece como «omitida» con el motivo: nunca se marca como
superada una prueba que no se ejecutó.
"""
import asyncio
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

import httpx

from . import navegador, sandbox, preflight

# OPENFORGE_FAST=1: timeouts cortos y sin segundo build de deploy (demo / latencia)
_RAPIDO = os.getenv("OPENFORGE_FAST", "1") == "1"


def _r(id: str, nombre: str, categoria: str, herramienta: str, estado: str, detalle: str, segundos: int = 0) -> dict:
    return {"id": id, "nombre": nombre, "categoria": categoria, "herramienta": herramienta, "estado": estado,
            "detalle": detalle, "segundos": segundos}


def _cola(salida: str, n: int = 3) -> str:
    from ..herramientas.github_investigacion import _ocultar_secretos
    lineas = [l.strip() for l,_ in _ocultar_secretos(salida) if l.strip()]
    return " · ".join(lineas[-n:])[:400]


def detectar(repo: Path) -> dict:
    if (repo / "package.json").exists():
        pkg = json.loads((repo / "package.json").read_text(encoding="utf-8", errors="replace"))
        deps = {**pkg.get("dependencies", {}), **pkg.get("devDependencies", {})}
        return {"pila": "node", "scripts": pkg.get("scripts", {}), "vite": "vite" in deps}
    if (repo / "requirements.txt").exists() or (repo / "pyproject.toml").exists():
        return {"pila": "python", "scripts": {}, "vite": False}
    return {"pila": "desconocida", "scripts": {}, "vite": False}


async def validar(repo: Path, base: str, dist_destino: Path, url_vista_previa: str,
                  nombre_negocio: str = "", captura: Path | None = None, despliegue: Path | None = None,
                  inventario_destino: Path | None = None, runtime_datos: bool=False) -> list[dict]:
    info = detectar(repo)
    res: list[dict] = []
    licencia = next((p.name for p in repo.iterdir() if p.name.upper().startswith(("LICENSE", "LICENCE", "COPYING"))), None)
    res.append(_r("licencia", "Aviso de licencia conservado", "Licencias", "OpenForge", "ok" if licencia else "fallo",
                  f"{licencia} se entrega con el proyecto" if licencia else "el proyecto no trae archivo de licencia"))
    if info["pila"] != "node":
        res.append(_r("pila", "Tecnología soportada", "Construcción", "OpenForge", "fallo",
                      f"pila {info['pila']}: el MVP construye proyectos Node (npm)"))
        return res
    if not licencia:
        raise ValueError("La base no conserva un archivo de licencia.")
    if sandbox.modo() != "docker":
        raise ValueError("Docker es obligatorio para ejecutar código de terceros.")
    seguridad = await preflight.revisar(repo)
    if seguridad["estado"] != "sin_hallazgos":
        raise ValueError("Revisión previa de la copia adaptada incompleta o con hallazgos; instalación bloqueada.")
    res.extend(_r("preflight_"+str(i), p["nombre"], "Seguridad", p["nombre"], "ok", p["detalle"])
               for i,p in enumerate(seguridad["pruebas"]))
    scripts = info["scripts"]

    # 1. Instalación (sin scripts de instalación: es donde un paquete malicioso ejecutaría código)
    r = await sandbox.ejecutar(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--loglevel=error"],
                               repo, timeout=420, red=True)
    ok = r["codigo"] == 0
    res.append(_r("instalacion", "Instalación de dependencias", "Construcción", "npm ci --ignore-scripts",
                  "ok" if ok else "fallo", "dependencias instaladas" if ok else _cola(r["salida"]), r["segundos"]))
    if not ok:
        return res

    # Scan installed artifacts before any project/dependency script is invoked.
    if (repo/"node_modules").is_dir():
        with tempfile.TemporaryDirectory(prefix="openmeld-installed-scan-") as d:
            av = await preflight.antivirus(repo/"node_modules", Path(d))
            guard = await preflight.cadena_suministro.guarddog(repo/"node_modules", Path(d))
        if guard["estado"] != "ok":
            raise ValueError(f"GuardDog ({guard['estado']}): {guard['detalle']} No se ejecutarán scripts.")
        res.append(_r("guarddog_deps", "GuardDog de dependencias", "Seguridad", "GuardDog", "ok", guard["detalle"]))
        if av["estado"] != "ok":
            raise ValueError("Antivirus de dependencias incompleto o con hallazgos. No se ejecutarán scripts.")
        res.append(_r("av_deps", "Antivirus de dependencias", "Seguridad", "Antivirus", "ok", av["detalle"]))

    # Audit actual locked dependencies BEFORE any untrusted build/lint/test script.
    audit = await sandbox.ejecutar(["npm","audit","--json","--audit-level=high"],repo,timeout=120,red=True)
    try:
        v = json.loads(audit["salida"])["metadata"]["vulnerabilities"]
        if audit["codigo"] not in (0,1) or not all(isinstance(v.get(k),int) for k in ("high","critical","total")):
            raise ValueError
        if v["high"] or v["critical"]:
            raise ValueError
    except (ValueError, KeyError, TypeError):
        raise ValueError("npm audit no concluyó o detectó vulnerabilidades altas/críticas. No se ejecutarán scripts.")
    res.append(_r("npm_audit","Vulnerabilidades conocidas","Seguridad","npm audit",
                  "aviso" if v["total"] else "ok",f"{v['total']} vulnerabilidades; ninguna alta/crítica."))

    if inventario_destino is not None:
        from .. import dependencias_integracion
        filas=dependencias_integracion.inventariar(repo,inventario_destino)
        res.append(_r("licencias_dependencias","Licencias de dependencias instaladas","Licencias","Inventario npm","ok",
                      f"{len(filas)} paquetes revisados, con avisos conservados."))
    # 2. Calidad
    if "lint" in scripts:
        r = await sandbox.ejecutar(["npm", "--ignore-scripts", "run", "lint"], repo, timeout=180)
        m = re.search(r"(\d+) problems?", r["salida"])
        res.append(_r("eslint", "Calidad del código", "Calidad", "ESLint (script lint del proyecto)",
                      "ok" if r["codigo"] == 0 else "aviso",
                      "sin problemas" if r["codigo"] == 0 else (f"{m.group(1)} problemas" if m else _cola(r["salida"], 2)),
                      r["segundos"]))
    else:
        res.append(_r("eslint", "Calidad del código", "Calidad", "ESLint", "omitida", "el proyecto no define un script lint"))

    # 3. Construcción
    args = ["npm", "--ignore-scripts", "run", "build"] + (["--", f"--base={base}"] if info["vite"] else [])
    r = await sandbox.ejecutar(args, repo, timeout=300)
    dist = next((repo / d for d in ("dist", "build", "out") if (repo / d / "index.html").exists()), None)
    construido = r["codigo"] == 0 and dist is not None
    peso = preflight.arbol_seguro(dist)//1024 if construido else 0
    res.append(_r("build", "Construcción", "Construcción", "npm run build", "ok" if construido else "fallo",
                  f"{dist.name}/ generado ({peso} KB)" if construido else _cola(r["salida"]), r["segundos"]))

    t_test = 90 if _RAPIDO else 240

    async def _npm_test():
        test = scripts.get("test", "")
        if not test or "no test specified" in test:
            return _r("pruebas", "Pruebas del proyecto", "Pruebas", "npm test", "omitida",
                      "el proyecto no define un script test")
        r = await sandbox.ejecutar(["npm", "--ignore-scripts", "test"], repo, timeout=t_test)
        return _r("pruebas", "Pruebas del proyecto", "Pruebas", "npm test",
                  "ok" if r["codigo"] == 0 else "fallo",
                  "pasaron" if r["codigo"] == 0 else _cola(r["salida"]), r["segundos"])

    res.append(await _npm_test())

    # 7. Prueba de humo: la vista previa responde y carga su JavaScript
    if construido:
        preflight.arbol_seguro(dist)
        with tempfile.TemporaryDirectory(prefix="openmeld-output-scan-") as d:
            av = await preflight.antivirus(dist, Path(d))
        if av["estado"] != "ok":
            raise ValueError("Antivirus del resultado incompleto o con hallazgos; vista previa bloqueada.")
        res.append(_r("av_dist", "Antivirus de resultado", "Seguridad", "Antivirus", "ok", av["detalle"]))
        if dist_destino.exists():
            shutil.rmtree(dist_destino)
        shutil.copytree(dist, dist_destino)
        if runtime_datos:
            return res  # Separate, isolated runtime performs the HTTP/browser checks.
        # Segundo build solo si hace falta deploy y no estamos en modo rápido
        if despliegue is not None and info["vite"] and not _RAPIDO:
            r = await sandbox.ejecutar(["npm", "--ignore-scripts", "run", "build", "--", "--base=/", "--outDir=dist-openforge"],
                                       repo, timeout=300)
            if r["codigo"] == 0 and (repo / "dist-openforge" / "index.html").exists():
                preflight.arbol_seguro(repo/"dist-openforge")
                with tempfile.TemporaryDirectory(prefix="openmeld-deploy-scan-") as d:
                    av = await preflight.antivirus(repo/"dist-openforge", Path(d))
                if av["estado"] != "ok":
                    raise ValueError("El artefacto de despliegue no completó el antivirus.")
                if despliegue.exists():
                    shutil.rmtree(despliegue)
                shutil.move(str(repo / "dist-openforge"), despliegue)
        elif despliegue is not None and info["vite"] and _RAPIDO:
            # reutilizar dist de preview (base distinta, pero evita +1 build en demo)
            if despliegue.exists():
                shutil.rmtree(despliegue)
            shutil.copytree(dist, despliegue)
        humo = await _humo(url_vista_previa)
        res.append(humo)
        if not navegador.disponible():
            res.append(_r("navegador", "Recorrido de un cliente", "Pruebas", "Playwright", "omitida",
                          "Playwright no está instalado en este servidor"))
        elif humo["estado"] == "ok" and captura is not None:
            res.append(await navegador.probar(url_vista_previa, nombre_negocio, captura))
        elif humo["estado"] != "ok":
            res.append(_r("navegador", "Recorrido de un cliente", "Pruebas", "Playwright", "omitida",
                          "omitido: la prueba de humo falló"))
    return res


async def _humo(url: str) -> dict:
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            from . import acceso_previa
            pagina = await c.get(url,headers=acceso_previa.cabeceras(url))
            scripts = re.findall(r'<script[^>]+src="([^"]+)"', pagina.text)
            base_url=httpx.URL(url)
            cargados=[]
            for s in scripts:
                destino=base_url.join(s)
                if (destino.scheme,destino.host,destino.port)!=(base_url.scheme,base_url.host,base_url.port) or not destino.path.startswith(base_url.path):
                    cargados.append(False)
                else:
                    cargados.append((await c.get(destino,headers=acceso_previa.cabeceras(destino))).status_code==200)
        ok = pagina.status_code == 200 and bool(scripts) and all(cargados)
        detalle = (f"la página responde y carga {len(scripts)} script(s)" if ok
                   else f"respuesta {pagina.status_code}, scripts cargados {sum(cargados)}/{len(scripts)}")
    except httpx.HTTPError as exc:
        ok, detalle = False, f"no respondió: {exc.__class__.__name__}"
    return _r("humo", "La vista previa abre", "Pruebas", "Prueba de humo HTTP", "ok" if ok else "fallo", detalle)
