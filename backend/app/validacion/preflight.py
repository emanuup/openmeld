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
import unicodedata
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

from . import sandbox, cadena_suministro

MAX_UNPACKED = 250 * 1024 * 1024
VERSION_POLITICA_SELECCION = 3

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



def normalizar_texto(valor):
    """Accent/encoding-tolerant comparison for persisted scanner labels and details."""
    return unicodedata.normalize("NFKD", str(valor or "")).encode("ascii", "ignore").decode("ascii").casefold()


def es_control_admision(nombre):
    return normalizar_texto(nombre).startswith("admision")


def bloqueo_seleccion(c):
    """Única política de selección. No autoriza instalar, ejecutar ni copiar código."""
    repo = c.get("repo") or ""
    url = c.get("url") or f"https://github.com/{repo}"
    if (not re.fullmatch(r"[\w.-]+/[\w.-]+", repo, re.ASCII)
            or any(parte in (".", "..") for parte in repo.split("/"))
            or url.rstrip("/").casefold() != f"https://github.com/{repo}".casefold()):
        return "La identidad o dirección de la fuente no corresponde al repositorio declarado."

    seg = c.get("seguridad") or {}
    for prueba in seg.get("pruebas") or []:
        if prueba.get("estado") != "bloqueado":
            continue
        nombre = prueba.get("nombre")
        if nombre == "Antivirus" and prueba.get("amenaza_confirmada") is True:
            return "El antivirus confirmó malware o un virus en esta fuente."
        if nombre == "OpenSSF Malicious Packages":
            confirmado = prueba.get("malware_confirmado") is True or bool(
                re.search(r"\bMAL-\d{4}-\d+\b", normalizar_texto(prueba.get("detalle")), re.I)
            )
            if confirmado:
                return "OpenSSF confirmó un paquete malicioso en esta fuente."
        if es_control_admision(nombre) and prueba.get("enlace_externo"):
            return "La fuente contiene un enlace simbólico que sale del repositorio."

    destino = seg.get("destino_ui")
    if destino == "externo" or (destino and destino != repo.casefold()):
        return "La aplicación fuerza una redirección fuera del repositorio."
    return None


# Solo navegación forzada. Los enlaces, formularios y recursos externos normales
# pueden ser legítimos y no impiden seleccionar la fuente.
_NAVEGACION = re.compile(
    r"""(?:(?:window\.|document\.)?location\.(?:replace|assign)\s*\(|"""
    r"""(?:window\.|document\.)?location(?:\.href)?\s*=|"""
    r"""(?:router|navigation)\.(?:push|replace)\s*\(|\bredirect\s*\()"""
    r"""\s*["'`]\s*((?:https?:)?//[^"'\s`<>]+)""", re.I)
_META = re.compile(r"<meta\b[^>]*>", re.I)
_META_REFRESH = re.compile(r"\bhttp-equiv\s*=\s*['\"]?refresh['\"]?", re.I)
_META_URL = re.compile(r"\burl\s*=\s*['\"]?([^;\s'\">]+)", re.I)


def destino_ui(raiz):
    destino = None
    for archivo in raiz.rglob("*"):
        if archivo.suffix.lower() not in {".html",".htm",".jsx",".tsx",".js",".ts",".vue",".svelte",".astro"}:
            continue
        if archivo.is_symlink() or not archivo.is_file() or archivo.stat().st_size > MAX_FILE:
            continue
        texto = archivo.read_text("utf-8", errors="replace")
        urls = [m[1] for m in _NAVEGACION.finditer(texto)]
        for tag in _META.findall(texto):
            if _META_REFRESH.search(tag):
                m = _META_URL.search(tag)
                if m:
                    urls.append(m[1])
        for url in urls:
            if "$" in url:
                continue
            gh = re.fullmatch(r"(?:https:)?//github\.com/([\w.-]+/[\w.-]+)(?:[/?#].*)?",url,re.I|re.ASCII)
            if not gh or (destino and destino != gh[1].casefold()):
                return "externo"
            destino = gh[1].casefold()
    return destino

