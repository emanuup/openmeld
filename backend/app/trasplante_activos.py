"""Exact, approved donor assets. Passive formats are verified by content,
not editable as text. The format readers are extensible; unknown or executable
binary data is not silently accepted. No donor bytes are sent to the model.
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import shutil
import struct
import tempfile
import wave
import zlib
from pathlib import Path

from pydantic import BaseModel, ConfigDict
from .validacion import preflight
from . import runtime_policy


class Solicitud(BaseModel):
    model_config=ConfigDict(extra="forbid")
    repo:str
    ruta:str
    destino:str


def _ruta(ruta):
    from .orquestacion_v2 import ruta_valida
    from .herramientas.github_investigacion import _ruta as validar
    from .entrega_local import _OMITIR,_privado
    validar(ruta)
    p=Path(ruta)
    if not p.suffix or any(_privado(x) or x.casefold() in _OMITIR for x in ruta.split("/")):
        raise ValueError("Ruta de activo reservada.")
    # Reuse the protected source-path policy, without its binary extension
    # ban. Actual format is separately confirmed by the content reader.
    if not ruta_valida(p.with_suffix(".asset").as_posix()):
        raise ValueError("Ruta de activo fuera del alcance seguro.")
    return p


def _png(b):
    if not b.startswith(b"\x89PNG\r\n\x1a\n"):raise ValueError("Firma PNG invalida.")
    pos=8;dim=None;idat=False;ended=False
    while pos+12<=len(b):
        size,kind=struct.unpack_from(">I4s",b,pos)
        end=pos+12+size
        if end>len(b) or not re.fullmatch(rb"[A-Za-z]{4}",kind):raise ValueError("Chunk PNG invalido.")
        data=b[pos+8:end-4]
        if zlib.crc32(kind+data)&0xffffffff!=struct.unpack_from(">I",b,end-4)[0]:
            raise ValueError("CRC PNG no coincide.")
        if pos==8:
            if kind!=b"IHDR" or size!=13:raise ValueError("Cabecera PNG invalida.")
            w,h,depth,color,comp,filt,inter=struct.unpack(">IIBBBBB",data)
            valid={0:{1,2,4,8,16},2:{8,16},3:{1,2,4,8},4:{8,16},6:{8,16}}
            if not 0<w<=16384 or not 0<h<=16384 or w*h>40_000_000 or depth not in valid.get(color,set()) or comp or filt or inter not in (0,1):
                raise ValueError("Dimensiones o formato PNG fuera de politica.")
            dim=(w,h)
        elif kind==b"IHDR":raise ValueError("Cabecera PNG duplicada.")
        if kind==b"IDAT":idat=True
        if kind==b"IEND":
            if size or end!=len(b):raise ValueError("Fin PNG invalido.")
            ended=True;break
        if kind[0]<97 and kind not in (b"IHDR",b"PLTE",b"IDAT"):
            raise ValueError("Chunk critico PNG desconocido.")
        pos=end
    if not dim or not idat or not ended:raise ValueError("PNG incompleto.")
    return {"formato":"png","ancho":dim[0],"alto":dim[1]}


def _wav(b):
    if len(b)<44 or b[:4]!=b"RIFF" or b[8:12]!=b"WAVE" or struct.unpack_from("<I",b,4)[0]!=len(b)-8:
        raise ValueError("Contenedor WAV invalido.")
    try:
        with wave.open(io.BytesIO(b),"rb") as f:
            n,c,width,rate=f.getnframes(),f.getnchannels(),f.getsampwidth(),f.getframerate()
            if not n or not 1<=c<=8 or width not in (1,2,3,4) or not 1<=rate<=192000 or n*c*width>len(b):
                raise ValueError("Audio WAV fuera de politica.")
            if len(f.readframes(n))!=n*c*width:raise ValueError("Audio WAV truncado.")
            return {"formato":"wav","canales":c,"muestras":n,"frecuencia":rate}
    except (wave.Error,EOFError) as exc:raise ValueError("WAV no verificable.") from exc


def _glb(b):
    if len(b)<20 or struct.unpack_from("<4sII",b)!=(b"glTF",2,len(b)):
        raise ValueError("Contenedor GLB invalido.")
    pos=12;doc=None;binary=False
    while pos+8<=len(b):
        n,kind=struct.unpack_from("<I4s",b,pos);end=pos+8+n
        if n%4 or end>len(b):raise ValueError("Chunk GLB invalido.")
        if doc is None:
            if kind!=b"JSON" or n>2_000_000:raise ValueError("Metadatos GLB no verificables.")
            doc=json.loads(b[pos+8:end].decode("utf8"))
            if not isinstance(doc,dict) or (doc.get("asset") or {}).get("version")!="2.0":raise ValueError("Version GLB no verificable.")
            stack=[doc];nodes=0
            while stack:
                x=stack.pop();nodes+=1
                if nodes>100000:raise ValueError("Metadatos GLB excesivos.")
                if isinstance(x,dict):
                    if "uri" in x:raise ValueError("GLB con recursos externos; requiere evidencia separada.")
                    stack.extend(x.values())
                elif isinstance(x,list):stack.extend(x)
        elif kind==b"BIN\x00" and not binary:binary=True
        else:raise ValueError("Chunk GLB desconocido o duplicado.")
        pos=end
    if doc is None or pos!=len(b):raise ValueError("GLB incompleto.")
    return {"formato":"glb","version":"2.0"}


_LECTORES={".png":_png,".wav":_wav,".glb":_glb}


def inspeccionar(raiz,ruta):
    rel=_ruta(ruta);p=raiz/rel
    if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(raiz.resolve()):
        raise ValueError("Activo no disponible en el repositorio fijado.")
    reader=_LECTORES.get(rel.suffix.casefold())
    if not reader:raise ValueError("Formato de activo sin lector verificable.")
    if not 0<p.stat().st_size<=preflight.MAX_FILE:raise ValueError("Activo fuera de limite tecnico.")
    raw=p.read_bytes()
    try:meta=reader(raw)
    except (struct.error,UnicodeError,RecursionError,TypeError,AttributeError) as exc:raise ValueError("Formato de activo no verificable.") from exc
    return {"ruta":ruta,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),**meta}


def catalogo(raiz):
    out=[]
    for p in sorted(raiz.rglob("*")):
        if p.suffix.casefold() not in _LECTORES:continue
        try:out.append(inspeccionar(raiz,p.relative_to(raiz).as_posix()))
        except (OSError,ValueError):continue
    return out


def _avisos(raiz,ruta):
    # This first policy supports assets covered by the root license. Nested
    # notices/overrides are not presumed to have the same terms.
    prefixes=("LICENSE","LICENCE","COPYING","NOTICE","COPYRIGHT","AUTHORS")
    for parent in Path(ruta).parents:
        if parent!=Path(".") and any(p.is_file() and p.name.upper().startswith(prefixes) for p in (raiz/parent).iterdir()):
            raise ValueError("Activo con aviso de licencia local; requiere revision especifica.")
    notices={}
    for p in sorted(raiz.iterdir()):
        if p.is_file() and p.name.upper().startswith(prefixes):
            if not preflight.texto_inspeccionable(p) or p.stat().st_size>250000:raise ValueError("Aviso de activo no verificable.")
            notices[p.name]=hashlib.sha256(p.read_bytes()).hexdigest()
    if not any(n.upper().startswith(("LICENSE","LICENCE","COPYING")) for n in notices):
        raise ValueError("Falta licencia de la fuente del activo.")
    return notices


def contrato(solicitud,componente,raiz):
    from .dependencias_integracion import LICENCIAS
    s=Solicitud.model_validate(solicitud)
    if s.repo!=componente["repo"] or componente.get("estrategia")!="fuente" or componente.get("licencia") not in LICENCIAS or not preflight.apta(componente["seguridad"]["estado"]):
        raise ValueError("Activo fuera de la fuente humana seleccionada y aprobada.")
    dest=_ruta(s.destino)
    if dest.suffix.casefold()!=Path(s.ruta).suffix.casefold():raise ValueError("Formato de destino de activo distinto.")
    return {**inspeccionar(raiz,s.ruta),"repo":s.repo,"destino":s.destino,
        "commit":componente["commit"],"archivo_sha256":componente["sha256"],
        "licencia":componente["licencia"],"avisos":_avisos(raiz,s.ruta)}


def _colisiones(rutas,ocupadas):
    keys=[r.casefold() for r in rutas];other={r.casefold() for r in ocupadas}
    if len(keys)!=len(set(keys)) or any(k in other or any(x.startswith(k+"/") or k.startswith(x+"/") for x in other) for k in keys) or any(a!=b and b.startswith(a+"/") for a in keys for b in keys):
        raise ValueError("Destino de activo duplicado, existente o solapado.")


def _destinos_nuevos(base,rutas):
    preflight.arbol_seguro(base)
    existentes={p.relative_to(base).as_posix().casefold():p for p in base.rglob("*")}
    directorios={}
    for ruta in rutas:
        rel=_ruta(ruta)
        for parent in rel.parents:
            if parent==Path("."):continue
            name=parent.as_posix()
            key=name.casefold()
            if key in directorios and directorios[key]!=name:
                raise ValueError("Alias de directorio de activo.")
            directorios[key]=name
            old=existentes.get(key)
            if old is not None and (not old.is_dir() or old.relative_to(base).as_posix()!=name):
                raise ValueError("Ruta de activo colisiona con el arbol existente.")
        if ruta.casefold() in existentes:raise ValueError("Destino de activo existente.")


async def _confirmar_licencia(raiz,avisos,licencia,tmp):
    exe=shutil.which("trivy")
    if not exe:raise ValueError("Trivy no disponible para licencia de activo.")
    for i,name in enumerate(n for n in avisos if n.upper().startswith(("LICENSE","LICENCE","COPYING"))):
        nd=tmp/str(i);nd.mkdir(parents=True)
        raw=(raiz/name).read_bytes()
        if hashlib.sha256(raw).hexdigest()!=avisos[name]:raise ValueError("Aviso de activo modificado.")
        (nd/"LICENSE").write_bytes(raw)
        code,out=await preflight._run(exe,["fs","--config","","--ignorefile","","--scanners","license","--license-full",
            "--license-confidence-level","0.9","--format","json","--quiet","--skip-version-check",str(nd)],tmp,90)
        found=[x for row in json.loads(out).get("Results",[]) for x in row.get("Licenses",[])]
        if code or {x.get("Name") for x in found}!={licencia} or any(x.get("Confidence",0)<0.9 for x in found):
            raise ValueError("Licencia real del donante no confirmada.")


def contratos(c,repos,raices,base):
    requests=c.get("activos") or []
    if not requests:return []
    result=[]
    for raw in requests:
        s=Solicitud.model_validate(raw)
        if s.repo not in c["repos"] or s.repo==base or s.repo not in repos:raise ValueError("Activo requiere donante seleccionado.")
        result.append(contrato(s.model_dump(),repos[s.repo],raices[s.repo]))
    rutas=[a["destino"] for a in result]
    _destinos_nuevos(raices[base],rutas)
    _colisiones(rutas,c.get("nuevos",[]))
    if sum(a["bytes"] for a in result)>preflight.MAX_UNPACKED:raise ValueError("Activos superan el limite total.")
    return result


def plan_activos(plan):
    assets=[a for h in plan["historias"] for a in (h.get("trasplante") or {}).get("activos",[])]
    _colisiones([a["destino"] for a in assets],[r for h in plan["historias"] for r in h.get("archivos",[])+h.get("nuevos",[])])
    if sum(a["bytes"] for a in assets)>preflight.MAX_UNPACKED:raise ValueError("Activos superan el limite total.")
    return assets


async def materializar(base,plan,fuentes):
    from . import trasplante
    trasplante.verificar_plan(plan)
    assets=plan_activos(plan)
    if not assets:return []
    if plan.get("trasplante_version")!=trasplante.VERSION or not plan.get("aprobado"):
        raise ValueError("Los activos requieren un contrato de trasplante sellado.")
    aprobados={c["repo"]:c for c in plan["componentes"]}
    seleccion={c["repo"]:(c,b) for c,b in fuentes}
    for a in assets:
        if a["repo"] not in aprobados or a["repo"] not in seleccion or aprobados[a["repo"]]!=seleccion[a["repo"]][0]:
            raise ValueError("El donante no coincide con la seleccion aprobada.")
    _destinos_nuevos(base,[a["destino"] for a in assets])
    runtime_policy.ensure_disk(base,preflight.arbol_seguro(base)+sum(a["bytes"] for a in assets))
    staged=[]
    with tempfile.TemporaryDirectory(prefix="openmeld-assets-") as td:
        tmp=Path(td)
        roots={}
        for i,a in enumerate(assets):
            if a["repo"] not in seleccion:raise ValueError("Donante de activo no seleccionado.")
            c,archivo=seleccion[a["repo"]]
            if a["repo"] not in roots:
                if hashlib.sha256(archivo).hexdigest()!=c["sha256"]:raise ValueError("ZIP donante cambio.")
                raiz=tmp/("donor-"+str(i));preflight.extraer(archivo,raiz)
                scan=await preflight.revisar(raiz,incluir_guarddog=False)
                if scan["estado"]!="sin_hallazgos":raise ValueError("Donante de activo no supero controles.")
                roots[a["repo"]]=raiz
                await _confirmar_licencia(raiz,_avisos(raiz,a["ruta"]),c["licencia"],tmp/("license-"+str(i)))
            raiz=roots[a["repo"]]
            check=contrato({k:a[k] for k in ("repo","ruta","destino")},c,raiz)
            if check!=a:raise ValueError("Activo o aviso aprobado cambio.")
            staged.append((a,raiz/a["ruta"]))
        copied=[]
        try:
            for a,p in staged:
                dest=base/a["destino"];dest.parent.mkdir(parents=True,exist_ok=True)
                with dest.open("xb") as f:
                    copied.append(dest)
                    f.write(p.read_bytes())
            preflight.arbol_seguro(base)
            verificar(base,plan)
        except BaseException:
            for p in reversed(copied):p.unlink(missing_ok=True)
            raise
    return [{"archivo":a["destino"],"motivo":"Copia exacta de activo donante aprobado","aplicado":True,"origen":a["repo"]} for a in assets]


def verificar(base,plan):
    preflight.arbol_seguro(base)
    assets=plan_activos(plan)
    for a in assets:
        meta=inspeccionar(base,a["destino"])
        if any(meta[k]!=a[k] for k in ("sha256","bytes","formato")):
            raise ValueError("Activo donante modificado tras su aprobacion.")
    return {a["repo"] for a in assets}
