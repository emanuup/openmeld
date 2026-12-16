"""Local, evidence-based source audit checkpoints. Never a build authorization."""
from copy import deepcopy
from datetime import datetime, timezone, timedelta
import hashlib
import json
import os
from functools import lru_cache
from pathlib import Path
import shutil
import subprocess

from .validacion import preflight, fuentes_docker, cadena_suministro
from .herramientas import licencias

# Initial review only. Dependency/build/plan gates remain independent.
VIGENCIA = timedelta(hours=24)
CONCLUYENTES = {"sin_hallazgos", "con_avisos", "bloqueado"}

def huella(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False,
                                    separators=(",", ":")).encode()).hexdigest()

# Semantic policy versions are deliberately explicit. Bump only when a rule,
# threshold, accepted result, or evidence interpretation changes; refactors,
# comments, formatting and implementation-only fixes do not invalidate scans.
VERSIONES_DOMINIO = {"preflight": 3, "docker": 1, "cadena_suministro": 1, "licencias": 1}

# A scanner result is reusable only under every domain that defines its meaning.
DOMINIOS_CONTROL = {
    "manifiesto": ("preflight", "docker"),
    "antivirus": ("preflight", "docker", "antivirus"),
    "semgrep": ("preflight", "docker", "semgrep"),
    "trivy": ("preflight", "docker", "trivy", "cadena_suministro"),
    "guarddog": ("cadena_suministro",),
    "openssf": ("cadena_suministro", "docker"),
    "licencias": ("licencias",),
}


@lru_cache(maxsize=8)
def _version_motor(nombre, argumentos):
    exe=shutil.which(nombre)
    if not exe:
        return {"ejecutable":None,"version":"no_disponible"}
    try:
        r=subprocess.run([exe,*argumentos],capture_output=True,text=True,timeout=3,
                         check=False,env={**os.environ,"NO_COLOR":"1"})
        salida=(r.stdout or r.stderr or "").strip().splitlines()
        return {"ejecutable":Path(exe).name,"version":salida[0][:180] if r.returncode==0 and salida else "no_verificable"}
    except (OSError,subprocess.TimeoutExpired):
        return {"ejecutable":Path(exe).name,"version":"no_verificable"}


@lru_cache(maxsize=1)
def _trivy_db():
    candidatos=[
        Path(os.getenv("TRIVY_CACHE_DIR",Path.home()/".cache"/"trivy"))/"db"/"metadata.json",
        Path(os.getenv("LOCALAPPDATA",Path.home()))/"trivy"/"cache"/"db"/"metadata.json",
    ]
    for path in candidatos:
        try:
            data=json.loads(path.read_text(encoding="utf-8"))
            return {k:data.get(k) for k in ("Version","UpdatedAt","NextUpdate","DownloadedAt")}
        except (OSError,ValueError,TypeError):
            continue
    return {"estado":"no_verificable"}


