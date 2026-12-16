"""Regression for StockFlow: SPARI metadata must never block public research.
Only controlled model/GitHub responses; no credentials, quota or project writes.
"""
import asyncio
import copy
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import ia
from app.agentes import investigador as inv
from app.herramientas import github_investigacion as gh
from app.ia.proveedores.antigravity_local import AntigravityLocal

REQ={"funcionalidades":["Registro de productos","Control de existencias","Exportar CSV"],
     "criterios_aceptacion":["Conservar datos tras reiniciar"],"tipo":"Inventario"}
REPO="fixture/inventory"
CAND={"repo":REPO,"rama":"main","descripcion":"Inventario","licencia":"MIT"}
QUERIES=["inventario ventas localStorage in:readme","inventory sales localStorage react",
         "inventory stock alert dashboard","inventory csv export language:JavaScript",
         "stock movement history inventory language:TypeScript","punto de venta inventario"]

def lote(*ops):
    return {"accion":"lote","operaciones":list(ops)}

def finalizar():
    return {"accion":"finalizar","motivo":"La evidencia disponible permite comparar alternativas; carencias no comprobadas."}

async def drive(state, turns, **kw):
    pending=list(turns)
    async def model(task,system,prompt,schema,max_tokens):
        assert task=="investigacion"
        assert "opcionales" in system if kw.get("spari",True) else True
        assert pending, "Unexpected extra inference"
        x=pending.pop(0)
        if callable(x):x=x(json.loads(prompt))
        # Reproduce the real Antigravity envelope; arbitrary narrative must not
        # affect the structured decision.
        return AntigravityLocal().extraer(json.dumps({"status":"SUCCESS","response":"Texto narrativo.","structured_output":x}),schema)[0]
    with patch.object(ia,"estructurado",side_effect=model) as call:
        result=await inv.investigar(REQ,{},estado=state,spari=kw.get("spari",True))
        assert not pending
        return result,call.await_count

async def main():
    # All six searches were previously rejected because the optional capability
    # field was missing. Distinct public queries must reach the tools.
    s=inv.nuevo_estado()
    batch=lote(*[{"accion":"buscar","consulta":q,"cantidad":10,
                   "pregunta_decision":"Encontrar candidatos","condicion_cierre":"Comparar alternativas"}
                  for q in QUERIES])
    def inspect_search(ctx):
        assert ctx["estadisticas"]["consultas"]==6
        assert ctx["estadisticas"]["total"]==1
        assert not s["estrategia_spari"]
        return lote({"accion":"leer","repo":REPO,"ruta":"src/App.js","desde":1,"hasta":1})
    def classify(ctx):
        ref=next(iter(s["evidencias"]))
        return lote({"accion":"clasificar","repo":REPO,"pertinente":True,
                     "motivo":"Tiene indicios de inventario","referencias":[ref],
                     "capacidades_encontradas":["No confirmada"]})
    def verify_classify(ctx):
        assert ctx["ultimo_resultado"]["resultado"]["aviso"]
        assert s["clasificacion"][REPO]["capacidades"]==[]
        assert s["clasificacion"][REPO]["pertinente"]
        return finalizar()
    with patch.object(gh,"buscar",AsyncMock(return_value={"repos":[CAND]})) as search, \
         patch.object(gh,"fijar",AsyncMock(return_value={"commit":"a"*40})), \
         patch.object(gh,"leer",AsyncMock(return_value={"desde":1,"hasta":1,"lineas":[{"linea":1,"texto":"const stock = []"}]})):
        result,calls=await drive(s,[batch,inspect_search,classify,verify_classify])
        assert search.await_count==6 and calls==4
        assert result["repos"][0]["pertinente"] and result["repos"][0]["evidencia_inspeccion"]
        assert not any(x["con_indicios"] for x in result["cobertura_spari"])
    print("PASS six formerly rejected searches, real adapter parsing, candidate and honest coverage")

    # Repeatedly changing a bad operation must not evade loop detection.
    s=inv.nuevo_estado()
    async def invalid(task,system,prompt,schema,max_tokens):
        if s["turnos_ia"]>1:assert "correccion_operaciones" in json.loads(prompt)
        return schema.model_validate(lote({"accion":"leer","repo":f"unseen/repo{s['turnos_ia']}","ruta":"x.py"}))
    with patch.object(ia,"estructurado",side_effect=invalid) as model, patch.object(gh,"fijar",AsyncMock()) as pin:
        try:await inv.investigar(REQ,{},estado=s,spari=True)
        except ValueError as exc:assert "consumo repetitivo" in str(exc)
        else:raise AssertionError("Unbounded rejection loop")
        assert model.await_count==2 and s["turnos_rechazados"]==2
        pin.assert_not_awaited()
    # Old checkpoint resumes normally; no total turn cap.
    restored=json.loads(json.dumps(s))
    with patch.object(gh,"buscar",AsyncMock(return_value={"repos":[]})) as search:
        turns=[lote({"accion":"buscar","consulta":q}) for q in QUERIES]+[finalizar()]
        result,calls=await drive(restored,turns)
        assert calls==7 and search.await_count==6
        assert result["repos"]==[] and result["estadisticas"]["turnos_rechazados"]==2
    print("PASS rejection loop stopped, old checkpoint resumes, six valid empty searches allowed")

    # One invalid turn gets a recovery chance, no hardcoded strategy.
    s=inv.nuevo_estado()
    def corrected(ctx):
        assert "correccion_operaciones" in ctx
        return lote({"accion":"buscar","consulta":"inventory"})
    with patch.object(gh,"buscar",AsyncMock(return_value={"repos":[CAND]})) as search:
        result,calls=await drive(s,[lote({"accion":"buscar","consulta":""}),corrected,finalizar()])
        assert calls==3 and search.await_count==1 and result["estadisticas"]["turnos_rechazados"]==1
    print("PASS one correction, valid search and free finalization")

    # Cannot report completed research without having searched/observed anything.
    s=inv.nuevo_estado()
    with patch.object(ia,"estructurado",AsyncMock(return_value=inv.TurnoIA.model_validate(finalizar()))) as model:
        try:await inv.investigar(REQ,{},estado=s,spari=True)
        except ValueError as exc:assert "sin investigar" in str(exc)
        else:raise AssertionError("False completion")
        assert model.await_count==2
    print("PASS false completion without research blocked")

if __name__=="__main__":
    asyncio.run(main())
