"""Public GitHub read tools for the autonomous investigator. No code execution."""
import asyncio
import base64
import contextvars
import json
import os
import re
import sys
import tempfile
from collections import OrderedDict
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote
import httpx
from . import github

class Interrumpida(RuntimeError):
    pass

# One public, credential-free pool per invocation, not per provider or process.
# Full redacted files and tree listings are memory-only and bounded by bytes.
_RECURSOS=contextvars.ContextVar("openmeld_research_resources",default=None)
MAX_CACHE_LOCAL=8*1024*1024

class Recursos:
    def __init__(self,client):
        self.client=client
        self.cache=OrderedDict()
        self.candados={}
        self.bytes=0
        self.interrupcion=None
        self.peticiones=0
        self.aciertos=0

    async def reutilizar(self,clave,fabrica):
        async with self.candados.setdefault(clave,asyncio.Lock()):
            if clave in self.cache:
                self.cache.move_to_end(clave)
                self.aciertos+=1
                return self.cache[clave][0]
            valor=await fabrica()
            if "error" in valor or valor.get("motor")=="no_disponible":return valor
            peso=len(json.dumps(valor,ensure_ascii=False,separators=(",",":")).encode("utf-8"))
            if peso<=MAX_CACHE_LOCAL:
                while self.cache and self.bytes+peso>MAX_CACHE_LOCAL:
                    _,(_,n)=self.cache.popitem(last=False);self.bytes-=n
                self.cache[clave]=(valor,peso);self.bytes+=peso
            return valor

@asynccontextmanager
async def recursos():
    # Direct tools still work outside the investigator with a one-shot client.
    async with httpx.AsyncClient(timeout=20.0,headers={"Accept":"application/vnd.github+json","User-Agent":"OpenMeld"},
            trust_env=False,follow_redirects=False,limits=httpx.Limits(max_connections=3,max_keepalive_connections=3)) as client:
        scope=Recursos(client)
        token=_RECURSOS.set(scope)
        try:yield scope
        finally:_RECURSOS.reset(token)

async def _reutilizar(clave,fabrica):
    scope=_RECURSOS.get()
    return await scope.reutilizar(clave,fabrica) if scope else await fabrica()

def _repo(nombre):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",nombre) or any(p in (".","..") for p in nombre.split("/")):
        raise ValueError("Identificador de repositorio inválido.")
    return nombre

def _ruta(ruta):
    if ruta and (len(ruta.encode("utf-8"))>1024 or any(p in ("",".","..") or p.startswith(".") for p in ruta.split("/"))
        or any(c in ruta for c in ("\\",":","\x00","?","#"))):
        raise ValueError("Ruta no admitida.")
    if ruta and re.search(r"(?i)(?:^|/)(?:credentials?|secrets?|id_rsa|id_ed25519)(?:[./_-]|$)|\.(?:pem|p12|pfx|key)$",ruta):
        raise ValueError("No se leen archivos de credenciales.")
    return quote(ruta,safe="/")

async def _get(path,params=None):
    scope=_RECURSOS.get()
    if scope is None:
        async with recursos():
            return await _get(path,params)
    if scope.interrupcion is not None:raise scope.interrupcion
    try:
        scope.peticiones+=1
        r=await scope.client.get(github.API+path,params=params)
        if r.status_code==429 or (r.status_code==403 and (r.headers.get("x-ratelimit-remaining")=="0" or r.headers.get("retry-after") or "rate limit" in r.text.lower())):
            raise Interrumpida("GitHub ha limitado las consultas. Puedes retomar cuando se restablezca su cuota.")
        if r.status_code in (404,422,403):
            return {"error":f"GitHub HTTP {r.status_code}; consulta o archivo no disponible."}
        r.raise_for_status()
        return r.json()
    except Interrumpida as exc:
        scope.interrupcion=exc
        raise
    except (httpx.HTTPError,ValueError) as exc:
        scope.interrupcion=Interrumpida("No se pudo completar la consulta a GitHub. Revisa la conexion y retoma la investigacion.")
        raise scope.interrupcion from exc

