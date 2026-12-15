"""Public GitHub read tools for the autonomous investigator. No code execution."""
import base64
import re
from urllib.parse import quote
import httpx
from . import github

class Interrumpida(RuntimeError):
    pass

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
    try:
        # The tool never sends account tokens or accesses private repositories.
        async with httpx.AsyncClient(timeout=20.0,headers={"Accept":"application/vnd.github+json","User-Agent":"OpenMeld"},trust_env=False) as c:
            r=await c.get(github.API+path,params=params)
            if r.status_code==429 or (r.status_code==403 and (r.headers.get("x-ratelimit-remaining")=="0" or r.headers.get("retry-after") or "rate limit" in r.text.lower())):
                raise Interrumpida("GitHub ha limitado las consultas. Puedes retomar cuando se restablezca su cuota.")
            if r.status_code in (404,422,403):
                return {"error":f"GitHub HTTP {r.status_code}; consulta o archivo no disponible."}
            r.raise_for_status()
            return r.json()
    except (httpx.HTTPError,ValueError) as exc:
        raise Interrumpida("No se pudo completar la consulta a GitHub. Revisa la conexión y retoma la investigación.") from exc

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
    d=await _get(f"/repos/{_repo(repo)}/contents/{_ruta(ruta)}",{"ref":sha})
    if isinstance(d,dict):return d if "error" in d else {"error":"La ruta no es un directorio."}
    if not isinstance(d,list):return {"error":"Directorio no verificable."}
    entradas=[{"ruta":x["path"],"tipo":x["type"],"bytes":x.get("size")} for x in d if x.get("type") in ("file","dir") and isinstance(x.get("path"),str)]
    inicio=(pagina-1)*cantidad
    return {"entradas":entradas[inicio:inicio+cantidad],"total_directorio":len(entradas),"siguiente":pagina+1 if inicio+cantidad<len(entradas) else None,
            "posible_truncamiento_github":len(d)>=1000}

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


async def leer(repo,sha,ruta,desde,hasta):
    if hasta<desde:raise ValueError("Rango de líneas inválido.")
    if not ruta or not re.fullmatch(r"[a-f0-9]{40}",sha):raise ValueError("Ruta o commit inválido.")
    d=await _get(f"/repos/{_repo(repo)}/contents/{_ruta(ruta)}",{"ref":sha})
    if not isinstance(d,dict) or d.get("type")!="file" or d.get("encoding")!="base64":
        return {"error":"Archivo de texto no disponible mediante Contents API."}
    # Per-file transport safety; no total file or repository inspection limit.
    if not isinstance(d.get("size"),int) or d["size"]>1024*1024:return {"error":"Archivo superior al tamaño de lectura de Contents API."}
    try:
        raw=base64.b64decode(d["content"])
        if len(raw)>1024*1024 or b"\x00" in raw:raise ValueError()
        texto=raw.decode("utf-8")
        lines=_ocultar_secretos(texto)
    except (ValueError,KeyError):return {"error":"Archivo binario o no UTF-8."}
    if desde>len(lines):return {"error":"Rango fuera del archivo.","total_lineas":len(lines)}
    salida=[];peso=0
    for n in range(desde-1,min(hasta,len(lines))):
        line,oculta=lines[n]
        # Keep excerpts bounded without silently truncating a long line.
        if len(line.encode("utf-8"))>12000:return {"error":"Línea demasiado extensa para un fragmento.","linea":n+1,"total_lineas":len(lines)}
        peso+=len(line.encode("utf-8"))+12
        if peso>12000:break
        salida.append({"linea":n+1,"texto":line,"oculta":True} if oculta else {"linea":n+1,"texto":line})
    return {"ruta":ruta,"desde":desde,"hasta":salida[-1]["linea"] if salida else desde-1,"total_lineas":len(lines),"lineas":salida,"posibles_credenciales":any(oculta for _,oculta in lines)}
