"""Scanner-only refresh preserves the previous IA decision without another call."""
import asyncio
import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="om-historical-review-") as tmp:
    os.environ.update(OPENFORGE_LOCAL="1", OPENFORGE_DATA=str(Path(tmp)/"db.json"),
                      SUPABASE_URL="", SUPABASE_SERVICE_ROLE_KEY="")
    from app import ia, store, orquestador, main
    from starlette.background import BackgroundTasks

    pid="historical-review"
    decision={"estado":"completada","decision":"revisar",
        "motivo":"La validacion historica detecto pendientes y bloqueos.",
        "fuentes":["fixture/repo"],"fecha":"2026-12-16T12:00:00+00:00"}
    revision_anterior={"id":"old-review","estado":"completada","tipo":"verificador",
        "huella":"old-fingerprint","iniciada_en":"2026-12-16T11:59:00+00:00",
        "completada_en":"2026-12-16T12:00:00+00:00",
        "informe":{"estado":"completada","veredicto":"Revision con pendientes",
                   "validacion_ia":decision}}
    revision_actual={"id":"new-review","estado":"en_curso","tipo":"reanudacion_selectiva_sin_ia",
        "huella":"new-fingerprint","iniciada_en":"2026-12-16T18:00:00+00:00",
        "validacion_ia_historica":decision,"revision_historica_id":"old-review"}
    project={"id":pid,"status":"trabajando","etapa_orquestacion":"proteccion",
        "categoria":"general","requisitos":{"objetivo":"fixture"},"requisitos_confirmados":True,
        "candidatos":[{"repo":"fixture/repo","commit":"a"*40,
            "calificacion":{"estado":"evaluada","puntos":70},
            "seguridad":{"estado":"con_avisos","sha256_fuente":"b"*64,"pruebas":[]}}],
        "proteccion_fuentes":[{"repo":"fixture/repo","commit":"a"*40}],
        "estado_calificacion":{"finalizada":True,"commits":{"fixture/repo":"a"*40},
                                "valoraciones":{"fixture/repo":{"puntos":70}}},
        "auditoria_fuentes":{},"uso":ia.uso_nuevo(),"events":[],
        "revision_evidencias":revision_actual,
        "revision_evidencias_historicas":[revision_anterior]}

    async def fake_proteger(*args,**kwargs):
        assert kwargs.get("usar_modelo") is False
        assert kwargs.get("actualizar_recomendacion") is False
        await store.update(pid,status="esperando_aprobacion",etapa_orquestacion=None,
                           proteccion_reintento=False)

    async def run():
        await store.put_project(project)
        with patch.object(orquestador,"proteger",side_effect=fake_proteger) as proteger, \
             patch.object(orquestador.recomendacion,"validar_informe",AsyncMock(side_effect=AssertionError("IA repeated"))) as validar:
            await orquestador.reintentar_proteccion(pid)
            proteger.assert_awaited_once()
            validar.assert_not_awaited()
        actual=store.get_project(pid)
        saved=actual["revision_evidencias"]
        assert saved["estado"]=="completada"
        assert saved["tipo"]=="reanudacion_selectiva_sin_ia"
        assert saved["informe"]["validacion_ia"]["estado"]=="historica"
        assert saved["informe"]["validacion_ia"]["decision"]=="revisar"
        assert "no aprueba" in saved["informe"]["validacion_ia"]["motivo"]
        assert actual["revision_evidencias_historicas"][0]==revision_anterior
        assert actual["status"]=="esperando_aprobacion"

        # Scanner-only refresh must not invoke any model even when qualification
        # is incomplete; the pending qualification state remains untouched.
        pending_pid="scanner-only-pending-qualification"
        pending_state={"finalizada":False,"commits":{"fixture/repo":"a"*40},
                       "valoraciones":{},"pendientes":["fixture/repo"]}
        pending_project={**project,"id":pending_pid,"estado_calificacion":pending_state,
            "revision_evidencias":{**revision_actual,"id":"pending-review","validacion_ia_historica":None},
            "revision_evidencias_historicas":[]}
        await store.put_project(pending_project)
        async def fake_pending_proteger(*args,**kwargs):
            assert kwargs.get("usar_modelo") is False
            assert kwargs.get("actualizar_recomendacion") is False
            await store.update(pending_pid,status="esperando_aprobacion",etapa_orquestacion=None,
                               proteccion_reintento=False)
        with patch.object(orquestador,"proteger",side_effect=fake_pending_proteger) as proteger:
            with patch.object(orquestador,"validar_informe_guardado",AsyncMock(side_effect=AssertionError("IA called"))) as validar:
                await orquestador.reintentar_proteccion(pending_pid)
                proteger.assert_awaited_once()
                validar.assert_not_awaited()
        pending_actual=store.get_project(pending_pid)
        assert pending_actual["estado_calificacion"]==pending_state
        assert pending_actual["revision_evidencias"]["informe"]["validacion_ia"]["estado"]=="no_ejecutada"
        assert pending_actual["status"]=="esperando_aprobacion"

        # API accepts a stale report with historical IA only for scanner refresh.
        route_pid="historical-route"
        route_project={**project,"id":route_pid,"status":"esperando_aprobacion",
            "revision_evidencias":revision_anterior,"revision_evidencias_historicas":[],
            "proteccion_reintento":True}
        await store.put_project(route_project)
        tasks=BackgroundTasks()
        with patch.object(main,"_dueno_orquestacion",return_value=None):
            response=await main.reintentar_proteccion(route_pid,None,tasks,repetir=False)
        assert response=={"ok":True,"validacion_solo":False}
        routed=store.get_project(route_pid)
        assert routed["status"]=="trabajando"
        assert routed["revision_evidencias"]["tipo"]=="reanudacion_selectiva_sin_ia"
        assert routed["revision_evidencias"]["validacion_ia_historica"]==decision
        assert routed["revision_evidencias_historicas"][0]==revision_anterior
        assert len(tasks.tasks)==1
        print("PASS historical revisar preserved verbatim, scanner-only API route accepted, zero repeat IA calls")

    asyncio.run(run())

