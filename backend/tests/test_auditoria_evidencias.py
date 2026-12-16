"""Controlled regression for evidence-based audit; no network or paid inference."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="om-audit-") as tmp:
    os.environ.update(OPENFORGE_LOCAL="1", OPENFORGE_DATA=str(Path(tmp)/"db.json"),
                      SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="")
    from app import informe_ejecucion as inf
    from app.agentes import evaluador as ev, calificacion as cal
    from app.validacion import preflight as pf
    from app import ia, store, auditoria_evidencias as audit
    from copy import deepcopy
    sha = "a" * 40
    rows = [{"repo":f"fixture/r{i}", "rama":"main", "commit":sha,
             "licencia":"MIT", "pertinente":True} for i in range(42)]
    state = cal.nuevo_estado()
    state.update(finalizada=True, motivo="Fixture")
    for row in rows[:9]:
        state["commits"][row["repo"]] = sha
        state["valoraciones"][row["repo"]] = cal.Valoracion(
            puntos=60, cobertura="Parcial", calidad_arquitectura="Modular",
            reutilizacion="Referencia", esfuerzo_adaptacion="Medio",
            compatibilidad="Web", licencias="MIT", priorizar=False).model_dump()
    calls = []
    second = False
    async def scan(data, progreso=None, **kwargs):
        idx = int(data.decode().split("r")[-1])
        calls.append(idx)
        tests = [{"nombre":n, "estado":"pendiente" if idx>=14 and not second and k=="trivy" else
                  "bloqueado" if idx in (12,13) and k=="antivirus" else
                  "aviso" if idx<12 and k=="guarddog" else "ok",
                  "detalle":"fixture"} for k,n in pf.CONTROLES]
        if progreso:
            for (k,_),r in zip(pf.CONTROLES,tests):
                await progreso(k,r["estado"],r)
        return {"estado":pf.estado_controles(tests), "pruebas":tests,
                "autenticacion":{}, "stack":["Vite"]}
    async def run():
        global second
        registros={}
        async def guardar(r):
            registros[r["repo"]]=r
        async def progreso(_):
            pass
        with patch.object(ev.github,"archivo_json",AsyncMock(return_value={})), \
             patch.object(ev.github,"descargar",AsyncMock(side_effect=lambda r,s:r.encode())), \
             patch.object(pf,"archivo",side_effect=scan), \
             patch.object(ia,"estructurado",AsyncMock(side_effect=AssertionError("No IA"))):
            result=await ev.evaluar(rows,{}, {},usar_modelo=False,estado_calificacion=state,
                                    progreso=progreso,guardar_diagnostico=guardar)
            assert len(calls)==42
            counts=[c["seguridad"]["estado"] for c in result["candidatos"]]
            assert counts.count("pendiente")==28 and counts.count("bloqueado")==2 and counts.count("con_avisos")==12
            p={"status":"esperando_aprobacion","requisitos_confirmados":True,
               "requisitos":{}, "candidatos":result["candidatos"],"events":[],
               "proteccion_fuentes":rows,"estado_calificacion":state,"uso":ia.uso_nuevo()}
            assert inf.disponible(p), "Informe inaccesible en Eliges"
            p.update(id="fixture-audit",auditoria_fuentes=registros)
            await store.put_project(p)
            store.load()
            p=store.get_project("fixture-audit")
            d=audit.dictamen(p)
            assert (d["total"],d["calificados"],d["concluyentes"],d["vigentes"])==(42,9,14,14),d
            assert set(d["cobertura_por_control"])=={"manifiesto","antivirus","semgrep","trivy","guarddog","openssf","licencias"}
            assert all(sum(v[k] for k in ("vigente","pendiente","vencido","bloqueado","no_ejecutado"))==42
                       for v in d["cobertura_por_control"].values())
            sin_nota=deepcopy(p)
            fila=next(c for c in sin_nota["candidatos"] if c["repo"]=="fixture/r0")
            fila["calificacion"].pop("puntos")
            assert audit.cobertura(sin_nota)["calificados"]==8
            fila["calificacion"]["puntos"]=0
            assert audit.cobertura(sin_nota)["calificados"]==9
            assert inf.crear(p)["estado"]=="en_curso"
            original=deepcopy(p["auditoria_fuentes"])
            r=original["fixture/r0"]
            assert audit.reutilizable(r,r["repo"],r["commit"],r["sha256"],r["politica"],{})
            # A supply-chain policy change invalidates only its dependent controls.
            policies=deepcopy(r["politicas_dominio"])
            policies["cadena_suministro"]={"version":policies["cadena_suministro"]["version"]+1,"huella":audit.huella({"test":"new supply-chain rule"})}
            selective=audit.analizar_reutilizacion(r,r["repo"],r["commit"],r["sha256"],audit.huella(policies),{},politicas=policies)
            assert set(selective["reutilizables"])=={"manifiesto","antivirus","semgrep","licencias"},selective
            assert set(selective["invalidaciones"])=={"trivy","guarddog","openssf"},selective
            policies=deepcopy(r["politicas_dominio"])
            policies["preflight"]={"version":policies["preflight"]["version"]+1,"huella":audit.huella({"test":"new preflight rule"})}
            selective=audit.analizar_reutilizacion(r,r["repo"],r["commit"],r["sha256"],audit.huella(policies),{},politicas=policies)
            assert set(selective["reutilizables"])=={"guarddog","openssf","licencias"},selective
            assert set(selective["invalidaciones"])=={"manifiesto","antivirus","semgrep","trivy"},selective
            assert not audit.reutilizable(r,r["repo"],"b"*40,r["sha256"],r["politica"],{})
            assert not audit.reutilizable(r,r["repo"],r["commit"],"b"*64,r["politica"],{})
            assert not audit.reutilizable(r,r["repo"],r["commit"],r["sha256"],"other",{})
            assert not audit.reutilizable(r,r["repo"],r["commit"],r["sha256"],r["politica"],{"changed":True})
            expired={**r,"fecha":"2020-01-01T00:00:00+00:00"}
            assert not audit.reutilizable(expired,r["repo"],r["commit"],r["sha256"],r["politica"],{})
            calls.clear()
            second=True
            result=await ev.evaluar(rows,{}, {},usar_modelo=False,estado_calificacion=state,
                         progreso=progreso,guardar_diagnostico=guardar,diagnosticos_previos=original)
            assert len(calls)==28 and set(calls)==set(range(14,42)),calls
            assert registros["fixture/r0"]["fecha"]==r["fecha"]
            assert sum(c["seguridad"]["estado"]=="bloqueado" for c in result["candidatos"])==2
            assert all(c["seguridad"]["estado"]!="pendiente" for c in result["candidatos"])
            assert sum(x["fila"].get("reutilizado",False) for x in registros.values())==14
            p.update(candidatos=result["candidatos"],auditoria_fuentes=registros)
            assert audit.dictamen(p)["concluyentes"]==42
            assert audit.dictamen(p)["estado"]=="pendiente" # 33 ungraded, no invented approval.
    asyncio.run(run())
    print("PASS fixture 42/9/14: report, persisted evidence, 14 reused/28 rescanned, no IA, invalidation and blocks")
