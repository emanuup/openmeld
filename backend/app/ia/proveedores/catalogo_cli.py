"""CLI catalogue: only entries in CLIS can run projects."""
CATALOGO_CLI = {
    "codex": {"nombre": "Codex (ChatGPT)", "url_instalacion": "https://learn.chatgpt.com/docs/auth?surface=cli", "comando_instalacion": "npm install -g @openai/codex", "aviso": "Utiliza la cuenta de Codex ya autorizada en este equipo. Si no existe una sesión válida, podrás autorizarla con la CLI oficial."},
    "claude": {"nombre": "Claude Code", "url_instalacion": "https://code.claude.com/docs/en/setup", "comando_instalacion": "npm install -g @anthropic-ai/claude-code", "aviso": "Integración pendiente de revisión de autenticación y permisos. Usa Claude por API Key mientras tanto."},
    "gemini": {"nombre": "Gemini CLI", "url_instalacion": "https://geminicli.com/docs/get-started/installation/", "comando_instalacion": "npm install -g @google/gemini-cli", "aviso": "Gemini CLI está orientada a Gemini Code Assist Standard y Enterprise. Para cuentas personales de Google, consulta Antigravity CLI. La compatibilidad de OpenMeld se verifica por separado."},
    "cursor": {"nombre": "Cursor", "url_instalacion": "https://cursor.com/docs/cli/installation", "comando_instalacion": "", "aviso": "Cursor Agent tiene un canal sucesor unificado con Grok Build. Consulta la guía oficial antes de migrar; no se cambia la cuenta ni la CLI automáticamente."},
    "copilot": {"nombre": "GitHub Copilot CLI", "url_instalacion": "https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/install-copilot-cli", "comando_instalacion": "npm install -g @github/copilot", "aviso": "Adaptador de OpenMeld pendiente; instalar la CLI no habilita aún la conexión."},
    "opencode": {"nombre": "OpenCode", "url_instalacion": "https://opencode.ai/docs", "comando_instalacion": "", "aviso": "Adaptador de OpenMeld pendiente; instalar la CLI no habilita aún la conexión."},
    "antigravity": {"nombre": "Google Antigravity CLI", "url_instalacion": "https://antigravity.google/docs/cli/getting-started", "comando_instalacion": "", "aviso": "Autoriza el uso de tu cuenta local de Antigravity. Windows puede compartir esta cuenta con la app oficial; OpenMeld no copia sus credenciales ni cierra su sesión al desconectar."},
    "grok": {"nombre": "Grok Build (xAI)", "url_instalacion": "https://docs.grok.com/build/overview", "comando_instalacion": "", "aviso": "Grok Build usa el canal unificado oficial. Sigue la instalación de Windows de la guía oficial; el adaptador de OpenMeld sigue pendiente."},
    "qwen": {"nombre": "Qwen Code", "url_instalacion": "https://github.com/QwenLM/qwen-code", "comando_instalacion": "npm install -g @qwen-code/qwen-code", "aviso": "Adaptador de OpenMeld pendiente. Consulta la guía oficial; instalar la CLI no habilita aún la conexión."},
    "kimi": {"nombre": "Kimi Code CLI", "url_instalacion": "https://www.kimi.com/code/docs/en/kimi-code-cli/guides/getting-started", "comando_instalacion": "npm install -g @moonshot-ai/kimi-code", "aviso": "Adaptador de OpenMeld pendiente. Consulta la guía oficial; instalar la CLI no habilita aún la conexión."},
    "kiro": {"nombre": "Kiro CLI (AWS)", "url_instalacion": "https://kiro.dev/docs/getting-started/installation/", "comando_instalacion": "", "aviso": "Adaptador de OpenMeld pendiente. Consulta la guía oficial; instalar la CLI no habilita aún la conexión."},
    "auggie": {"nombre": "Auggie (Augment Code)", "url_instalacion": "https://www.augmentcode.com/product/cli", "comando_instalacion": "npm install -g @augmentcode/auggie", "aviso": "Adaptador de OpenMeld pendiente. Consulta la guía oficial; instalar la CLI no habilita aún la conexión."},
    "aider": {"nombre": "Aider", "url_instalacion": "https://aider.chat/docs/install.html", "comando_instalacion": "", "aviso": "Adaptador de OpenMeld pendiente. Consulta la guía oficial; instalar la CLI no habilita aún la conexión."},
}

# Detection is independent from the availability of an OpenMeld adapter.
import os
import shutil
from pathlib import Path

BINARIOS = {
    "codex": ("codex",),
    "claude": ("claude",),
    "gemini": ("gemini",),
    "cursor": ("agent", "cursor-agent"),
    "copilot": ("copilot",),
    "opencode": ("opencode",),
    "antigravity": ("agy",),
    "grok": ("grok",),
    "qwen": ("qwen",),
    "kimi": ("kimi",),
    "kiro": ("kiro-cli",),
    "auggie": ("auggie",),
    "aider": ("aider",),
}

