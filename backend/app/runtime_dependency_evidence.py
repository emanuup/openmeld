"""Native metadata evidence for automatically resolved dependency identities.

This is an evidence reader, not a package manager. An installed distribution
must account for its actual files and recorded hashes before a notice can be
associated with its PURL. Unrecognized evidence fails closed; callers must not
infer a license from an unrelated file. Supports wheel installations and exact
Maven JARs in an independently inventoried, hash-locked artifact directory.
"""
from __future__ import annotations

import base64
import csv
from email import policy
from email.parser import BytesParser
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import unquote

VERSION = "native-evidence-v1"
_NOTICE = ("LICENSE","LICENCE","UNLICENSE","COPYING","NOTICE","COPYRIGHT")


def _normal(name):
    return re.sub(r"[-_.]+","-",name).lower()


def _read(p,limit=2_000_000):
    if not p.is_file() or p.is_symlink() or p.stat().st_size>limit:
        raise ValueError("Metadato de dependencia no verificable.")
    return p.read_bytes()


def _record_path(root,base,rel):
    # Installed wheel RECORD paths are relative to the distribution root.
    # Do not follow RECORD entries outside this disposable snapshot.
    from .runtime_deps import _ruta
    _ruta(rel)
    p=base/rel
    if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(root.resolve()):
        raise ValueError("RECORD refiere a un archivo fuera de la cache.")
    return p


def _wheel(root,meta,esperados):
    raw=_read(meta/"METADATA")
    md=BytesParser(policy=policy.default).parsebytes(raw)
    names=md.get_all("Name",[]);versions=md.get_all("Version",[])
    if len(names)!=1 or len(versions)!=1:
        raise ValueError("Identidad de distribucion ambigua.")
    name=str(names[0]);version=str(versions[0])
    if not re.fullmatch(r"[A-Za-z0-9_.-]+",name) or not re.fullmatch(r"[A-Za-z0-9_.+!-]+",version):
        raise ValueError("Identidad de distribucion no verificable.")
    matches=[]
    for purl in esperados:
        m=re.fullmatch(r"pkg:pypi/([^@?#]+)@([^?#]+)",purl)
        if m and _normal(unquote(m[1]))==_normal(name) and unquote(m[2])==version:
            matches.append(purl)
    if len(matches)!=1:
        raise ValueError("Distribucion instalada no corresponde a una identidad declarada.")
    if _normal(meta.name[:-len(".dist-info")].rsplit("-",1)[0])!=_normal(name):
        # Names may contain underscores in wheels. Identity comes from the
        # metadata and exact declared PURL, not an arbitrary directory label.
        raise ValueError("Nombre de metadato de distribucion incoherente.")
    record=meta/"RECORD"
    rows=csv.reader(_read(record,8_000_000).decode("utf8").splitlines())
    owned=set();notices=[]
    for row in rows:
        if len(row)!=3:raise ValueError("RECORD incompleto.")
        rel,checksum,length=row
        p=_record_path(root,meta.parent,rel)
        key=p.relative_to(root).as_posix()
        if key in owned:raise ValueError("Archivo duplicado en RECORD.")
        owned.add(key)
        if p==record:
            if checksum or length:raise ValueError("RECORD autorreferente no verificable.")
            continue
        if not re.fullmatch(r"sha256=[A-Za-z0-9_-]{43}",checksum) or not length.isdigit():
            raise ValueError("Archivo instalado sin hash y longitud verificables.")
        with p.open("rb") as f:actual=hashlib.file_digest(f,"sha256").digest()
        encoded=base64.urlsafe_b64encode(actual).rstrip(b"=").decode("ascii")
        if checksum!="sha256="+encoded or int(length)!=p.stat().st_size:
            raise ValueError("Archivo instalado no coincide con RECORD.")
        if p.is_relative_to(meta) and p.name.upper().startswith(_NOTICE):
            notices.append(p)
    if (meta/"METADATA").relative_to(root).as_posix() not in owned or record.relative_to(root).as_posix() not in owned:
        raise ValueError("Metadatos no cubiertos por RECORD.")
    # License-File is mandatory evidence when the package declares it.
    for label in md.get_all("License-File",[]):
        from .runtime_deps import _ruta
        rel=_ruta(str(label))
        candidates=[meta/"licenses"/rel,meta/rel]
        found=[p for p in candidates if p.relative_to(root).as_posix() in owned]
        if len(found)!=1:raise ValueError("Aviso declarado ausente o ambiguo.")
        notices.extend(found)
    if not notices:
        raise ValueError("Distribucion sin avisos de licencia asociados.")
    return matches[0],owned,sorted({p.relative_to(root).as_posix() for p in notices})


