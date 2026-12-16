"""Read license notices from an actual Maven artifact, without extracting it.

The PURL must correspond to the embedded pom.properties identity. This
reader only handles an ordinary unambiguous JAR; shaded/ambiguous artifacts
need additional evidence. Untrusted member names are never host paths.
"""
from __future__ import annotations

import re
import stat
from pathlib import Path
from urllib.parse import unquote
from zipfile import ZipFile, BadZipFile

_NOTICE=("LICENSE","LICENCE","UNLICENSE","COPYING","NOTICE","COPYRIGHT")


def identidad_maven(purl):
    m=re.fullmatch(r"pkg:maven/([^/@?#]+)/([^/@?#]+)@([^?#]+)(?:\?type=jar)?",purl)
    if not m:raise ValueError("PURL Maven de JAR no verificable.")
    parts=tuple(unquote(x) for x in m.groups())
    if any(not re.fullmatch(r"[A-Za-z0-9_.+-]+",x) or x in (".","..") for x in parts):
        raise ValueError("Identidad Maven no portable.")
    return parts


def _read_member(z,name,limit):
    matches=[i for i in z.infolist() if i.filename==name]
    if len(matches)!=1:raise ValueError("Miembro de archivo ausente o ambiguo.")
    i=matches[0]
    mode=stat.S_IFMT(i.external_attr>>16)
    if i.is_dir() or mode not in (0,stat.S_IFREG) or i.flag_bits&1 or i.file_size>limit:
        raise ValueError("Miembro de archivo no verificable.")
    with z.open(i) as f:raw=f.read(limit+1)
    if len(raw)!=i.file_size or len(raw)>limit:
        raise ValueError("Tamano de miembro no verificable.")
    return raw


def candidatos(snapshot:Path,ruta:str,purl:str):
    """Discover actual license members; validate the exact embedded identity."""
    from .runtime_deps import _ruta
    _ruta(ruta)
    target=snapshot/ruta
    if target.suffix.casefold()!=".jar" or not target.is_file() or target.is_symlink() or not target.resolve().is_relative_to(snapshot.resolve()):
        raise ValueError("Artefacto Maven no verificable.")
    try:
        with ZipFile(target) as z:
            names=[i.filename for i in z.infolist() if not i.is_dir() and i.filename.startswith("META-INF/")
                   and Path(i.filename).name.upper().startswith(("LICENSE","LICENCE","COPYING"))]
        if not names or len(names)!=len(set(names)):
            raise ValueError("Avisos de licencia Maven ausentes o ambiguos.")
        for member in names:
            leer(snapshot,ruta,member,purl)
        return sorted(names)
    except (BadZipFile,OSError) as exc:
        raise ValueError("Artefacto Maven no verificable.") from exc


def leer(snapshot:Path, ruta:str, miembro:str, purl:str):
    from .runtime_deps import _ruta
    _ruta(ruta);_ruta(miembro)
    if not miembro.startswith("META-INF/") or not Path(miembro).name.upper().startswith(_NOTICE):
        raise ValueError("Aviso JAR fuera de metadatos de licencia.")
    group,artifact,version=identidad_maven(purl)
    target=snapshot/ruta
    if target.suffix.casefold()!=".jar" or not target.is_file() or target.is_symlink() or not target.resolve().is_relative_to(snapshot.resolve()):
        raise ValueError("Artefacto Maven no verificable.")
    meta=f"META-INF/maven/{group}/{artifact}/pom.properties"
    try:
        with ZipFile(target) as z:
            identities=[x.filename for x in z.infolist() if x.filename.startswith("META-INF/maven/") and x.filename.endswith("/pom.properties")]
            if identities!=[meta]:
                raise ValueError("Identidades Maven ambiguas; se requiere evidencia adicional.")
            raw=_read_member(z,meta,65536).decode("utf8")
            props={}
            for line in raw.splitlines():
                line=line.strip()
                if not line or line.startswith(("#","!")):continue
                key,sep,value=line.partition("=")
                if not sep or key.strip() in props:raise ValueError("Metadato Maven ambiguo.")
                props[key.strip()]=value.strip()
            if (props.get("groupId"),props.get("artifactId"),props.get("version"))!=(group,artifact,version):
                raise ValueError("PURL no corresponde al artefacto instalado.")
            return _read_member(z,miembro,250000)
    except (BadZipFile,UnicodeError,RuntimeError,OSError) as exc:
        raise ValueError("No se pudo verificar el aviso Maven.") from exc
