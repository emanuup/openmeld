"""Conservative feature tracing and evidence contracts, inspired by Repo Transplant.

No execution of donor code, no network, no dependency installation. JS/TS lexical
and Python AST analysis are hints, not a proof of dependency closure.
Upstream reference: hs-hui/repo-transplant @ 4e8b946ce5de1ee8edbb09fd7bbe22f939e11804 (MIT).
"""
import ast
import hashlib
import json
import posixpath
import re
import sys
import tempfile
import tomllib
from collections import deque
from pathlib import Path
from .validacion import preflight
from . import trasplante_native
from .herramientas.github_investigacion import _ruta, _ocultar_secretos

VERSION = "transplant-v1"
REVISION = "4e8b946ce5de1ee8edbb09fd7bbe22f939e11804"
JS = {".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts"}
EXT = JS | {".py", ".css", ".scss", ".json", ".sql", ".prisma", ".html", ".svg"}
IGNORAR = {"node_modules", ".git", ".venv", "__pycache__", "dist", "build", "out", "vendor"}
# Technical resource ceilings: explicitly mark incomplete results; never silently certify.
MAX_TEXT = 1024 * 1024
MAX_TOTAL = 32 * 1024 * 1024
MAX_TRACE = 600
LIMITES = ["JS/TS: analisis lexico; aliases, imports dinamicos y convenciones pueden quedar sin resolver.",
           "Python: AST sin ejecutar; inyeccion de dependencias y carga dinamica no demostradas.",
           "C/C++ y Java: includes/imports explicitos como indicios; rutas del compilador, macros, simbolos implicitos y classpath requieren herramientas nativas.",
           "Rutas, modelos y migraciones son indicios estaticos; no prueban autorizacion ni compatibilidad."]

