"""Opaque, revocable account consent generation (no raw identity persisted)."""
import hashlib
import hmac
import json
import os
import re
import tempfile
import uuid
from pathlib import Path

_HEX = re.compile(r"[0-9a-f]{32}")
_HASH = re.compile(r"[0-9a-f]{64}")

def leer(path):
    try:
        if path.stat().st_size>4096: return None
        d=json.loads(path.read_text(encoding="ascii"))
        if not isinstance(d,dict) or not isinstance(d.get("revision"),str) or not _HEX.fullmatch(d["revision"]):
            return None
        h=d.get("huella")
        if h is not None and (not isinstance(h,str) or not _HASH.fullmatch(h)): return None
        return {"revision":d["revision"],"huella":h}
    except (OSError,ValueError,UnicodeError):
        return None

def guardar(path, d):
    fd,nombre=tempfile.mkstemp(prefix=".vinculo-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="ascii") as f: json.dump(d,f,ensure_ascii=True)
        os.replace(nombre,path)
    finally:
        Path(nombre).unlink(missing_ok=True)

def nueva(path):
    d={"revision":uuid.uuid4().hex,"huella":None}
    guardar(path,d)
    return d

def huella(d, identidad):
    # An official account identifier is required. Workspace/plan may be
    # unavailable; this is not a proof of every possible workspace change.
    if not isinstance(identidad,dict) or not isinstance(identidad.get("correo"),str) or not identidad["correo"]:
        return None
    # Subscription tier is optional, mutable metadata, not an account ID.
    datos=json.dumps([identidad.get(k) for k in ("correo","workspace","tipo")],ensure_ascii=True).encode()
    return hmac.new(bytes.fromhex(d["revision"]),datos,hashlib.sha256).hexdigest()

def comprobar(path,d,identidad,permitir_sellado=False):
    # A disconnect or replacement during the external identity probe wins.
    if leer(path)!=d: return None
    h=huella(d,identidad)
    if not h: return None
    if d["huella"] is None and permitir_sellado:
        guardar(path,dict(d,huella=h))
        return d["revision"]
    if d["huella"] and hmac.compare_digest(d["huella"],h): return d["revision"]
    return None
