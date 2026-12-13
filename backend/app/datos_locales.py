"""Explicit local record API contract, no generated server code or credentials."""
import math
import re
from pathlib import Path
from .validacion import preflight

_NOMBRE=re.compile(r"[a-z][a-z0-9_-]{0,39}")
_CAMPO=re.compile(r"[a-zA-Z][a-zA-Z0-9_]{0,39}")
_RESERVADOS={"__proto__","constructor","prototype"}

def valor_valido(v,t):
    if t=="texto":return isinstance(v,str) and len(v)<=1000
    if t=="numero":return type(v) in (int,float) and abs(v)<=1e12 and math.isfinite(v)
    if t=="booleano":return type(v) is bool
    return False

def validar(m):
    if not isinstance(m,dict) or set(m)!={"perfil","colecciones"} or m.get("perfil")!="registro-local-v1":
        raise ValueError("Contrato de datos local no soportado.")
    col=m["colecciones"]
    if not isinstance(col,dict) or not 1<=len(col)<=8:
        raise ValueError("Cantidad de colecciones fuera del contrato.")
    for nombre,c in col.items():
        if not isinstance(nombre,str) or not _NOMBRE.fullmatch(nombre) or nombre in _RESERVADOS:
            raise ValueError("Nombre de colección inválido.")
        if not isinstance(c,dict) or set(c)!={"campos","inicial"}:
            raise ValueError("Esquema de colección inválido.")
        campos,inicial=c["campos"],c["inicial"]
        if not isinstance(campos,dict) or not 1<=len(campos)<=12 or not isinstance(inicial,dict) or set(campos)!=set(inicial):
            raise ValueError("Registro inicial no corresponde al esquema.")
        for k,t in campos.items():
            if not isinstance(k,str) or not _CAMPO.fullmatch(k) or k in _RESERVADOS or not valor_valido(inicial[k],t):
                raise ValueError("Campo o valor inicial no soportado.")
    return m

def inspeccionar(raiz:Path):
    p=raiz/"openmeld-data.json"
    if not p.exists():return None
    if p.stat().st_size>24000:raise ValueError("Contrato de datos demasiado grande.")
    return validar(preflight._json(p))

def ejemplo(c):
    """Deterministic alternative value for an isolated acceptance probe."""
    r=dict(c["inicial"])
    k,t=next(iter(c["campos"].items()))
    v=r[k]
    r[k]=("Prueba OpenMeld" if v!="Prueba OpenMeld" else "Otro valor") if t=="texto" else (not v if t=="booleano" else (0 if v!=0 else 1))
    return r
