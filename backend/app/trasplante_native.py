"""Conservative navigation hints for native sources, never dependency closure.

These hints operate on already inspected text from the selected revision.
Unknown include paths, implicit symbols and build-time resolution remain
explicitly unresolved; agents can use native tools in the approved sandbox.
"""
from __future__ import annotations

import posixpath
import re
from pathlib import PurePosixPath

C_FAMILY={".c",".cc",".cpp",".cxx",".c++",".h",".hh",".hpp",".hxx",".ipp",".inl"}


def _include_candidates(spec,rel,textos):
    if not spec or spec.startswith("/") or "\\" in spec or ":" in spec:
        return set()
    # Exact relative path is stronger than an include-directory guess.
    local=posixpath.normpath(posixpath.join(posixpath.dirname(rel),spec))
    if local in textos:return {local}
    exact=posixpath.normpath(spec)
    if exact.startswith("../") or exact=="..":return set()
    return {r for r in textos if r==exact or r.endswith("/"+exact)}


def c_family(rel,text,textos):
    internal=set();unknown={"c_cpp_resolver_con_compilador_y_flags"}
    # Strip block comments for navigation; macros/conditional includes are
    # not evaluated. Never infer that a header belongs to an external package.
    text=re.sub(r"/\*.*?\*/",lambda m:"\n"*m[0].count("\n"),text,flags=re.S)
    for m in re.finditer(r'^\s*#\s*include\s*(.*)$',text,re.M):
        raw=m[1].strip()
        match=re.match(r'(?:"([^"\r\n]+)"|<([^>\r\n]+)>)',raw)
        if not match:
            unknown.add("include_macro_o_no_resuelto")
            continue
        spec=match[1] or match[2]
        candidates=_include_candidates(spec,rel,textos)
        if len(candidates)==1:
            internal.update(candidates)
            if match[2]:unknown.add("include_busqueda_compilador:"+spec)
        elif len(candidates)>1:unknown.add("include_ambiguo:"+spec)
        else:unknown.add("include_externo_o_sistema:"+spec)
    return internal,set(),unknown


def _java_index(textos):
    index={}
    for ruta,t in textos.items():
        p=PurePosixPath(ruta)
        if p.suffix.lower()!=".java":continue
        package=re.search(r"^\s*package\s+([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)\s*;",t,re.M)
        if package:
            name=package[1]+"."+p.stem
            index.setdefault(name,set()).add(ruta)
    return index


def java(rel,text,textos,index=None):
    internal=set();unknown={"java_simbolos_implicitos_y_classpath_requieren_herramientas_nativas"}
    if index is None:index=_java_index(textos)
    text=re.sub(r"/\*.*?\*/",lambda m:"\n"*m[0].count("\n"),text,flags=re.S)
    for m in re.finditer(r"^\s*import\s+(static\s+)?([\w$]+(?:\.[\w$]+)*(?:\.\*)?)\s*;",text,re.M):
        name=m[2]
        if name.endswith(".*") and not m[1]:
            unknown.add("java_import_comodin:"+name)
            continue
        lookup=name.removesuffix(".*")
        while lookup not in index and "." in lookup:
            lookup=lookup.rsplit(".",1)[0]
        candidates=index.get(lookup,set())-{rel}
        if len(candidates)==1:internal.update(candidates)
        elif len(candidates)>1:unknown.add("java_import_ambiguo:"+name)
        else:unknown.add("java_import_externo_o_classpath:"+name)
    return internal,set(),unknown


def rastrear(rel,text,textos,index=None):
    ext=PurePosixPath(rel).suffix.lower()
    if ext in C_FAMILY:return c_family(rel,text,textos)
    if ext==".java":return java(rel,text,textos,index)
    return None
