"""Source-level audit for general Docker projects, distinct from npm build eligibility."""
import asyncio
import json
import re
import shutil
import tempfile
import xml.etree.ElementTree as ET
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

def es_declaracion(ruta):
    p=Path(ruta)
    n=p.name.casefold()
    return (n in _DECLARACIONES or n.startswith("requirements") and n.endswith(".txt") or
            p.suffix.casefold() in {".csproj",".fsproj"})

def declaraciones(repo):
    found=[]
    for p in repo.rglob("*"):
        if not p.is_file():continue
        n=p.name.casefold()
        if es_declaracion(p):
            # An explicitly empty requirements file declares no Python dependencies.
            if n.startswith("requirements") and n.endswith(".txt") and not any(x.strip() and not x.lstrip().startswith("#") for x in p.read_text(encoding="utf-8").splitlines()):continue
            found.append(p.relative_to(repo).as_posix())
    return sorted(found)

def manifiesto(repo):
    from . import preflight
    try:
        preflight.arbol_seguro(repo)
        marcados = sorted(p.relative_to(repo).as_posix() for p in repo.rglob("*") if p.is_file() and (p.suffix.casefold() in _ARCHIVOS or p.name.casefold() in (".semgrepignore",".npmrc",".trivyignore",".trivyignore.yaml")))
        if marcados:
            muestra = ", ".join(preflight._nombre_visible(m, 60) for m in marcados[:3])
            mas = f" y {len(marcados) - 3} más" if len(marcados) > 3 else ""
            return cs.prueba("Manifiesto de fuente","pendiente",f"Artefactos compilados o configuración de escáner/registro requieren revisión: {muestra}{mas}.")
        ds=declaraciones(repo)
        # Do not let nested npm projects bypass their exact registry lock gate.
        for p in repo.rglob("package.json"):
            if preflight.manifiesto(p.parent)["estado"]!="ok":
                return cs.prueba("Manifiesto de fuente","pendiente",f"Manifiesto npm sin lock reproducible: {preflight._nombre_visible(p.relative_to(repo).as_posix(), 60)}.")
        return cs.prueba("Manifiesto de fuente","ok",f"{len(ds)} declaraciones de dependencias detectadas; se contrastan con Trivy y OSV. No presupone un constructor.")
    except (OSError,ValueError,UnicodeError):return cs.prueba("Manifiesto de fuente","pendiente","Inventario de fuente no verificable.")

def _raiz_maven_propia(repo,row,p,url):
    """Exclude only the scanner's verified source-project identity, never
    installed JAR identities. Vulnerability and secret results are unchanged.
    """
    if row.get("Type")!="pom" or p.get("Relationship")!="root":
        return False
    target=row.get("Target")
    if not isinstance(target,str):return False
    rel=Path(target)
    if rel.is_absolute() or ".." in rel.parts or rel.name!="pom.xml":
        return False
    source=repo/rel
    try:
        if not source.is_file() or source.is_symlink() or not source.resolve().is_relative_to(repo.resolve()) or source.stat().st_size>1000000:
            return False
        raw=source.read_bytes()
        if b"<!doctype" in raw.lower() or b"<!entity" in raw.lower():return False
        root=ET.fromstring(raw)
        prefix="{http://maven.apache.org/POM/4.0.0}" if root.tag.startswith("{") else ""
        if root.tag!=prefix+"project":return False
        fields=[root.findall(prefix+k) for k in ("groupId","artifactId","version")]
        if any(len(xs)!=1 for xs in fields):return False
        group,artifact,version=[(xs[0].text or "").strip() for xs in fields]
        if any(not re.fullmatch(r"[A-Za-z0-9_.+-]+",x) for x in (group,artifact,version)):return False
        return url=="pkg:maven/"+group+"/"+artifact+"@"+version and p.get("Name")==group+":"+artifact and p.get("Version")==version
    except (OSError,ValueError,ET.ParseError):
        return False


async def _inventario_trivy(repo,cwd,*,instalado=False):
    """Use each scanner target for the kind of evidence it actually sees.

    Filesystem scans declarations; rootfs scans installed packages and JARs.
    The rootfs CLI does not support --include-dev-deps.
    """
    from . import preflight
    exe=shutil.which("trivy")
    if not exe:raise ValueError("Trivy no está instalado.")
    target="rootfs" if instalado else "fs"
    flags=["--pkg-types","library"] if instalado else ["--include-dev-deps"]
    code,out=await preflight._run(exe,[target,"--config","","--ignorefile","","--secret-config","","--scanners","vuln,secret",
        "--list-all-pkgs",*flags,"--format","json","--quiet","--skip-version-check","--timeout","2m",str(repo)],cwd,150)
    data=json.loads(out)
    if code!=0 or not isinstance(data,dict) or not isinstance(data.get("SchemaVersion"),int):raise ValueError("Inventario Trivy incompleto.")
    rows=data.get("Results") or []
    if not isinstance(rows,list):raise ValueError("Resultados Trivy inválidos.")
    packages=[]
    for row in rows:
        for p in row.get("Packages") or []:
            url=(p.get("Identifier") or {}).get("PURL")
            if not instalado and _raiz_maven_propia(repo,row,p,url):continue
            # Trivy can report the project's own unversioned root (Go modules,
            # among others). It is not an external package. Do not mistake it
            # for an unidentifiable dependency or omit versioned dependencies.
            if (not instalado and p.get("Relationship")=="root" and not p.get("Version") and isinstance(url,str)
                    and url.startswith("pkg:") and "@" not in url):
                continue
            if not isinstance(url,str) or not url.startswith("pkg:") or "@" not in url or len(url)>1000:
                raise ValueError("Dependencia sin identidad PURL verificable.")
            packages.append(url)
    grave=sum(v.get("Severity") in ("HIGH","CRITICAL") for r in rows for v in r.get("Vulnerabilities") or [])
    sec=sum(len(r.get("Secrets") or []) for r in rows)
    return set(packages),grave,sec


