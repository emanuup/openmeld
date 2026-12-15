"""Interview -> repository search: deterministic fixtures, no accounts/network."""
import asyncio, io, os, sys, tempfile, zipfile
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as d:
    os.environ.update(OPENFORGE_DATA=str(Path(d)/"db.json"),OPENFORGE_MOCK="1",
                      SUPABASE_URL="",SUPABASE_SERVICE_ROLE_KEY="")
    from app import categorias, ia, orquestador as o, store
    from app.agentes import entrevistador as e, investigador as i, adaptador as a
    def req(**kw):
        return e.Requisitos(nombre_negocio="Tablero", tipo="task manager web", productos=[],
           publico="equipo", colores=[], tono="", idioma="español", funcionalidades=["crear tareas","mover tareas"],
           textos=e.Textos(eslogan="",titular_portada="",subtitulo_portada="",boton_portada=""),
           fuera_de_alcance=[], objetivo="organizar tareas", criterios_aceptacion=["mover tarea entre columnas"],
           **kw)
    def q(id,txt): return e.Pregunta(id=id,pregunta=txt,ejemplo="")
    def ent(): return e.Entrevista(resumen="Aclaremos tu idea",preguntas=[q("objetivo","¿Qué quieres crear?"),q("extra","¿Otra pregunta?")])
    def seg(txt): return e.Seguimiento(suficiente=False,resumen="Entiendo",preguntas=[q("objetivo",txt)])
    async def crear(pid,descripcion):
        await store.put_project({"id":pid,"descripcion":descripcion,"status":"trabajando",
          "uso":ia.uso_nuevo(),"events":[],"conexion":{"proveedor":"codex"}})
        await o.entrevistar(pid)
        return store.get_project(pid)
    async def main():
        calls=[]
        results=[ent(),seg("¿Qué acciones debe tener?"),seg("¿Quién lo usará?"),
                 e.Seguimiento(suficiente=True,resumen="Claro",preguntas=[]),req(),
                 i.TurnoIA(accion="lote",operaciones=[i.Operacion(accion="buscar",consulta="kanban task board react",cantidad=30)]),
                 i.TurnoIA(accion="lote",operaciones=[i.Operacion(accion="buscar",consulta="task manager web",cantidad=50)]),
                 i.TurnoIA(accion="lote",operaciones=[i.Operacion(accion="clasificar",repo="fake/repo",pertinente=True,motivo="no existe")]),
                 i.TurnoIA(accion="lote",operaciones=[i.Operacion(accion="clasificar",repo="real/kanban",pertinente=True,motivo="tablero de tareas")]),
                 i.TurnoIA(accion="finalizar",motivo="Coincidencia inicial")]
        async def structured(etapa,system,prompt,schema,max_tokens):
            calls.append((etapa,system,prompt,schema))
            r=results.pop(0);assert isinstance(r,schema),(schema,r)
            return r
        repos=[{"repo":"real/kanban","descripcion":"Kanban board","archivado":False,"estrellas":8},
               {"repo":"real/restaurant","descripcion":"Restaurant landing page","archivado":False,"estrellas":999}]
        async def evaluate(rows,requirements,category,**kwargs):
            assert [r["repo"] for r in rows]==["real/kanban","real/restaurant"]
            assert rows[0]["pertinente"] and not rows[1]["pertinente"]
            assert requirements["objetivo"]=="organizar tareas" and category["id"]=="general"
            await kwargs["progreso"]({"estado":"finalizada","total":len(rows),"repositorios":[],"sugeridas":0})
            return {"candidatos":[{**rows[0],"excluido":False}],"recomendado":None,"por_que":"Sin revisión en este fixture","con_modelo":True}
        with patch.object(ia,"estructurado",side_effect=structured),patch.object(i.gh,"buscar",new=AsyncMock(return_value={"repos":repos})) as search,patch.object(i.gh,"fijar",new=AsyncMock()) as fixed,patch.object(o.evaluador,"evaluar",side_effect=evaluate):
            p=await crear("p1","hola como estas")
            assert p["status"]=="entrevista" and p["categoria"]=="general" and len(p["preguntas"])==1
            assert "cafetería" not in calls[0][2] and "quetzales" not in calls[0][2]
            await o.investigar("p1",{"objetivo":"Un tablero kanban para tareas"})
            p=store.get_project("p1");assert p["ronda"]==2 and len(p["preguntas"])==1
            assert not search.called
            await o.investigar("p1",{p["preguntas"][0]["id"]:"Crear y mover tareas"})
            p=store.get_project("p1");assert p["ronda"]==3 and len(p["preguntas_previas"])==2
            assert not search.called
            await o.investigar("p1",{p["preguntas"][0]["id"]:"Mi equipo"})
            p=store.get_project("p1")
            assert p["status"]=="entrevista" and p["revision_requisitos"] and not search.called
            await o.investigar("p1",{})
            p=store.get_project("p1")
            assert p["status"]=="esperando_aprobacion",p.get("error")
            assert all(s in calls[4][2] for s in ("Un tablero kanban para tareas","Crear y mover tareas","Mi equipo","¿Qué quieres crear?"))
            assert [x.args for x in search.call_args_list]==[("kanban task board react",1,30),("task manager web",1,50)]
            assert p["busqueda_informe"]["total"]==2 and p["busqueda_informe"]["consultas"]==2
            fixed.assert_not_called();assert not results
        print("Natural interview: 3 rounds, full context, real-ID relevance filtering, no fixed restaurant")
        # Well-defined requests need no unnecessary questions; unsupported ones must stop before GitHub.
        with patch.object(ia,"estructurado",new=AsyncMock(side_effect=[e.Entrevista(resumen="Definido",preguntas=[]),req(compatible_mvp=False,motivo_limite="Requiere una aplicación nativa")])):
            p=await crear("p2","Aplicación nativa fuera del alcance")
            assert p["preguntas"]==[]
            with patch.object(i,"investigar",new=AsyncMock()) as search:
                await o.investigar("p2",{})
                assert store.get_project("p2")["status"]=="entrevista"
                assert store.get_project("p2")["revision_requisitos"]
                assert not store.get_project("p2")["requisitos"]["compatible_mvp"]
                assert "nativa" in store.get_project("p2")["requisitos"]["motivo_limite"]
                search.assert_not_called()
        print("No redundant interview, explicit unsupported scope, no GitHub search")
        with patch.object(ia,"estructurado",new=AsyncMock(side_effect=[ent(),*[seg(f"¿Detalle {n}?") for n in range(12)],e.Seguimiento(suficiente=True,resumen="Claro",preguntas=[]),req(),e.Seguimiento(suficiente=True,resumen="Ajustado",preguntas=[]),req()])):
            p=await crear("p3","Quiero hacer algo")
            with patch.object(i,"investigar",new=AsyncMock()) as search:
                for n in range(13):
                    p=store.get_project("p3")
                    assert p["status"]=="entrevista" and len(p["preguntas"])==1
                    await o.investigar("p3",{p["preguntas"][0]["id"]:f"respuesta {n}"})
                p=store.get_project("p3")
                assert p["status"]=="entrevista" and p["revision_requisitos"]
                assert len(p["respuestas_previas"])==13
                await o.investigar("p3",{},ajuste="Agregar prioridades")
                p=store.get_project("p3")
                assert p["revision_requisitos"] and len(p["respuestas_previas"])==14
                assert "Agregar prioridades" in p["respuestas_previas"].values()
                search.assert_not_called()
        print("13 rounds and revision: no arbitrary ceiling, explicit confirmation required")
        # Recover the old five-round failure without discarding or duplicating answers.
        old_error="Aún falta definir la idea para buscar una base pertinente. Vuelve al inicio y completa la descripción."
        saved=[q(f"pregunta_{n}",f"Pregunta {n}").model_dump() for n in range(1,6)]
        await store.put_project({"id":"p4","descripcion":"Web con chatbot","categoria":"general","status":"error","error":old_error,
            "ronda":5,"preguntas":[saved[-1]],"preguntas_previas":saved,"respuestas_previas":{q["id"]:f"Respuesta {n}" for n,q in enumerate(saved)},
            "uso":ia.uso_nuevo(),"events":[],"conexion":{"proveedor":"codex"}})
        assert o.puede_retomar_entrevista(store.get_project("p4"))
        with patch.object(ia,"estructurado",new=AsyncMock(side_effect=[seg("¿Detalle adicional?"),e.Seguimiento(suficiente=True,resumen="Claro",preguntas=[]),req()])):
            await o.investigar("p4",{},reanudar=True)
            p=store.get_project("p4")
            assert p["status"]=="entrevista" and p["ronda"]==6 and len(p["preguntas_previas"])==5 and not p["error"]
            await o.investigar("p4",{p["preguntas"][0]["id"]:"Nueva respuesta"})
            assert store.get_project("p4")["revision_requisitos"] and len(store.get_project("p4")["respuestas_previas"])==6
        print("Old interrupted interview recovers all saved answers")
        # General adapter must not call shop transformations and uses existing safe changes.
        buf=io.BytesIO()
        with zipfile.ZipFile(buf,"w") as z:z.writestr("repo/src/App.tsx","export default function App(){return <h1>Tasks</h1>}")
        plan=a.Plan(resumen="Ajustar título",cambios=[a.Cambio(archivo="src/App.tsx",buscar="<h1>Tasks</h1>",reemplazar="<h1>Tablero</h1>",motivo="nombre")])
        with patch.object(ia,"estructurado",new=AsyncMock(return_value=plan)),patch.object(a,"_catalogo_local") as shop,patch.object(a,"fotos_por_item") as photo:
            out=await a.adaptar(buf.getvalue(),req().model_dump(),categorias.CATEGORIAS["general"],Path(d)/"app",None)
            assert any(x["aplicado"] for x in out["cambios"])
            assert "Tablero" in (Path(d)/"app/src/App.tsx").read_text()
            shop.assert_not_called();photo.assert_not_called()
        print("Generic adapter does not transform projects into shops")
    asyncio.run(main())
