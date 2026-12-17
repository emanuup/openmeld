"""Per-domain policy invalidation and selective scanner execution regression."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="om-selective-") as tmp:
    os.environ.update(OPENFORGE_LOCAL="1", OPENFORGE_DATA=str(Path(tmp)/"db.json"),
                      SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="")
    from app import auditoria_evidencias as audit
    from app.agentes import evaluador
    from app.validacion import preflight as pf, cadena_suministro, fuentes_docker

    def check(name, state="ok"):
        return pf._prueba(name, state, "fixture")

    async def run():
        current=audit.politicas_por_dominio()
        repo="fixture/selective"
        digest="a"*64
        commit="b"*40
        ficha={"repo":repo,"commit":commit,"licencia":"MIT","licencia_veredicto":"aprobada",
            "seguridad":{"estado":"sin_hallazgos","sha256_fuente":digest,
            "pruebas":[check(name) for _,name in pf.CONTROLES]}}
        fila={"repo":repo,"estado":"sin_hallazgos","controles":[{"id":i,"nombre":n,"estado":"ok"} for i,n in pf.CONTROLES]}
        record=audit.registrar(ficha,fila,audit.huella(current),{})
        changed={**current,"cadena_suministro":{**current["cadena_suministro"],"version":current["cadena_suministro"]["version"]+1}}
        changed["cadena_suministro"]["huella"]=audit.huella({"new":"supply policy"})
        decision=audit.analizar_reutilizacion(record,repo,commit,digest,audit.huella(changed),{},politicas=changed)
        assert set(decision["reutilizables"])=={"manifiesto","antivirus","semgrep","licencias"}
        assert set(decision["invalidaciones"])=={"trivy","guarddog","openssf"}
        assert record["politicas_controles"]["guarddog"]["cadena_suministro"]==current["cadena_suministro"]
        assert set(record["trazabilidad_dominio"])=={"preflight","docker","cadena_suministro","licencias","antivirus","semgrep","trivy"}
        assert all(x["estado_vigencia"]=="vigente" for x in record["trazabilidad_dominio"].values())
        # A semantic Semgrep engine/config identity change invalidates only Semgrep.
        changed_semgrep={**current,"semgrep":{**current["semgrep"],"version":current["semgrep"]["version"]+1,
            "huella":audit.huella({"semgrep":"new engine or effective rules"})}}
        semgrep_decision=audit.analizar_reutilizacion(record,repo,commit,digest,audit.huella(changed_semgrep),{},politicas=changed_semgrep)
        assert "semgrep" in semgrep_decision["invalidaciones"]
        assert "trivy" in semgrep_decision["reutilizables"] and "antivirus" in semgrep_decision["reutilizables"]
        changed_trivy={**current,"trivy":{**current["trivy"],"motor":{**current["trivy"]["motor"],"version":"Trivy v99"},
            "huella":audit.huella({"trivy":"new engine or database revision"})}}
        trivy_decision=audit.analizar_reutilizacion(record,repo,commit,digest,audit.huella(changed_trivy),{},politicas=changed_trivy)
        assert "trivy" in trivy_decision["invalidaciones"]
        assert "semgrep" in trivy_decision["reutilizables"] and "antivirus" in trivy_decision["reutilizables"]
        changed_db={**current,"trivy":{**current["trivy"],"base_datos":{**current["trivy"]["base_datos"],"UpdatedAt":"2026-12-17T00:00:00Z"},
            "huella":audit.huella({"trivy_db":"new update date"})}}
        db_decision=audit.analizar_reutilizacion(record,repo,commit,digest,audit.huella(changed_db),{},politicas=changed_db)
        assert "trivy" in db_decision["invalidaciones"]
        assert "semgrep" in db_decision["reutilizables"] and "antivirus" in db_decision["reutilizables"]
        assert record["trazabilidad_dominio"]["cadena_suministro"]["sha256_evidencia"]==digest
        no_license={k:v for k,v in ficha.items() if k not in ("licencia","licencia_veredicto")}
        pending_license=audit.registrar(no_license,fila,audit.huella(current),{})
        assert pending_license["trazabilidad_controles"]["licencias"]["estado_vigencia"]=="pendiente"
        assert pending_license["trazabilidad_dominio"]["licencias"]["estado_vigencia"]=="pendiente"
        forced_license_reuse=audit.registrar(no_license,fila,audit.huella(current),{},
            controles_reutilizados=["licencias"],previo=record)
        assert forced_license_reuse["trazabilidad_controles"]["licencias"]["estado_vigencia"]=="pendiente"
        metrics=audit.metricas_por_control({"candidatos":[ficha],"auditoria_fuentes":{repo:record}})
        assert metrics["licencias"]["vigente"]==1 and metrics["semgrep"]["vigente"]==1
        expired_record=__import__("copy").deepcopy(record)
        expired_record["trazabilidad_controles"]["semgrep"]["fecha_ejecucion"]="2020-01-01T00:00:00+00:00"
        expired_metrics=audit.metricas_por_control({"candidatos":[ficha],"auditoria_fuentes":{repo:expired_record}})
        assert expired_metrics["semgrep"]["vencido"]==1
        partial_metrics=audit.metricas_por_control({"candidatos":[ficha],"auditoria_fuentes":{repo:{"trazabilidad_controles":{}}}})
        assert partial_metrics["semgrep"]["no_ejecutado"]==1
        blocked_record=__import__("copy").deepcopy(record)
        blocked_record["trazabilidad_controles"]["openssf"]["estado_resultado"]="bloqueado"
        blocked_metrics=audit.metricas_por_control({"candidatos":[ficha],"auditoria_fuentes":{repo:blocked_record}})
        assert blocked_metrics["openssf"]["bloqueado"]==1
        pending_metrics=audit.metricas_por_control({"candidatos":[ficha],"auditoria_fuentes":{repo:pending_license}})
        assert pending_metrics["licencias"]["pendiente"]==1
        selective_record=audit.registrar(ficha,fila,audit.huella(changed),{},procedencia="revalidacion_selectiva",controles_reutilizados=["manifiesto","antivirus","semgrep","licencias"],
            motivos_invalidacion=decision["invalidaciones"],previo=record)
        assert selective_record["trazabilidad_controles"]["antivirus"]["fecha_ejecucion"]==record["trazabilidad_controles"]["antivirus"]["fecha_ejecucion"]
        assert selective_record["trazabilidad_controles"]["guarddog"]["motivo_invalidacion"]==decision["invalidaciones"]["guarddog"]
        assert selective_record["trazabilidad_dominio"]["cadena_suministro"]["estado_vigencia"]=="vigente"
        assert selective_record["trazabilidad_dominio"]["preflight"]["procedencia"]=="reutilizacion_selectiva"

        with tempfile.TemporaryDirectory(prefix="om-selective-repo-") as source:
            root=Path(source)
            (root/"package.json").write_text('{"name":"fixture","version":"1.0.0"}',encoding="utf-8")
            previous={"manifiesto":check("Manifiesto npm"),"antivirus":check("Antivirus"),
                      "semgrep":check("Semgrep"),"trivy":check("Trivy"),
                      "guarddog":check("GuardDog"),"openssf":check("OpenSSF Malicious Packages")}
            antivirus=AsyncMock(return_value=check("Antivirus"))
            semgrep=AsyncMock(return_value=check("Semgrep"))
            trivy=AsyncMock(return_value=check("Trivy"))
            guarddog=AsyncMock(return_value=check("GuardDog"))
            openssf=AsyncMock(return_value=check("OpenSSF Malicious Packages"))
            with patch.object(pf,"manifiesto",return_value=check("Manifiesto npm")), \
                 patch.object(pf,"antivirus",antivirus), patch.object(pf,"semgrep",semgrep), \
                 patch.object(pf,"trivy",trivy), patch.object(cadena_suministro,"guarddog",guarddog), \
                 patch.object(cadena_suministro,"openssf",openssf):
                report=await pf.revisar(root,controles_a_ejecutar={"guarddog"},pruebas_previas=previous)
            assert report["estado"]=="sin_hallazgos",report
            guarddog.assert_awaited_once()
            antivirus.assert_not_awaited(); semgrep.assert_not_awaited(); trivy.assert_not_awaited(); openssf.assert_not_awaited()

        # The non-npm/Docker source route must obey the same selective contract.
        with tempfile.TemporaryDirectory(prefix="om-selective-docker-") as source:
            root=Path(source)
            (root/"pyproject.toml").write_text("[project]\nname='fixture'\nversion='1.0'\n",encoding="utf-8")
            (root/"main.py").write_text("print('fixture')\n",encoding="utf-8")
            antivirus=AsyncMock(return_value=check("Antivirus")); semgrep=AsyncMock(return_value=check("Semgrep"))
            inventario=AsyncMock(return_value=(check("Trivy"),{"pkg:pypi/fixture@1.0"}))
            guarddog=AsyncMock(return_value=check("GuardDog")); osv=AsyncMock(return_value=set())
            previas={"manifiesto":check("Manifiesto de fuente"),"antivirus":check("Antivirus"),
                     "semgrep":check("Semgrep"),"trivy":check("Trivy"),
                     "guarddog":check("GuardDog"),"openssf":check("OpenSSF Malicious Packages")}
            with patch.object(fuentes_docker,"manifiesto",return_value=check("Manifiesto de fuente")), \
                 patch.object(pf,"antivirus",antivirus),patch.object(pf,"semgrep",semgrep), \
                 patch.object(fuentes_docker,"inventario",inventario),patch.object(cadena_suministro,"guarddog",guarddog), \
                 patch.object(fuentes_docker,"osv_purls",osv):
                report=await fuentes_docker.revisar(root,controles_a_ejecutar={"guarddog"},pruebas_previas=previas)
            assert report["estado"]=="sin_hallazgos",report
            guarddog.assert_awaited_once()
            antivirus.assert_not_awaited();semgrep.assert_not_awaited();inventario.assert_not_awaited();osv.assert_not_awaited()
        # A completed qualification must not trigger a second IA call, and only
        # the 15 assessed candidates are inspected (not all 42 discoveries).
        candidates=[]; valoraciones={}; commits={}
        for i in range(42):
            name=f"fixture/repo-{i}"
            commit=(f"{i+1:040x}")[-40:]
            rated=i<15
            candidates.append({"repo":name,"rama":"main","commit":commit,"licencia":"MIT",
                "pertinente":i<5,"url":f"https://github.com/{name}","bloqueo_seleccion":"MAL-2025-1" if i==41 else None,"seguridad":
                ({"estado":"bloqueado","sha256_fuente":"c"*64,"pruebas":[{"nombre":"OpenSSF Malicious Packages","estado":"bloqueado","detalle":"MAL-2025-1","malware_confirmado":True}]} if i==41 else {"estado":"pendiente","pruebas":[{"nombre":"Manifiesto npm","estado":"pendiente","detalle":"old"}]})})
            if rated:
                commits[name]=commit
                valoraciones[name]={"puntos":80-i,"cobertura":"fixture","calidad_arquitectura":"fixture",
                    "reutilizacion":"fixture","esfuerzo_adaptacion":"fixture","compatibilidad":"fixture",
                    "licencias":"MIT","priorizar":False,"referencias":[]}
        state={"finalizada":True,"commits":commits,"valoraciones":valoraciones,"evidencias":{}}
        checks=[check(name,"aviso" if ident=="guarddog" else "ok") for ident,name in pf.CONTROLES]
        scan=AsyncMock(return_value={"estado":"con_avisos","pruebas":checks,"autenticacion":{},"stack":[]})
        grade=AsyncMock(side_effect=AssertionError("unexpected IA qualification"))
        saved=[]
        async def save(record):saved.append(record)
        with patch.object(evaluador.github,"archivo_json",AsyncMock(return_value={})), \
             patch.object(evaluador.github,"descargar",AsyncMock(return_value=b"fixture archive")), \
             patch.object(evaluador.preflight,"archivo",scan), \
             patch.object(evaluador.calificacion,"calificar",grade):
            result=await evaluador.evaluar(candidates,{}, {},usar_modelo=False,estado_calificacion=state,
                diagnosticos_previos={},guardar_diagnostico=save)
        assert scan.await_count==15,scan.await_count
        grade.assert_not_awaited()
        assert len(saved)==15
        blocked=next(c for c in result["candidatos"] if c["repo"]=="fixture/repo-41")
        assert blocked["seguridad"]["estado"]=="bloqueado"
        assert blocked["seguridad"]["pruebas"][0]["detalle"]=="MAL-2025-1"
        assert blocked.get("bloqueo_seleccion")
        unselected=next(c for c in result["candidatos"] if c["repo"]=="fixture/repo-20")
        assert unselected["seguridad"]["pruebas"][0]["detalle"]=="old"
        rescanned=next(c for c in result["candidatos"] if c["repo"]=="fixture/repo-0")
        assert rescanned["seguridad"]["pruebas"][0]["detalle"]=="fixture"
        assert rescanned["diagnosticos_historicos"][0]["seguridad"]["pruebas"][0]["detalle"]=="old"
        print("PASS domain fingerprints, traceability, selective npm/Docker scans, 15/42 shortlist, preserved old diagnostics/blockers, and no IA calls")

    asyncio.run(run())

