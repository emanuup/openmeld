"""Private in-process capability for the validation browser, never persisted."""
import contextvars
import secrets
from urllib.parse import urlsplit

HEADER="X-OpenMeld-Validacion"
_actual=contextvars.ContextVar("openmeld_previa_validacion",default=None)
_activos={}

def estricto(p):
    return p.get("politica_entrega")=="e2e" or (p.get("plan_integracion") or {}).get("metodologia_pruebas") in ("tester-v1","tester-v2","tester-v3")

def lista(p):
    return p.get("status")=="listo" and p.get("resultado_funcional")=="verificado" and bool(p.get("version_entrega"))

def abrir(pid,url):
    token=secrets.token_urlsafe(32)
    _activos[pid]=token
    return (pid,token,_actual.set((urlsplit(url),token)))

def cerrar(acceso):
    if acceso is None:return
    pid,token,ctx=acceso
    if _activos.get(pid)==token:_activos.pop(pid,None)
    _actual.reset(ctx)

def autorizado(pid,token):
    actual=_activos.get(pid)
    return bool(actual and token and token.isascii() and secrets.compare_digest(actual,token))

def cabeceras(url):
    actual=_actual.get()
    if not actual:return {}
    base,token=actual
    u=urlsplit(str(url))
    if (u.scheme,u.netloc)==(base.scheme,base.netloc) and u.path.startswith(base.path):
        return {HEADER:token}
    return {}
