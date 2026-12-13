"""Ejecución aislada del código de terceros.

- Con Docker (OPENFORGE_SANDBOX=docker, o automático si Docker está instalado): cada comando corre en un
  contenedor desechable con CPU, memoria y procesos limitados, sin las variables del servidor, y sin
  red cuando el paso no la necesita (todo menos instalar y auditar).
- Sin Docker: proceso local con tiempo límite y un entorno limpio (sin claves de IA, GitHub ni hosting).
  Es menos aislado, y el informe lo dice tal cual.
"""
import asyncio
import contextvars
from contextlib import contextmanager
import re
import os
import shutil
import subprocess
import time
from pathlib import Path

IMAGEN = os.getenv("OPENFORGE_IMAGEN_NODE", "node:22-slim")
_imagen_fijada=contextvars.ContextVar("openmeld_imagen_build",default=None)

@contextmanager
def imagen_fijada(image):
    if image is not None and not re.fullmatch(r"sha256:[a-f0-9]{64}",image):
        raise ValueError("Imagen de construcción no fijada.")
    token=_imagen_fijada.set(image)
    try:yield
    finally:_imagen_fijada.reset(token)
_PERMITIDAS = ("PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "TEMP", "TMP", "HOME",
               "USERPROFILE", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "NUMBER_OF_PROCESSORS")


def modo() -> str:
    elegido = os.getenv("OPENFORGE_SANDBOX", "auto")
    if elegido == "docker" or (elegido == "auto" and shutil.which("docker")):
        return "docker"
    return "local"


def descripcion() -> str:
    if modo() == "docker":
        return f"contenedor Docker desechable ({_imagen_fijada.get() or IMAGEN}, 2 CPU, 2 GB, sin variables del servidor)"
    return "proceso local con tiempo límite y entorno limpio (sin Docker en este servidor)"


def _entorno() -> dict:
    env = {k: v for k, v in os.environ.items() if k.upper() in _PERMITIDAS}
    env.update({"CI": "true", "NODE_ENV": "development", "npm_config_update_notifier": "false"})
    return env


def _matar(proc) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
    else:
        proc.kill()


async def ejecutar(args: list[str], cwd: Path, timeout: int = 300, red: bool = False) -> dict:
    inicio = time.monotonic()
    if modo() == "docker":
        image=_imagen_fijada.get() or IMAGEN
        cmd = ["docker", "run", "--rm", *(["--pull","never"] if _imagen_fijada.get() else []), "--cpus", "2", "--memory", "2g", "--pids-limit", "512", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
               *([] if red else ["--network", "none"]), "-e", "CI=true", "-v", f"{cwd.resolve()}:/app", "-w", "/app",
               image, *args]
    else:
        exe = shutil.which(args[0])
        if not exe:
            return {"codigo": None, "salida": f"{args[0]} no está instalado", "segundos": 0}
        cmd = [exe, *args[1:]]
    proc = await asyncio.create_subprocess_exec(*cmd, cwd=cwd, env=_entorno() if modo() == "local" else None,
                                                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    try:
        salida, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        _matar(proc)
        return {"codigo": None, "salida": f"superó el tiempo límite de {timeout} s",
                "segundos": round(time.monotonic() - inicio)}
    return {"codigo": proc.returncode, "salida": salida.decode(errors="replace"),
            "segundos": round(time.monotonic() - inicio)}