def politicas_por_dominio():
    """Independent semantic identities, unaffected by non-semantic code edits."""
    return {
        "preflight": {"version": VERSIONES_DOMINIO["preflight"],
                      "huella": huella({"controles":preflight.CONTROLES,
                                         "version_seleccion":preflight.VERSION_POLITICA_SELECCION,
                                         "limites":(preflight.MAX_UNPACKED, preflight.MAX_FILES, preflight.MAX_FILE),
                                         "resultados":("ok", "aviso", "bloqueado", "pendiente")})},
        "antivirus": {"version": 1, "motor": {"clamav":_version_motor("clamscan",("--version",)),
                        "defender":"Microsoft Defender (version de plataforma/firmas no expuesta por el scanner)"},
                        "configuracion":{"modo":"scan-files-disable-remediation","interpretacion":"malware-confirmado-bloquea"},
                        "huella": huella({"defender": "scan-files-disable-remediation",
                        "clamav": _version_motor("clamscan",("--version",)), "interpretacion": "malware-confirmado-bloquea"})},
        "semgrep": {"version": 1, "motor":_version_motor("semgrep",("--version",)),
                        "configuracion":"p/security-audit (alias upstream; revision exacta no resuelta)",
                        "flags":["--metrics","off","--disable-nosem","--no-git-ignore"],
                        "huella": huella({"motor": _version_motor("semgrep",("--version",)),
                        "config": "p/security-audit", "flags": ["--metrics","off","--disable-nosem","--no-git-ignore"],
                        "interpretacion": "hallazgo-aviso"})},
        "trivy": {"version": 1, "motor":_version_motor("trivy",("--version",)),
                        "base_datos":_trivy_db(),"configuracion":{"scanners":["vuln","secret"],"include_dev_deps":True,
                        "config_ignore_secret_config":"vacios","timeout":"2m","severidad_alerta":["HIGH","CRITICAL"]},
                        "huella": huella({"motor": _version_motor("trivy",("--version",)),
                        "base_datos": _trivy_db(), "scanners": ["vuln","secret"], "include_dev_deps": True,
                        "configuracion": "config-ignore-secret-config-vacios", "timeout": "2m",
                        "severidad_alerta": ["HIGH","CRITICAL"]})},
        "docker": {"version": VERSIONES_DOMINIO["docker"],
                   "huella": huella({"declaraciones":sorted(fuentes_docker._DECLARACIONES),
                                      "artefactos":sorted(fuentes_docker._ARCHIVOS)})},
        "cadena_suministro": {"version": VERSIONES_DOMINIO["cadena_suministro"],
                              "huella": huella({"guarddog_image":cadena_suministro.IMAGEN,
                                                 "guarddog_rules":"upstream-image-default",
                                                 "openssf_endpoint":cadena_suministro.OSV,
                                                 "openssf_contract":"querybatch-package-version-MAL",
                                                 "controles":("GuardDog", "OpenSSF Malicious Packages"),
                                                 "malware":cadena_suministro._MAL.pattern})},
        "licencias": {"version": VERSIONES_DOMINIO["licencias"],
                      "huella": huella({"permisivas":sorted(licencias.PERMISIVAS),
                                         "copyleft_debil":sorted(licencias.COPYLEFT_DEBIL),
                                         "gpl":sorted(licencias.GPL),"agpl":sorted(licencias.AGPL),
                                         "fuente": "licencias.revisar"})},
    }


def politicas_por_control(politicas=None):
    dominios = politicas or politicas_por_dominio()
    return {control:{d:deepcopy(dominios[d]) for d in nombres}
            for control,nombres in DOMINIOS_CONTROL.items()}


def politica():
    """Legacy aggregate fingerprint retained for old reports and callers."""
    return huella(politicas_por_dominio())