async def inventario(repo,cwd,*,exigir_paquetes=True,instalado=False):
    """Return combined source/installed evidence, failing closed on either scan."""
    packages,grave,sec=await _inventario_trivy(repo,cwd)
    if instalado:
        installed,g,s=await _inventario_trivy(repo,cwd,instalado=True)
        packages|=installed
        grave+=g;sec+=s
    if exigir_paquetes and declaraciones(repo) and not packages:raise ValueError("Las declaraciones no produjeron un inventario de dependencias.")
    mode="fuente y artefactos instalados" if instalado else "fuente"
    return cs.prueba("Trivy","aviso" if grave or sec else "ok",f"{mode}: {len(packages)} paquetes inventariados; {grave} hallazgos de vulnerabilidad altos/críticos y {sec} posibles secretos (pueden repetirse entre análisis)."),sorted(packages)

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

async def revisar(repo,progreso=None,incluir_guarddog=True,*,controles_a_ejecutar=None,pruebas_previas=None):
    from . import preflight
    seleccionados=set(controles_a_ejecutar) if controles_a_ejecutar is not None else {i for i,_ in preflight.CONTROLES}
    previas=dict(pruebas_previas or {})
    checks={}
    async def report(id,r):
        checks[id]=r
        if progreso:await progreso(id,r["estado"],r)
    async def start(id):
        if progreso:await progreso(id,"analizando",None)
    if "manifiesto" in seleccionados or "manifiesto" not in previas:
        await start("manifiesto");await report("manifiesto",manifiesto(repo))
    else:
        checks["manifiesto"]=previas["manifiesto"]
    if checks["manifiesto"]["estado"]=="ok":
        with tempfile.TemporaryDirectory(prefix="openmeld-general-source-") as tmp:
            cwd=Path(tmp)
            inventario_cache={"packages":None}
            async def get_or_run(id,fn):
                if id not in seleccionados and id in previas:
                    checks[id]=previas[id]
                    return
                await start(id)
                try:
                    await report(id,await fn())
                except (OSError,ValueError,TypeError,KeyError,AttributeError,httpx.HTTPError,asyncio.TimeoutError):
                    await report(id,cs.prueba(dict(preflight.CONTROLES)[id],"pendiente","No se obtuvo evidencia verificable para este control."))
            await get_or_run("antivirus",lambda:preflight.antivirus(repo,cwd))
            await get_or_run("semgrep",lambda:preflight.semgrep(repo,cwd))
            async def scan_trivy():
                try:
                    r,packages=await inventario(repo,cwd)
                    inventario_cache["packages"]=packages
                    return r
                except (OSError,ValueError,TypeError,KeyError,AttributeError):
                    return cs.prueba("Trivy","pendiente","No se obtuvo inventario verificable de la fuente.")
            await get_or_run("trivy",scan_trivy)
            if incluir_guarddog:
                await get_or_run("guarddog",lambda:cs.guarddog(repo,cwd) if any(repo.rglob("package.json")) or any(repo.rglob("*.py")) else cs.prueba("GuardDog","pendiente","Ecosistema sin analisis heuristico disponible."))
            async def scan_openssf():
                try:
                    packages=inventario_cache["packages"]
                    if packages is None:
                        packages,_,_=await _inventario_trivy(repo,cwd)
                    ids=await asyncio.wait_for(osv_purls(packages),timeout=90)
                    return cs.prueba("OpenSSF Malicious Packages","bloqueado" if ids else "ok",f"{len(packages)} identidades de dependencias declaradas contrastadas con OSV; {len(ids)} avisos MAL. La auditoria de imagenes es independiente.")
                except (OSError,ValueError,KeyError,TypeError,httpx.HTTPError,asyncio.TimeoutError):
                    return cs.prueba("OpenSSF Malicious Packages","pendiente","Inventario de dependencias no contrastado.")
            await get_or_run("openssf",scan_openssf)
    else:
        for id,name in preflight.CONTROLES[1:]:
            if id=="guarddog" and not incluir_guarddog:continue
            checks[id]=cs.prueba(name,"pendiente","No se ejecuto porque el control de manifiesto no fue concluyente.")
    ordered=[checks[i] for i,_ in preflight.CONTROLES if i in checks]
    return {"estado":preflight.estado_controles(ordered),"pruebas":ordered,
            "autenticacion":preflight.autenticacion(repo),"stack":preflight.stack(repo)}