def _path_registro():
    """Windows effective persistent PATH, read without modifying registry."""
    import winreg
    def leer(root, key, obligatorio=False):
        try:
            with winreg.OpenKey(root,key,0,winreg.KEY_READ) as k:
                value, tipo = winreg.QueryValueEx(k,"Path")
        except FileNotFoundError:
            if obligatorio: raise
            return ""
        if not isinstance(value,str): raise ValueError("PATH inválido")
        return value
    maquina=leer(winreg.HKEY_LOCAL_MACHINE,r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",True)
    usuario=leer(winreg.HKEY_CURRENT_USER,r"Environment")
    # Expand a user %PATH% reference using the current machine value, never
    # the stale PATH inherited by the backend.
    import re
    maquina=winreg.ExpandEnvironmentStrings(maquina)
    usuario=re.sub(r"%PATH%",lambda _:maquina,usuario,flags=re.I)
    usuario=winreg.ExpandEnvironmentStrings(usuario)
    return os.pathsep.join((maquina,usuario))


def path_vigente():
    """No restart or process-global PATH mutation is needed on Windows."""
    if os.name != "nt":
        return os.environ.get("PATH","")
    try:
        return _path_registro()
    except (OSError,ValueError):
        # Do not silently use an old process PATH if the current one cannot
        # be confirmed. A later refresh will retry the registry.
        return ""


def _rutas(id):
    for raw in path_vigente().split(os.pathsep):
        yield raw, "path"
    # Fixed official install locations, not arbitrary process PATH entries or
    # another application's bundled binaries. Mark this provenance separately.
    if os.name=="nt":
        if os.getenv("APPDATA"):
            yield str(Path(os.environ["APPDATA"])/"npm"), "ubicacion_oficial"
        if id=="antigravity" and os.getenv("LOCALAPPDATA"):
            yield str(Path(os.environ["LOCALAPPDATA"])/"agy"/"bin"), "ubicacion_oficial"
        if id=="grok" and os.getenv("USERPROFILE"):
            yield str(Path(os.environ["USERPROFILE"])/".grok"/"bin"), "ubicacion_oficial"


def resolver(id):
    candidatos=BINARIOS.get(id,())
    vistos=set()
    for raw,origen in _rutas(id):
        ruta=raw.strip().strip('"')
        if not ruta or not Path(ruta).is_absolute():continue
        clave=os.path.normcase(ruta)
        if clave in vistos:continue
        vistos.add(clave)
        if id=="copilot" and os.name=="nt" and "copilot-shim" in {p.lower() for p in Path(ruta).parts}:continue
        for binario in candidatos:
            base=Path(ruta)/binario
            if os.name=="nt":
                # Extensionless npm shims are Unix scripts, not executable by
                # Windows. Prefer actual Windows PATHEXT commands.
                extensiones=[e.lower() for e in os.environ.get("PATHEXT",".COM;.EXE;.BAT;.CMD").split(";") if e.lower() in (".com",".exe",".bat",".cmd")]
                for ext in extensiones:
                    candidato=base.with_suffix(ext)
                    if candidato.is_file():return str(candidato.resolve()),origen
            else:
                encontrado=shutil.which(str(base))
                if encontrado:return str(Path(encontrado).resolve()),origen
    return None,None


def localizar(id: str) -> str | None:
    return resolver(id)[0]


def huella_binario(id):
    """Opaque change marker for UI refresh; never expose a personal PC path."""
    import hashlib
    exe=ejecutable(id)
    if not exe:return None
    try:
        stat=Path(exe).stat()
        return hashlib.sha256(repr((os.path.normcase(exe),stat.st_size,stat.st_mtime_ns)).encode()).hexdigest()
    except OSError:return None

def instalado(id: str) -> bool:
    return localizar(id) is not None

def ejecutable(id: str) -> str | None:
    """Resolve official native binaries behind the detected npm shim."""
    import platform
    encontrado=localizar(id)
    if not encontrado:return None
    p=Path(encontrado)
    if os.name!="nt" or p.suffix.lower()==".exe":return encontrado
    root=p.parent/"node_modules"
    arch="aarch64" if platform.machine().lower() in ("arm64","aarch64") else "x86_64"
    candidatos=[]
    if id=="codex":
        parent=root/"@openai"/"codex"
        alias=Path("@openai")/("codex-win32-"+("arm64" if arch=="aarch64" else "x64"))
        # npm may nest the platform alias or hoist it alongside the wrapper.
        # Native layouts have changed from vendor/.../codex/ to vendor/.../bin/.
        for paquete in (parent/"node_modules"/alias,root/alias,parent):
            for sub in ("bin","codex"):
                candidatos.append(paquete/"vendor"/(arch+"-pc-windows-msvc")/sub/"codex.exe")
    elif id=="opencode":
        cpu="arm64" if arch=="aarch64" else "x64"
        parent=root/"@opencode"/"cli"
        alias=Path("@opencode")/("cli-windows-"+cpu)
        candidatos=[parent/"node_modules"/alias/"bin"/"opencode.exe",root/alias/"bin"/"opencode.exe",parent/"bin"/"opencode.exe",root/"opencode-ai"/"bin"/"opencode.exe"]
    for candidato in candidatos:
        if candidato.is_file():return str(candidato.resolve())
    return encontrado
