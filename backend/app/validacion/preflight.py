"""Read-only checks of third-party source, before running npm or any repo script.

No scanner result is a guarantee of absence of malware. Missing, failed or
incomplete checks are not passes. No raw scan output (may contain secrets)
is stored in the project or sent to the model.
"""
import asyncio
import io
import json
import logging
import os
import re
import shutil
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from . import sandbox, cadena_suministro

MAX_UNPACKED = 250 * 1024 * 1024
MAX_FILES = 12000
MAX_FILE = 25 * 1024 * 1024


def texto_inspeccionable(p: Path) -> bool:
    """A text file is eligible by content, never by a language whitelist."""
    from ..herramientas.github_investigacion import _ocultar_secretos
    try:
        if p.is_symlink() or not p.is_file() or p.stat().st_size>MAX_FILE:return False
        t=p.read_text(encoding="utf-8")
        return not any(ord(c)<32 and c not in "\n\r\t\f" for c in t) and not any(x for _,x in _ocultar_secretos(t))
    except (OSError,UnicodeError):
        return False

class FuenteNoAdmitida(ValueError):
    """The source breaks an intake rule.

    ``bloqueante`` separates a policy violation (final verdict, the source is blocked)
    from a resource limit (the source could not be reviewed, so it stays pending).
    """
    def __init__(self, mensaje, bloqueante=True):
        super().__init__(mensaje)
        self.bloqueante = bloqueante


def _nombre_visible(ruta, maximo=80):
    """Repository-controlled name made safe and short for display."""
    limpio = re.sub(r"[^\w./@+ -]", "?", str(ruta))
    return limpio if len(limpio) <= maximo else limpio[:maximo - 1] + "…"


def _mensaje_enlaces(nombres):
    rutas = ["/".join(PurePosixPath(n).parts[1:]) or n for n in nombres]
    muestra = ", ".join(_nombre_visible(r) for r in rutas[:2])
    if len(rutas) == 1:
        detalle = f"un enlace simbólico ({muestra})"
    else:
        resto = len(rutas) - 2
        detalle = f"{len(rutas)} enlaces simbólicos ({muestra}" + (f" y {resto} más)" if resto > 0 else ")")
    return (f"El repositorio contiene {detalle}. Por seguridad no se extraen ni se siguen enlaces, "
            "así que la fuente no se admite.")


def _informe_no_admitida(exc):
    """An explicit verdict for a source that cannot enter review, instead of an exception."""
    estado = "bloqueado" if exc.bloqueante else "pendiente"
    return {"estado": estado, "pruebas": [_prueba("Admisión de la fuente", estado, str(exc))],
            "autenticacion": {"sso": "pendiente", "api": "pendiente", "evidencia_sso": [], "evidencia_api": []},
            "stack": []}


def extraer(zip_bytes: bytes, destino: Path) -> None:
    """Extract a GitHub zipball into an empty directory with bounded, safe paths."""
    destino.mkdir(parents=True, exist_ok=True)
    if any(destino.iterdir()):
        raise ValueError("La carpeta de extracción debe estar vacía.")
    raiz = destino.resolve()
    vistos = set()
    total = 0
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as z:
        entries = z.infolist()
        if len(entries) > MAX_FILES:
            raise FuenteNoAdmitida("Demasiados archivos en el repositorio para revisarlo.", bloqueante=False)
        enlaces = [i.filename for i in entries if stat.S_ISLNK(i.external_attr >> 16)]
        if enlaces:
            raise FuenteNoAdmitida(_mensaje_enlaces(enlaces))
        root = None
        for info in entries:
            raw = info.filename
            parts = PurePosixPath(raw).parts
            if not parts or raw.startswith("/") or "\\" in raw or any(
                p in (".", "..") or ":" in p or p.rstrip(" .") != p or
                re.fullmatch(r"(?i)(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])(?:\..*)?", p)
                for p in parts
            ):
                raise FuenteNoAdmitida("Ruta no admitida en el repositorio.")
            root = root or parts[0]
            if parts[0] != root:
                raise FuenteNoAdmitida("Archivo sin una raíz común.")
            if stat.S_ISLNK(info.external_attr >> 16):
                raise FuenteNoAdmitida("Enlaces simbólicos no admitidos.")
            if info.is_dir():
                continue
            if len(parts) < 2 or any(p.casefold() in (".git", "node_modules") for p in parts[1:]):
                raise FuenteNoAdmitida("Contenido de repositorio no admitido (.git o node_modules).")
            key = "/".join(parts[1:]).casefold()
            if key in vistos:
                raise FuenteNoAdmitida("Rutas duplicadas en el repositorio.")
            vistos.add(key)
            total += info.file_size
            if total > MAX_UNPACKED or info.file_size > MAX_FILE:
                raise FuenteNoAdmitida("El repositorio supera el límite de tamaño para revisarlo.", bloqueante=False)
            out = destino.joinpath(*parts[1:]).resolve()
            if not out.is_relative_to(raiz):
                raise FuenteNoAdmitida("Ruta fuera del destino.")
            out.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, out.open("xb") as dst:
                shutil.copyfileobj(src, dst)