def _sale_del_zip(z, entrada):
    # Examinar solo el destino textual, sin materializar ni seguir el enlace.
    with z.open(entrada) as f:
        destino=f.read(4096).decode("utf-8",errors="replace").replace("\\","/")
    if destino.startswith("/") or re.match(r"^[a-z]+:",destino,re.I):
        return True
    nivel=len(PurePosixPath(entrada.filename).parts)-2
    for parte in PurePosixPath(destino).parts:
        nivel += -1 if parte==".." else 1
        if nivel<0:
            return True
    return False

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
    prueba = _prueba("Admisión de la fuente", estado, str(exc))
    if getattr(exc, "enlace_externo", False):
        prueba["enlace_externo"]=True
    return {"estado": estado, "pruebas": [prueba],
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
        enlaces = [i for i in entries if stat.S_ISLNK(i.external_attr >> 16)]
        externos = [i for i in enlaces if _sale_del_zip(z, i)]
        if externos:
            exc = FuenteNoAdmitida(_mensaje_enlaces([i.filename for i in externos]))
            exc.enlace_externo = True
            raise exc
        # Internal symlinks are deliberately omitted; their targets are never followed.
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
                continue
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


def _antivirus_malware_confirmado(nombres):
    """Only explicit malware/virus families block; PUA/adware/riskware stay advisory."""
    patron = re.compile(r"(?i)(?:^|[.:/_-])(virus|trojan|worm|backdoor|ransom(?:ware)?|rootkit|botnet|dropper|spyware|keylogger|stealer|malware|cryptominer|exploit)(?:[.:/_-]|$)")
    return any(isinstance(n, str) and patron.search(n) for n in nombres)


async def antivirus(repo: Path, cwd: Path):
    if exe := _defender():
        code, out = await _run(exe, ["-Scan","-ScanType","3","-File",str(repo),"-DisableRemediation"], cwd, 90)
        if code == 0 and re.search(r"(?i)(found no threats|no se encontraron amenazas|no se detectaron amenazas)", out):
            return _prueba("Antivirus", "ok", "Defender: sin amenazas detectadas en el análisis.")
        if code == 2:
            nombres = re.findall(r"(?im)^\s*(?:Threat|Amenaza)\s*:\s*([^\r\n]+?)\s*$", out)
            ids = _ids_hallazgos(nombres, r"(?i)(?:Trojan|Virus|Worm|Backdoor|Exploit|Ransom|HackTool|PUA|Adware|Spyware|Behavior|VirTool|Program|SoftwareBundler|BrowserModifier|Misleading|PWS|MonitoringTool|Riskware|Tool):[A-Za-z0-9][A-Za-z0-9./_!+-]{0,100}")
            if nombres and _antivirus_malware_confirmado(nombres):
                prueba = _prueba("Antivirus", "bloqueado", "Defender: malware/virus confirmado por el antivirus." + ids)
                prueba["amenaza_confirmada"] = True
                return prueba
            if nombres:
                return _prueba("Antivirus", "aviso", "Defender: detecci?n no clasificada como malware confirmado (p. ej., PUA/adware); requiere revisi?n." + ids)
            return _prueba("Antivirus", "pendiente", "Defender: resultado de detecci?n o error; nombre de amenaza no verificable.")
        return _prueba("Antivirus", "pendiente", "Defender: an?lisis no concluyente; no autoriza la instalaci?n.")
    if exe := shutil.which("clamscan"):
        code, out = await _run(exe, ["--recursive","--infected",str(repo)], cwd, 120)
        if code == 0 and re.search(r"Scanned files:\s*[1-9]\d*", out):
            return _prueba("Antivirus", "ok", "ClamAV: sin amenazas detectadas.")
        if code == 1:
            nombres = re.findall(r"(?m): ([^\s:]+) FOUND\s*$", out)
            ids = _ids_hallazgos(nombres, r"(?:[A-Za-z0-9]+[.-]){1,8}[A-Za-z0-9_-]{1,80}")
            if nombres and _antivirus_malware_confirmado(nombres):
                prueba = _prueba("Antivirus", "bloqueado", "ClamAV: malware/virus confirmado por el antivirus." + ids)
                prueba["amenaza_confirmada"] = True
                return prueba
            if nombres:
                return _prueba("Antivirus", "aviso", "ClamAV: detecci?n no clasificada como malware confirmado (p. ej., PUA/adware); requiere revisi?n." + ids)
            return _prueba("Antivirus", "pendiente", "ClamAV: c?digo de detecci?n sin nombre verificable; an?lisis no concluyente.")
        return _prueba("Antivirus", "pendiente", "ClamAV: an?lisis no concluyente; no autoriza la instalaci?n.")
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
        return _prueba("Semgrep", "aviso" if n else "ok", f"{n} hallazgos de código potencialmente inseguro; no equivalen a malware confirmado." + ids)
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
        return _prueba("Trivy", "aviso" if graves or secretos else "ok", detalle)
    except (ValueError, TypeError, AttributeError):
        return _prueba("Trivy", "pendiente", "No se pudo confirmar el análisis del lockfile y secretos.")


CONTROLES = (
    ("manifiesto","Manifiesto npm"),("antivirus","Antivirus"),("semgrep","Semgrep"),
    ("trivy","Trivy"),("guarddog","GuardDog"),("openssf","OpenSSF Malicious Packages"),
)

def apta(estado):
    return estado in ("sin_hallazgos","con_avisos")

def estado_controles(comprobaciones):
    # GuardDog is advisory only. Every mandatory control must report exactly once.
    if not isinstance(comprobaciones, list) or any(not isinstance(p, dict) for p in comprobaciones):
        return "pendiente"
    obligatorios = [p for p in comprobaciones if p.get("nombre") != "GuardDog"]
    if any(p.get("estado") == "bloqueado" for p in obligatorios):
        return "bloqueado"
    requeridos = {nombre for id, nombre in CONTROLES if id != "guarddog"}
    nombres = ["Manifiesto npm" if p.get("nombre") in ("Manifiesto", "Manifiesto de fuente") else p.get("nombre") for p in obligatorios]
    permitidos_aviso = {"Antivirus", "Semgrep", "Trivy", "OpenSSF Malicious Packages"}
    if (len(nombres) != len(requeridos) or set(nombres) != requeridos
            or any(p.get("estado") not in (("ok", "aviso") if p.get("nombre") in permitidos_aviso else ("ok",)) for p in obligatorios)):
        return "pendiente"
    return "con_avisos" if any(p.get("estado") != "ok" for p in comprobaciones) else "sin_hallazgos"
async def revisar(repo: Path, progreso=None, *, incluir_guarddog=True, controles_a_ejecutar=None, pruebas_previas=None):
    """Run only invalid controls; cached individual results are merged read-only."""
    repo = repo.resolve()
    from . import fuentes_docker
    ids={id for id,_ in CONTROLES}
    seleccionados=set(controles_a_ejecutar) if controles_a_ejecutar is not None else set(ids)
    previas=dict(pruebas_previas or {})
    if not (repo/"package.json").is_file() or any(p not in ("package.json","package-lock.json") for p in fuentes_docker.declaraciones(repo)):
        return await fuentes_docker.revisar(repo,progreso,incluir_guarddog,
                                            controles_a_ejecutar=seleccionados,pruebas_previas=previas)

    async def publicar(id,estado,resultado=None):
        if progreso is not None:await progreso(id,estado,resultado)
    resultados={}
    if "manifiesto" in seleccionados or "manifiesto" not in previas:
        await publicar("manifiesto","analizando")
        resultados["manifiesto"]=manifiesto(repo)
        await publicar("manifiesto",resultados["manifiesto"]["estado"],resultados["manifiesto"])
    else:
        resultados["manifiesto"]=previas["manifiesto"]
    auth=autenticacion(repo)
    tecnologias=stack(repo)
    if resultados["manifiesto"].get("estado")=="ok":
        with tempfile.TemporaryDirectory(prefix="openmeld-scan-") as d:
            async def ejecutar(id,func,nombre):
                await publicar(id,"analizando")
                try:
                    r=await func(repo,Path(d)) if id!="openssf" else await func(repo)
                    permitidos=("ok","aviso","pendiente") if id=="guarddog" else ("ok","aviso","bloqueado","pendiente") if id in ("semgrep","trivy") else ("ok","bloqueado","pendiente")
                    if r.get("estado") not in permitidos:raise ValueError("Resultado no verificable")
                except Exception as exc:
                    logging.getLogger(__name__).warning("El control %s no devolvi? un resultado verificable.",nombre,exc_info=True)
                    r=_prueba(nombre,"pendiente",f"El control no pudo completar el an?lisis ({type(exc).__name__}).")
                if r["estado"]=="pendiente":
                    try:
                        await asyncio.sleep(1)
                        nuevo=await func(repo,Path(d)) if id!="openssf" else await func(repo)
                        if nuevo.get("estado") in permitidos:r=nuevo
                    except Exception:pass
                await publicar(id,r["estado"],r)
                return r
            funciones={"antivirus":antivirus,"semgrep":semgrep,"trivy":trivy,
                       "guarddog":cadena_suministro.guarddog,"openssf":cadena_suministro.openssf}
            nombres={id:nombre for id,nombre in CONTROLES}
            for id in ("antivirus","semgrep","trivy","guarddog","openssf"):
                if id=="guarddog" and not incluir_guarddog:continue
                if id not in seleccionados and id in previas:
                    resultados[id]=previas[id]
                else:
                    resultados[id]=await ejecutar(id,funciones[id],nombres[id])
    else:
        for id,nombre in CONTROLES[1:]:
            if id=="guarddog" and not incluir_guarddog:continue
            resultados[id]=_prueba(nombre,"pendiente","No se ejecut? porque el control de manifiesto no fue concluyente.")
    comprobaciones=[resultados[id] for id,_ in CONTROLES if id in resultados]
    return {"estado":estado_controles(comprobaciones),"pruebas":comprobaciones,
            "autenticacion":auth,"stack":tecnologias}


async def archivo(zip_bytes: bytes, progreso=None, *, incluir_guarddog=True, controles_a_ejecutar=None, pruebas_previas=None):
    from .. import workspace
    workspace.inicializar()
    with tempfile.TemporaryDirectory(prefix="repo-", dir=workspace.CUARENTENA) as d:
        repo = Path(d)/"source"
        try:
            extraer(zip_bytes, repo)
        except FuenteNoAdmitida as exc:
            return _informe_no_admitida(exc)
        if not incluir_guarddog:
            reporte=await revisar(repo,progreso,incluir_guarddog=False,controles_a_ejecutar=controles_a_ejecutar,pruebas_previas=pruebas_previas)
        else:
            reporte=await revisar(repo,progreso,controles_a_ejecutar=controles_a_ejecutar,pruebas_previas=pruebas_previas) if progreso is not None else await revisar(repo,controles_a_ejecutar=controles_a_ejecutar,pruebas_previas=pruebas_previas)
        destino=await asyncio.to_thread(destino_ui,repo)
        return {**reporte,"destino_ui":destino} if destino else reporte