def huella(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()

def _safe(rel):
    try:
        _ruta(rel)
        return bool(rel) and not any(x.casefold() in IGNORAR or x.startswith(".") for x in rel.split("/"))
    except ValueError:
        return False

def _test(rel):
    return bool(re.search(r"(^|/)(tests?|__tests__)/|(^|/)test_|[._](test|spec)\.", rel, re.I))

def _textos(raiz):
    preflight.arbol_seguro(raiz, IGNORAR)
    textos, omitidos, total = {}, [], 0
    for p in sorted(raiz.rglob("*")):
        rel = p.relative_to(raiz).as_posix()
        if not _safe(rel) or not p.is_file():
            continue
        if p.is_symlink() or not p.resolve().is_relative_to(raiz.resolve()):
            raise ValueError("Ruta de analisis no segura.")
        size = p.stat().st_size
        if size > MAX_TEXT or total + size > MAX_TOTAL:
            omitidos.append(rel)
            continue
        try:
            t = p.read_text(encoding="utf-8")
        except UnicodeError:
            omitidos.append(rel)
            continue
        if any(ord(c)<32 and c not in "\n\r\t\f" for c in t) or any(oculta for _, oculta in _ocultar_secretos(t)):
            omitidos.append(rel)
            continue
        textos[rel] = t
        total += size
    return textos, omitidos

def _resolve(spec, rel, textos):
    if not spec.startswith("."):
        return None
    ruta = posixpath.normpath(posixpath.join(posixpath.dirname(rel), spec))
    if ruta.startswith("../") or ruta == ".." or ruta.startswith("/"):
        return None
    candidates = [ruta] + [ruta + e for e in sorted(EXT)] + [ruta + "/index" + e for e in sorted(JS)]
    if ruta.endswith(".js"):
        candidates += [ruta[:-3] + ".ts", ruta[:-3] + ".tsx"]
    return next((x for x in candidates if x in textos), None)

def _python(spec, level, rel, textos):
    parent = posixpath.dirname(rel)
    base = parent
    for _ in range(max(0, level - 1)):
        base = posixpath.dirname(base)
    stem = spec.replace(".", "/")
    roots = [posixpath.join(base, stem)] if level else [stem, "src/" + stem, posixpath.join(parent, stem)]
    return next((x for root in roots for x in (root + ".py", root.rstrip("/") + "/__init__.py") if x in textos), None)

def _imports(rel, text, textos, indice_nativo=None):
    internal, external, unknown = set(), set(), set()
    ext = Path(rel).suffix.lower()
    if ext in JS or ext in {".css", ".scss"}:
        specs = re.findall(r"""(?:\b(?:import|export)\s+(?:[^;\n]*?\s+from\s*)?|\b(?:import|require)\s*\(\s*|@import\s+|url\(\s*)['"]([^'"\r\n]+)['"]""", text)
        for spec in specs:
            if spec.startswith("."):
                target = _resolve(spec, rel, textos)
                (internal if target else unknown).add(target or spec)
            elif spec.startswith(("@/", "~/", "#", "/", "http:", "https:")):
                unknown.add("alias_o_remoto")
            elif not spec.startswith("node:"):
                parts = spec.split("/")
                pkg = "/".join(parts[:2]) if spec.startswith("@") else parts[0]
                if re.fullmatch(r"(?:@[\w.-]+/)?[\w.-]+", pkg):
                    external.add("npm:" + pkg)
                else:
                    unknown.add("import_no_resuelto")
        if re.search(r"\b(?:import|require)\s*\(\s*(?!['\"])\S", text):
            unknown.add("import_dinamico")
    elif ext == ".py":
        try:
            tree = ast.parse(text)
        except (SyntaxError, RecursionError, ValueError):
            return internal, external, {"python_sintaxis_no_analizada"}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                specs = [(x.name, 0) for x in n.names]
            elif isinstance(n, ast.ImportFrom):
                mod = n.module or ""
                specs = [(mod, n.level)] if mod else [(x.name, n.level) for x in n.names]
                if mod:
                    for x in n.names:
                        target = _python(mod + "." + x.name, n.level, rel, textos)
                        if target:
                            internal.add(target)
            else:
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "__import__":
                    unknown.add("import_dinamico")
                continue
            for spec, level in specs:
                target = _python(spec, level, rel, textos)
                if target:
                    internal.add(target)
                elif level:
                    unknown.add("import_relativo:" + spec)
                elif spec.split(".")[0] not in sys.stdlib_module_names:
                    external.add("python:" + spec.split(".")[0])
    else:
        nativo=trasplante_native.rastrear(rel,text,textos,indice_nativo)
        if nativo is not None:return nativo
        if ext not in {".md",".txt",".json",".yaml",".yml",".xml",".toml",".lock",".html",".svg",".sql",".prisma"}:
            # Unknown formats remain valid textual evidence, not proven closure.
            unknown.add("dependencias_requieren_inspeccion_del_agente")
    return internal, external, unknown

def _surface(paths, textos):
    routes, data, migrations, env = [], [], [], []
    for rel in sorted(paths):
        t = textos[rel]
        for m in re.finditer(r"""(?:\b(?:app|router|api|server)\s*\.\s*|@\w+\.)(get|post|put|patch|delete|route)\s*\(\s*['"](/[^'"\r\n]*)['"]""", t, re.I):
            # Do not export arbitrary URLs or query strings.
            if re.fullmatch(r"/[A-Za-z0-9_/{}/:.-]*", m[2]):
                routes.append({"archivo":rel, "metodo":m[1].upper(), "ruta":m[2], "linea":t.count("\n",0,m.start())+1})
        for m in re.finditer(r"(?:^\s*model\s+(\w+)\s*\{|^\s*class\s+(\w+)\s*\([^\n]*(?:Model|Base)[^\n]*\)|\bCREATE\s+TABLE\s+(\w+))", t, re.I|re.M):
            data.append({"archivo":rel, "nombre":next(x for x in m.groups() if x), "linea":t.count("\n",0,m.start())+1})
        if re.search(r"(^|/)(migrations?|alembic)(/|$)", rel, re.I) or rel.endswith(".sql"):
            migrations.append(rel)
        for m in re.finditer(r"""(?:process\.env\.([A-Z][A-Z0-9_]*)|(?:getenv|environ\.get)\(\s*['"]([A-Z][A-Z0-9_]*)['"])""", t):
            env.append({"archivo":rel, "nombre":m[1] or m[2]})
    # Schema/migration conventions need explicit review even when not imported.
    for rel in sorted(set(textos)-set(paths)):
        if rel.endswith((".prisma",".sql")) or re.search(r"(^|/)(migrations?|alembic)(/|$)",rel,re.I):
            migrations.append(rel)
    return {"rutas":routes,"modelos":data,"migraciones":migrations,"variables":env}

def _manifest(textos):
    deps = {}
    for rel,t in textos.items():
        if posixpath.basename(rel) == "package.json":
            try:
                data=json.loads(t)
                for scope in ("dependencies","devDependencies","peerDependencies","optionalDependencies"):
                    for k,v in (data.get(scope) or {}).items():
                        if isinstance(v,str) and re.fullmatch(r"[0-9A-Za-z.*^~<>=|!+, -]{1,100}", v):
                            deps.setdefault("npm:"+k,set()).add(v)
            except (ValueError,AttributeError,TypeError):
                continue
        elif posixpath.basename(rel) == "pyproject.toml":
            try:
                data=tomllib.loads(t)
                project=data.get("project",{})
                for spec in project.get("dependencies",[]):
                    m=re.fullmatch(r"([A-Za-z0-9_.-]+)\s*([0-9A-Za-z.*+<>=!~ ,.-]*)",spec)
                    if m:deps.setdefault("python:"+m[1].lower().replace("_","-"),set()).add(m[2].strip() or "sin_version")
            except (ValueError,AttributeError,TypeError):
                continue
        elif posixpath.basename(rel) == "requirements.txt":
            for line in t.splitlines():
                m=re.fullmatch(r"([A-Za-z0-9_.-]+)\s*(==|>=|<=|~=|>|<)\s*([0-9A-Za-z.*+.-]+)",line.strip())
                if m:
                    deps.setdefault("python:"+m[1].lower().replace("_","-"),set()).add(m[2]+m[3])
    return {k:sorted(v) for k,v in sorted(deps.items())}

def indice(raiz):
    """Read immutable, screened source once per planning attempt."""
    return _textos(raiz)


def buscar(ind, consulta):
    textos, omitidos = ind
    terms=set(re.findall(r"[\w]+", consulta.lower()))
    filas=[]
    for ruta, texto in textos.items():
        if not terms or _test(ruta):
            continue
        r=ruta.lower(); t=texto.lower()
        score=sum(3*(q in r)+(q in t) for q in terms)
        if score:
            # Navigation only: offsets into the original UTF-8 text, not P evidence.
            match=re.search("|".join(re.escape(q) for q in sorted(terms,key=lambda x:(-len(x),x))),texto,re.I)
            filas.append({"ruta":ruta,"puntos":score,"desde":match.start() if match else None,
                          "termino":match.group(0) if match else None})
    filas.sort(key=lambda x:(-x["puntos"],x["ruta"]))
    return filas


def analizar(raiz, semillas, consulta="", *, ind=None):
    textos, omitidos = indice(raiz) if ind is None else ind
    if len(set(semillas))>MAX_TRACE:raise ValueError("Demasiadas semillas para un solo rastreo; divide el criterio.")
    if any(not _safe(x) or x not in textos for x in semillas):
        raise ValueError("Semilla no disponible para analisis estatico.")
    indice_nativo=trasplante_native._java_index(textos)
    grafo={r:_imports(r,t,textos,indice_nativo) for r,t in textos.items()}
    reverse={r:set() for r in textos}
    for r,(internos,_,_) in grafo.items():
        for x in internos:
            reverse[x].add(r)
    # No arbitrary search quota. Ranking only provides an initial navigation aid.
    coincidencias=[f["ruta"] for f in buscar((textos,omitidos),consulta)]
    found={r:0 for r in semillas}
    queue=deque(semillas)
    shared=set()
    truncated=False
    while queue:
        r=queue.popleft()
        for dep in sorted(grafo[r][0]):
            if dep in found:
                continue
            if len(reverse[dep])>=max(8,len(textos)//20):
                shared.add(dep)
                continue
            if len(found)>=MAX_TRACE:
                truncated=True
                continue
            found[dep]=found[r]+1
            queue.append(dep)
    relevant=set(found)|shared
    external=sorted({x for r in relevant for x in grafo[r][1]})
    unresolved=[{"archivo":r,"referencia":x} for r in sorted(relevant) for x in sorted(grafo[r][2])]
    tests=sorted(r for r in textos if _test(r) and (grafo[r][0]&relevant or any(Path(x).stem in Path(r).stem for x in found)))
    points=sorted({p for r in relevant for p in reverse[r] if p not in relevant and not _test(p)})
    surface=_surface(relevant,textos)
    return {"version":VERSION,"semillas":sorted(set(semillas)),
        "archivos":[{"ruta":r,"profundidad":found[r],"sha256":hashlib.sha256(textos[r].encode()).hexdigest()} for r in sorted(found)],
        "compartidos":sorted(shared),"paquetes":external,"sin_resolver":unresolved,
        "pruebas":tests,"puntos_integracion":points,"backend":surface,
        "manifiestos":_manifest(textos),"omitidos":omitidos,"truncado":truncated,
        "coincidencias":coincidencias, "total_coincidencias":len(coincidencias), "limitaciones":LIMITES}

def desde_zip(archivo, semillas, consulta=""):
    with tempfile.TemporaryDirectory(prefix="openmeld-trace-") as d:
        raiz=Path(d)/"source"
        preflight.extraer(archivo,raiz)
        return analizar(raiz,semillas,consulta)

def comparar(origen,destino):
    salida=[]
    for pkg in origen["paquetes"]:
        a=origen["manifiestos"].get(pkg,[])
        b=destino["manifiestos"].get(pkg,[])
        estado="coincidencia_declarada" if a and a==b else "revisar_version" if b else "no_declarado_destino"
        salida.append({"paquete":pkg,"origen":a,"destino":b,"estado":estado})
    return salida

def resumen(trace):
    return {"archivos":len(trace["archivos"]),"paquetes":trace["paquetes"],"rutas":len(trace["backend"]["rutas"]),
            "sin_resolver":len(trace["sin_resolver"]),"truncado":trace["truncado"],"omitidos":len(trace["omitidos"]),
            "estado":"parcial" if trace["truncado"] or trace["omitidos"] or trace["sin_resolver"] else "indicios"}

# Approval covers immutable plan inputs, not mutable history statuses or E2E results.
def alcance(plan):
    campos=("id","criterio","repos","enfoque","archivos","nuevos","subtareas","depende","comprobacion","delta_propio","referencias_reuso","evidencias_reuso","trasplante","modelo","metodologia","spari","infraestructura")
    return {"version":plan["version"],"trasplante_version":plan.get("trasplante_version"),"trasplante_revision":plan.get("trasplante_revision"),"componentes":plan["componentes"],"runtime":plan.get("runtime"),
            "imagen_build":plan.get("imagen_build"),"criterios":plan["criterios"],"roles":plan.get("roles"),
            "ciclos":plan.get("ciclos"),"propuesta":plan.get("propuesta"),"bloqueos":plan["bloqueos"],
            "historias":[{k:h.get(k) for k in campos} for h in plan["historias"]]}
def sello(plan):
    return huella(alcance(plan))
def verificar_plan(plan):
    if plan.get("trasplante_version") and (not plan.get("aprobado") or plan.get("bloqueos") or plan["trasplante_version"]!=VERSION or plan.get("trasplante_revision")!=REVISION or plan.get("trasplante_hash")!=sello(plan) or plan.get("trasplante_aprobado")!=plan.get("trasplante_hash")):
        raise ValueError("El contrato de trasplante cambio: requiere nueva aprobacion.")

def inventario(raiz):
    preflight.arbol_seguro(raiz)
    return {p.relative_to(raiz).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(raiz.rglob("*")) if p.is_file()}

def auditar(antes,despues,permitidos):
    cambios=sorted(k for k in antes.keys()|despues.keys() if antes.get(k)!=despues.get(k))
    if set(cambios)-set(permitidos) or any(k not in despues for k in cambios):
        raise ValueError("Cambios fuera del contrato de trasplante.")
    return [{"archivo":k,"antes":antes.get(k),"despues":despues[k]} for k in cambios]

# Planning only: facts are recomputed from the selected, pinned source archives.
PLANIFICACION = """
Perfil Trasplante: el contexto registro_avance contiene fuentes aprobadas con IDs exactos,
archivos candidatos, referencias P observadas y rastreos persistidos. No vuelvas a buscar
lo ya localizado: si hay un candidato plausible, usa inspeccionar (lecturas: lista de
{repo,ruta,desde,caracteres}, hasta 3 fragmentos, 2000 caracteres por defecto,
6000 agregados por llamada; usa desde/siguiente para ampliar. Lee y rastrea
simultaneamente) o leer (caracteres opcional). Si inspeccionar devuelve
lecturas_reutilizadas, esas P ya cubren el intervalo solicitado: utiliza sus IDs
en definir, no vuelvas a pedirlas. Para recuperar texto puntual de una P
existente usa leer con motivo y caracteres ajustados al dato que falta.
Para ver mas referencias, candidatos o rastreos usa evidencias(repo,pagina,cantidad).
buscar_funcion(repo,consulta,pagina,cantidad) es navegacion, no evidencia: justifica una
nueva consulta con motivo cuando ya hay candidatos. Si una busqueda no aporta rutas
nuevas, lee un candidato existente, cambia de fuente, define el criterio con P reales,
o declara la carencia; solo vuelve a buscar si necesitas evidencia distinta.
Usa rastrear(repo, referencias de lecturas P reales, pagina, cantidad)
para seguir imports, paquetes, infraestructura compartida y superficie API/datos. Es
evidencia estatica parcial, no compatibilidad ni permiso para instalar. En otros lenguajes y cuando existan simbolos sin resolver, preve comprobaciones con compilador y herramientas nativas dentro del entorno aprobado. Para definir,
incluye referencias por fuente, archivos destino/subtareas, delta y comprobacion del
comportamiento. Declara carencias; no inventes archivos ni contratos. El servidor
deriva el mapa de trasplante de las fuentes aprobadas. Si necesitas mas archivos,
rastrearlos y ampliar el plan antes de confirmar. No copiar migraciones ciegamente,
ni ejecutar donantes ni agregar dependencias fuera del contrato del motor.
"""

def contrato_criterio(c, repos, raices, base, cache=None):
    if cache is None:
        cache={}
    def trace(repo, semillas):
        key=(repo,tuple(sorted(set(semillas))))
        if key not in cache:
            cache[key]=analizar(raices[repo],list(key[1]))
        return cache[key]
    destino=trace(base, [])
    from . import trasplante_activos
    activos=trasplante_activos.contratos(c,repos,raices,base)
    fuentes=[]
    for repo in dict.fromkeys(c["repos"]):
        componente=repos[repo]
        refs=[e for e in c.get("evidencias_reuso",[]) if e["repo"]==repo]
        usa_activos=any(a["repo"]==repo for a in activos)
        if (not refs and not usa_activos) or any(e["commit"]!=componente["commit"] for e in refs):
            raise ValueError("Trasplante requiere evidencia del commit seleccionado.")
        semillas=sorted({e["ruta"] for e in refs if _safe(e["ruta"]) and preflight.texto_inspeccionable(raices[repo]/e["ruta"])})
        if not semillas and not usa_activos:
            raise ValueError("Trasplante requiere evidencia textual o un activo verificable por fuente.")
        mapa=trace(repo,semillas)
        cal=componente.get("calificacion") or {}
        decisiones=[d for d in cal.get("decisiones_reuso",[]) if d.get("capacidad")==c["requisito"]]
        fuentes.append({"repo":repo,"commit":componente["commit"],"sha256":componente["sha256"],
                        "licencia":componente.get("licencia"),"estrategia":componente.get("estrategia","base" if repo==base else "fuente"),
                        "referencias":[e["id"] for e in refs],"decisiones_spari":decisiones,
                        "mapa":mapa,"compatibilidad":comparar(mapa,destino)})
    return {"version":VERSION,"criterio":c["requisito"],"base":base,"comportamiento":c["enfoque"],
            "destinos":sorted(set(c["archivos"]+c["nuevos"])),"delta_propio":c.get("delta_propio",""),
            "comprobacion":c.get("comprobacion"),"fuentes":fuentes,
            **({"activos":activos} if activos else {}),
            "estado":"pendiente" if not fuentes else "parcial" if any(resumen(f["mapa"])["estado"]=="parcial" for f in fuentes) else "indicios",
            "nota":"Contrato de alcance, no certificado funcional. Las dependencias nuevas requieren autorizacion del motor existente."}

def rutas_fuente(contrato, repo):
    f=next((f for f in contrato["fuentes"] if f["repo"]==repo),None)
    if not f:return set()
    mapa=f["mapa"]
    return {a["ruta"] for a in mapa["archivos"]}|set(mapa["compartidos"])|set(mapa["pruebas"])

def verificar_atribucion(h, antes, despues, refs):
    contrato=h.get("trasplante")
    if not contrato:return
    fuentes={f["repo"]:f for f in contrato["fuentes"]}
    cambios={r for r in despues if despues[r]!=antes[r]}
    if cambios-set(contrato["destinos"]):
        raise ValueError("Destino fuera del contrato de trasplante.")
    for ref in refs:
        f=fuentes.get(ref["repo"])
        if not f or ref["commit"]!=f["commit"] or ref["ruta"] not in rutas_fuente(contrato,ref["repo"]) or ref["archivo_destino"] not in cambios:
            raise ValueError("Atribucion fuera del contrato de trasplante.")
    requeridas={r for r,f in fuentes.items() if f["estrategia"]=="fuente"}
    if requeridas and cambios and requeridas-{r["repo"] for r in refs}-{a["repo"] for a in contrato.get("activos",[])}:
        raise ValueError("Falta atribucion real de las fuentes de trasplante.")

def inventario_publicable(inventario):
    from .entrega_local import _OMITIR, _privado
    return {ruta:sha for ruta,sha in inventario.items()
            if not any(n.casefold() in _OMITIR or _privado(n) for n in ruta.split("/"))
            and not ruta.startswith("openmeld-docs/") and ruta!="OPENFORGE_REPORTE.md"}

def documentar_entrega(destino,plan,evidencia,verificado):
    if evidencia.get("estado")!="verificado" or evidencia.get("contrato")!=sello(plan):
        raise ValueError("No existe evidencia aprobada de trasplante.")
    carpeta=destino/"trasplante"
    carpeta.mkdir(exist_ok=True)
    prov={"version":VERSION,"referencia_upstream":REVISION,"contrato":plan["trasplante_hash"],
          "fuentes":[{k:c.get(k) for k in ("repo","commit","sha256","licencia","estrategia")} for c in plan["componentes"]],
          "historias":[{"id":h["id"],"criterio":h["criterio"],"contrato":h.get("trasplante"),
                        "atribuciones":h.get("fuentes_reutilizadas",[]),"auditoria":h.get("auditoria_trasplante",[])}
                       for h in plan["historias"]]}
    (carpeta/"PROVENANCE.json").write_text(json.dumps(prov,indent=2,ensure_ascii=False),encoding="utf-8")
    prueba={"contrato":evidencia["contrato"],"estado":evidencia["estado"],
            "huella_fuente":evidencia["huella_fuente"],"huella_runtime":evidencia["huella_runtime"],
            "archivos_publicables_verificados":inventario_publicable(verificado),
            "controles":[{k:r.get(k) for k in ("id","estado","herramienta")} for r in evidencia["controles"]],
            "aceptacion":[{k:r.get(k) for k in ("criterio","estado")} for r in evidencia["aceptacion"]]}
    (carpeta/"EVIDENCIA.json").write_text(json.dumps(prueba,indent=2,ensure_ascii=False),encoding="utf-8")
    lineas=["# Arquitectura de la entrega","",
            "Base: "+plan["componentes"][0]["repo"],"Perfil de ejecucion: "+(plan.get("runtime") or {}).get("perfil","frontend"),
            "","## Funcionalidades y destinos aprobados",""]
    for h in plan["historias"]:
        c=h.get("trasplante") or {}
        lineas.extend(["- "+h["criterio"]+" | "+", ".join(c.get("destinos",[]))+" | "+", ".join(h["repos"])])
    lineas.extend(["","Los mapas son indicios estaticos. Consulta PROVENANCE.json y EVIDENCIA.json.",
                   "Las instrucciones de ejecucion y los avisos de licencia permanecen en la entrega."])
    (carpeta/"ARCHITECTURE.md").write_text("\n".join(lineas)+"\n",encoding="utf-8")
