"""Independent, sealed expectations for generated files in a disposable QA folder.

The constructor chooses the application's implementation, not the observation:
the trusted runtime mounts only a new output directory at a fixed location.
No file is executed, opened through a link, or returned to the model.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator

from . import preflight

MOUNT = "/openmeld-output"


class ArchivoEsperado(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ruta: str = Field(min_length=1, max_length=300)
    sha256: str | None = None
    texto: str | None = None

    @model_serializer(mode="wrap")
    def serializar(self, handler):
        return {k: v for k, v in handler(self).items() if v is not None}

    @model_validator(mode="after")
    def validar(self):
        from .. import entrega_local
        from ..herramientas.github_investigacion import _ocultar_secretos
        partes = self.ruta.split("/")
        if any(not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", x)
               or x.endswith(".")
               or entrega_local._privado(x)
               or re.fullmatch(r"(?i)(con|prn|aux|nul|com[1-9]|lpt[1-9])(?:\..*)?", x)
               for x in partes):
            raise ValueError("Ruta de resultado no portable o privada.")
        if (self.sha256 is None) == (self.texto is None):
            raise ValueError("Se requiere texto exacto o SHA-256 esperado, no ambos.")
        if self.sha256 is not None and not re.fullmatch(r"[a-f0-9]{64}", self.sha256):
            raise ValueError("SHA-256 esperado no valido.")
        if self.texto is not None and (len(self.texto.encode("utf8")) > 65536
                or any(x for _,x in _ocultar_secretos(self.texto))):
            raise ValueError("Texto de resultado demasiado grande o privado.")
        return self

    def digest(self):
        return self.sha256 if self.sha256 is not None else hashlib.sha256(self.texto.encode("utf8")).hexdigest()


def validar_expectativas(archivos):
    rutas = [a.ruta.casefold() for a in archivos]
    if len(rutas) != len(set(rutas)) or any(
        b.startswith(a + "/") for a in rutas for b in rutas if a != b
    ):
        raise ValueError("Resultados duplicados o solapados.")


def validar_montajes(servicio):
    for ruta in [*servicio.volumenes.values(), *servicio.temporales]:
        if ruta == MOUNT or ruta.startswith(MOUNT + "/") or MOUNT.startswith(ruta + "/"):
            raise ValueError("Ruta de resultados de QA reservada.")


def observar(root: Path, archivos: list[ArchivoEsperado]):
    """Collect actual hashes only after the app exits. Reject extra files too."""
    validar_expectativas(archivos)
    preflight.arbol_seguro(root)
    existentes = {p.relative_to(root).as_posix(): p for p in root.rglob("*") if p.is_file()}
    if set(existentes) != {a.ruta for a in archivos}:
        raise ValueError("Conjunto de archivos de resultado distinto al aprobado.")
    hechos=[]
    for a in archivos:
        p=existentes[a.ruta]
        with p.open("rb") as f:digest=hashlib.file_digest(f,"sha256").hexdigest()
        hechos.append({"ruta":a.ruta,"sha256":digest,"bytes":p.stat().st_size})
    return hechos


def coincide(archivos: list[ArchivoEsperado], hechos):
    if not isinstance(hechos,list) or len(hechos) != len(archivos):
        return False
    return all(isinstance(h,dict) and h.get("ruta") == a.ruta
               and h.get("sha256") == a.digest()
               and type(h.get("bytes")) is int and 0 <= h["bytes"] <= preflight.MAX_FILE
               and (a.texto is None or h["bytes"] == len(a.texto.encode("utf8")))
               for a,h in zip(archivos,hechos))