def registrar(ficha, fila, firma, requisitos, *, politicas=None, procedencia="ejecucion",
             controles_reutilizados=None, motivos_invalidacion=None, previo=None):
    ahora = datetime.now(timezone.utc).isoformat()
    seguridad = ficha.get("seguridad") or {}
    dominios = deepcopy(politicas or politicas_por_dominio())
    reutilizados=set(controles_reutilizados or ())
    invalidaciones=deepcopy(motivos_invalidacion or {})
    pruebas={nombre:prueba for prueba in seguridad.get("pruebas") or []
             for control,nombre in preflight.CONTROLES if nombre==prueba.get("nombre")}
    trazabilidad_controles={}
    anterior=(previo or {}).get("trazabilidad_controles") or {}
    for control,nombres in DOMINIOS_CONTROL.items():
        if control=="licencias":
            licencia=ficha.get("licencia")
            resultado=licencias.revisar({"licencia":licencia}) if isinstance(licencia,str) and licencia.strip() else None
            veredicto=(resultado or {}).get("veredicto")
            prueba={"estado":veredicto,"detalle":(resultado or {}).get("razon")} if veredicto in ("aprobada","con_aviso","excluida") else None
        else:
            prueba=pruebas.get(dict(preflight.CONTROLES)[control])
        estados_concluyentes=("ok","aviso","bloqueado","aprobada","con_aviso","excluida") if control=="licencias" else ("ok","aviso","bloqueado")
        if control in reutilizados and control in anterior and (prueba or {}).get("estado") in estados_concluyentes:
            traza=deepcopy(anterior[control])
            traza.update(politicas={d:deepcopy(dominios[d]) for d in nombres},sha256_evidencia=seguridad.get("sha256_fuente"),
                         estado_resultado=(prueba or {}).get("estado"),estado_vigencia="vigente")
        else:
            traza={"politicas":{d:deepcopy(dominios[d]) for d in nombres},
                   "sha256_evidencia":seguridad.get("sha256_fuente"),"fecha_ejecucion":ahora,
                   "procedencia":"reutilizacion" if control in reutilizados else procedencia,
                   "estado_resultado":(prueba or {}).get("estado"),
                   "estado_vigencia":"vigente" if (prueba or {}).get("estado") in ("ok","aviso","bloqueado","aprobada","con_aviso","excluida") else "pendiente",
                   "motivo_invalidacion":invalidaciones.get(control)}
        trazabilidad_controles[control]=traza
    trazabilidad_dominio={}
    for dominio,politica_dominio in dominios.items():
        controles=[c for c,nombres in DOMINIOS_CONTROL.items() if dominio in nombres]
        if dominio=="licencias":
            traza_licencia=trazabilidad_controles["licencias"]
            trazabilidad_dominio[dominio]={"version":politica_dominio["version"],"huella_politica":politica_dominio["huella"],
                "sha256_evidencia":seguridad.get("sha256_fuente"),"fecha_ejecucion":traza_licencia.get("fecha_ejecucion"),
                "procedencia":traza_licencia.get("procedencia"),"estado_resultado":traza_licencia.get("estado_resultado"),
                "estado_vigencia":traza_licencia.get("estado_vigencia","pendiente"),
                "motivo_invalidacion":traza_licencia.get("motivo_invalidacion") or ("sin resultado verificable de licencia" if traza_licencia.get("estado_vigencia")!="vigente" else None)}
            continue
        trazas=[trazabilidad_controles[c] for c in controles]
        estados=[t.get("estado_vigencia") for t in trazas]
        fechas=[t.get("fecha_ejecucion",ahora) for t in trazas]
        procedencias={t.get("procedencia") for t in trazas}
        razones={c:trazabilidad_controles[c].get("motivo_invalidacion") for c in controles
                 if trazabilidad_controles[c].get("motivo_invalidacion")}
        trazabilidad_dominio[dominio]={"version":politica_dominio["version"],"huella_politica":politica_dominio["huella"],
            "sha256_evidencia":seguridad.get("sha256_fuente"),"fecha_ejecucion":max(fechas),
            "procedencia":next(iter(procedencias)) if len(procedencias)==1 else "reutilizacion_selectiva",
            "estado_vigencia":"vigente" if estados and all(x=="vigente" for x in estados) else "parcial",
            "motivo_invalidacion":razones or None}
    estado_global="vigente" if all(x["estado_vigencia"]=="vigente" for x in trazabilidad_dominio.values()) else "parcial"
    return {"repo":ficha["repo"], "commit":ficha.get("commit"),
            "sha256":seguridad.get("sha256_fuente"), "politica":firma,
            "politicas_dominio":dominios, "huellas_dominio":{k:v["huella"] for k,v in dominios.items()},
            "versiones_politica":{k:v["version"] for k,v in dominios.items()},
            "politicas_controles":politicas_por_control(dominios),
            "trazabilidad_controles":trazabilidad_controles,"trazabilidad_dominio":trazabilidad_dominio,
            "fecha":ahora, "fecha_ejecucion":ahora, "procedencia":procedencia,
            "estado_vigencia":estado_global, "motivo_invalidacion":invalidaciones or None,
            "requisitos":huella(requisitos), "ficha":deepcopy(ficha), "fila":deepcopy(fila)}

