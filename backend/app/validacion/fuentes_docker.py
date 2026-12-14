"""Source-level audit for general Docker projects, distinct from npm build eligibility."""
import asyncio
import json
import re
import shutil
import tempfile
from pathlib import Path
import httpx
from . import cadena_suministro as cs

# Manifests are evidence of dependencies, not a list of allowed frameworks.
_DECLARACIONES={"package.json","package-lock.json","npm-shrinkwrap.json","pnpm-lock.yaml","yarn.lock",
 "pyproject.toml","poetry.lock","uv.lock","pipfile","pipfile.lock","setup.py","setup.cfg",
 "go.mod","go.sum","cargo.toml","cargo.lock","pom.xml","build.gradle","build.gradle.kts","gradle.lockfile",
 "composer.json","composer.lock","gemfile","gemfile.lock","packages.lock.json","packages.config",
 "pubspec.yaml","pubspec.lock","mix.exs","mix.lock","conanfile.txt","conan.lock","vcpkg.json"}
_ARCHIVOS={".jar",".war",".ear",".whl",".so",".dll",".exe",".dylib",".a",".o",".deb",".rpm",".tgz",".zip",".tar",".gz"}

def declaraciones(repo):
    found=[]
    for p in repo.rglob("*"):
        if not p.is_file():continue
        n=p.name.casefold()
        if n in _DECLARACIONES or n.startswith("requirements") and n.endswith(".txt") or p.suffix.casefold() in {".csproj",".fsproj"}:
            # An explicitly empty requirements file declares no Python dependencies.
            if n.startswith("requirements") and n.endswith(".txt") and not any(x.strip() and not x.lstrip().startswith("#") for x in p.read_text(encoding="utf-8").splitlines()):continue
            found.append(p.relative_to(repo).as_posix())
    return sorted(found)

def manifiesto(repo):
    from . import preflight
    try:
        preflight.arbol_seguro(repo)
        if any(p.is_file() and (p.suffix.casefold() in _ARCHIVOS or p.name.casefold() in (".semgrepignore",".npmrc",".trivyignore",".trivyignore.yaml")) for p in repo.rglob("*")):
            return cs.prueba("Manifiesto de fuente","pendiente","Artefactos compilados o configuración de escáner/registro requieren revisión.")
        ds=declaraciones(repo)
        # Do not let nested npm projects bypass their exact registry lock gate.
        for p in repo.rglob("package.json"):
            if preflight.manifiesto(p.parent)["estado"]!="ok":
                return cs.prueba("Manifiesto de fuente","pendiente","Manifiesto npm anidado sin lock reproducible.")
        return cs.prueba("Manifiesto de fuente","ok",f"{len(ds)} declaraciones de dependencias detectadas; se contrastan con Trivy y OSV. No presupone un constructor.")
    except (OSError,ValueError,UnicodeError):return cs.prueba("Manifiesto de fuente","pendiente","Inventario de fuente no verificable.")

async def inventario(repo,cwd):
    """Return Trivy report and PURLs, never raw scanner results to the model."""
    from . import preflight
    exe=shutil.which("trivy")
    if not exe:raise ValueError("Trivy no está instalado.")
    code,out=await preflight._run(exe,["fs","--config","","--ignorefile","","--secret-config","","--scanners","vuln,secret",
        "--list-all-pkgs","--include-dev-deps","--format","json","--quiet","--skip-version-check","--timeout","2m",str(repo)],cwd,150)
    data=json.loads(out)
    if code!=0 or not isinstance(data,dict) or not isinstance(data.get("SchemaVersion"),int):raise ValueError("Inventario Trivy incompleto.")
    rows=data.get("Results") or []
    if not isinstance(rows,list):raise ValueError("Resultados Trivy inválidos.")
    packages=[]
    for row in rows:
        for p in row.get("Packages") or []:
            url=(p.get("Identifier") or {}).get("PURL")
            if not isinstance(url,str) or not url.startswith("pkg:") or "@" not in url or len(url)>1000:
                raise ValueError("Dependencia sin identidad PURL verificable.")
            packages.append(url)
    if declaraciones(repo) and not packages:raise ValueError("Las declaraciones no produjeron un inventario de dependencias.")
    grave=sum(v.get("Severity") in ("HIGH","CRITICAL") for r in rows for v in r.get("Vulnerabilities") or [])
    sec=sum(len(r.get("Secrets") or []) for r in rows)
    return cs.prueba("Trivy","bloqueado" if grave or sec else "ok",f"{len(set(packages))} paquetes inventariados; {grave} vulnerabilidades altas/críticas y {sec} posibles secretos."),sorted(set(packages))

async def osv_purls(items):
    ids=set()
    async with httpx.AsyncClient(timeout=15,trust_env=False,follow_redirects=False) as c:
        for i in range(0,len(items),100):
            q=[{"package":{"purl":p}} for p in items[i:i+100]]
            for _ in range(5):
                if not q:break
                r=await c.post(cs.OSV,json={"queries":q});r.raise_for_status()
                rows=r.json()["results"]
                if len(rows)!=len(q):raise ValueError("Respuesta OSV incompleta.")
                nextq=[]
                for query,row in zip(q,rows):
                    if set(row)-{"vulns","next_page_token"}:raise ValueError("Respuesta OSV inválida.")
                    for v in row.get("vulns",[]):
                        if cs._MAL.fullmatch(v["id"]):ids.add(v["id"])
                    if token:=row.get("next_page_token"):nextq.append({**query,"page_token":token})
                q=nextq
            if q:raise ValueError("Paginación OSV incompleta.")
    return ids

async def revisar(repo,progreso=None,incluir_guarddog=True):
    from . import preflight
    checks=[]
    async def report(id,r):
        checks.append(r)
        if progreso:await progreso(id,r["estado"],r)
    async def start(id):
        if progreso:await progreso(id,"analizando",None)
    await start("manifiesto");await report("manifiesto",manifiesto(repo))
    if checks[0]["estado"]=="ok":
        with tempfile.TemporaryDirectory(prefix="openmeld-general-source-") as tmp:
            cwd=Path(tmp)
            for id,fn in (("antivirus",preflight.antivirus),("semgrep",preflight.semgrep)):
                await start(id);await report(id,await fn(repo,cwd))
            await start("trivy")
            packages=None
            try:r,packages=await inventario(repo,cwd)
            except (OSError,ValueError,TypeError,KeyError,AttributeError):r=cs.prueba("Trivy","pendiente","No se obtuvo inventario verificable de la fuente.")
            await report("trivy",r)
            if incluir_guarddog:
                await start("guarddog")
                await report("guarddog",await cs.guarddog(repo,cwd) if any(repo.rglob("package.json")) or any(repo.rglob("*.py")) else cs.prueba("GuardDog","pendiente","Ecosistema sin análisis heurístico disponible."))
            await start("openssf")
            try:
                if packages is None:raise ValueError
                ids=await asyncio.wait_for(osv_purls(packages),timeout=90)
                r=cs.prueba("OpenSSF Malicious Packages","bloqueado" if ids else "ok",f"{len(packages)} identidades de dependencias declaradas contrastadas con OSV; {len(ids)} avisos MAL. La auditoría de imágenes es independiente.")
            except (OSError,ValueError,KeyError,TypeError,httpx.HTTPError,asyncio.TimeoutError):r=cs.prueba("OpenSSF Malicious Packages","pendiente","Inventario de dependencias no contrastado.")
            await report("openssf",r)
    return {"estado":preflight.estado_controles(checks),"pruebas":checks,"autenticacion":preflight.autenticacion(repo),"stack":preflight.stack(repo)}
