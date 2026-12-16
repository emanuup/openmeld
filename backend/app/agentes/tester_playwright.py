"""Tester V4: Playwright-native accessibility references and resumable generation.

Adapted from Microsoft Playwright Test Agents v1.66.0 (Apache-2.0): explore
a fresh page, generate from the plan, execute steps before review, diagnose and
replay. Native snapshots are the same primitive used by Playwright MCP. See
.agents/references/playwright-test-agents/UPSTREAM.json. No external MCP server,
model-selected JavaScript, free selectors, test code, or assertion weakening.
The existing tester_e2e coverage and frozen-suite gates remain authoritative.
"""
from __future__ import annotations

import copy
import json
import os
import re
from typing import Literal, get_args
from pydantic import BaseModel, ConfigDict, Field, ValidationError, create_model
from .. import ia
from ..validacion import interacciones as i
from . import tester_e2e as e, tester_autonomo as explorer

VERSION = "playwright-native-v4"
MAX_CICLOS = 3
REVISION_HEALER = "observacion-dinamica-v1"
MAX_REFS = 80
MAX_VISTA = 12000
_SCOPE = {"row", "listitem", "dialog", "region"}
_ROLES = set(get_args(i.Rol)) - {"label", "texto"}
_INFRA = {"recargar", "volver", "reiniciar", "viewport_movil", "sin_desbordamiento"}
_LINE = re.compile(r'^([ ]*)- ([a-z]+)(?: ("(?:\\.|[^"\\])*"))?')
_REF = re.compile(r'\[ref=(e[0-9]+)\]')