def analizar_reutilizacion(r, repo, commit, sha256, firma, requisitos, politicas=None):
    """Return reusable controls and explicit invalidation reasons per control.

    Legacy records without domain metadata remain reusable only when their
    original aggregate policy exactly matches the current aggregate policy.
    """
    actuales = politicas or politicas_por_dominio()
    actuales_control = politicas_por_control(actuales)
    ids = set(DOMINIOS_CONTROL)
    razones = {control:"sin registro" for control in ids}
    if firma != huella(actuales):
        return {"reutilizables":{}, "invalidaciones":{k:"huella de pol?tica actual inconsistente" for k in ids}}
    if not isinstance(r, dict) or not sha256 or not commit:
        return {"reutilizables":{}, "invalidaciones":razones}
    if (r.get("repo"), r.get("commit"), r.get("sha256"), r.get("requisitos")) != (
            repo, commit, sha256, huella(requisitos)):
        return {"reutilizables":{}, "invalidaciones":{k:"cambi? repositorio, commit, evidencia o requisitos" for k in ids}}
    try:
        fecha = datetime.fromisoformat(r.get("fecha") or r["fecha_ejecucion"])
        edad = datetime.now(timezone.utc) - fecha
    except (KeyError, ValueError, TypeError):
        return {"reutilizables":{}, "invalidaciones":{k:"fecha de ejecuci?n no verificable" for k in ids}}
    if not timedelta(0) <= edad <= VIGENCIA:
        return {"reutilizables":{}, "invalidaciones":{k:"evidencia vencida" for k in ids}}
    ficha = r.get("ficha") or {}
    seguridad = ficha.get("seguridad") or {}
    fila = r.get("fila") or {}
    if (ficha.get("repo"), ficha.get("commit"), seguridad.get("sha256_fuente")) != (repo, commit, sha256):
        return {"reutilizables":{}, "invalidaciones":{k:"la ficha no coincide con la evidencia fijada" for k in ids}}
    pruebas = seguridad.get("pruebas") or []
    por_nombre = {nombre:control for control,nombre in preflight.CONTROLES}
    por_control = {}
    for prueba in pruebas:
        control = por_nombre.get(prueba.get("nombre"))
        if not control or control in por_control:
            continue
        por_control[control] = prueba
    previas_control = r.get("politicas_controles")
    # Migration: old aggregate-only reports cannot prove selective validity.
    legado_vigente = not previas_control and r.get("politica") == huella(actuales)
    reutilizables = {}
    for control in ids:
        if control=="licencias":
            licencia=ficha.get("licencia")
            resultado=licencias.revisar({"licencia":licencia}) if isinstance(licencia,str) and licencia.strip() else None
            veredicto=(resultado or {}).get("veredicto")
            if veredicto not in ("aprobada","con_aviso","excluida"):
                razones[control]="no existe resultado verificable de licencia"
                continue
            prueba={"estado":veredicto}
        else:
            prueba = por_control.get(control)
        if not prueba:
            razones[control] = "no existe resultado individual"
            continue
        estados_concluyentes=("ok","aviso","bloqueado","aprobada","con_aviso","excluida") if control=="licencias" else ("ok","aviso","bloqueado")
        if prueba.get("estado") not in estados_concluyentes:
            razones[control] = "resultado pendiente o no concluyente"
            continue
        if previas_control:
            anterior = previas_control.get(control) or {}
            if anterior != actuales_control[control]:
                razones[control] = "cambi? la pol?tica del dominio: " + ", ".join(
                    d for d in DOMINIOS_CONTROL[control] if anterior.get(d) != actuales_control[control].get(d))
                continue
        elif not legado_vigente:
            razones[control] = "registro hist?rico sin huellas por dominio; migraci?n conservadora"
            continue
        reutilizables[control] = deepcopy(prueba)
        razones[control] = "pol?tica y evidencia vigentes"
    # A fully blocked result remains reusable only for controls that actually
    # produced a conclusive finding; no approval is inferred from it.
    return {"reutilizables":reutilizables, "invalidaciones":{k:v for k,v in razones.items() if k not in reutilizables}}


