"""Post-verifier advice: real routing, persistent decision, independent selection gate.
All provider responses and scans in this suite are controlled. No network/model quota.
"""
import asyncio
import copy
import json
import os
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix="om-rec-") as temp:
    os.environ.update(OPENFORGE_LOCAL="1",OPENFORGE_DATA=str(Path(temp)/"db.json"),
                      OPENFORGE_SESIONES=str(Path(temp)/"sessions"),
                      SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from fastapi.testclient import TestClient
    from app import ia,store,orquestador
    from app.main import app
    from app.agentes import recomendacion as rec, evaluador as ev
    from app.validacion import preflight as pf
    from app.ia import claves,modelos_disponibles as md
    from app.ia.proveedores import CLIS,catalogo_cli

    sid="recomendacion_fixture_session_01"
    h={"X-Sesion":sid}
    foreign={"X-Sesion":"recomendacion_foreign_session"}
    sha="a"*40
    secret="fixture-never-sent-to-provider"
    modelos={"api-openai":"fixture-api","local-ollama":"fixture-local","antigravity":"fixture-cli"}
    cred=claves.Credencial("openai","old-model",secret)
    claves.guardar(sid,cred)
    def cand(name,puntos,license="MIT",state="sin_hallazgos",evidence=True):
        repo="fixture/"+name
        pruebas=[{"nombre":n,"estado":"bloqueado" if state=="bloqueado" and ident=="trivy" else
                  "pendiente" if state=="pendiente" and ident=="trivy" else
                  "aviso" if state=="con_avisos" and ident=="guarddog" else "ok","detalle":"fixture audit"} for ident,n in pf.CONTROLES]
        return {"repo":repo,"rama":"main","url":"https://github.com/"+repo,"commit":sha,
                "descripcion":"Reserva","licencia":license,"licencia_veredicto":"excluida" if license=="NOASSERTION" else "aprobada",
                "excluido":False,"sugerida":True,"puntos":puntos,"pertinente":True,"criterios":[],
                "calificacion":{"estado":"evaluada","puntos":puntos,"priorizar":puntos>80,"cobertura":"Agenda","esfuerzo_adaptacion":"Medio"},
                "stack":["Vite"],"stack_compatibilidad":{"estado":"compatible","faltantes":[]},
                "seguridad":{"estado":state,"pruebas":pruebas,"sha256_fuente":"b"*64},
                "autenticacion":{"sso":"indicios","api":"no_detectado","evidencia_sso":["package.json: next-auth"],"evidencia_api":[]},
                "evidencia_inspeccion":[{"repo":repo,"commit":sha,"id":"E"+name,"ruta":"src/App.js","desde":1,"hasta":4}] if evidence else []}
    rows=[cand("high",95),cand("base",67),cand("auth",60,state="con_avisos"),
          cand("blocked",99,state="bloqueado"),cand("unknown",90,license="NOASSERTION"),
          cand("pending",90,state="pendiente"),cand("no-evidence",90,evidence=False),cand("incomplete",90)]
    rows[-1]["seguridad"]["pruebas"]=[]
    def project(pid,provider="local-ollama"):
        return {"id":pid,"status":"esperando_aprobacion","descripcion":"Agenda","categoria":"general",
                "requisitos_confirmados":True,"requisitos":{"funcionalidades":["Agenda","Inicio de sesiÃ³n"],"criterios_aceptacion":["Evitar reservas dobles"]},
                "estado_calificacion":{"finalizada":True},"estado_investigacion":{"motivo_final":"Encontradas fuentes"},
                "motivo_calificacion":"EvaluaciÃ³n comparativa","candidatos":copy.deepcopy(rows),"proteccion_fuentes":copy.deepcopy(rows),
                "conexion":{"proveedor":provider,"modelo":modelos[provider],"sesion":sid,"revision":cred.revision if provider=="api-openai" else "rev-fixture"},
                "events":[],"uso":ia.uso_nuevo(),"seleccion":[]}
    def source(name):
        return {"repo":"fixture/"+name,"aporte":"Aporta una capacidad requerida.","referencias":["E"+name]}
    def decision(base="base",others=("auth",)):
        return rec.Decision(accion="recomendar",base=source(base),complementos=[source(x) for x in others],
                            motivo="Mejor combinaciÃ³n para agenda y acceso, no solo puntuaciÃ³n.",
                            integracion="Adaptar la base e integrar el complemento; probar compatibilidad.",
                            pendientes=["Comprobar el inicio de sesiÃ³n y la prevenciÃ³n de reservas dobles."])
    alt=rec.Decision(accion="buscar_alternativas",motivo="La combinaciÃ³n no cubre la agenda.",
                     orientacion="Buscar calendarios con prevenciÃ³n de solapamientos.",pendientes=["Agenda semanal"])
    def reject(p,d):
        try:rec._publicar(p,d,rec.huella(p))
        except ValueError:return
        raise AssertionError("Unsafe or unsupported recommendation accepted")
    def inspect(prompt,schema):
        d=json.loads(prompt)
        assert schema is rec.Decision
        assert d["requisitos"]["criterios_aceptacion"]==["Evitar reservas dobles"]
        assert d["investigacion"]=="Encontradas fuentes" and d["evaluacion"]=="EvaluaciÃ³n comparativa"
        assert set(d["elegibles"])=={"fixture/high","fixture/base","fixture/auth","fixture/blocked","fixture/unknown","fixture/pending","fixture/incomplete"}
        assert len(d["candidatos"])==len(rows)
        b=next(x for x in d["candidatos"] if x["repo"]=="fixture/base")
        assert b["autenticacion"]["evidencia_sso"]==["package.json: next-auth"]
        assert len(b["controles"])==6 and b["evidencias"][0]["id"]=="Ebase"
        assert secret not in prompt
    p=project("rec-fixture")
    assert set(rec.elegibles(p))=={"fixture/high","fixture/base","fixture/auth","fixture/blocked","fixture/unknown","fixture/pending","fixture/incomplete"}
    for name in ("no-evidence","invented"):
        reject(p,decision(name,()))
    for name in ("blocked","unknown","pending","incomplete"):
        assert rec._publicar(p,decision(name,()),rec.huella(p))["estado"]=="lista"
    reject(p,decision("base",("base",)))
    bad=decision().model_dump();bad["base"]["referencias"]=["Eauth"]
    reject(p,bad)
    bad=decision().model_dump();bad["base"]["referencias"]=["inventada"]
    reject(p,bad)
    print("PASS recommendation retains secondary findings; missing/wrong evidence, duplicate or invented source remain rejected")
    from app import auditoria_evidencias as audit
    from app.agentes import ampliacion
    review=decision().model_dump()
    review["revision_informe"]={"decision":"revisar","motivo":"Queda pendiente la evidencia de una fuente.","fuentes":["fixture/pending"]}
    p_review=project("fixture-revision")
    firma=audit.huella(audit.cobertura(p_review))
    p_review["recomendacion_ia"]=rec._publicar(p_review,review,rec.huella(p_review),firma)
    assert rec.vista(p_review)["revision_informe"]["fuentes"]==["fixture/pending"]
    review["revision_informe"]["fuentes"]=["inventada/fuente"]
    p_review["recomendacion_ia"]=rec._publicar(p_review,review,rec.huella(p_review),firma)
    assert rec.vista(p_review)["revision_informe"] is None
    piece=next(c for c in ampliacion.por_estudiar(p_review) if c["repo"]=="fixture/no-evidence")
    p_review["evaluaciones_piezas"]={piece["repo"]:{"estado":"concluida","firma":ampliacion.firma_pieza(p_review,piece),"resultado":{"aporte":False}}}
    assert piece["repo"] not in {c["repo"] for c in ampliacion.por_estudiar(p_review)}
    p_review["requisitos"]["funcionalidades"].append("Cambio real")
    assert piece["repo"] in {c["repo"] for c in ampliacion.por_estudiar(p_review)}
    print("PASS saved IA report review, invented source hidden, negative component result reused and invalidated")

    # A single-purpose component is not a standalone app. It still needs
    # a pinned implementation citation, license, matching stack and audit.
    mix=project("rec-donor")
    donor=cand("schema",12)
    donor.update(sugerida=False,pertinente=False)
    donor["calificacion"]["referencias"]=["Eschema"]
    donor["evidencia_inspeccion"][0]["ruta"]="sql/clientes.sql"
    mix["candidatos"].append(donor)
    assert rec.roles(rec.elegibles(mix))["solo_complementos"]==["fixture/schema"]
    reject(mix,decision("schema",()))
    reject(mix,decision("base",()))
    skipped=decision("base",()).model_dump()
    skipped["descartes"]=[{"repo":"fixture/schema","motivo":"La base ya resuelve las citas."}]
    mix["recomendacion_ia"]=rec._publicar(mix,skipped,rec.huella(mix))
    assert rec.vista(mix)["descartes"]==skipped["descartes"]
    combined=decision("base",("schema",))
    mix["recomendacion_ia"]=rec._publicar(mix,combined,rec.huella(mix))
    result=rec.vista(mix)
    assert result["complementos"][0]["evidencias"][0]["ruta"]=="sql/clientes.sql"
    assert rec.seleccion(mix,result["version"],["fixture/base","fixture/schema"])==["fixture/base","fixture/schema"]
    for field,value in (("licencia_veredicto","excluida"),("excluido",True),("seguridad",{"estado":"pendiente"}),
                        ("stack_compatibilidad",{"estado":"incompatible"})):
        old=donor[field]
        donor[field]=value
        assert rec._publicar(mix,combined,rec.huella(mix))["estado"]=="lista"
        donor[field]=old
    old=donor["calificacion"]
    donor["calificacion"]={"estado":"pendiente"}
    reject(mix,combined)
    donor["calificacion"]=old
    for edit in ({"ruta":"../outside.py"},{"commit":"b"*40},{"id":"otro"},{"posibles_credenciales":True}):
        old=donor["evidencia_inspeccion"]
        donor["evidencia_inspeccion"]=[{**old[0],**edit}]
        reject(mix,combined)
        donor["evidencia_inspeccion"]=old
    print("PASS component-only role, explicit omissions, selection, source evidence and independent gates")

    with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
        # Use real central IA routing and account binding; patch the actual
        # provider transports, not the recommendation function.
        for provider in modelos:
            pid="rec-"+provider
            p=project(pid,provider)
            asyncio.run(store.put_project(p))
            path="/api/projects/"+pid
            d=decision(others=() if provider=="api-openai" else ("auth",))
            async def api_call(cred,system,prompt,schema,max_tokens):
                assert cred.modelo==modelos["api-openai"]
                inspect(prompt,schema)
                return d,12,5
            async def local_call(provider,model,system,prompt,schema,max_tokens):
                assert provider=="local-ollama" and model==modelos[provider]
                inspect(prompt,schema)
                return d,12,5
            async def cli_call(session,system,prompt,schema,max_tokens,modelo=None):
                assert session==sid and modelo==modelos["antigravity"]
                inspect(prompt,schema)
                # Actual Antigravity structured envelope parser.
                obj,_,_=CLIS["antigravity"].extraer(json.dumps({"status":"SUCCESS","response":"Texto narrativo","structured_output":d.model_dump()}),schema)
                return obj,12,5
            with ExitStack() as s:
                s.enter_context(patch.object(md,"validar",AsyncMock()))
                ar=s.enter_context(patch.object(claves,"ejecutar",AsyncMock(side_effect=api_call)))
                lr=s.enter_context(patch.object(ia.llm_locales,"estructurado",AsyncMock(side_effect=local_call)))
                cr=s.enter_context(patch.object(CLIS["antigravity"],"estructurado",AsyncMock(side_effect=cli_call)))
                s.enter_context(patch.object(CLIS["antigravity"],"revision_conexion",AsyncMock(return_value="rev-fixture")))
                s.enter_context(patch.object(catalogo_cli,"huella_binario",return_value="fixture-binary"))
                assert client.get(path).json()["recomendacion_ia"]["estado"]=="pendiente"
                assert client.post(path+"/recommendation",headers=foreign).status_code==404
                assert client.post(path+"/recommendation",headers=h).status_code==200
                after=client.get(path).json()
                r=after["recomendacion_ia"]
                assert r["estado"]=="lista",r
                assert r["base"]["repo"]=="fixture/base" and r["base"]["evidencias"][0]["commit"]==sha
                assert after["seleccion"]==[] and after["uso"]["llamadas"]==1
                assert r["base"]["autenticacion"]["sso"]=="indicios"
                assert client.post(path+"/recommendation",headers=h).json()["iniciada"] is False
                assert client.get(path).json()["recomendacion_ia"]["version"]==r["version"]
                assert [ar.await_count,lr.await_count,cr.await_count]==[int(provider==x) for x in modelos]
                repos=[r["base"]["repo"],*[x["repo"] for x in r["complementos"]]]
                assert client.put(path+"/selection",headers=foreign,json={"repos":repos,"recomendacion_version":r["version"]}).status_code==404
                assert client.put(path+"/selection",headers=h,json={"repos":["fixture/high"],"recomendacion_version":r["version"]}).status_code==409
                assert client.put(path+"/selection",headers=h,json={"repos":repos,"recomendacion_version":r["version"]}).status_code==200
                assert client.get(path).json()["seleccion"]==repos
                # Persisted record is the exact evidence-bound decision.
                persisted=json.loads(Path(os.environ["OPENFORGE_DATA"]).read_text(encoding="utf8"))["projects"][pid]
                assert persisted["recomendacion_ia"]["version"]==r["version"]
                # A changed authentication finding invalidates the prior decision,
                # even when all chosen sources are still individually admissible.
                changed=copy.deepcopy(persisted["candidatos"])
                changed[1]["autenticacion"]["sso"]="no_detectado"
                asyncio.run(store.update(pid,candidatos=changed))
                assert client.get(path).json()["recomendacion_ia"]["estado"]=="desactualizada"
                assert client.put(path+"/selection",headers=h,json={"repos":repos,"recomendacion_version":r["version"]}).status_code==409
                assert sum(x.await_count for x in (ar,lr,cr))==1
            print("PASS",provider,"exact transport/model, single or multiple source, persistence, no auto-selection, idempotency, stale rejection")

        pid="rec-alternativas"
        asyncio.run(store.put_project(project(pid)))
        path="/api/projects/"+pid
        with patch.object(ia.llm_locales,"estructurado",AsyncMock(return_value=(alt,8,2))) as model:
            assert client.post(path+"/recommendation",headers=h).status_code==200
            r=client.get(path).json()["recomendacion_ia"]
            assert r["estado"]=="alternativas" and r["base"] is None and r["orientacion"]==alt.orientacion
            assert client.post(path+"/recommendation",headers=h).json()["iniciada"] is False
            assert model.await_count==1
        pid="rec-none"
        p=project(pid);p["candidatos"]=[c for c in rows if not rec.apta(c)]
        asyncio.run(store.put_project(p))
        path="/api/projects/"+pid
        with patch.object(ia,"estructurado",AsyncMock(side_effect=AssertionError("No IA allowed"))) as model:
            r=client.get(path).json()["recomendacion_ia"]
            assert r["estado"]=="sin_fuentes" and r["origen"]=="controles"
            assert client.post(path+"/recommendation",headers=h).status_code==409
            model.assert_not_awaited()
        print("PASS autonomous alternative search vs deterministic no-source case without model")

        pid="rec-error"
        p=project(pid)
        asyncio.run(store.put_project(p))
        path="/api/projects/"+pid
        with patch.object(ia.llm_locales,"estructurado",AsyncMock(return_value=(decision("no-evidence",()),3,2))) as model:
            assert client.post(path+"/recommendation",headers=h).status_code==200
            d=client.get(path).json()
            assert d["status"]=="esperando_aprobacion" and d["recomendacion_ia"]["estado"]=="error"
            assert d["seleccion"]==[] and d["puede_generar_recomendacion"]
        with patch.object(ia.llm_locales,"estructurado",AsyncMock(side_effect=AssertionError("budget must stop inference"))) as model:
            uso=ia.uso_nuevo(1)
            asyncio.run(store.update(pid,uso=uso))
            assert client.post(path+"/recommendation",headers=h).status_code==200
            d=client.get(path).json()
            assert d["recomendacion_ia"]["estado"]=="error" and d["uso"]["agotado"]
            model.assert_not_awaited()
        print("PASS invalid model decision and exhausted budget preserve completed evaluation")

        # Initial protection invokes final advice exactly once; a repeat of
        # scanners alone doesn't call the model. A test fixture stands in for
        # already verified candidates (the other suites exercise the scanners).
        pid="rec-initial"
        p=project(pid)
        p.update(status="trabajando",etapa_orquestacion="proteccion")
        asyncio.run(store.put_project(p))
        async def assessed(*args,**kwargs):
            await kwargs["progreso"]({"estado":"finalizada","repositorios":[{"estado":"sin_hallazgos"}],"sugeridas":3})
            return {"candidatos":copy.deepcopy(args[0]),"recomendado":"fixture/high","por_que":"PuntuaciÃ³n previa","motivo_calificacion":"EvaluaciÃ³n comparativa"}
        async def initial():
            p=store.get_project(pid)
            with ia.conexion(p["conexion"]),ia.presupuesto(p["uso"]):
                await orquestador.proteger(pid,rows[:3],p["requisitos"],{},p["uso"],usar_modelo=True)
                assert rec.vista(store.get_project(pid))["base"]["repo"]=="fixture/base"
                await orquestador.proteger(pid,rows,p["requisitos"],{},p["uso"],usar_modelo=False)
        with patch.object(ev,"evaluar",side_effect=assessed),patch.object(ia.llm_locales,"estructurado",AsyncMock(return_value=(decision(),7,4))) as model:
            asyncio.run(initial())
            assert model.await_count==1
        print("PASS initial advice after independent verifier; scanner-only repetition does not call IA")
        # Large catalog and oversized individual evidence block must fit the
        # native Windows command line without hiding sources or setting a
        # maximum number of recommended repositories.
        pid="rec-paginated"
        p=project(pid,"antigravity")
        extra=[cand("extra-"+str(i),55) for i in range(12)]
        more=[cand("pending-"+str(i),30,state="pendiente") for i in range(80)]
        p["candidatos"].extend(extra+more)
        p["candidatos"][1]["analisis_trasplante"]={"estado":"analizado","motivo":"evidencia de integraciÃ³n "*2500}
        asyncio.run(store.put_project(p))
        path="/api/projects/"+pid
        pages=[]
        sources=set()
        fragments={}
        chosen=decision("base",("auth",*[f"extra-{i}" for i in range(12)]))
        async def paginated_cli(session,system,prompt,schema,max_tokens,modelo=None):
            assert modelo==modelos["antigravity"] and rec._tamano_cli(system,prompt)<=rec._CLI_MAX
            data=json.loads(prompt)
            assert data["pagina"]==len(pages)+1
            if pages:assert data["memoria_previa"]=="SÃ­ntesis fixture con referencias exactas."
            pages.append(data)
            for block in data["bloques"]:
                if "fuente" in block:sources.add(block["fuente"]["repo"])
                if "fragmento_json" in block:
                    fragments.setdefault(block["bloque"],[]).append(block)
            if schema is rec.LecturaPagina:
                assert data["pagina"]<data["total"]
                return schema(memoria="SÃ­ntesis fixture con referencias exactas."),10,2
            assert schema is rec.Decision and data["pagina"]==data["total"]
            return chosen,10,5
        with patch.object(md,"validar",AsyncMock()),patch.object(catalogo_cli,"huella_binario",return_value="fixture-binary"),patch.object(CLIS["antigravity"],"revision_conexion",AsyncMock(return_value="rev-fixture")),patch.object(CLIS["antigravity"],"estructurado",AsyncMock(side_effect=paginated_cli)) as model:
            assert client.post(path+"/recommendation",headers=h).status_code==200
            actual=client.get(path).json()
            assert actual["recomendacion_ia"]["estado"]=="lista",actual["recomendacion_ia"]
            assert len(actual["recomendacion_ia"]["complementos"])==13
            assert len(pages)>1 and model.await_count==len(pages)==actual["uso"]["llamadas"]
            avisos=[e["datos"]["recomendacion_progreso"] for e in actual["events"] if (e.get("datos") or {}).get("recomendacion_progreso")]
            assert [a["fase"] for a in avisos]==["preparacion"]+["lectura"]*len(pages)+["validacion","lista"]
            assert [a["completados"] for a in avisos[1:-2]]==list(range(len(pages)))
            assert avisos[-1]["total"]==avisos[-1]["completados"]==len(pages)
            assert all(a["pct"]!=100 for a in avisos[:-1])
            for name,parts in fragments.items():
                parts.sort(key=lambda x:x["parte"])
                assert len(parts)==parts[0]["partes"]
                block=json.loads("".join(x["fragmento_json"] for x in parts))
                if "fuente" in block:sources.add(block["fuente"]["repo"])
            assert sources=={c["repo"] for c in p["candidatos"]}
        print("PASS paginated Windows CLI dossier: all candidates and oversized block preserved, no repo-count cap, budgeted calls")
        # Explicit exploration preserves existing selection, does not re-scan
        # verified sources and validates a new implementation before assembly.
        pid="rec-explore"
        p=project(pid)
        path="/api/projects/"+pid
        pieza=cand("schema",0)
        pieza.update(sugerida=False,pertinente=False,calificacion={"estado":"pendiente"},evidencia_inspeccion=[])
        p.update(candidatos=[cand("base",90),pieza,cand("blocked",100,state="bloqueado")],
                 seleccion=["fixture/base"],proteccion_fuentes=[])
        asyncio.run(store.put_project(p))
        assert client.get(path).json()["ampliacion_disponible"]=={"verificar":0,"evaluar":1}
        assert client.post(path+"/assembly/explore",headers=foreign).status_code==404
        cal=ev.calificacion
        async def explorar(tarea,system,prompt,schema,**kw):
            data=json.loads(prompt)
            if schema==cal.TurnoIA:
                if data["calificados"]:
                    return cal.Decision(accion="finalizar",motivo="Se revisaron las tablas")
                if not data["ultimo_resultado"]:
                    return cal.Decision(accion="leer",repo="fixture/schema",ruta="clientes.sql",desde=1,hasta=1)
                v=cal.Valoracion(puntos=30,cobertura="Clientes",calidad_arquitectura="Tablas",
                    reutilizacion="Modelo de datos",esfuerzo_adaptacion="Medio",compatibilidad="SQL",
                    licencias="MIT",referencias=[data["ultimo_resultado"]["referencia"]])
                return cal.Decision(accion="calificar",repo="fixture/schema",valoracion=v)
            assert schema==rec.Decision and data["solo_complementos"]==["fixture/schema"]
            item=next(c for c in data["candidatos"] if c["repo"]=="fixture/schema")
            d=decision("base",("schema",))
            d.complementos[0].referencias=[item["evidencias"][0]["id"]]
            return d
        fragment={"desde":1,"hasta":1,"lineas":[{"linea":1,"texto":"CREATE TABLE clientes (id int);"}]}
        with patch.object(ia,"estructurado",side_effect=explorar),patch.object(cal.gh,"leer",AsyncMock(return_value=fragment)),patch.object(ev.github,"descargar",AsyncMock()) as download:
            assert client.post(path+"/assembly/explore",headers=h).status_code==200
            download.assert_not_awaited()
            final=client.get(path).json()
            assert final["seleccion"]==["fixture/base"] and final["status"]=="esperando_aprobacion"
            assert final["recomendacion_ia"]["estado"]=="lista",final.get("resultado_ampliacion")
            assert final["recomendacion_ia"]["complementos"][0]["repo"]=="fixture/schema"
            assert final["ampliacion_disponible"] is None
            assert client.post(path+"/assembly/explore",headers=h).status_code==409
        print("PASS targeted component exploration, authorization, citations and preserved selection")
        # Un catÃ¡logo distinto, con candidatos sin evidencia y bloqueados, se completa
        # sin pulsar ningÃºn botÃ³n ni repetir los controles que acaban de terminar.
        pid="automatic-components"
        p.update(id=pid,status="trabajando",etapa_orquestacion="proteccion",seleccion=[])
        p["candidatos"] += [cand(f"denied{i}",90,state="bloqueado") for i in range(39)]
        asyncio.run(store.put_project(p))
        with patch.object(ev,"evaluar",side_effect=assessed) as scanner,patch.object(ia,"estructurado",side_effect=explorar),patch.object(cal.gh,"leer",AsyncMock(return_value=fragment)):
            asyncio.run(orquestador.proteger(pid,p["candidatos"],p["requisitos"],{},p["uso"],usar_modelo=True))
            final=store.get_project(pid)
            result=rec.vista(final)
            assert scanner.await_count==1 and final["status"]=="esperando_aprobacion" and final["seleccion"]==[]
            assert result.get("revisados")==42 and result["base"]["repo"]=="fixture/base",result
            assert [x["repo"] for x in result["complementos"]]==["fixture/schema"]
        assert final["revision_evidencias"]["tipo"]=="verificador"
        reporte=final["revision_evidencias"]["informe"]
        assert reporte["cobertura"]["total"]==42 and not reporte.get("validacion_ia")
        path="/api/projects/"+pid
        answer={"decision":"revisar","motivo":"Revisar la base.","fuentes":["fixture/base"]}
        with patch.object(ia,"estructurado",AsyncMock(return_value=answer)) as consulta, patch.object(ev,"evaluar",AsyncMock()) as scanner:
            assert client.get(path).json()["proteccion_reintento"]
            respuesta=client.post(path+"/protection/retry",headers=h)
            assert respuesta.status_code==200 and respuesta.json()["validacion_solo"]
            assert client.post(path+"/protection/retry",headers=h).status_code==409
            assert client.post(path+"/protection/retry?repetir=true",headers=h).status_code==409
            final=client.get(path).json()
            assert not final["proteccion_reintento"] and not final["seleccion"]
            assert final["revision_evidencias"]["informe"]["validacion_ia"]["fuentes"]==answer["fuentes"]
            assert final["recomendacion_ia"]["version"]==result["version"]
            consulta.assert_awaited_once()
            scanner.assert_not_awaited()
        print("PASS automatic report on 42 sources, one optional contrast, no rescan or reselection")
        # Manual selection does not manufacture grades or change AI recommendations.
        pid="grade-all"
        path="/api/projects/"+pid
        p=project(pid)
        sin_nota=cand("links",99)
        sin_nota.update(calificacion={"estado":"pendiente"},sugerida=False,evidencia_inspeccion=[])
        p.update(candidatos=[sin_nota,cand("base",70),cand("blocked",90,state="bloqueado")],
                 seleccion=[sin_nota["repo"]])
        asyncio.run(store.put_project(p))
        assert client.get(path).json()["calificaciones_pendientes"]==["fixture/links"]
        assert client.put(path+"/selection",headers=h,json={"repos":["fixture/links"]}).status_code==200
        assert client.post(path+"/orchestration",headers=h).status_code==200
        assert client.put(path+"/selection",headers=h,json={"repos":["fixture/base"]}).status_code==200
        assert not rec.calificada({"calificacion":{"estado":"evaluada"},"puntos":60})
        d=cal.Decision(accion="finalizar",motivo="Solo enlaces.")
        nota=cal.Valoracion(puntos=0,cobertura="No cubre la agenda.",calidad_arquitectura="Directorio",
            reutilizacion="Sin implementaciÃ³n",esfuerzo_adaptacion="Alto",compatibilidad="No aplica",licencias="MIT")
        respuestas=[d,cal.Decision(accion="calificar",repo="fixture/links",valoracion=nota),d,decision("base",())]
        with patch.object(ia,"estructurado",AsyncMock(side_effect=respuestas)) as modelo,patch.object(ev,"evaluar",AsyncMock()) as scanner:
            url=path+"/assembly/explore?solo_calificar=true"
            assert client.post(url,headers=foreign).status_code==404
            assert client.post(url,headers=h).status_code==200
            scanner.assert_not_awaited()
            actual=client.get(path).json()
            assert not actual["calificaciones_pendientes"],actual.get("resultado_ampliacion")
            assert actual["candidatos"][0]["calificacion"]["puntos"]==0
            assert set(actual["fuentes_admisibles_recomendacion"])=={"fixture/base","fixture/blocked"}
            assert client.put(path+"/selection",headers=h,json={"repos":["fixture/links"]}).status_code==200
            assert client.post(url,headers=h).status_code==409
            assert client.post(path+"/orchestration",headers=h).status_code==200
            assert modelo.await_count==4
        print("PASS optional grades, manual choice scored zero, no repeat or automatic selection")
        # Simulated process interruption: start-up recovery never infers.
        asyncio.run(store.update("rec-error",status="trabajando",etapa_orquestacion="recomendacion"))
    with patch.object(ia,"estructurado",AsyncMock(side_effect=AssertionError("No startup inference"))) as model:
        with TestClient(app,base_url="http://127.0.0.1",client=("127.0.0.1",50000)) as client:
            d=client.get("/api/projects/rec-error").json()
            assert d["status"]=="esperando_aprobacion" and d["recomendacion_ia"]["estado"]=="error"
        model.assert_not_awaited()
    print("PASS interrupted recommendation recovered without losing audit or calling IA")