def compacto(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

async def capturar(page):
    """Resolve native snapshot refs to exact, replayable locators.

    A native ref is never persisted in a test. Only a unique exact role/name
    (optionally scoped) matching the actual native ref is offered. Ambiguous,
    unnamed, sensitive and unsupported nodes cannot become actionable refs.
    """
    raw = await page.locator("body").aria_snapshot(mode="ai", timeout=8000)
    vista = i.limpio(raw)
    # Do not send navigation URLs or arbitrary selector syntax to the model.
    vista = "\n".join(l for l in vista.splitlines() if not l.lstrip().startswith("- /url:"))
    refs = {}
    scopes = []
    for line in raw.splitlines():
        m = _LINE.match(line)
        if not m:
            continue
        indent, role, encoded = m.groups()
        depth = len(indent)
        while scopes and scopes[-1][0] >= depth:
            scopes.pop()
        if not encoded:
            continue
        try:
            name = json.loads(encoded)
        except ValueError:
            continue
        if not name.strip() or len(name)>300 or i.limpio(name)!=name:
            continue
        ref = _REF.search(line[m.end():])
        if ref and role in _ROLES and len(refs)<MAX_REFS:
            key = ref.group(1)
            target = {"rol":role, "nombre":name}
            candidates = [target] + [{**target,"dentro_rol":r,"dentro_nombre":n} for _,r,n in reversed(scopes)]
            for spec in candidates:
                try:
                    p = i.Paso(accion="visible", **spec)
                    loc = i.localizar(page,p)
                    if await loc.count()==1 and await loc.and_(page.locator("aria-ref="+key)).count()==1:
                        refs[key] = spec
                        break
                except (ValueError, ValidationError):
                    continue
        if role in _SCOPE:
            scopes.append((depth,role,name))
    # Unverified reference labels are removed, but their text is still evidence.
    vista = _REF.sub(lambda m: m.group(0) if m.group(1) in refs else "", vista)
    # Never offer a reference outside the actual observation window.
    vista = vista[:MAX_VISTA]
    shown = set(_REF.findall(vista))
    return {"vista":vista,"referencias":{k:v for k,v in refs.items() if k in shown},
            "truncada":len(vista)==MAX_VISTA or len(refs)>=MAX_REFS}

class PasoBreve(BaseModel):
    model_config = ConfigDict(extra="forbid")
    accion: i.Accion
    ref: str = ""
    rol: i.Rol = "texto"
    nombre: str = Field(default="",max_length=300)
    valor: str = Field(default="",max_length=2000)
    dentro_rol: Literal["row","listitem","dialog","region"] | None = None
    dentro_nombre: str = Field(default="",max_length=300)

class CasoBreve(BaseModel):
    model_config = ConfigDict(extra="forbid")
    escenario: str
    pasos: list[PasoBreve] = Field(min_length=1,max_length=40)

class GeneracionV4(BaseModel):
    model_config = ConfigDict(extra="forbid")
    casos: list[CasoBreve] = Field(min_length=1,max_length=8)

def esquema_generacion(ids, refs):
    step = create_model("PasoReferenciado",__base__=PasoBreve,
                        ref=(Literal[tuple(["",*refs])],""))
    case = create_model("CasoReferenciado",__base__=CasoBreve,
                        escenario=(Literal[tuple(ids)],...),
                        pasos=(list[step],Field(min_length=1,max_length=40)))
    return create_model("GeneracionReferenciada",__base__=GeneracionV4,
                        casos=(list[case],Field(min_length=1,max_length=len(ids))))

def compilar(caso, referencias, actual):
    pasos=[]
    for n, p in enumerate(caso.pasos,1):
        d=p.model_dump(exclude={"ref"})
        if p.ref:
            if p.accion in _INFRA or p.rol!="texto" or p.nombre or p.dentro_rol or p.dentro_nombre:
                raise ValueError(f"Paso {n}: ref no admite otro objetivo.")
            if p.ref not in referencias or actual.get(p.ref)!=referencias[p.ref]:
                raise ValueError(f"Paso {n}: referencia ausente, ambigua o caducada.")
            d.update(referencias[p.ref])
        elif p.accion not in _INFRA and not p.nombre.strip() and not (p.accion=="cantidad" and p.rol in ("row","listitem") and p.nombre==""):
            raise ValueError(f"Paso {n}: falta objetivo exacto.")
        # Future dynamic targets/expected absences use literal name, never
        # selector code; the existing executor resolves them at each step.
        pasos.append(i.Paso.model_validate(d))
    return e.Caso(escenario=caso.escenario,pasos=pasos)

class PasoCompacto(BaseModel):
    model_config=ConfigDict(extra="forbid")
    a: i.Accion
    t: list[str] = Field(max_length=4)
    v: str = Field(max_length=2000)

class GeneracionCompacta(BaseModel):
    model_config=ConfigDict(extra="forbid")
    pasos: list[PasoCompacto] = Field(min_length=1,max_length=40)


def compilar_compacto(escenario, respuesta, referencias, actual):
    breves=[]
    for n,p in enumerate(respuesta.pasos,1):
        t=p.t
        if p.a in _INFRA:
            if t or p.v:raise ValueError(f"Paso {n}: infraestructura sin objetivo ni valor.")
            d={}
        elif p.a=="cantidad" and len(t)==1 and t[0] in ("row","listitem"):
            d={"rol":t[0],"nombre":""}
        elif len(t)==1:
            if not re.fullmatch(r"e[0-9]+",t[0]) or t[0] not in referencias:
                raise ValueError(f"Paso {n}: referencia no observada.")
            d={"ref":t[0]}
        elif len(t)==2:
            d={"rol":t[0],"nombre":t[1]}
        elif len(t)==4:
            d={"dentro_rol":t[0],"dentro_nombre":t[1],"rol":t[2],"nombre":t[3]}
        else:raise ValueError(f"Paso {n}: objetivo debe tener 1, 2 o 4 partes.")
        breves.append(PasoBreve(accion=p.a,valor=p.v,**d))
    return compilar(CasoBreve(escenario=escenario,pasos=breves),referencias,actual)


async def diagnostico_localizador(browser,url,caso,hecho):
    # Only a demonstrable locator mismatch in an unfrozen draft is repairable.
    # Replay the successful prefix and require the SAME exact text inside the
    # requested role. A missing expected result is NOT a locator diagnosis.
    if hecho.get("estado")!="fallo" or not hecho.get("pasos"):return ""
    n=hecho["pasos"][-1]["paso"]-1
    if n<0 or n>=len(caso.pasos):return ""
    p=caso.pasos[n]
    if p.accion not in ("visible","cantidad") or p.rol not in ("listitem","row","region","dialog","heading") or p.dentro_rol:return ""
    if p.accion=="cantidad" and p.valor!="1":return ""
    ctx=await i.contexto(browser,url)
    try:
        page,errores=await i.abrir(ctx,url)
        for previo in caso.pasos[:n]:
            await i.ejecutar(page,previo)
        if errores or await i.localizar(page,p).count()!=0:return ""
        texto=page.get_by_text(p.nombre,exact=True)
        if await texto.count()!=1 or not await texto.is_visible():return ""
        roles=page.get_by_role(p.rol)
        if await roles.and_(texto).count()!=1 and await roles.filter(has=texto).count()!=1:return ""
        return (f"Paso {n+1}: el texto exacto {p.nombre!r} existe dentro del rol {p.rol}, "
                "pero NO es su nombre accesible. Conserva la expectativa y usa t=[texto,nombre exacto]. "
                "Aplica el mismo objetivo en precondicion y resultado. No cambies datos ni aserciones.")
    except Exception:
        return ""
    finally:await ctx.close()


async def resolver_objetivo_en_vivo(page,p):
    """Locator-only repair for an unfrozen exploratory assertion.

    Never match by the expected value or repair an existing locator whose
    assertion failed. Require a unique observed target with the same meaning.
    """
    if p.dentro_rol or not p.nombre or await i.localizar(page,p).count()!=0:return None
    if p.rol in ("row","listitem") and (p.accion=="visible" or p.accion=="cantidad" and p.valor=="1"):
        nuevo=i.Paso.model_validate({**p.model_dump(),"rol":"texto","dentro_rol":p.rol,"dentro_nombre":""})
        loc=i.localizar(page,nuevo)
        if await loc.count()==1 and await loc.is_visible():return nuevo
    if p.rol not in ("textbox","label") or p.accion not in ("visible","valor","csv_filas"):return None
    scopes=[]
    for role in ("region","dialog"):
        loc=page.get_by_role(role,name=p.nombre,exact=True)
        if await loc.count()==1 and await loc.is_visible():scopes.append((role,loc))
    if len(scopes)!=1:return None
    role,scope=scopes[0]
    fields=scope.get_by_role("textbox")
    if await fields.count()!=1 or not await fields.is_visible():return None
    if (await fields.get_attribute("type") or "").lower() in {"password","file","hidden"}:return None
    snap=await capturar(page)
    candidatos=[]
    for spec in snap["referencias"].values():
        if spec["rol"]!="textbox":continue
        nuevo=i.Paso.model_validate({**p.model_dump(),"rol":"textbox","nombre":spec["nombre"],"dentro_rol":role,"dentro_nombre":p.nombre})
        loc=i.localizar(page,nuevo)
        if await loc.count()==1 and await loc.and_(fields).count()==1 and nuevo not in candidatos:candidatos.append(nuevo)
    return candidatos[0] if len(candidatos)==1 else None


async def reparar_dinamico(browser,url,caso,hecho):
    """Resolve a *draft* locator only with replayed browser evidence.

    The named container must be unique and contain exactly one visible field
    of the intended kind. Never select a candidate by matching its value to
    the expected result. Preserve every action and assertion value. Record
    observed stable targets even when a locator cannot be repaired.
    """
    if hecho.get("estado")!="fallo" or not hecho.get("pasos"):return None,None,None
    n=hecho["pasos"][-1]["paso"]-1
    if n<0 or n>=len(caso.pasos):return None,None,None
    p=caso.pasos[n]
    ctx=await i.contexto(browser,url)
    try:
        page,errores=await i.abrir(ctx,url)
        for previo in caso.pasos[:n]:
            await i.ejecutar(page,previo)
        if errores:return None,None,None
        snap=await capturar(page)
        obs={"paso":n+1,"objetivo":p.model_dump(),"vista":_REF.sub("",snap["vista"]),
             "controles":[v for v in snap["referencias"].values()]}
        if p.rol not in ("textbox","label") or p.accion not in ("visible","valor","csv_filas") or p.dentro_rol:
            return None,None,obs
        if await i.localizar(page,p).count()!=0:return None,None,obs
        # The model confused the region/dialog's accessible name with that
        # of its child field. Verify a semantic relation, not a fuzzy match.
        scopes=[]
        for role in ("region","dialog"):
            loc=page.get_by_role(role,name=p.nombre,exact=True)
            if await loc.count()==1 and await loc.is_visible():scopes.append((role,loc))
        if len(scopes)!=1:return None,None,obs
        role,scope=scopes[0]
        fields=scope.get_by_role("textbox")
        if await fields.count()!=1 or not await fields.is_visible():return None,None,obs
        if (await fields.get_attribute("type") or "").lower() in {"password","file","hidden"}:return None,None,obs
        candidatos=[]
        for spec in snap["referencias"].values():
            if spec["rol"]!="textbox":continue
            target={"rol":"textbox","nombre":spec["nombre"],"dentro_rol":role,"dentro_nombre":p.nombre}
            loc=i.localizar(page,i.Paso(accion="visible",**target))
            if await loc.count()==1 and await loc.and_(fields).count()==1 and target not in candidatos:candidatos.append(target)
        if len(candidatos)!=1:return None,None,obs
        target=candidatos[0]
        obs["vinculo_verificado"]=target
        # Apply the same target to matching before/after assertions; never
        # change unrelated assertions, data, actions, or expected values.
        pasos=[]
        for old in caso.pasos:
            d=old.model_dump()
            if old.rol in ("textbox","label") and old.nombre==p.nombre and not old.dentro_rol:
                d.update(target)
            pasos.append(i.Paso.model_validate(d))
        repaired=e.Caso(escenario=caso.escenario,pasos=pasos)
        return repaired,{"antes":p.model_dump(),"despues":target,"paso":n+1},obs
    except Exception:
        return None,None,None
    finally:await ctx.close()


async def reforzar_pertenencia(browser,url,caso):
    """Strengthen, never replace, expected text assertions with row membership.

    Rehearse the entire prior draft. Append only a read-only assertion of the
    SAME exact text in a uniquely observed row/listitem, not a new value.
    No fixture names, application selectors or scenario-specific logic.
    """
    ctx=await i.contexto(browser,url)
    nuevos=[];evidencias=[]
    try:
        page,errores=await i.abrir(ctx,url)
        for n,p in enumerate(caso.pasos,1):
            await i.ejecutar(page,p)
            if errores:return None,[]
            nuevos.append(p)
            if p.accion!="visible" or p.rol!="texto" or p.dentro_rol:continue
            candidatos=[]
            for role in ("listitem","row"):
                scope=i.Paso(accion="visible",rol="texto",nombre=p.nombre,dentro_rol=role,dentro_nombre="")
                loc=i.localizar(page,scope)
                if await loc.count()==1 and await loc.is_visible():candidatos.append(scope)
            if len(candidatos)==1:
                await i.ejecutar(page,candidatos[0])
                nuevos.append(candidatos[0])
                evidencias.append({"paso_original":n,"asercion_adicional":candidatos[0].model_dump()})
        if not evidencias:return None,[]
        return e.Caso(escenario=caso.escenario,pasos=nuevos),evidencias
    except Exception:return None,[]
    finally:await ctx.close()


def abrir_ronda_reparacion(d):
    """One explicit, versioned repair round; accumulated counters never reset."""
    if os.getenv("OPENMELD_TESTER_REPAIR_ROUND")!=REVISION_HEALER or not d["escenarios"]:return False
    if any(x["motor"]==REVISION_HEALER for x in d.get("rondas_reparacion",[])):return False
    d.setdefault("rondas_reparacion",[]).append({"motor":REVISION_HEALER,
        "intentos_anteriores":copy.deepcopy(d["intentos"]),"revision_anterior":d["revision"],
        "feedback_anterior":copy.deepcopy(d["feedback"]),"escenarios_anteriores":copy.deepcopy(d["escenarios"]),
        "replanificar_anterior":d["replanificar"]})
    # The previous plan is still intact; repair its pending cases and submit
    # the ENTIRE plan to independent review again, even after prior rejection.
    d["replanificar"]=False
    return True


def _intentos_ronda(d,k):
    rondas=d.get("rondas_reparacion",[])
    base=rondas[-1]["intentos_anteriores"].get(k,0) if rondas else 0
    return d["intentos"].get(k,0)-base


def _revision_ronda(d):
    rondas=d.get("rondas_reparacion",[])
    return d["revision"]-(rondas[-1]["revision_anterior"] if rondas else 0)


def _validar_caso(criterio, escenario, caso):
    if caso.escenario != escenario.id:
        raise ValueError("Identificador de escenario incorrecto.")
    if escenario.modo=="flujo":
        e.validar_flujo(caso.pasos)
    else:
        e.validar_suite(criterio,[escenario],[caso])

def _identidad(h, fuente):
    return explorer.firma([VERSION,fuente,h["id"],h["criterio"],h.get("enfoque"),h.get("comprobacion")])

def _nuevo(h, fuente):
    return {"version":VERSION,"entrada":_identidad(h,fuente),"escenarios":[],
            "casos":{},"evidencia":{},"intentos":{},"revision":0,"feedback":{},"replanificar":False}

def _recuperar(h, fuente):
    d=h.get("borrador_e2e_v4")
    if not d or d.get("entrada")!=_identidad(h,fuente):
        return _nuevo(h,fuente)
    contenido={k:v for k,v in d.items() if k!="firma"}
    if d.get("firma")!=explorer.firma(contenido) or d.get("version")!=VERSION:
        raise ValueError("Borrador Tester V4 alterado.")
    d=copy.deepcopy(contenido)
    escenarios=[e.Escenario.model_validate(s) for s in d["escenarios"]]
    by={s.id:s for s in escenarios}
    if len(by)!=len(escenarios) or set(d["casos"])-set(by) or set(d["evidencia"])!=set(d["casos"]):
        raise ValueError("Borrador Tester V4 inconsistente.")
    for k,v in d["casos"].items():
        _validar_caso(h["criterio"],by[k],e.Caso.model_validate(v))
    return d

PLANNER=e.COMUN+"\nPlanner: explora la vista accesible y deriva escenarios normales, negativos y de limite obligatorios del criterio literal. Cada escenario empieza en estado limpio, tiene objetivo y resultado comprobable. No uses capturas si basta la vista. Usa planificar con escenarios; observar/interactuar solo si falta evidencia. "+e.HERRAMIENTAS
GENERATOR=e.COMUN+"""
Generator: genera un solo recorrido para el escenario solicitado. Salida pasos=[{a:accion,t:objetivo,v:valor}].
 t=["e12"] SOLO si e12 aparece en referencias_verificadas. No deduzcas otros numeros ni uses referencias para elementos futuros. [rol,nombre exacto] para control futuro; ["texto",texto exacto] para resultado textual. Una linea ARIA listitem: texto NO significa que ese texto sea el nombre accesible del listitem. [rol_ambito,nombre_ambito,rol,nombre] para acotar. t=[] solo infraestructura. v="" cuando no procede. No selectores ni referencias inventadas.
 Ejemplo de formato: {"pasos":[{"a":"ausente","t":["texto","QA A"],"v":""},{"a":"rellenar","t":["e12"],"v":"QA A"},{"a":"pulsar","t":["e13"],"v":""},{"a":"visible","t":["texto","QA A"],"v":""}]}.
 Incluye precondicion y resultado distinto del MISMO objetivo tras una accion funcional. Un escenario negativo que conserva estado debe comprobar esa conservacion Y una transicion positiva de control dentro del mismo caso. No eco de campo ni toast. Comprueba registros reales, no solo controles decorativos.
 Roles: button, link, tab, menuitem, checkbox, radio, switch, textbox, combobox, spinbutton, heading, row, listitem, dialog, region, label, texto. Ambitos: row/listitem/dialog/region. cantidad=numero exacto. Para contar TODOS los row/listitem usa t=["listitem"] o ["row"] (o [rol_ambito,nombre_ambito,"listitem",""]); incluye filas de estado vacio, no presupongas que son cero. No cuentes controles ajenos. Para demostrar que un texto pertenece a una fila/listitem aun sin nombre accesible, usa t=["listitem","","texto",texto exacto] o ["row","","texto",texto exacto] SOLO para visible/ausente/cantidad. Para preservar una lista, compara cantidad antes/despues y el registro exacto DENTRO de la lista. marcado=si/no. csv_filas: campo textbox/label, v=matriz JSON de cadenas con encabezado y todas las filas; verifica comas y comillas sin imponer orden. Movil: viewport_movil y sin_desbordamiento. Persistencia: mismo resultado antes/despues de recargar o reiniciar si disponible. Termina en asercion. Mantiene expectativas del criterio y feedback. Observaciones_dinamicas contiene estados posteriores a interacciones reales, no referencias reutilizables. Usa el rol/nombre exactos observados para campos futuros; si existe vinculo_verificado, usa el ambito y campo indicados. No confundas una region con un textbox. Una asercion csv_filas incluye espera de visibilidad del campo. No omitas casos."""
REVIEW=e.COMUN+"\nRevisor independiente: revisa cobertura, no resultados. Rechaza cualquier caso insuficiente, expectativa inventada, toast solo, requisito omitido o prueba tecnica no soportada. Identifica escenarios realmente cubiertos. Un fallo observado no invalida una expectativa correcta. Aprueba solo el criterio entero. csv_filas comprueba campo visible y encabezado exacto, parsea CSV estricto y compara multiconjunto completo de filas SIN imponer orden; el orden del JSON canonico no es una exigencia. cantidad sin nombre para row/listitem cuenta todos los elementos de ese rol, incluidas filas de estado vacio. Texto exacto con dentro_rol row/listitem y dentro_nombre vacio comprueba pertenencia real al rol, no texto global. Los controles positivos que prueban la transicion exigida no son requisitos nuevos; evita exigir estados ajenos innecesarios."
HEALER="Healer: corrige exclusivamente los casos solicitados y el defecto de localizador/estructura indicado. Conserva el objetivo, datos y expectativas validas. No omitas pruebas ni cambies aserciones para conseguir verde."

async def preparar(browser,url,h,pausa,guardar,fuente):
    """Persist valid plans and cases before any subsequent provider call.

    Invalid draft cases are repaired individually. A valid case with a failing
    browser assertion is evidence of a possible application defect, not a
    reason to heal the expectation. Coverage review and freeze remain separate.
    """
    d=_recuperar(h,fuente)
    async def salvar():
        data=copy.deepcopy(d)
        data["firma"]=explorer.firma(data)
        await guardar(h,data)
        h["borrador_e2e_v4"]=data
    async def detener():
        return pausa and await pausa()
    if abrir_ronda_reparacion(d):await salvar()
    async def ensayar_reparar(k,caso,hecho):
        nuevo,diagnostico,obs=await reparar_dinamico(browser,url,caso,hecho)
        if obs:
            observaciones=d.setdefault("observaciones_dinamicas",{})
            observaciones[k]=obs
        if nuevo is not None:
            _validar_caso(h["criterio"],e.Escenario.model_validate(next(s for s in d["escenarios"] if s["id"]==k)),nuevo)
            repetido=await e.ejecutar_caso(browser,url,nuevo)
            d.setdefault("diagnosticos_localizador",[]).append({"escenario":k,"caso":caso.model_dump(),
                "ensayo":hecho,"diagnostico":diagnostico,"reparado":nuevo.model_dump(),"repeticion":repetido})
            return nuevo,repetido
        return caso,hecho
    # Recover draft failures diagnosed against the actual same source, without
    # rewriting or discarding any passing case or any frozen suite.
    for k,hecho in list(d["evidencia"].items()):
        if await detener():return None,"pausa"
        if hecho.get("estado")=="fallo":
            caso=e.Caso.model_validate(d["casos"][k])
            caso,hecho=await ensayar_reparar(k,caso,hecho)
            d["casos"][k]=caso.model_dump();d["evidencia"][k]=hecho
            diag=await diagnostico_localizador(browser,url,caso,hecho)
            if diag:
                d.setdefault("diagnosticos_localizador",[]).append({"escenario":k,"caso":d["casos"].pop(k),"ensayo":d["evidencia"].pop(k),"diagnostico":diag})
                d["feedback"][k]=diag
            await salvar()
    # Reuse the last reviewed draft for the same scenario objective. Cases
    # rejected only for inadequate proof are eligible for a strictly stronger
    # replay; their expectations, inputs, and prior rejection stay in history.
    # The entire suite still needs independent approval.
    async def recuperar_revisados():
        historiales=d.get("historial_revision",[])
        if not historiales:return
        ultimo=historiales[-1]
        planes={s["id"]:s for s in ultimo["contenido"]["escenarios"]}
        previos={c["escenario"]:c for c in ultimo["contenido"]["casos"]}
        cubiertos=set(ultimo["revision"]["escenarios_cubiertos"])
        for s in d["escenarios"]:
            k=s["id"]
            if k in d["casos"] or k not in previos or k not in planes:continue
            if any(s[f]!=planes[k][f] for f in ("id","objetivo","modo")):continue
            old=e.Caso.model_validate(previos[k])
            candidato=old;pruebas=[]
            if k not in cubiertos or s!=planes[k]:
                candidato,pruebas=await reforzar_pertenencia(browser,url,old)
                if candidato is None:continue
            try:_validar_caso(h["criterio"],e.Escenario.model_validate(s),candidato)
            except ValueError:continue
            hecho=await e.ejecutar_caso(browser,url,candidato)
            if hecho["estado"]!="ok":continue
            d.setdefault("recuperaciones_revision",[]).append({"escenario":k,"revision_previa":ultimo["revision"],"caso_original":old.model_dump(),"pruebas_adicionales":pruebas,"repeticion":hecho})
            d["casos"][k]=candidato.model_dump();d["evidencia"][k]=hecho
            await salvar()
    await recuperar_revisados()
    base={"criterio":h["criterio"],"enfoque":h.get("enfoque",""),
          "prueba_del_plan":h.get("comprobacion"),"runtime_reiniciable":i.puede_reiniciar(),
          "obligaciones":e.obligaciones(h["criterio"])}
    while _revision_ronda(d)<MAX_CICLOS:
        if await detener():return None,"pausa"
        if not d["escenarios"] or d["replanificar"]:
            ctx=await i.contexto(browser,url)
            try:
                page,errors=await i.abrir(ctx,url)
                vistos=set()
                exploracion=[]
                for _ in range(MAX_CICLOS):
                    if await detener():return None,"pausa"
                    snap=await capturar(page)
                    p=await ia.estructurado("planificacion",PLANNER,compacto({**base,"vista_real":snap["vista"],
                        "exploracion":exploracion,"revision_anterior":d["feedback"].get("cobertura",""),
                        "escenarios_previos":d["escenarios"]}),e.PlanPruebas,max_tokens=1800)
                    if p.accion=="bloqueo":return None,i.limpio(p.motivo) or "Requisito sin prueba soportada."
                    if p.accion=="planificar":break
                    if p.accion!="interactuar" or not p.paso:return None,"La observacion requiere un recorrido soportado."
                    sig=explorer.firma([snap["vista"],p.paso.model_dump()])
                    if sig in vistos:return None,"Exploracion repetida."
                    vistos.add(sig)
                    try:
                        paso=i.Paso.model_validate(p.paso.model_dump())
                        await i.ejecutar(page,paso)
                        estado="fallo" if errors else "ok"
                    except Exception:estado="fallo"
                    exploracion.append({"paso":p.paso.model_dump(),"estado":estado})
                else:return None,"Exploracion sin plan verificable."
                nuevos=[s.model_dump() for s in p.escenarios]
                ids=[s["id"] for s in nuevos]
                if not ids or len(ids)!=len(set(ids)) or len(ids)>8:return None,"Escenarios vacios, duplicados o excesivos."
                anteriores={s["id"]:s for s in d["escenarios"]}
                conservar={s["id"] for s in nuevos if anteriores.get(s["id"])==s}
                d.setdefault("historial_plan",[]).append({"escenarios":copy.deepcopy(d["escenarios"]),"casos":copy.deepcopy(d["casos"]),"evidencia":copy.deepcopy(d["evidencia"]),"intentos":copy.deepcopy(d["intentos"]),"feedback":copy.deepcopy(d["feedback"])})
                for field in ("casos","evidencia"):
                    d[field]={k:v for k,v in d[field].items() if k in conservar}
                d["escenarios"]=nuevos
                d["replanificar"]=False
                await salvar()
            finally:await ctx.close()
        escenarios=[e.Escenario.model_validate(s) for s in d["escenarios"]]
        por_id={s.id:s for s in escenarios}
        while faltan:=[s.id for s in escenarios if s.id not in d["casos"]]:
            if await detener():return None,"pausa"
            if all(_intentos_ronda(d,k)>=MAX_CICLOS for k in faltan):
                return None,"Limite de correccion del caso pendiente; borrador conservado."
            # One scenario per call: bounded output, no loss of valid siblings
            # on CLI timeout. The persisted scenario ID is assigned by the server.
            k=next(k for k in faltan if _intentos_ronda(d,k)<MAX_CICLOS)
            ctx=await i.contexto(browser,url)
            try:
                page,_=await i.abrir(ctx,url)
                snap=await capturar(page)
                prompt={**base,"vista_real":snap["vista"],"referencias_verificadas":snap["referencias"],"escenario":por_id[k].model_dump(),
                        "observaciones_dinamicas":d.get("observaciones_dinamicas",{}),
                        "feedback":{j:d["feedback"][j] for j in (k,"cobertura") if j in d["feedback"]}}
                g=await ia.estructurado("pruebas",GENERATOR+("\n"+HEALER if prompt["feedback"] else ""),compacto(prompt),GeneracionCompacta,max_tokens=1800)
                actual=await capturar(page)
                d["intentos"][k]=d["intentos"].get(k,0)+1
                try:
                    caso=compilar_compacto(k,g,snap["referencias"],actual["referencias"])
                    _validar_caso(h["criterio"],por_id[k],caso)
                except ValidationError as exc:
                    d["feedback"][k]=e.diagnostico_validacion(exc)
                except ValueError as exc:
                    d["feedback"][k]=i.limpio(str(exc))[:500]
                else:
                    hecho=await e.ejecutar_caso(browser,url,caso)
                    caso,hecho=await ensayar_reparar(k,caso,hecho)
                    diag=await diagnostico_localizador(browser,url,caso,hecho)
                    if diag:
                        d.setdefault("diagnosticos_localizador",[]).append({"escenario":k,"caso":caso.model_dump(),"ensayo":hecho,"diagnostico":diag})
                        d["feedback"][k]=diag
                    else:
                        d["casos"][k]=caso.model_dump()
                        d["evidencia"][k]=hecho
                        d["feedback"].pop(k,None)
                await salvar()
            finally:await ctx.close()
        casos=[e.Caso.model_validate(d["casos"][s.id]) for s in escenarios]
        try:e.validar_suite(h["criterio"],escenarios,casos)
        except ValueError as exc:
            d["feedback"]["cobertura"]=i.limpio(str(exc))[:500]
            d["revision"]+=1;d["replanificar"]=True
            await salvar();continue
        if await detener():return None,"pausa"
        contenido={"criterio":h["criterio"],"escenarios":[s.model_dump() for s in escenarios],
                   "casos":[c.model_dump() for c in casos]}
        rev=await ia.estructurado("orquestacion",REVIEW,compacto({**contenido,"ensayo":d["evidencia"]}),e.Cobertura,max_tokens=1200)
        if rev.suficiente and set(rev.escenarios_cubiertos)==set(por_id):
            contenido["revision"]={**rev.model_dump(),"motivo":i.limpio(rev.motivo)}
            return {"id":explorer.firma(contenido),**contenido},""
        d["revision"]+=1
        d["feedback"]["cobertura"]=i.limpio(rev.motivo)[:700]
        d.setdefault("historial_revision",[]).append({"revision":rev.model_dump(),"contenido":copy.deepcopy(contenido),"ensayo":copy.deepcopy(d["evidencia"])})
        cubiertos=set(rev.escenarios_cubiertos)&set(por_id)
        for field in ("casos","evidencia"):
            d[field]={k:v for k,v in d[field].items() if k in cubiertos}
        # If the reviewer identified some sufficient scenarios, repair only
        # the rejected cases without needless planner churn. A review with
        # no covered cases, or a plan-level rejection, still replans.
        d["replanificar"]=not (0<len(cubiertos)<len(por_id))
        await salvar()
    return None,"Limite de revision de cobertura; borrador conservado."