def reutilizable(r, repo, commit, sha256, firma, requisitos):
    resultado = analizar_reutilizacion(r, repo, commit, sha256, firma, requisitos)
    return len(resultado["reutilizables"]) == len(DOMINIOS_CONTROL)

def cobertura(p):
    """Count current catalogue entries, not cumulative retry events."""
    candidatos = {c["repo"]:c for c in p.get("candidatos") or [] if c.get("repo")}
    fuentes = {c["repo"]:c for c in p.get("proteccion_fuentes") or [] if c.get("repo")}
    nombres = set(fuentes) or set(candidatos)
    estado = p.get("estado_calificacion") or {}
    notas = estado.get("valoraciones") or {}
    commits = estado.get("commits") or {}
    def candidato(n):
        f = candidatos.get(n,{})
        esperado = commits.get(n) or fuentes.get(n,{}).get("commit")
        return f if not esperado or f.get("commit")==esperado else {}
    from .agentes.recomendacion import calificada
    def tiene_nota(n):
        if n in candidatos:
            return calificada(candidato(n))
        # Mientras se crean las fichas, solo cuentan notas de la versión investigada.
        commit = commits.get(n)
        if not commit or (fuentes[n].get("commit") or commit) != commit:
            return False
        return calificada({"calificacion":{"estado":"evaluada", **(notas.get(n) or {})}})
    calificados = sum(tiene_nota(n) for n in nombres)
    concluyentes = sum((candidato(n).get("seguridad") or {}).get("estado") in CONCLUYENTES for n in nombres)
    bloqueados = sum((candidato(n).get("seguridad") or {}).get("estado") == "bloqueado" for n in nombres)
    previos = p.get("auditoria_fuentes") or {}
    firma = politica() if previos else None
    vigentes = sum(reutilizable(previos.get(n),n,candidato(n).get("commit"),
                               (candidato(n).get("seguridad") or {}).get("sha256_fuente"),
                               firma,p.get("requisitos") or {}) for n in nombres)
    return {"total":len(nombres), "calificados":calificados, "concluyentes":concluyentes,
            "bloqueados":bloqueados, "sin_calificar":len(nombres)-calificados,
            "pendientes":len(nombres)-concluyentes, "vigentes":vigentes,
            "por_contrastar":len(nombres)-vigentes}

def metricas_por_control(p):
    """Independent, mutually exclusive states per control; no global percentage masks gaps."""
    nombres={c.get("repo") for c in (p.get("candidatos") or [])+ (p.get("proteccion_fuentes") or []) if c.get("repo")}
    registros=p.get("auditoria_fuentes") or {}
    salida={}
    for control in DOMINIOS_CONTROL:
        conteo={"vigente":0,"pendiente":0,"vencido":0,"bloqueado":0,"no_ejecutado":0}
        for repo in nombres:
            traza=((registros.get(repo) or {}).get("trazabilidad_controles") or {}).get(control)
            if not isinstance(traza,dict):
                conteo["no_ejecutado"]+=1
                continue
            resultado=traza.get("estado_resultado")
            if resultado=="bloqueado":
                conteo["bloqueado"]+=1
                continue
            try:
                fecha=datetime.fromisoformat(traza.get("fecha_ejecucion") or "")
                edad=datetime.now(timezone.utc)-fecha
            except (ValueError,TypeError):
                edad=VIGENCIA+timedelta(seconds=1)
            if edad>VIGENCIA or "vencida" in str(traza.get("motivo_invalidacion") or "").casefold():
                conteo["vencido"]+=1
            elif traza.get("estado_vigencia")=="vigente":
                conteo["vigente"]+=1
            elif resultado in ("pendiente",None):
                conteo["pendiente"]+=1
            else:
                conteo["no_ejecutado"]+=1
        salida[control]={"total":len(nombres),**conteo}
    return salida