async def buscar(consulta,pagina,cantidad):
    if not consulta.strip() or any(c in consulta for c in ("\r","\n","\x00")):
        raise ValueError("Consulta inválida.")
    # GitHub's actual search pagination limit, not a research budget.
    if (pagina-1)*cantidad>=1000:
        return {"error":"GitHub solo expone hasta 1000 resultados por consulta. Reformula la búsqueda."}
    d=await _get("/search/repositories",{"q":consulta+" is:public","page":pagina,"per_page":cantidad})
    if not isinstance(d,dict):raise Interrumpida("Respuesta de búsqueda no verificable.")
    if "error" in d:return d
    items=[github._resumen_repo(r) for r in d.get("items",[]) if r.get("private") is False]
    total=d.get("total_count",0)
    return {"repos":items,"total_github":total,"incompleta":bool(d.get("incomplete_results")),"siguiente":pagina+1 if pagina*cantidad<min(total,1000) and items else None}

async def fijar(repo,rama):
    d=await _get(f"/repos/{_repo(repo)}/commits/{quote(rama,safe='')}")
    if not isinstance(d,dict):raise Interrumpida("Respuesta de commit no verificable.")
    if "error" in d:return d
    sha=d.get("sha","")
    if not re.fullmatch(r"[a-f0-9]{40}",sha):return {"error":"Commit no verificable."}
    return {"commit":sha}

async def listar(repo,sha,ruta,pagina,cantidad):
    if not re.fullmatch(r"[a-f0-9]{40}",sha):raise ValueError("Commit inválido.")
    repo=_repo(repo);url=_ruta(ruta)
    async def cargar():
        d=await _get(f"/repos/{repo}/contents/{url}",{"ref":sha})
        if isinstance(d,dict):return d if "error" in d else {"error":"La ruta no es un directorio."}
        if not isinstance(d,list):return {"error":"Directorio no verificable."}
        entradas=[{"ruta":x["path"],"tipo":x["type"],"bytes":x.get("size")} for x in d
                  if isinstance(x,dict) and x.get("type") in ("file","dir") and _ruta_visible(x.get("path"))]
        return {"entradas":entradas,"posible_truncamiento_github":len(d)>=1000}
    r=await _reutilizar(("directorio",repo,sha,ruta),cargar)
    if "error" in r:return r
    entradas=r["entradas"];inicio=(pagina-1)*cantidad
    return {"entradas":entradas[inicio:inicio+cantidad],"total_directorio":len(entradas),
            "siguiente":pagina+1 if inicio+cantidad<len(entradas) else None,
            "posible_truncamiento_github":r["posible_truncamiento_github"]}

# Redact affected lines, including complete private-key blocks, before slicing.
_FIRMA_SECRETO = re.compile(r"github_pat_[A-Za-z0-9_]+|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[A-Z0-9]{16}|sk-[A-Za-z0-9_-]{20,}")
_INICIO_CLAVE = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
_FIN_CLAVE = re.compile(r"-----END [A-Z ]*PRIVATE KEY-----")


def _ocultar_secretos(texto):
    lineas = []
    en_clave = False
    for original in texto.splitlines():
        inicios = list(_INICIO_CLAVE.finditer(original))
        finales = list(_FIN_CLAVE.finditer(original))
        ocultar = en_clave or bool(inicios or finales or _FIRMA_SECRETO.search(original))
        marcas = [(m.start(), True) for m in inicios] + [(m.start(), False) for m in finales]
        if marcas:
            en_clave = max(marcas)[1]
        lineas.append(("[LINEA OCULTA: posible credencial]", True) if ocultar else (original, False))
    return lineas


def _ruta_visible(ruta):
    if not isinstance(ruta,str) or not ruta or any(ord(c)<32 or ord(c)==127 for c in ruta) or _FIRMA_SECRETO.search(ruta):
        return False
    try:_ruta(ruta)
    except ValueError:return False
    return True


async def _archivo(repo,sha,ruta):
    repo=_repo(repo)
    if not _ruta_visible(ruta) or not re.fullmatch(r"[a-f0-9]{40}",sha):
        raise ValueError("Ruta o commit invalido.")
    url=_ruta(ruta)
    async def cargar():
        d=await _get(f"/repos/{repo}/contents/{url}",{"ref":sha})
        if not isinstance(d,dict) or d.get("type")!="file" or d.get("encoding")!="base64":
            return {"error":"Archivo de texto no disponible mediante Contents API."}
        if not isinstance(d.get("size"),int) or d["size"]>1024*1024:return {"error":"Archivo superior al tamano de lectura de Contents API."}
        try:
            raw=base64.b64decode(d["content"])
            if len(raw)>1024*1024 or b"\x00" in raw:raise ValueError()
            lines=_ocultar_secretos(raw.decode("utf-8"))
        except (ValueError,KeyError,TypeError):return {"error":"Archivo binario o no UTF-8."}
        return {"lineas":lines,"posibles_credenciales":any(oculta for _,oculta in lines)}
    return await _reutilizar(("archivo",repo,sha,ruta),cargar)


