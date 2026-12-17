"""Controlled AI decisions, real policy and preflight gates; no quota or remote code."""
import asyncio
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import ia
from app.agentes import evaluador as ev, calificacion as ca

async def run():
    sha = "a" * 40
    def candidato(i):
        repo = f"fixture/repo{i}"
        return {"repo":repo,"rama":"main","descripcion":"Tablero","licencia":"NOASSERTION" if i==5 else "MIT",
                "ultimo_cambio":"2015-01-01" if i==0 else "2026-01-01","tamano_kb":200000 if i==0 else 100,
                "archivado":i==0,"estrellas":0 if i==0 else 1000,"pertinente":True,"investigacion_autonoma":True,
                "commit":sha,"evidencia_inspeccion":[{"id":f"E{i}","repo":repo,"commit":sha,"ruta":"src/App.js","desde":1,"hasta":2}]}
    rows = [candidato(i) for i in range(7)]
    estado = ca.nuevo_estado()
    def val(i, refs=None, complementos=None):
        return ca.Valoracion(puntos=100 if i in (1,5) else 99-i,cobertura="Tablero según evidencia",calidad_arquitectura="Indicio estático",
            reutilizacion="Adaptar interfaz",esfuerzo_adaptacion="Pendiente de build",compatibilidad="Hipótesis, no probada",
            licencias="Revisar obligaciones",referencias=refs if refs is not None else [f"E{i}"],
            complementos=complementos if complementos is not None else ["fixture/repo1" if i==0 else "fixture/repo0"],priorizar=True)
    def grade(i,v=None):
        return ca.Decision(accion="calificar",repo=f"fixture/repo{i}",valoracion=v or val(i))
    decisions = [
        ca.Decision(accion="catalogo",pagina=2,cantidad=4),
        grade(0,val(0,refs=["E1"])),
        grade(0,val(0,complementos=["fake/repo"])),
        ca.Decision(accion="leer",repo="fixture/repo0",ruta="src/App.js",desde=1,hasta=2),
        *[grade(i) for i in range(6)],
        ca.Decision(accion="finalizar",motivo="Seis valorados; queda uno pendiente."),
    ]
    req = {"objetivo":"Tablero de tareas","funcionalidades":["Mover tareas"],"criterios_aceptacion":["Mover tarea"]}
    async def model(task,system,prompt,schema,max_tokens):
        assert task == "evaluacion" and json.loads(prompt)["requisitos"] == req
        ultimo = json.loads(prompt)["ultimo_resultado"]
        d = decisions.pop(0)
        if d.accion == "calificar" and d.valoracion.referencias == ["E1"] and d.repo == "fixture/repo0":
            assert [f["repo"] for f in ultimo["fichas"]] == ["fixture/repo4","fixture/repo5","fixture/repo6"]
        if d.accion == "calificar" and "fake/repo" in d.valoracion.complementos:
            assert "Referencia" in ultimo["error"]
        if d.accion == "leer":
            assert "Complemento" in ultimo["error"]
        if d.accion == "calificar" and d.repo == "fixture/repo0" and d.valoracion.referencias == ["E0"] and "fake/repo" not in d.valoracion.complementos:
            d.valoracion.referencias = [ultimo["referencia"]]
        return d
    reports = []
    async def scan(data, **kw):
        i = int(data.decode()[-1])
        reports.append(data)
        return {"estado": ["sin_hallazgos","bloqueado","pendiente","sin_hallazgos","sin_hallazgos"][i % 5],
                "pruebas":[],"autenticacion":{},"stack":["Vite"]}
    pkg={"dependencies":{"vite":"1.0.0"},"scripts":{"build":"vite build"}}
    with patch.object(ev.github,"archivo_json",AsyncMock(return_value=pkg)), patch.object(ev.github,"descargar",AsyncMock(side_effect=lambda repo,sha:repo.encode())), patch.object(ev.preflight,"archivo",side_effect=scan), patch.object(ca.gh,"leer",AsyncMock(return_value={"desde":1,"hasta":2,"lineas":[{"linea":1,"texto":"function Board() {}"}]})), patch.object(ia,"estructurado",side_effect=model):
        r=await ev.evaluar(rows,req,{},estado_calificacion=estado)
    by={f["repo"]:f for f in r["candidatos"]}
    assert len(by)==7 and len(reports)==len(rows) and estado["finalizada"]
    assert by["fixture/repo0"]["sugerida"] and r["recomendado"]=="fixture/repo0"
    assert by["fixture/repo0"]["puntos"]==99 and by["fixture/repo0"]["calificacion"]["complementos"]==["fixture/repo1"]
    assert any(e["id"].startswith("C") for e in by["fixture/repo0"]["evidencia_inspeccion"])
    assert by["fixture/repo1"]["excluido"] and not by["fixture/repo2"]["sugerida"]
    assert by["fixture/repo5"]["excluido"] and not by["fixture/repo5"]["sugerida"]
    assert by["fixture/repo6"]["calificacion"]["estado"]=="pendiente" and not by["fixture/repo6"]["sugerida"]
    assert not decisions
    with patch.object(ev.github,"archivo_json",AsyncMock(return_value=pkg)),patch.object(ev.github,"descargar",AsyncMock(side_effect=lambda repo,sha:repo.encode())),patch.object(ev.preflight,"archivo",side_effect=scan),patch.object(ia,"estructurado",AsyncMock(side_effect=AssertionError("No extra AI"))):
        r2=await ev.evaluar(rows,req,{},usar_modelo=False,estado_calificacion=estado)
    assert r2["recomendado"]==r["recomendado"] and len(reports)==2*len(rows)
    print("OK: unrestricted catalog and seven diagnostic scans, including a license-excluded source, old/large/zero-star candidate recommended, validated references and complements, license/security gates, ungraded pending, retry without AI")
    interrupted=ca.nuevo_estado()
    saved=[]
    async def progress(s):
        saved.append(json.loads(json.dumps(s)))
    with patch.object(ia,"estructurado",AsyncMock(side_effect=[grade(0),ia.IAConexionInterrumpida("quota")])):
        try:
            await ca.calificar(rows,req,interrupted,progress)
        except ia.IAConexionInterrumpida:
            pass
        else:
            raise AssertionError("Quota failure must stop")
    assert saved[-1]["valoraciones"]["fixture/repo0"]["puntos"]==99 and not interrupted["finalizada"]
    with patch.object(ia,"estructurado",AsyncMock(return_value=ca.Decision(accion="finalizar",motivo="Retomado"))):
        resumed=await ca.calificar(rows,req,saved[-1],progress)
    assert resumed["finalizada"] and "fixture/repo0" in resumed["valoraciones"]
    print("OK: quota interruption and persisted resume without losing grade")

if __name__=="__main__":
    asyncio.run(run())