def dictamen(p):
    """A deterministic summary, not a claim that an IA performed a review."""
    c = cobertura(p)
    total = c["total"]
    if not total:
        estado, mensaje = "pendiente", "Todavía no hay un catálogo con evidencias para contrastar."
    elif c["bloqueados"] == total:
        estado, mensaje = "bloqueado", "Todas las fuentes tienen un bloqueo de seguridad registrado."
    elif c["pendientes"] or c["sin_calificar"]:
        estado = "pendiente"
        mensaje = (f"He contrastado el registro: {c['calificados']} de {total} calificaciones y "
                   f"{c['concluyentes']} de {total} diagnósticos concluyentes. "
                   f"{c['sin_calificar']} sin calificar y {c['pendientes']} diagnósticos pendientes. "
                   f"Hay {c['vigentes']} diagnósticos con procedencia y vigencia comprobables en el registro; "
                   "revisa solo los pendientes o desactualizados. El resto no se considera aprobado por defecto.")
    elif c["por_contrastar"]:
        estado = "contrastar"
        mensaje = ("El catálogo tiene resultados concluyentes registrados, pero falta acreditar la vigencia "
                   f"de {c['por_contrastar']} diagnósticos. No se certifica una auditoría completa y vigente.")
    else:
        estado = "cobertura_completa"
        mensaje = ("He contrastado el registro: todas las fuentes del catálogo tienen calificación y "
                   "diagnóstico concluyente con procedencia y vigencia registradas. No hace falta repetir "
                   "la auditoría inicial sin un cambio de evidencia. La selección sigue sujeta a elegibilidad, "
                   "licencias, aprobación del plan y controles posteriores.")
    return {**c, "cobertura_por_control":metricas_por_control(p), "estado":estado, "origen":"controles", "mensaje":mensaje}


def _fuentes_revision(p):
    """Stable input identity for a user-requested evidence review."""
    candidatos = {c.get("repo"):c for c in p.get("candidatos") or [] if c.get("repo")}
    fuentes = {c.get("repo"):c for c in p.get("proteccion_fuentes") or [] if c.get("repo")}
    registros = p.get("auditoria_fuentes") or {}
    commits = (p.get("estado_calificacion") or {}).get("commits") or {}
    salida = []
    for repo in sorted(set(candidatos) | set(fuentes)):
        candidato = candidatos.get(repo) or {}
        fuente = fuentes.get(repo) or {}
        registro = registros.get(repo) or {}
        seguridad = candidato.get("seguridad") or (registro.get("ficha") or {}).get("seguridad") or {}
        salida.append({
            "repo":repo,
            "commit":commits.get(repo) or candidato.get("commit") or fuente.get("commit") or registro.get("commit"),
            "sha256":seguridad.get("sha256_fuente") or registro.get("sha256"),
        })
    return salida


def huella_revision(p, firma=None):
    """Fingerprint requirements, source revisions and local security policy."""
    return huella({
        "requisitos":p.get("requisitos") or {},
        "categoria":p.get("categoria"),
        "spari":bool(p.get("spari")),
        "trasplante":bool(p.get("trasplante")),
        "politica":firma or politica(),
        "fuentes":_fuentes_revision(p),
    })