def leer_lock(path: Path, esperados):
    """A native resolver can publish this small normalized lock as a declaration.
    Every artifact is independently matched to the real installed PURL and bytes.
    It is not a registry signature or a substitute for the scanner inventory.
    """
    from .runtime_deps import _ruta
    from .runtime_archive_evidence import identidad_maven
    def pairs(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError("Clave repetida en lock de artefactos.")
            out[k]=v
        return out
    try:lock=json.loads(_read(path).decode("utf8"),object_pairs_hook=pairs)
    except (UnicodeError,RecursionError) as exc:raise ValueError("Lock de artefactos no verificable.") from exc
    if not isinstance(lock,dict) or not lock:raise ValueError("Lock de artefactos vacio.")
    seen=set();rutas=set()
    for ruta,meta in lock.items():
        _ruta(ruta)
        if (Path(ruta).suffix.casefold()!=".jar" or ruta.casefold() in rutas or not isinstance(meta,dict)
                or set(meta)!={"purl","sha256"} or not isinstance(meta["purl"],str)
                or meta["purl"] not in esperados or meta["purl"] in seen
                or not isinstance(meta["sha256"],str) or not re.fullmatch(r"[a-f0-9]{64}",meta["sha256"])):
            raise ValueError("Lock de artefactos ambiguo o fuera de inventario.")
        identidad_maven(meta["purl"]);seen.add(meta["purl"]);rutas.add(ruta.casefold())
    if seen!={p for p in esperados if p.startswith("pkg:maven/")}:
        raise ValueError("Lock de artefactos incompleto para Maven.")
    return lock


def descubrir(root: Path, esperados, *, lock=None, instalados=()):
    """Exact identity set and complete installed-file coverage, or reject.

    Future native evidence formats can be added without changing the policy,
    package-manager commands or construction engine.
    """
    from .validacion import preflight
    preflight.arbol_seguro(root)
    esperados=set(esperados)
    if not esperados:raise ValueError("Inventario dinamico vacio.")
    archivos={p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    owned=set();seen=set();notices=[]
    for meta in sorted(root.rglob("*.dist-info")):
        if not meta.is_dir() or meta.is_symlink():continue
        purl,files,paths=_wheel(root,meta,esperados)
        if purl in seen or owned&files:raise ValueError("Identidad o propiedad de archivo ambigua.")
        seen.add(purl);owned.update(files)
        notices.extend({"purl":purl,"ruta":r} for r in paths)
    if lock:
        from . import runtime_archive_evidence
        for ruta,meta in sorted(lock.items()):
            purl=meta["purl"]
            path=root/ruta
            if ruta not in archivos or ruta in owned or purl in seen or purl not in instalados:
                raise ValueError("JAR no confirmado por inventario independiente.")
            with path.open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
            if actual!=meta["sha256"]:raise ValueError("JAR no coincide con lock aprobado.")
            for member in runtime_archive_evidence.candidatos(root,ruta,purl):
                notices.append({"purl":purl,"ruta":ruta,"miembro":member})
            seen.add(purl);owned.add(ruta)
    if seen!=esperados or owned!=archivos:
        raise ValueError("Formato de evidencia nativa no cubierto o cache con archivos sin identidad.")
    return notices
