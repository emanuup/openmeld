"""Version-audited Codex options: no shell, external MCP or notify commands.

Do not rewrite the user's native configuration or override its authentication store.
"""
import re
import subprocess
import tomllib
from pathlib import Path

# 0.63.0: dotted overrides replace the root TOML entry, not a merge.
# See the upstream version's config/mod.rs and tools/spec.rs.
VERSION_VALIDADA = "0.63.0"
LIMITES = [
    "-c", "mcp_servers={}",
    "-c", "notify=[]",
    "-c", "plugins={}",
    "-c", "hooks={}",
    "-c", "features.shell_tool=false",
    "-c", "features.unified_exec=false",
    "-c", "features.web_search_request=false",
    "-c", "features.view_image_tool=false",
    "-c", "features.apply_patch_freeform=false",
    "-c", 'sandbox_mode="read-only"',
    "-c", 'approval_policy="never"',
    "-c", 'shell_environment_policy.inherit="none"',
    "-c", 'history.persistence="none"',
]

def perfil_herramientas(modelo):
    """Static tool dispatch in rust-v0.63.0 core/src/model_family.rs.

    Match the implementation's tool profile, not a hand-curated marketing list.
    Experimental direct file readers and unknown families remain unreviewed.
    Source: core/src/tools/spec.rs and core/src/safety.rs (read-only + never
    denies mutating apply_patch even when the family exposes that tool).
    This is source review, not runtime isolation certification.
    """
    if not isinstance(modelo,str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:/-]{0,199}",modelo):
        return None
    if modelo.startswith(("test-gpt-5","codex-exp-")):
        return "lectura_directa_no_revisada"
    if modelo.startswith(("gpt-5.1-codex-max","gpt-5.1-codex","gpt-5-codex","codex-","gpt-5.1")):
        return "patch_sujeto_a_politica"
    if modelo.startswith(("gpt-5","o3","o4-mini")):
        return "shell_desactivable"
    return None

def modelo_revisado(modelo):
    return perfil_herramientas(modelo) in ("patch_sujeto_a_politica","shell_desactivable")

# Cache only the native executable's version and successful compatibility
# check for the life of this process. A changed file is probed again.
from functools import lru_cache

def _firma(exe):
    p=Path(exe);s=p.stat()
    return str(p.resolve()),s.st_size,s.st_mtime_ns

@lru_cache(maxsize=8)
def _version_nativa(firma):
    r=subprocess.run([firma[0],"--version"],capture_output=True,text=True,timeout=8)
    m=re.fullmatch(r"codex-cli ([0-9]+\.[0-9]+\.[0-9]+)",r.stdout.strip())
    if r.returncode or not m:raise ValueError("Versión no reconocida.")
    return m.group(1)

@lru_cache(maxsize=8)
def _calificar_nativo(firma):
    import asyncio,os,tempfile
    from .codex_protocolo import consultar
    with tempfile.TemporaryDirectory(prefix="openmeld-codex-path-",ignore_cleanup_errors=True) as d:
        home=Path(d);(home/"codex").mkdir()
        env={k:os.environ[k] for k in ("SYSTEMROOT","SYSTEMDRIVE","WINDIR","COMSPEC","TEMP","TMP") if k in os.environ}
        env.update(HOME=d,USERPROFILE=d,APPDATA=d,LOCALAPPDATA=d,CODEX_HOME=str(home/"codex"))
        asyncio.run(asyncio.wait_for(consultar(firma[0],env,home,negativas=True),60))
    return True

def moderno(exe):
    # No duplicate binary or hard-coded latest model list. Use the official
    # PATH executable's actual protocol and isolation behavior.
    firma=_firma(exe)
    if _version_nativa(firma)==VERSION_VALIDADA:return False
    if not _calificar_nativo(firma):raise RuntimeError("Codex no confirmó su compatibilidad.")
    return True

def revisar(exe, home, para_ejecucion=False, modelo=None):
    """Fail closed for unreviewed versions, active profiles or custom endpoints."""
    try:
        es_moderno=moderno(exe)
        p=Path(home)/"config.toml"
        if p.exists() and p.stat().st_size > 1024*1024:
            raise ValueError()
        c=tomllib.loads(p.read_text(encoding="utf-8")) if p.exists() else {}
    except (OSError,ValueError,RuntimeError,TimeoutError,subprocess.SubprocessError):
        raise RuntimeError("Esta versión o configuración de Codex requiere una revisión de seguridad antes de reutilizar la cuenta local.") from None
    # Preserve organizational policies; never redirect a provider or inherit
    # custom profiles, instructions, endpoints or experimental tool lists.
    if (c.get("profile") or c.get("profiles") or c.get("model_provider") not in (None,"openai")
            or any(c.get(k) for k in ("model_providers","chatgpt_base_url","openai_base_url",
                "instructions","developer_instructions","experimental_instructions_file",
                "experimental_compact_prompt_file","compact_prompt","model_catalog_json"))
            or any((Path(home)/f).exists() for f in ("AGENTS.md","AGENTS.override.md"))):
        raise RuntimeError("Codex tiene un perfil o configuración personalizada que OpenMeld aún no puede reutilizar con seguridad.")
    # Model families with experimental direct file-reading tools are not audited.
    model=modelo or c.get("model")
    if es_moderno:
        from .codex_protocolo import flags_restringidos
        # Modern engines use the qualified permissions profile, not the
        # old model-family allowlist. The live catalogue gates model IDs.
        return flags_restringidos({"CODEX_HOME":str(home)},True)
    if para_ejecucion and model and not modelo_revisado(model):
        raise RuntimeError("El modelo configurado en Codex requiere una revisión de compatibilidad.")
    return list(LIMITES)