def estado_revision(p, ahora=None):
    """Return the persisted review state, invalidating changed or expired reports."""
    revision = p.get("revision_evidencias") or {}
    estado = revision.get("estado")
    if estado not in ("en_curso", "interrumpida", "completada"):
        return "pendiente"
    if estado == "en_curso":
        return estado
    try:
        if revision.get("huella") != huella_revision(p):
            return "desactualizada"
    except (OSError, ValueError, TypeError):
        return "desactualizada"
    if estado == "completada":
        try:
            fecha = datetime.fromisoformat(revision["completada_en"])
            edad = (ahora or datetime.now(timezone.utc)) - fecha
        except (KeyError, ValueError, TypeError):
            return "desactualizada"
        if not timedelta(0) <= edad <= VIGENCIA:
            return "desactualizada"
    return estado


def _uso_snapshot(uso):
    uso = uso or {}
    return {
        "entrada":int(uso.get("entrada") or 0),
        "salida":int(uso.get("salida") or 0),
        "llamadas":int(uso.get("llamadas") or 0),
        "por_tarea":deepcopy(uso.get("por_tarea") or {}),
    }


def _delta_uso(inicial, final):
    inicial = inicial or {}
    final = _uso_snapshot(final)
    claves = ("entrada", "salida", "llamadas")
    delta = {k:max(0, int(final.get(k, 0))-int(inicial.get(k, 0))) for k in claves}
    tareas = {}
    antes = inicial.get("por_tarea") or {}
    despues = final.get("por_tarea") or {}
    for nombre in sorted(set(antes) | set(despues)):
        a, b = antes.get(nombre) or {}, despues.get(nombre) or {}
        fila = {k:max(0, int(b.get(k, 0))-int(a.get(k, 0))) for k in claves}
        if any(fila.values()):
            tareas[nombre] = fila
    return {**delta, "tokens":delta["entrada"]+delta["salida"], "por_tarea":tareas}


def nueva_revision(p, repetir=False):
    """Create a durable one-shot review checkpoint before launching any work."""
    from uuid import uuid4
    return {
        "version":1,
        "id":uuid4().hex,
        "estado":"en_curso",
        "tipo":"auditoria_completa" if repetir else "reanudacion_selectiva",
        "huella":huella_revision(p),
        "iniciada_en":datetime.now(timezone.utc).isoformat(),
        "completada_en":None,
        "dictamen_inicial":deepcopy(dictamen(p)),
        "consumo_inicial":_uso_snapshot(p.get("uso")),
        "informe":None,
    }