def _prueba(nombre, estado, detalle):
    return {"nombre": nombre, "estado": estado, "detalle": detalle}


def _json(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def manifiesto(repo: Path):
    """Only the currently supported npm build/lock format, without custom registries."""
    pkg = _json(repo / "package.json")
    lock = _json(repo / "package-lock.json")
    if not pkg:
        return _prueba("Manifiesto npm", "pendiente", "No hay package.json verificable.")
    if lock.get("lockfileVersion") not in (2, 3) or not isinstance(lock.get("packages"), dict):
        return _prueba("Manifiesto npm", "pendiente", "Se necesita package-lock.json reproducible (v2/v3).")
    if pkg.get("workspaces") or any(p.name.casefold() in (".npmrc",".semgrepignore") for p in repo.rglob("*")):
        return _prueba("Manifiesto npm", "pendiente", "Workspaces o configuración npm/omisiones Semgrep propias requieren revisión.")
    # Restrict package sources to the public npm registry. Reject local/git/URL
    # dependencies, links, and entries without integrity in a locked build.
    for name, value in lock["packages"].items():
        if name == "":
            continue
        if not isinstance(value, dict) or not name.startswith("node_modules/") or value.get("link"):
            return _prueba("Manifiesto npm", "bloqueado", "Dependencia local o enlace no admitido.")
        url = urlsplit(str(value.get("resolved", "")))
        if (url.scheme != "https" or url.netloc != "registry.npmjs.org"
                or not isinstance(value.get("integrity"), str)
                or not value["integrity"].startswith(("sha512-", "sha384-", "sha256-", "sha1-"))):
            return _prueba("Manifiesto npm", "bloqueado", "Dependencias sin origen npm público e integridad verificable.")
    return _prueba("Manifiesto npm", "ok", "Manifiesto y lockfile presentes; orígenes npm públicos declarados.")


def stack(repo: Path):
    pkg = _json(repo / "package.json")
    deps = set()
    for k in ("dependencies", "devDependencies"):
        if isinstance(pkg.get(k), dict):
            deps.update(pkg[k])
    mapping = {"react":"React","vite":"Vite","next":"Next.js","@angular/core":"Angular",
               "vue":"Vue","nuxt":"Nuxt","svelte":"Svelte","@sveltejs/kit":"SvelteKit",
               "astro":"Astro","typescript":"TypeScript","tailwindcss":"Tailwind CSS",
               "react-scripts":"Create React App"}
    found = {label for dep,label in mapping.items() if dep in deps}
    if (repo/"tsconfig.json").is_file():
        found.add("TypeScript")
    if "TypeScript" not in found and any(p.suffix in (".js",".jsx") for p in repo.rglob("*") if p.is_file()):
        found.add("JavaScript")
    if pkg:
        found.add("npm")
    for ext,label in ((".py","Python"),(".go","Go"),(".rs","Rust"),(".java","Java"),(".php","PHP"),(".rb","Ruby"),(".cs","C#"),(".kt","Kotlin")):
        if any(p.is_file() for p in repo.rglob("*"+ext)):found.add(label)
    return sorted(found)


def stack_coincide(requerido, encontrado):
    def canon(s):
        s = re.sub(r"[^a-z0-9]","",str(s).casefold())
        return {"nextjs":"next","vuejs":"vue","reactjs":"react","angularjs":"angular",
                "tailwindcss":"tailwind","ts":"typescript","js":"javascript",
                "sveltekit":"sveltekit"}.get(s,s)
    disponibles = {canon(x) for x in encontrado}
    faltan = [str(x) for x in requerido or [] if canon(x) not in disponibles]
    return {"estado":"pendiente" if faltan else "compatible","faltantes":faltan}


def arbol_seguro(raiz: Path, omitir=()):
    """Reject generated links, reparse points and oversized artifacts before host reads."""
    def verificar(p):
        st = p.lstat()
        if stat.S_ISLNK(st.st_mode) or getattr(st,"st_file_attributes",0) & 0x400:
            raise ValueError("La salida contiene enlaces o puntos de reanálisis.")
        if not (stat.S_ISREG(st.st_mode) or stat.S_ISDIR(st.st_mode)):
            raise ValueError("La salida contiene un archivo especial.")
        return st
    verificar(raiz)
    total = n = 0
    for actual, dirs, files in os.walk(raiz, followlinks=False):
        dirs[:] = [d for d in dirs if d not in omitir]
        for nombre in [*dirs,*files]:
            p = Path(actual)/nombre
            if nombre in omitir:
                continue
            st = verificar(p)
            if stat.S_ISREG(st.st_mode):
                n += 1
                total += st.st_size
                if n > MAX_FILES or total > MAX_UNPACKED or st.st_size > MAX_FILE:
                    raise ValueError("La salida supera los límites de archivos o tamaño.")
    return total


def autenticacion(repo: Path):
    """Evidence hints, not a claim that login works or is secure."""
    pkg = _json(repo / "package.json")
    deps = set()
    for k in ("dependencies", "devDependencies"):
        if isinstance(pkg.get(k), dict):
            deps.update(pkg[k])
    sso_libs = deps & {"next-auth", "@auth/core", "oidc-client-ts", "openid-client",
                      "@azure/msal-browser", "@azure/msal-node", "@node-saml/passport-saml",
                      "passport-saml", "passport-openidconnect", "@auth0/auth0-react",
                      "@auth0/nextjs-auth0", "keycloak-js"}
    sso, api = [], []
    if sso_libs:
        sso.append("package.json: " + ", ".join(sorted(sso_libs)))
    inspected = 0
    for path in repo.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in (".ts",".tsx",".js",".jsx",".py",".md",".yaml",".yml"):
            continue
        if path.stat().st_size > 200000 or inspected >= 250:
            continue
        inspected += 1
        text = path.read_text(encoding="utf-8", errors="replace")
        name = path.relative_to(repo).as_posix()
        if len(sso) < 4 and re.search(r"(?i)\b(openid connect|oidc|saml|single sign-on|sso)\b", text):
            sso.append(name)
        if len(api) < 4 and re.search(r"(?i)(x-api-key|authorization\s*:\s*bearer|bearerAuth|apiKeyAuth|API key authentication)", text):
            api.append(name)
    return {"sso": "indicios" if sso else "no_detectado", "api": "indicios" if api else "no_detectado",
            "evidencia_sso": sso, "evidencia_api": api}


async def _run(exe, args, cwd, timeout):
    try:
        p = await asyncio.create_subprocess_exec(exe, *args, cwd=cwd, env=sandbox._entorno(),
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
        try:
            out, _ = await asyncio.wait_for(p.communicate(), timeout)
        except asyncio.TimeoutError:
            sandbox._matar(p)
            await p.wait()
            return None, ""
        return p.returncode, out.decode("utf-8", errors="replace")
    except OSError:
        return None, ""


def _defender():
    if os.name != "nt":
        return None
    base = Path(os.getenv("PROGRAMDATA", r"C:\ProgramData")) / "Microsoft/Windows Defender/Platform"
    try:
        versions = sorted((p for p in base.iterdir() if p.is_dir()), key=lambda p:p.stat().st_mtime, reverse=True)
    except OSError:
        versions = []
    for p in [*versions, Path(os.getenv("PROGRAMFILES", r"C:\Program Files")) / "Windows Defender"]:
        exe = p / "MpCmdRun.exe"
        if exe.is_file():
            return str(exe)
    return None


def _ids_hallazgos(valores, patron):
    """Bounded scanner identifiers only; never matched snippets, paths or raw logs."""
    ids = sorted({v for v in valores if isinstance(v, str) and re.fullmatch(patron, v)})
    if not ids:
        return ""
    visibles = ids[:12]
    return " Identificadores: " + ", ".join(visibles) + (f" (+{len(ids)-len(visibles)} más)." if len(ids)>len(visibles) else ".")


async def antivirus(repo: Path, cwd: Path):
    if exe := _defender():
        code, out = await _run(exe, ["-Scan","-ScanType","3","-File",str(repo),"-DisableRemediation"], cwd, 90)
        if code == 0 and re.search(r"(?i)(found no threats|no se encontraron amenazas|no se detectaron amenazas)", out):
            return _prueba("Antivirus", "ok", "Defender: sin amenazas detectadas en el análisis.")
        if code == 2:
            nombres = re.findall(r"(?im)^\s*(?:Threat|Amenaza)\s*:\s*([^\r\n]+?)\s*$", out)
            ids = _ids_hallazgos(nombres, r"(?i)(?:Trojan|Virus|Worm|Backdoor|Exploit|Ransom|HackTool|PUA|Adware|Spyware|Behavior|VirTool|Program|SoftwareBundler|BrowserModifier|Misleading|PWS|MonitoringTool|Riskware|Tool):[A-Za-z0-9][A-Za-z0-9./_!+-]{0,100}")
            return _prueba("Antivirus", "bloqueado", "Defender: " + ("amenaza reportada por el antivirus." + ids if ids else "resultado de detección o error; nombre de amenaza no verificable."))
        return _prueba("Antivirus", "pendiente", "Defender: análisis no concluyente; no autoriza la instalación.")
    if exe := shutil.which("clamscan"):
        code, out = await _run(exe, ["--recursive","--infected",str(repo)], cwd, 120)
        if code == 0 and re.search(r"Scanned files:\s*[1-9]\d*", out):
            return _prueba("Antivirus", "ok", "ClamAV: sin amenazas detectadas.")
        if code == 1:
            nombres = re.findall(r"(?m): ([^\s:]+) FOUND\s*$", out)
            ids = _ids_hallazgos(nombres, r"(?:[A-Za-z0-9]+[.-]){1,8}[A-Za-z0-9_-]{1,80}")
            return _prueba("Antivirus", "bloqueado", "ClamAV: amenaza reportada por el antivirus." + (ids or " Nombre de amenaza no verificable."))
        return _prueba("Antivirus", "pendiente", "ClamAV: análisis no concluyente; no autoriza la instalación.")
    return _prueba("Antivirus", "pendiente", "Defender o ClamAV no disponible.")


async def semgrep(repo: Path, cwd: Path):
    exe = shutil.which("semgrep")
    if not exe:
        return _prueba("Semgrep", "pendiente", "Semgrep no está instalado.")
    code, out = await _run(exe, ["scan","--config","p/security-audit","--metrics","off",
            "--disable-nosem","--no-git-ignore","--json","--quiet",str(repo)], cwd, 120)
    try:
        d = json.loads(out)
        if code != 0 or d.get("errors") or not d.get("paths",{}).get("scanned") or not isinstance(d.get("results"),list):
            raise ValueError
        n = len(d["results"])
        ids = _ids_hallazgos((r.get("check_id") for r in d["results"]), r"[A-Za-z0-9][A-Za-z0-9_.-]{0,160}")
        return _prueba("Semgrep", "bloqueado" if n else "ok", f"{n} hallazgos de código potencialmente inseguro; no equivalen a malware confirmado." + ids)
    except (ValueError, TypeError, AttributeError):
        return _prueba("Semgrep", "pendiente", "Análisis de código no concluyente.")


async def trivy(repo: Path, cwd: Path):
    exe = shutil.which("trivy")
    if not exe:
        return _prueba("Trivy", "pendiente", "Trivy no está instalado.")
    # Trusted working directory and explicit empty config/ignore paths; repo config
    # cannot suppress findings. Include dev dependencies used by build scripts.
    code, out = await _run(exe, ["fs","--config","","--ignorefile","","--secret-config","",
            "--scanners","vuln,secret","--include-dev-deps",
            "--format","json","--quiet","--skip-version-check","--timeout","2m",str(repo)], cwd, 150)
    try:
        d = json.loads(out)
        rows = d.get("Results") or []
        if code != 0 or not any(r.get("Type") == "npm" for r in rows):
            raise ValueError
        vulnerabilidades = [v for r in rows for v in r.get("Vulnerabilities") or []]
        secretos = [s for r in rows for s in r.get("Secrets") or []]
        graves = [v for v in vulnerabilidades if v.get("Severity") in ("HIGH", "CRITICAL")]
        ids = _ids_hallazgos((v.get("VulnerabilityID") for v in graves), r"(?:CVE-\d{4}-\d{4,}|GHSA-[a-z0-9]{4}-[a-z0-9]{4}-[a-z0-9]{4}|OSV-[A-Za-z0-9-]{1,60})")
        detalle = (f"{len(graves)} vulnerabilidades altas/críticas, "
                   f"{len(vulnerabilidades)-len(graves)} de otras severidades y {len(secretos)} posibles secretos. "
                   "Los secretos no se muestran; estos hallazgos no confirman malware." + ids)
        return _prueba("Trivy", "bloqueado" if graves or secretos else "ok", detalle)
    except (ValueError, TypeError, AttributeError):
        return _prueba("Trivy", "pendiente", "No se pudo confirmar el análisis del lockfile y secretos.")


CONTROLES = (
    ("manifiesto","Manifiesto npm"),("antivirus","Antivirus"),("semgrep","Semgrep"),
    ("trivy","Trivy"),("guarddog","GuardDog"),("openssf","OpenSSF Malicious Packages"),
)

def apta(estado):
    return estado in ("sin_hallazgos","con_avisos")

def estado_controles(comprobaciones):
    # GuardDog is advisory only. Require one result for every mandatory
    # control: a partial (or duplicate) successful response is not evidence.
    if not isinstance(comprobaciones, list) or any(not isinstance(p, dict) for p in comprobaciones):
        return "pendiente"
    obligatorios = [p for p in comprobaciones if p.get("nombre") != "GuardDog"]
    if any(p.get("estado") == "bloqueado" for p in obligatorios):
        return "bloqueado"
    nombres = ["Manifiesto" if p.get("nombre") in ("Manifiesto npm", "Manifiesto de fuente") else p.get("nombre") for p in obligatorios]
    requeridos = {"Manifiesto", "Antivirus", "Semgrep", "Trivy", "OpenSSF Malicious Packages"}
    if len(nombres) != len(requeridos) or set(nombres) != requeridos or any(p.get("estado") != "ok" for p in obligatorios):
        return "pendiente"
    return "con_avisos" if any(p.get("nombre") == "GuardDog" and p.get("estado") != "ok" for p in comprobaciones) else "sin_hallazgos"

async def revisar(repo: Path, progreso=None, *, incluir_guarddog=True):
    repo = repo.resolve()
    from . import fuentes_docker
    if not (repo/"package.json").is_file() or any(p not in ("package.json","package-lock.json") for p in fuentes_docker.declaraciones(repo)):
        return await fuentes_docker.revisar(repo,progreso,incluir_guarddog)
    async def publicar(id,estado,resultado=None):
        if progreso is not None:await progreso(id,estado,resultado)
    await publicar("manifiesto","analizando")
    comprobaciones = [manifiesto(repo)]
    await publicar("manifiesto",comprobaciones[0]["estado"],comprobaciones[0])
    auth = autenticacion(repo)
    tecnologias = stack(repo)
    if comprobaciones[0]["estado"] == "ok":
        with tempfile.TemporaryDirectory(prefix="openmeld-scan-") as d:
            async def ejecutar(id,func,nombre):
                await publicar(id,"analizando")
                try:
                    r=await func(repo,Path(d)) if id!="openssf" else await func(repo)
                    if r.get("estado") not in (("ok","aviso","pendiente") if id=="guarddog" else ("ok","bloqueado","pendiente")):
                        raise ValueError("Resultado no verificable")
                except Exception as exc:
                    # Fail closed, but keep the cause diagnosable: only the exception type is
                    # stored (messages may carry paths); the traceback stays in the server log.
                    logging.getLogger(__name__).warning("El control %s no devolvió un resultado verificable.", nombre, exc_info=True)
                    r=_prueba(nombre,"pendiente",f"El control no pudo completar el análisis ({type(exc).__name__}).")
                if r["estado"] == "pendiente":
                    # Preserve the fail-closed verdict; retry transient scanner failures once.
                    try:
                        await asyncio.sleep(1)
                        nuevo=await func(repo,Path(d)) if id!="openssf" else await func(repo)
                        if nuevo.get("estado") in (("ok","aviso","pendiente") if id=="guarddog" else ("ok","bloqueado","pendiente")):
                            r=nuevo
                    except Exception:
                        pass
                await publicar(id,r["estado"],r)
                return r
            funciones=(antivirus,semgrep,trivy,cadena_suministro.guarddog,cadena_suministro.openssf)
            comprobaciones += await asyncio.gather(*(ejecutar(id,func,nombre) for (id,nombre),func in zip(CONTROLES[1:],funciones) if incluir_guarddog or id != "guarddog"))
    estado = estado_controles(comprobaciones)

    return {"estado": estado, "pruebas": comprobaciones, "autenticacion": auth, "stack":tecnologias}


async def archivo(zip_bytes: bytes, progreso=None, *, incluir_guarddog=True):
    from .. import workspace
    workspace.inicializar()
    with tempfile.TemporaryDirectory(prefix="repo-", dir=workspace.CUARENTENA) as d:
        repo = Path(d)/"source"
        try:
            extraer(zip_bytes, repo)
        except FuenteNoAdmitida as exc:
            return _informe_no_admitida(exc)
        if not incluir_guarddog:
            return await revisar(repo,progreso,incluir_guarddog=False)
        return await revisar(repo,progreso) if progreso is not None else await revisar(repo)
