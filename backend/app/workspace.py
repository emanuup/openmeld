"""Private storage for third-party code and generated artifacts.

Keep the database location unchanged. In local mode, a legacy database inside
the source checkout must not cause new repositories to be stored there.
"""
import os
import re
import shutil
import stat
from pathlib import Path

from . import store

DATOS = store.DATA_FILE.parent.resolve()
REPO = Path(__file__).resolve().parents[2]


def raiz(datos: Path, local: bool) -> Path:
    datos = datos.resolve()
    if local and datos.is_relative_to(REPO):
        return Path.home() / ".openmeld" / "workspace"
    return datos / "workspace"


RAIZ = raiz(DATOS, os.getenv("OPENFORGE_LOCAL") == "1")
REPOSITORIOS = RAIZ / "repositories"
PROYECTOS = RAIZ / "projects"
CUARENTENA = RAIZ / "quarantine"
EXPORTACIONES = RAIZ / "exports"


def inicializar() -> None:
    for carpeta in (REPOSITORIOS, PROYECTOS, CUARENTENA, EXPORTACIONES):
        carpeta.mkdir(parents=True, exist_ok=True, mode=0o700)


def _id(pid: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", pid):
        raise ValueError("Identificador de proyecto inválido.")
    return pid


def proyecto(pid: str) -> Path:
    return PROYECTOS / _id(pid)


def original(pid: str, sha: str, contenido: bytes) -> Path:
    """Preserve the original archive after a completed source inspection."""
    if not re.fullmatch(r"[a-f0-9]{40}", sha):
        raise ValueError("Commit inválido.")
    carpeta = REPOSITORIOS / _id(pid)
    carpeta.mkdir(parents=True, exist_ok=True)
    destino = carpeta / f"{sha}.zip"
    # One archive per selected revision. Never execute from this directory.
    temporal = carpeta / f"{sha}.zip.tmp"
    temporal.write_bytes(contenido)
    temporal.replace(destino)
    return destino


def _resultado(nuevo: Path, anterior: Path, escribir: bool) -> Path:
    # Read legacy artifacts in place; writes never target the legacy path.
    if not escribir and not nuevo.exists() and anterior.exists():
        return anterior
    if escribir:
        nuevo.parent.mkdir(parents=True, exist_ok=True)
    return nuevo


def entrega(pid: str, *, escribir: bool = False) -> Path:
    pid = _id(pid)
    return _resultado(EXPORTACIONES / f"{pid}.zip", DATOS / "entregas" / f"{pid}.zip", escribir)


def previa(pid: str, *, escribir: bool = False) -> Path:
    pid = _id(pid)
    return _resultado(proyecto(pid) / "preview", DATOS / "previas" / pid, escribir)


def captura(pid: str, *, escribir: bool = False) -> Path:
    pid = _id(pid)
    return _resultado(proyecto(pid) / "capture.png", DATOS / "capturas" / f"{pid}.png", escribir)


def despliegue(pid: str, *, escribir: bool = False) -> Path:
    pid = _id(pid)
    return _resultado(proyecto(pid) / "deploy", DATOS / "despliegues" / pid, escribir)

def eliminar(pid: str) -> None:
    """Remove only this project's managed paths, never follow a parent link."""
    pid = _id(pid)
    destinos = [
        PROYECTOS / pid, REPOSITORIOS / pid, EXPORTACIONES / f"{pid}.zip",
        DATOS / "trabajo" / pid, DATOS / "previas" / pid,
        DATOS / "entregas" / f"{pid}.zip", DATOS / "capturas" / f"{pid}.png",
        DATOS / "despliegues" / pid,
    ]
    # Validate every parent before changing anything. A junction or symlink
    # must not redirect a project deletion into someone else's directory.
    def enlace(st):
        return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)
    for destino in destinos:
        for padre in destino.parents:
            try:
                st = padre.lstat()
            except FileNotFoundError:
                continue
            if enlace(st) or not stat.S_ISDIR(st.st_mode):
                raise OSError("Una ruta de almacenamiento no es segura para eliminar.")
    for destino in destinos:
        try:
            st = destino.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(st.st_mode):
            destino.unlink()
        elif enlace(st):
            # Windows junctions: remove only the reparse point.
            if stat.S_ISDIR(st.st_mode):
                destino.rmdir()
            else:
                destino.unlink()
        elif stat.S_ISDIR(st.st_mode):
            shutil.rmtree(destino)
        else:
            destino.unlink()
