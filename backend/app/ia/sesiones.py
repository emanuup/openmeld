"""Sesiones de conexión de IA: un HOME aislado por (sesión, proveedor).

Nada de esto va a git ni a la BD. Las credenciales viven solo en disco efímero.
"""
from __future__ import annotations

import os
import re
import shutil
import tempfile
import time
from pathlib import Path

RAIZ = Path(
    os.getenv("OPENFORGE_SESIONES") or (Path(tempfile.gettempdir()) / "openforge-sesiones")
).expanduser()
def _ttl() -> int:
    return int(os.getenv("OPENFORGE_SESION_TTL") or (30 * 24 * 3600 if os.getenv("OPENFORGE_LOCAL") == "1" else 2 * 3600))


TTL = _ttl()
MAX_SESIONES = int(os.getenv("OPENFORGE_MAX_SESIONES", "25"))
RE_SESION = re.compile(r"^[A-Za-z0-9_-]{16,64}$")


def validar_id(sid: str) -> str:
    if not RE_SESION.match(sid or ""):
        raise ValueError("sesión inválida")
    return sid


def home(sid: str, proveedor: str) -> Path:
    p = RAIZ / validar_id(sid) / proveedor
    p.mkdir(parents=True, exist_ok=True, mode=0o700)
    return p


def entorno(sid: str, proveedor: str) -> dict:
    """Entorno mínimo para el hijo: no hereda claves del servidor."""
    from .proveedores.catalogo_cli import path_vigente
    h = home(sid, proveedor)
    return {
        "PATH": path_vigente(),
        "HOME": str(h),
        "LANG": "C.UTF-8",
        "TERM": "dumb",
        "NO_COLOR": "1",
        "CLAUDE_CONFIG_DIR": str(h / ".claude"),
        "CODEX_HOME": str(h / ".codex"),
        "XDG_CONFIG_HOME": str(h / ".config"),
        "XDG_DATA_HOME": str(h / ".local" / "share"),
        "XDG_CACHE_HOME": str(h / ".cache"),
        "NO_BROWSER": "true",
    }


def contar_sesiones() -> int:
    if not RAIZ.exists():
        return 0
    return sum(1 for d in RAIZ.iterdir() if d.is_dir())


def borrar(sid: str, proveedor: str | None = None) -> None:
    base = RAIZ / validar_id(sid)
    p = base / proveedor if proveedor else base
    shutil.rmtree(p, ignore_errors=True)
    if proveedor and base.exists() and not any(base.iterdir()):
        shutil.rmtree(base, ignore_errors=True)


def limpiar_viejas() -> None:
    ahora = time.time()
    if not RAIZ.exists():
        return
    for d in RAIZ.iterdir():
        try:
            if ahora - d.stat().st_mtime > _ttl():
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


def tocar(sid: str, proveedor: str) -> None:
    """Actualiza mtime para que el TTL no borre sesiones activas."""
    h = home(sid, proveedor)
    ahora = time.time()
    os.utime(h, (ahora, ahora))
    os.utime(h.parent, (ahora, ahora))
