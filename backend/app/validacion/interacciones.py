"""Restricted browser tools. All requests stay in the isolated preview."""
import re
import contextvars
from contextlib import contextmanager

_api_prueba=contextvars.ContextVar('openmeld_api_prueba',default=None)

@contextmanager
def api_prueba(url,ruta):
    token=_api_prueba.set((url,ruta))
    try:yield
    finally:_api_prueba.reset(token)
from typing import Literal
from urllib.parse import unquote, urlsplit
from pydantic import BaseModel, Field, model_validator
from ..herramientas.github_investigacion import _ocultar_secretos

Accion = Literal["pulsar","rellenar","seleccionar","marcar","desmarcar","visible","ausente","valor","cantidad","marcado","tecla","recargar","volver"]
Rol = Literal["button","link","tab","menuitem","checkbox","radio","switch","textbox","combobox","spinbutton","heading","row","listitem","dialog","region","label","texto"]


class Paso(BaseModel):
    accion: Accion
    rol: Rol = "texto"
    nombre: str = Field(default="",max_length=300)
    valor: str = Field(default="",max_length=2000)
    dentro_rol: Literal["row","listitem","dialog","region"] | None = None
    dentro_nombre: str = Field(default="",max_length=300)

    @model_validator(mode="after")
    def validar(self):
        if self.accion not in ("recargar","volver") and not self.nombre.strip():
            raise ValueError("Se requiere un nombre accesible o texto exacto.")
        if self.accion in ("rellenar","seleccionar","valor") and self.rol not in ("label","textbox","combobox","spinbutton"):
            raise ValueError("Usa una etiqueta o rol de campo de formulario.")
        if self.accion in ("pulsar","marcar","desmarcar") and self.rol not in ("button","link","tab","menuitem","checkbox","radio","switch","label"):
            raise ValueError("Usa un control interactivo.")
        if bool(self.dentro_rol)!=bool(self.dentro_nombre.strip()):
            raise ValueError("El ámbito requiere rol y nombre exactos.")
        if self.accion=="cantidad" and not re.fullmatch(r"0|[1-9][0-9]{0,5}",self.valor):
            raise ValueError("Cantidad esperada inválida.")
        if self.accion=="marcado" and (self.rol not in ("checkbox","radio","switch","label") or self.valor not in ("si","no")):
            raise ValueError("Estado marcado inválido.")
        if self.accion=="tecla" and self.valor not in ("Enter","Escape","Tab","Space","ArrowUp","ArrowDown","ArrowLeft","ArrowRight"):
            raise ValueError("Tecla no admitida.")
        for s in (self.nombre,self.valor,self.dentro_nombre):
            if "\x00" in s or any(oculta for _,oculta in _ocultar_secretos(s)):
                raise ValueError("No se permiten posibles credenciales.")
        return self


ASERCIONES={"visible","ausente","valor","cantidad","marcado"}


def validar_recorrido(pasos):
    # At least one observed state transition, not just an already present label.
    if not pasos or pasos[-1].accion not in ASERCIONES:
        raise ValueError("El recorrido debe terminar en una comprobacion objetiva.")
    previos={}
    interacciones=0
    cambio=False
    for p in pasos:
        if p.accion in ASERCIONES:
            k=(p.dentro_rol,p.dentro_nombre,p.rol,p.nombre,p.accion if p.accion in ("valor","cantidad","marcado") else "visibilidad")
            valor=p.valor if p.accion in ("valor","cantidad","marcado") else p.accion
            previo=previos.get(k)
            if previo and previo[0]!=valor and previo[1]<interacciones:cambio=True
            previos[k]=(valor,interacciones)
        else:interacciones+=1
    if not cambio:
        raise ValueError("Incluye una precondicion y un resultado distinto tras interactuar.")
    return pasos


def limpio(texto):
    return "\n".join(l for l,_ in _ocultar_secretos(str(texto)))


def _misma_ruta(url,base):
    try:
        u=urlsplit(url)
        if (u.scheme,u.netloc)!=(base.scheme,base.netloc) or u.username or u.password:
            return False
        # Reject ambiguous encoded separators, dot segments and backslashes.
        path=unquote(u.path)
        return (path.startswith(base.path) and "%" not in path and "\\" not in path
                and not any(p in (".","..") for p in path.split("/")))
    except ValueError:return False


