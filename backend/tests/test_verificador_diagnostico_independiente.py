"""The Verifier diagnoses useful assessed sources independently of IA priority.
No paid inference, external downloads, or execution of candidate code.
"""
import asyncio
import json
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="om-diagnostico-") as temp:
    os.environ.update(OPENFORGE_LOCAL="1",OPENFORGE_DATA=str(Path(temp)/"db.json"),
                      SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from fastapi.testclient import TestClient
    from app import ia,store,orquestador
    from app.main import app
    from app.agentes import evaluador as ev,calificacion as cal
    from app.validacion import preflight as pf

    sha="a"*40
    sid="sesion_diagnostico_fixture_0001"
    def cand(name,license="MIT",pertinente=True,evidence=True):
        repo="fixture/"+name
        return {"repo":repo,"rama":"main","commit":sha,"licencia":license,
                "descripcion":"Reservas","pertinente":pertinente,"investigacion_autonoma":True,
                "evidencia_inspeccion":[{"repo":repo,"commit":sha,"id":"E"+name,"ruta":"src/App.js","desde":1,"hasta":4}] if evidence else []}
    rows=[cand("mit"),cand("unknown","NOASSERTION"),cand("risk"),cand("pending"),
          cand("no-evidence",evidence=False),cand("ungraded"),cand("irrelevant",pertinente=False)]
    state=cal.nuevo_estado()
    for f in rows:
        if f["repo"]=="fixture/ungraded":continue
        v=cal.Valoracion(puntos=62,cobertura="Parcial",calidad_arquitectura="Modular",
                         reutilizacion="Referencia",esfuerzo_adaptacion="Medio",
                         compatibilidad="Web",licencias="Revisión preliminar",priorizar=False)
        state["valoraciones"][f["repo"]]=v.model_dump()
        state["commits"][f["repo"]]=sha
    state.update(finalizada=True,motivo="Alternativas parciales; ninguna priorizada.")
    scans=[]
    async def scan(data,progreso=None,**_kwargs):
        name=data.decode().split("/")[-1]
        scans.append(name)
        tests=[]
        for ident,n in pf.CONTROLES:
            st="bloqueado" if name=="risk" and ident=="semgrep" else "pendiente" if name=="pending" and ident=="trivy" else "ok"
            test={"nombre":n,"estado":st,"detalle":"fixture"}
            tests.append(test)
            if progreso:await progreso(ident,st,test)
        return {"estado":pf.estado_controles(tests),"pruebas":tests,"autenticacion":{"sso":"indicios","api":"no_detectado","evidencia_sso":["package.json: next-auth"],"evidencia_api":[]},"stack":["Vite"]}
    async def main():
        snapshots=[]
        async def progress(s):snapshots.append(s)
        with patch.object(ev.github,"archivo_json",AsyncMock(return_value={"scripts":{"build":"vite build"},"dependencies":{"vite":"1"}})),patch.object(ev.github,"descargar",AsyncMock(side_effect=lambda r,sha:r.encode())),patch.object(pf,"archivo",side_effect=scan),patch.object(ia,"estructurado",AsyncMock(side_effect=AssertionError("No inference allowed"))):
            r=await ev.evaluar(rows,{"stack_requerido":["Vite"]},{},progreso=progress,usar_modelo=False,estado_calificacion=state,spari=True)
        by={f["repo"]:f for f in r["candidatos"]}
        assert len(scans)==len(rows) and set(scans)=={r["repo"].split("/")[-1] for r in rows}
        assert r["recomendado"]=="fixture/mit"
        assert "no la priorizó" in r["por_que"]
        assert by["fixture/mit"]["sugerida"] and not by["fixture/mit"]["calificacion"]["priorizar"]
        assert by["fixture/unknown"]["seguridad"]["estado"]=="sin_hallazgos"
        assert by["fixture/unknown"]["excluido"] and by["fixture/unknown"]["sugerida"]  # licencia por resolver: sugerible, no reutilizable
        assert not by["fixture/risk"]["excluido"] and by["fixture/risk"]["sugerida"]  # hallazgo estatico: advertencia, no bloqueo de seleccion  # hallazgo estatico: advertencia, no bloqueo de seleccion
        assert not by["fixture/pending"]["sugerida"] and not by["fixture/no-evidence"]["sugerida"]
        assert not by["fixture/ungraded"]["sugerida"] and not by["fixture/irrelevant"]["sugerida"]
        assert snapshots[-1]["sugeridas"]==3 and len(snapshots[-1]["repositorios"])==len(rows)
        assert by["fixture/ungraded"]["seguridad"]["estado"]=="sin_hallazgos"
        assert by["fixture/irrelevant"]["seguridad"]["estado"]=="sin_hallazgos"
        # Old project with completed grades, no previous scans and no retry flag.
        old=[{**f,"calificacion":{"estado":"evaluada",**state["valoraciones"][f["repo"]]},
              "seguridad":{"estado":"pendiente","pruebas":[]},"sugerida":False}
             for f in rows if f["repo"] in state["valoraciones"]]
        p={"id":"fixture-diagnostico","status":"esperando_aprobacion","descripcion":"fixture",
           "categoria":"general","requisitos":{},"events":[],"uso":ia.uso_nuevo(),
           "conexion":{"sesion":sid},"proteccion_fuentes":rows,"candidatos":old,
           "estado_calificacion":state,"proteccion_reintento":False}
        assert ev.diagnostico_pendiente(p)
        assert ev.diagnostico_repetible(p)
        assert not ev.diagnostico_repetible({**p,"estado_calificacion":{"finalizada":False}})
        assert not ev.diagnostico_repetible({**p,"plan_integracion":{"aprobado":True}})
        assert not ev.diagnostico_repetible({**p,"status":"trabajando"})
        assert not ev.diagnostico_pendiente({**p,"plan_integracion":{"aprobado":True}})
        assert not ev.diagnostico_pendiente({**p,"status":"trabajando"})
        p["requisitos_confirmados"]=True
        await store.put_project(p)
    asyncio.run(main())
    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
        path="/api/projects/fixture-diagnostico"
        assert client.get(path).json()["proteccion_reintento"] is True
        with patch.object(orquestador,"validar_informe_guardado",AsyncMock()) as retry:
            assert client.post(path+"/protection/retry",headers={"X-Sesion":"sesion_ajena_00000000001"}).status_code==404
            assert client.post(path+"/protection/retry",headers={"X-Sesion":sid}).status_code==200
            assert client.post(path+"/protection/retry",headers={"X-Sesion":sid}).status_code==409
            retry.assert_awaited_once_with("fixture-diagnostico")
        # With no persisted Eliges report, exactly one review action is offered.
        completed=store.get_project("fixture-diagnostico")
        for c in completed["candidatos"]:
            c["seguridad"]={"estado":"sin_hallazgos","pruebas":[{"nombre":"fixture","estado":"ok","detalle":"previous scan"}]}
        asyncio.run(store.update("fixture-diagnostico",status="esperando_aprobacion",proteccion_reintento=False,
                                 revision_evidencias=None,candidatos=completed["candidatos"],
                                 seleccion=["fixture/mit","fixture/risk"],requisitos={"stack_requerido":["Vite"]}))
        before=client.get(path).json()
        assert before["proteccion_reintento"] is True
        assert before["proteccion_repetible"] is False
        with patch.object(orquestador,"validar_informe_guardado",AsyncMock()) as retry:
            assert client.post(path+"/protection/retry",headers={"X-Sesion":sid}).status_code==200
            retry.assert_awaited_once_with("fixture-diagnostico")
            assert client.post(path+"/protection/retry?repetir=true",headers={"X-Sesion":sid}).status_code==409
        # A completed report suppresses the one-shot action even if the live
        # catalogue still has ungraded or unverified sources.
        from app import auditoria_evidencias as audit
        proyecto=store.get_project("fixture-diagnostico")
        revision=audit.nueva_revision(proyecto)
        revision["estado"]="completada"
        revision["completada_en"]=audit.datetime.now(audit.timezone.utc).isoformat()
        revision["huella"]=audit.huella_revision(proyecto)
        revision["informe"]=audit.informe_revision(proyecto,revision)
        asyncio.run(store.update("fixture-diagnostico",status="esperando_aprobacion",revision_evidencias=revision,proteccion_reintento=True))
        saved=client.get(path).json()
        assert saved["revision_evidencias"]["estado"]=="completada"
        assert saved["revision_evidencias"]["informe"]["veredicto"]
        assert saved["proteccion_reintento"] is True
        assert saved["proteccion_repetible"] is False
        # A legacy saved report without an AI comparison gets one compact
        # validation-only action; the source scanner/orchestrator is not run.
        with patch.object(orquestador,"validar_informe_guardado",AsyncMock()) as validar, \
             patch.object(orquestador,"reintentar_proteccion",AsyncMock()) as retry:
            assert client.post(path+"/protection/retry",headers={"X-Sesion":sid}).status_code==200
            validar.assert_awaited_once_with("fixture-diagnostico")
            retry.assert_not_awaited()

        # A stale legacy report also gets only its missing comparison.
        revision["completada_en"]=(audit.datetime.now(audit.timezone.utc)-audit.VIGENCIA-audit.timedelta(minutes=1)).isoformat()
        asyncio.run(store.update("fixture-diagnostico",status="esperando_aprobacion",revision_evidencias=revision,proteccion_reintento=True))
        stale=client.get(path).json()
        assert stale["revision_evidencias"]["estado"]=="desactualizada"
        assert stale["revision_evidencias"]["informe"]["veredicto"]
        assert stale["proteccion_reintento"] is True
        with patch.object(orquestador,"validar_informe_guardado",AsyncMock()) as validar, \
             patch.object(orquestador,"reintentar_proteccion",AsyncMock()) as retry:
            assert client.post(path+"/protection/retry",headers={"X-Sesion":sid}).status_code==200
            validar.assert_awaited_once_with("fixture-diagnostico")
            retry.assert_not_awaited()
        revision["informe"]["validacion_ia"]={"estado":"completada","decision":"revisar","motivo":"El informe histórico requiere revisión.","fuentes":[]}
        asyncio.run(store.update("fixture-diagnostico",status="esperando_aprobacion",revision_evidencias=revision,proteccion_reintento=True))
        validado_vencido=client.get(path).json()
        assert validado_vencido["revision_evidencias"]["estado"]=="desactualizada"
        assert validado_vencido["revision_evidencias"]["informe"]["validacion_ia"]["motivo"]
        assert validado_vencido["proteccion_reintento"] is False
        assert validado_vencido["proteccion_repetible"] is False
        assert validado_vencido["revalidacion_selectiva_disponible"] is True
        with patch.object(orquestador,"validar_informe_guardado",AsyncMock()) as validar, \
             patch.object(orquestador,"reintentar_proteccion",AsyncMock()) as retry:
            resp=client.post(path+"/protection/retry",headers={"X-Sesion":sid})
            assert resp.status_code==200 and resp.json()=={"ok":True,"validacion_solo":False}
            retry.assert_awaited_once_with("fixture-diagnostico")
            validar.assert_not_awaited()
        revision["completada_en"]=audit.datetime.now(audit.timezone.utc).isoformat()
        revision["huella"]=audit.huella_revision(store.get_project("fixture-diagnostico"))
        asyncio.run(store.update("fixture-diagnostico",status="esperando_aprobacion",etapa_orquestacion=None,revision_evidencias=revision,proteccion_reintento=False))
        validado=client.get(path).json()
        assert validado["revision_evidencias"]["estado"]=="completada"
        assert validado["proteccion_reintento"] is False
        assert validado["proteccion_repetible"] is False
        assert validado["revalidacion_selectiva_disponible"] is False
        with patch.object(orquestador,"reintentar_proteccion",AsyncMock()) as retry:
            assert client.post(path+"/protection/retry",headers={"X-Sesion":sid}).status_code==409
            retry.assert_not_awaited()
        asyncio.run(store.update("fixture-diagnostico",plan_integracion={"aprobado":True}))
        assert client.post(path+"/protection/retry?repetir=true",headers={"X-Sesion":sid}).status_code==409
        print("PASS explicit repeat after completed scan: same sources, auth evidence refreshed, no IA, unsafe selection removed, approved plan protected")
    print("PASS: diagnostic independent of priority/license, honest suggestion, pending/risk/evidence gates, owner-only recovery without inference")
