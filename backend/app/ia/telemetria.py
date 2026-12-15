"""Provider-independent phase timing. No prompts, identity or credential data."""
import contextvars
import time
from contextlib import contextmanager

_ACTIVA=contextvars.ContextVar("openmeld_ia_timing",default=None)

@contextmanager
def traza(uso,tarea,proveedor):
    token=_ACTIVA.set((uso,tarea,proveedor) if uso is not None else None)
    try:yield
    finally:_ACTIVA.reset(token)

@contextmanager
def medir(fase):
    ctx=_ACTIVA.get()
    if ctx is None:
        yield
        return
    inicio=time.monotonic()
    fallo=True
    try:
        yield
        fallo=False
    finally:
        uso,tarea,proveedor=ctx
        clave=uso.setdefault("tiempos_ia",{}).setdefault(tarea,{}).setdefault(proveedor,{})
        r=clave.setdefault(fase,{"llamadas":0,"errores":0,"segundos":0.0})
        r["llamadas"]+=1
        r["errores"]+=int(fallo)
        r["segundos"]=round(r["segundos"]+time.monotonic()-inicio,6)