def informe_revision(p, revision, error=None):
    """Build a compact, deterministic and persistent review report from stored data."""
    cierre = dictamen(p)
    requisitos_huella = huella(p.get("requisitos") or {})
    candidatos = {c.get("repo"):c for c in p.get("candidatos") or [] if c.get("repo")}
    fuentes = {c.get("repo"):c for c in p.get("proteccion_fuentes") or [] if c.get("repo")}
    registros = p.get("auditoria_fuentes") or {}
    commits = (p.get("estado_calificacion") or {}).get("commits") or {}
    actuales = []
    for repo in sorted(set(candidatos) | set(fuentes)):
        registro = registros.get(repo) or {}
        esperado = commits.get(repo) or (candidatos.get(repo) or {}).get("commit") or (fuentes.get(repo) or {}).get("commit")
        if (registro.get("repo") == repo and registro.get("requisitos") == requisitos_huella
                and registro.get("commit") and (not esperado or registro.get("commit") == esperado)
                and isinstance(registro.get("fila"), dict)):
            actuales.append(registro)
    reutilizados = sum(bool(r["fila"].get("reutilizado")) for r in actuales)
    revisados = len(actuales)-reutilizados
    sin_registro = max(0, cierre["total"]-len(actuales))
    consumo = _delta_uso(revision.get("consumo_inicial"), p.get("uso"))
    if cierre["bloqueados"]:
        veredicto = "Revisión completada con bloqueos de seguridad"
    elif cierre["sin_calificar"] or cierre["pendientes"] or cierre["por_contrastar"]:
        veredicto = "Revisión completada con pendientes"
    else:
        veredicto = "Evidencia inicial contrastada"
    partes = [f"La revisión terminó sobre {cierre['total']} fuentes: se recuperaron {reutilizados} diagnósticos registrados y se revisaron {revisados} fuentes."]
    if cierre["sin_calificar"]:
        partes.append(f"Quedan {cierre['sin_calificar']} fuentes sin calificación; no se les asigna una valoración por defecto.")
    if cierre["pendientes"]:
        partes.append(f"Quedan {cierre['pendientes']} diagnósticos pendientes o no concluyentes.")
    if cierre["bloqueados"]:
        partes.append(f"Se conservan {cierre['bloqueados']} bloqueos de seguridad; no se consideran aprobados ni reutilizables.")
    if sin_registro:
        partes.append(f"Falta el registro completo de {sin_registro} fuentes.")
    if not (cierre["sin_calificar"] or cierre["pendientes"] or cierre["por_contrastar"] or cierre["bloqueados"]):
        partes.append("La cobertura de la revisión inicial tiene calificación y diagnóstico concluyente con procedencia vigente.")
    partes.append("Este informe describe evidencias de las fuentes; no certifica el funcionamiento de la aplicación ni autoriza instalación o construcción.")
    return {
        "version":1,
        "estado":"interrumpida" if error else "completada",
        "veredicto":veredicto,
        "conclusion":" ".join(partes),
        "fecha":datetime.now(timezone.utc).isoformat(),
        "cobertura":{k:cierre[k] for k in ("total","calificados","sin_calificar","concluyentes","pendientes","bloqueados","vigentes","por_contrastar")},
        "cobertura_por_control":metricas_por_control(p),
        "fuentes_reutilizadas":reutilizados,
        "fuentes_revisadas":revisados,
        "fuentes_sin_checkpoint":sin_registro,
        "consumo":consumo,
        "contraste":cierre["mensaje"],
        "motivo_interrupcion":error,
        "nota":"El cierre de esta revisión no equivale a cobertura completa. Las etapas de plan, construcción y pruebas mantienen sus propios controles.",
    }


def cierre_verificador(p):
    """Informe sin inferencia. La consulta de contraste se reserva para Eliges."""
    revision = nueva_revision(p)
    informe = informe_revision(p, revision)
    resultado={**revision, "tipo":"verificador", "estado":"completada",
            "completada_en":informe["fecha"], "informe":informe}
    resultado["vigente"]=estado_revision({**p,"revision_evidencias":resultado})=="completada"
    return resultado


def vista_revision(p):
    """Public projection of the saved report, without local evidence payloads."""
    revision = p.get("revision_evidencias")
    if not isinstance(revision, dict):
        return None
    salida = {k:deepcopy(revision.get(k)) for k in ("id", "tipo", "iniciada_en", "completada_en", "informe")}
    salida["estado"] = estado_revision(p)
    salida["vigente"] = revision.get("vigente") is True and salida["estado"] == "completada"
    if salida["estado"] == "desactualizada":
        salida["motivo"] = "Cambió la huella de requisitos, fuentes o política, o venció la vigencia de la revisión anterior."
    elif salida["estado"] == "interrumpida":
        salida["motivo"] = "La revisión se interrumpió; puede recuperarse desde los checkpoints guardados."
    return salida


def cierre_tecnico_completado(p):
    """Single backend contract mirrored by the Eliges frontend close predicate."""
    revision=vista_revision(p)
    informe=(revision or {}).get("informe") or {}
    return bool(
        p.get("status")=="esperando_aprobacion"
        and revision
        and revision.get("estado")=="completada"
        and revision.get("vigente") is True
        and isinstance(revision.get("completada_en"),str)
        and revision.get("completada_en")
        and informe.get("estado")=="completada"
        and isinstance(informe.get("fecha"),str)
        and informe.get("fecha")
    )