async def leer(repo,sha,ruta,desde,hasta):
    if desde<1 or hasta<desde:raise ValueError("Rango de lineas invalido.")
    r=await _archivo(repo,sha,ruta)
    if "error" in r:return r
    return _fragmento(r,ruta,desde,hasta)


def _fragmento(r,ruta,desde,hasta):
    lines=r["lineas"]
    if desde>len(lines):return {"error":"Rango fuera del archivo.","total_lineas":len(lines)}
    salida=[];peso=0
    for n in range(desde-1,min(hasta,len(lines))):
        line,oculta=lines[n]
        if len(line.encode("utf-8"))>12000:return {"error":"Linea demasiado extensa para un fragmento.","linea":n+1,"total_lineas":len(lines)}
        peso+=len(line.encode("utf-8"))+12
        if peso>12000:break
        salida.append({"linea":n+1,"texto":line,"oculta":True} if oculta else {"linea":n+1,"texto":line})
    return {"ruta":ruta,"desde":desde,"hasta":salida[-1]["linea"] if salida else desde-1,
            "total_lineas":len(lines),"lineas":salida,"posibles_credenciales":r["posibles_credenciales"]}


def _terminos(texto):
    # Preserve compound identifiers as well as their camel/snake components.
    normal=re.sub(r"([a-z0-9])([A-Z])",r"\1 \2",texto)
    return set(re.findall(r"[a-z0-9]{2,60}",texto.casefold())) | set(re.findall(r"[a-z0-9]{2,60}",normal.casefold()))


async def localizar(repo,sha,ruta,consulta,pagina=1,cantidad=30):
    """Find model-chosen literal terms, return an exact pinned source range.
    Unlike a map, this is a real read. No semantic/functionality claims.
    """
    _validar_localizar(consulta,pagina,cantidad)
    r=await _archivo(repo,sha,ruta)
    if "error" in r:return r
    return localizar_fragmentos(r,ruta,consulta,pagina,cantidad)


def _validar_localizar(consulta,pagina,cantidad):
    if not consulta.strip() or len(consulta)>500 or any(ord(c)<32 for c in consulta):
        raise ValueError("Consulta de codigo invalida.")
    if pagina<1 or not 1<=cantidad<=100:raise ValueError("Pagina invalida.")
    terms=_terminos(consulta)
    if not terms:raise ValueError("Indica terminos de codigo.")
    return terms


