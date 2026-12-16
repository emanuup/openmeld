"""Ejecución aislada del código de terceros.

- Con Docker (OPENFORGE_SANDBOX=docker, o automático si Docker está instalado): cada comando corre en un
  contenedor desechable con CPU, memoria y procesos limitados, sin las variables del servidor, y sin
  red cuando el paso no la necesita (todo menos instalar y auditar).
- Sin Docker: se bloquea la ejecución de código de proyectos. No se recurre al host.
"""
import asyncio
import contextvars
from contextlib import contextmanager
import re
import logging
import secrets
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
    return "sin Docker: ejecución de código de proyectos bloqueada"


def _entorno() -> dict:
    env = {k: v for k, v in os.environ.items() if k.upper() in _PERMITIDAS}
    env.update({"CI": "true", "NODE_ENV": "development", "npm_config_update_notifier": "false"})
    return env


def _matar(proc) -> None:
    if proc.returncode is not None:
        return
    try:
        if os.name == "nt":
            result = subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)],
                                    capture_output=True, timeout=8)
            if result.returncode and proc.returncode is None:
                proc.kill()
        else:
            proc.kill()
    except ProcessLookupError:
        pass


async def _limpiar_interrupcion(proc, nombre: str | None) -> bool:
    """Kill the client, then remove only the container owned by this call.

    Killing a Docker CLI is not equivalent to stopping its container.
    The random name is allocated before launch so timeout/cancellation can
    explicitly remove the isolated workload, even if docker run is detached.
    """
    cliente_limpio = proc is None
    if proc is not None:
        try:
            _matar(proc)
            await asyncio.wait_for(proc.communicate(), timeout=8)
            cliente_limpio = proc.returncode is not None
        except (OSError, RuntimeError, subprocess.TimeoutExpired, asyncio.TimeoutError):
            cliente_limpio = False
    if nombre is None:
        return cliente_limpio
    try:
        # If --rm already ran, docker rm returns nonzero; verify absence.
        result = await asyncio.to_thread(subprocess.run,
            ["docker", "rm", "-f", nombre], capture_output=True, timeout=20)
        if result.returncode == 0:
            return cliente_limpio
        check = await asyncio.to_thread(subprocess.run,
            ["docker", "ps", "-aq", "--filter", f"name=^/{nombre}$"],
            capture_output=True, timeout=10)
        return cliente_limpio and check.returncode == 0 and not check.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return False


async def ejecutar(args: list[str], cwd: Path, timeout: int = 300, red: bool = False, *, estricto: bool = False) -> dict:
    if modo()!="docker":
        raise ValueError("Docker obligatorio para ejecutar codigo de proyectos.")
    from .. import runtime_admission
    from ..runtime_multiservicio import _docker
    async with runtime_admission.reserve(_docker,(2.0,2048),wait_seconds=runtime_admission.runtime_policy.contention_wait()):
        return await _ejecutar(args,cwd,timeout,red,estricto=estricto)


async def _ejecutar(args: list[str], cwd: Path, timeout: int = 300, red: bool = False, *, estricto: bool = False) -> dict:
    inicio = time.monotonic()
    es_docker = modo() == "docker"
    # Repository commands never execute directly on the host.
    # Trusted scanners have their own explicit runner in preflight.
    if not es_docker:
        raise ValueError("Docker es obligatorio para ejecutar código de proyectos; no hay ejecución local de respaldo.")
    if estricto and (not es_docker or red or not _imagen_fijada.get() or args[:2]!=["/bin/sh","-c"] or len(args)!=3):
        raise ValueError("La shell requiere Docker offline, imagen fijada y comando aislado.")
    nombre = "openmeld-sandbox-" + secrets.token_hex(12) if es_docker else None
    if es_docker:
        image=_imagen_fijada.get() or IMAGEN
        cmd = ["docker", "run", "--rm", "--name", nombre, *(["--pull","never"] if _imagen_fijada.get() else []), "--cpus", "2", "--memory", "2g", "--pids-limit", "512", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
               *([] if red else ["--network", "none"]), "-e", "CI=true", "-v", f"{cwd.resolve()}:/app", "-w", "/app",
               image, *args]
        if estricto:
            cmd = ["docker","run","--rm","--name",nombre,"--pull","never","--network","none",
                   "--cpus","2","--memory","2g","--pids-limit","256","--cap-drop","ALL",
                   "--security-opt","no-new-privileges","--read-only","--user","1000:1000",
                   "--tmpfs","/tmp:rw,nosuid,nodev,size=512m","-e","HOME=/tmp","-e","CI=true",
                   "--mount",f"type=bind,source={cwd.resolve()},target=/source,readonly",
                   "--entrypoint","/bin/sh",image,"-c",
                   'mkdir /tmp/work && cp -R /source/. /tmp/work/ && cd /tmp/work && exec /bin/sh -c "$1"',
                   "openmeld-workspace",args[2]]
    proc = None
    try:
        proc = await asyncio.create_subprocess_exec(*cmd, cwd=cwd, env=None if es_docker and not estricto else _entorno(),
                                                    stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
        truncado=False
        if estricto:
            async def capturar():
                datos=bytearray()
                cortado=False
                while True:
                    chunk=await proc.stdout.read(8192)
                    if not chunk:break
                    datos.extend(chunk)
                    if len(datos)>64000:
                        del datos[:-64000]
                        cortado=True
                await proc.wait()
                return bytes(datos),cortado
            salida,truncado=await asyncio.wait_for(capturar(),timeout=timeout)
        else:
            salida, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        limpio = await _limpiar_interrupcion(proc, nombre)
        detalle = f"superó el tiempo límite de {timeout} s"
        if not limpio:
            detalle += "; no se pudo confirmar la limpieza del entorno aislado. Revisa Docker."
        return {"codigo": None, "salida": detalle,
                "segundos": round(time.monotonic() - inicio)}
    except asyncio.CancelledError:
        if not await _limpiar_interrupcion(proc, nombre):
            logging.getLogger(__name__).warning("No se pudo confirmar la limpieza tras cancelar el sandbox.")
        raise
    return {"codigo": proc.returncode, "salida": salida.decode(errors="replace"),
            "segundos": round(time.monotonic() - inicio), **({"truncado":truncado} if estricto else {})}