async def contexto(browser,url,datos=()):
    from . import acceso_previa
    base=urlsplit(url)
    internas=acceso_previa.cabeceras(url)
    if base.scheme not in ("http","https") or not base.netloc or not base.path.endswith("/") or base.username or base.password:
        raise ValueError("Origen de vista previa no valido.")
    ctx=await browser.new_context(service_workers="block",accept_downloads=False,viewport={"width":1280,"height":800})
    if not hasattr(ctx,"route_web_socket"):
        await ctx.close()
        raise RuntimeError("No se puede aislar WebSocket en esta version del navegador.")
    aprobada=_api_prueba.get()
    async def ruta(r):
        req=r.request
        u=urlsplit(req.url)
        escritura=req.method=="PUT" and u.path in {"/api/openmeld/"+n for n in datos}
        if aprobada and aprobada[0]==url and req.method in ("POST","PUT","PATCH","DELETE"):
            ruta_api=aprobada[1]
            escritura=escritura or u.path==ruta_api or bool(re.fullmatch(re.escape(ruta_api)+r"/[A-Za-z0-9_-]+",u.path))
        if not _misma_ruta(req.url,base) or not (req.method in ("GET","HEAD") or escritura):
            await r.abort()
            return
        try:
            # Do not let the browser follow a redirect outside the approved preview.
            res=await r.fetch(headers={**req.headers,**internas} if internas else None,max_redirects=0,max_retries=0,timeout=15000)
            if 300<=res.status<400:
                await r.abort()
            else:
                await r.fulfill(response=res)
        except Exception:
            await r.abort()
    await ctx.route("**/*",ruta)
    await ctx.route_web_socket("**/*",lambda ws:ws.close())
    return ctx


async def abrir(ctx,url):
    page=await ctx.new_page()
    errores=[]
    page.on("pageerror",lambda _:errores.append(True))
    response=await page.goto(url,wait_until="domcontentloaded",timeout=30000)
    if not response or not response.ok:
        raise ValueError("Vista previa no disponible.")
    return page,errores


def localizar(page,p):
    if p.dentro_rol:
        page=page.get_by_role(p.dentro_rol,name=p.dentro_nombre,exact=True)
    if p.rol=="texto":return page.get_by_text(p.nombre,exact=True)
    if p.rol=="label":return page.get_by_label(p.nombre,exact=True)
    return page.get_by_role(p.rol,name=p.nombre,exact=True)


async def ejecutar(page,p):
    """No model-supplied selectors, JS, URL, shell or file access."""
    if p.accion in ("recargar","volver"):
        r=await (page.reload(wait_until="domcontentloaded",timeout=15000) if p.accion=="recargar" else page.go_back(wait_until="domcontentloaded",timeout=15000))
        if r and not r.ok:raise ValueError("La navegacion no respondio correctamente.")
        return
    loc=localizar(page,p)
    if p.accion=="cantidad":
        from playwright.async_api import expect
        await expect(loc).to_have_count(int(p.valor),timeout=5000)
        return
    if p.accion=="ausente":
        # All exact matches must be hidden, including duplicates.
        for item in await loc.all():
            if await item.is_visible():raise ValueError("El elemento que debia estar ausente esta visible.")
        return
    if p.accion=="visible":
        await loc.wait_for(state="visible",timeout=5000)
        return
    await loc.wait_for(state="visible",timeout=5000)
    if await loc.count()!=1:raise ValueError("El control no es unico.")
    if p.accion in ("rellenar","seleccionar","valor"):
        tipo=await loc.get_attribute("type")
        if (tipo or "").lower() in {"password","file","hidden"}:
            raise ValueError("Campo sensible o no admitido.")
    if p.accion=="pulsar":await loc.click(timeout=5000)
    elif p.accion=="rellenar":await loc.fill(p.valor,timeout=5000)
    elif p.accion=="seleccionar":await loc.select_option(label=p.valor,timeout=5000)
    elif p.accion=="marcar":await loc.check(timeout=5000)
    elif p.accion=="desmarcar":await loc.uncheck(timeout=5000)
    elif p.accion=="tecla":await loc.press(p.valor,timeout=5000)
    elif p.accion=="marcado":
        from playwright.async_api import expect
        await expect(loc).to_be_checked(checked=p.valor=="si",timeout=5000)
    elif p.accion=="valor":
        from playwright.async_api import expect
        await expect(loc).to_have_value(p.valor,timeout=5000)


async def observar(page,desde=0):
    # ARIA snapshot uses real browser state; paginate instead of dropping the rest.
    texto=limpio(await page.locator("body").aria_snapshot(timeout=8000))
    fin=min(len(texto),desde+12000)
    return {"vista":texto[desde:fin],"desde":desde,"siguiente":fin if fin<len(texto) else None,"total":len(texto)}


async def recorrido(ctx,url,pasos):
    page,errores=await abrir(ctx,url)
    hechos=[]
    try:
        for i,p in enumerate(pasos,1):
            try:
                await ejecutar(page,p)
                if errores:raise ValueError("Error de JavaScript durante el recorrido.")
                hechos.append({"paso":i,"accion":p.accion,"nombre":p.nombre,"estado":"ok"})
            except Exception:
                hechos.append({"paso":i,"accion":p.accion,"nombre":p.nombre,"estado":"fallo"})
                return False,hechos
        return True,hechos
    finally:
        await page.close()