def localizar_fragmentos(r,ruta,consulta,pagina=1,cantidad=30):
    """Search a complete, already sanitized pinned file."""
    terms=_validar_localizar(consulta,pagina,cantidad)
    hits=[]
    for n,(line,hidden) in enumerate(r["lineas"],1):
        if hidden:continue
        words=_terminos(line)
        score=len(words&terms)
        if score:hits.append((-score,n))
    hits.sort()
    windows=[];seen=set()
    total=len(r["lineas"])
    for _,n in hits:
        first=max(1,min(n-cantidad//3,total-cantidad+1))
        last=min(total,first+cantidad-1)
        if (first,last) not in seen:
            seen.add((first,last));windows.append((first,last,n))
    if pagina>len(windows):
        return {"error":"Sin coincidencia textual en esta pagina; usa otros terminos o leer.","total_coincidencias":len(windows)}
    first,last,n=windows[pagina-1]
    fragmento=_fragmento(r,ruta,first,last)
    # An oversize line or output window must not pretend to contain the hit.
    if "error" in fragmento:return fragmento
    if not any(l["linea"]==n and not l.get("oculta") for l in fragmento["lineas"]):
        fragmento=_fragmento(r,ruta,n,min(total,n+cantidad-1))
    if "error" in fragmento:return fragmento
    return {**fragmento,"coincidencia_linea":n,"total_coincidencias":len(windows),
            "siguiente":pagina+1 if pagina<len(windows) else None,
            "nota":"Coincidencia textual y fragmento exacto; no prueba funcional."}


async def _arbol(repo,sha):
    async def cargar():
        c=await _get(f"/repos/{repo}/git/commits/{sha}")
        if not isinstance(c,dict) or c.get("sha")!=sha or not isinstance(c.get("tree"),dict):
            return {"error":"Arbol del commit no verificable; usa listar."}
        tree=c["tree"].get("sha","")
        if not isinstance(tree,str) or not re.fullmatch(r"[a-f0-9]{40}",tree):
            return {"error":"Arbol del commit no verificable; usa listar."}
        d=await _get(f"/repos/{repo}/git/trees/{tree}",{"recursive":"1"})
        if not isinstance(d,dict) or d.get("sha")!=tree or not isinstance(d.get("tree"),list):
            return {"error":"Arbol no disponible; usa listar."}
        entries=[{"ruta":x["path"],"tipo":"file" if x["type"]=="blob" else "dir","bytes":x.get("size")}
                 for x in d["tree"] if isinstance(x,dict) and
                 ((x.get("type")=="blob" and x.get("mode") in ("100644","100755")) or
                  (x.get("type")=="tree" and x.get("mode")=="040000")) and _ruta_visible(x.get("path"))]
        return {"entradas":entries,"truncado_github":bool(d.get("truncated"))}
    return await _reutilizar(("arbol",repo,sha),cargar)


async def _simbolos(texto,extension,consulta):
    # The trusted parser runs in a separate process: no import, shell,
    # config or execution of the investigated source. Only redacted text.
    from ..ia.proveedores.subprocesos import ejecutar
    worker=Path(__file__).with_name("mapa_sintactico_worker.py").resolve()
    data=json.dumps({"texto":texto,"extension":extension,"consulta":consulta},ensure_ascii=False).encode("utf-8")
    if len(texto.encode("utf-8"))>256*1024:
        return {"motor":"no_disponible","simbolos":[],"nota":"Archivo grande; usa leer por rangos."}
    async def invocar():
        with tempfile.TemporaryDirectory(prefix="openmeld-mapa-") as tmp:
            env={k:os.environ[k] for k in ("SYSTEMROOT","WINDIR","SYSTEMDRIVE","TEMP","TMP") if k in os.environ}
            p=await asyncio.create_subprocess_exec(sys.executable,"-I",str(worker),env=env,cwd=tmp,
                      stdin=asyncio.subprocess.PIPE,stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL)
            try:
                out,_=await asyncio.wait_for(p.communicate(data),5)
                if p.returncode or len(out)>8*1024*1024:raise ValueError()
                result=json.loads(out)
                if not isinstance(result,dict) or not isinstance(result.get("simbolos"),list):raise ValueError()
                return result
            finally:
                if p.returncode is None:
                    try:p.kill()
                    except ProcessLookupError:pass
                    await p.wait()
    try:return await ejecutar(invocar)
    except (OSError,ValueError,asyncio.TimeoutError,RuntimeError):
        return {"motor":"no_disponible","simbolos":[],"nota":"Analisis estatico no disponible; usa leer."}


async def mapa(repo,sha,ruta="",consulta="",pagina=1,cantidad=30):
    repo=_repo(repo)
    if not re.fullmatch(r"[a-f0-9]{40}",sha):raise ValueError("Commit invalido.")
    if len(consulta)>500 or any(ord(c)<32 for c in consulta):raise ValueError("Consulta de mapa invalida.")
    if pagina<1 or not 1<=cantidad<=100:raise ValueError("Pagina invalida.")
    inicio=(pagina-1)*cantidad
    if not ruta:
        r=await _arbol(repo,sha)
        if "error" in r:return r
        terms=_terminos(consulta)
        def score(e):
            name=_terminos(e["ruta"])
            return (-len(terms&name),e["tipo"]!="file",len(e["ruta"].split("/")),e["ruta"].casefold())
        rows=sorted(r["entradas"],key=score) if terms else r["entradas"]
        return {"entradas":rows[inicio:inicio+cantidad],"total_mapa":len(rows),
                "siguiente":pagina+1 if inicio+cantidad<len(rows) else None,
                "truncado_github":r["truncado_github"],"nota":"Mapa de rutas, no evidencia funcional; usa leer o mapa con ruta. Si GitHub trunca, usa listar."}
    r=await _archivo(repo,sha,ruta)
    if "error" in r:return r
    texto="\n".join("" if oculta else line for line,oculta in r["lineas"])
    ext=Path(ruta).suffix.lower()
    parsed=await _reutilizar(("simbolos",repo,sha,ruta,consulta),lambda:_simbolos(texto,ext,consulta))
    rows=parsed["simbolos"]
    return {"ruta":ruta,"motor":parsed["motor"],"simbolos":rows[inicio:inicio+cantidad],
            "total_mapa":len(rows),"siguiente":pagina+1 if inicio+cantidad<len(rows) else None,
            "posibles_credenciales":r["posibles_credenciales"],"nota":parsed["nota"],
            "incompleta":parsed["motor"]=="no_disponible"}
