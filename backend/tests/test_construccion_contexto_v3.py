"""Regression: the executor retains valid source references across role calls."""
import asyncio,json,sys
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import ia
from app.agentes import construccion_autonoma as ex

h={"id":"H001","criterio":"Cambiar titulo","enfoque":"Actualizar titulo","archivos":["src/a.js","src/b.js"],"nuevos":[],"firmas":[],"revision":None,"comprobacion":None}
before={"src/a.js":"export const a = 'old'","src/b.js":"export const b = 'old'"}
async def run():
    calls=[]
    async def decide(tarea,system,prompt,schema,max_tokens):
        ctx=json.loads(prompt)
        if tarea=="pruebas":return schema(decision="aprobar",evidencia="Cambio limitado a la historia")
        calls.append(ctx)
        refs={r["archivo"]:r for r in ctx["contexto_fragmentos"]}
        assert set(refs)==set(before)
        if len(calls)<=2:return schema(accion="leer",archivo="src/a.js")
        if len(calls)==3:
            assert "repetida" in ctx["ultimo_resultado"]["error"]
            return schema(accion="editar",archivo="src/b.js",referencia=refs["src/b.js"]["referencia"],buscar="'old'",reemplazar="'new'",motivo="Cambiar titulo")
        assert refs["src/b.js"]["texto"].endswith("'new'")
        assert refs["src/b.js"]["referencia"]!=next(r["referencia"] for r in calls[0]["contexto_fragmentos"] if r["archivo"]=="src/b.js")
        return schema(accion="finalizar",motivo="Cambio revisado")
    with patch.object(ia,"estructurado",side_effect=decide):
        after,review,_=await ex.ejecutar(h,before)
    assert after["src/b.js"].endswith("'new'") and before["src/b.js"].endswith("'old'")
    assert review["decision"]=="aprobar" and len(calls)==4
    async def repeated(tarea,system,prompt,schema,max_tokens):
        return schema(accion="leer",archivo="src/a.js")
    with patch.object(ia,"estructurado",side_effect=repeated):
        after,review,_=await ex.ejecutar(h,before)
    assert after is None and review["decision"]=="bloquear"
    # The reviewer sees a complete cross-file proposal, never half a contract.
    roles=[]
    async def batch(tarea,system,prompt,schema,max_tokens):
        ctx=json.loads(prompt);roles.append(tarea)
        if tarea=="adaptacion":
            return schema(decision="cambiar",motivo="Consistent two-file change",cambios=[
                {"archivo":r,"buscar":"'old'","reemplazar":"'new'","motivo":"update"} for r in before])
        assert all(t.endswith("'new'") for t in ctx["despues"].values())
        return schema(decision="aprobar",evidencia="Complete scoped proposal")
    with patch.object(ia,"estructurado",side_effect=batch):
        after,review,_=await ex.ejecutar(h,before,lote=True)
    assert roles==["adaptacion","pruebas"] and all(t.endswith("'new'") for t in after.values())
    async def invalid(tarea,system,prompt,schema,max_tokens):
        assert tarea=="adaptacion"
        return schema(decision="cambiar",motivo="bad",cambios=[{"archivo":"../outside.js","buscar":"old","reemplazar":"new","motivo":"bad"}])
    with patch.object(ia,"estructurado",side_effect=invalid):
        after,review,_=await ex.ejecutar(h,before,lote=True)
    assert after is None and review["decision"]=="solicitar_cambios"
    assert not ex.admite_lote({**h,"nuevos":["src/c.js"]},before)
    assert not ex.admite_lote({**h,"trasplante":{"fuentes":[{"estrategia":"fuente"}]}},before)
    source={"src/a.js":"same\nlabel = 'old'\nsame\n"}
    def ed(desde,hasta,new):
        return ex.EdicionLote(archivo="src/a.js",desde=desde,hasta=hasta,reemplazar=new,motivo="test")
    out=ex.aplicar_lote(source,[ed(3,3,"third"),ed(1,1,"first\ninsert")])
    assert out["src/a.js"]=="first\ninsert\nlabel = 'old'\nthird\n"
    for edits in ([ed(1,2,"a"),ed(2,3,"b")],[ed(4,4,"x")],[ed(1,1,"same")]):
        try:ex.aplicar_lote(source,edits)
        except ValueError:pass
        else:raise AssertionError("Invalid range accepted")
    assert source["src/a.js"].startswith("same")
    assert ex.aplicar_lote(source,[ed(2,2,"label = 'new'")])["src/a.js"].splitlines()[1]=="label = 'new'"
    print("PASS line ranges address repeated lines, preserve original coordinates, reject overlaps/out-of-range/no-change")
    # A validated draft is durable before independent review. Resumption
    # revalidates the exact input, not a previously approved verdict.
    saved={}
    async def persist(d):
        saved.update(d)
    async def interrupted(tarea,system,prompt,schema,max_tokens):
        if tarea=="adaptacion":
            return schema(decision="cambiar",motivo="update",cambios=[
                {"archivo":"src/a.js","desde":1,"hasta":1,"reemplazar":"export const a = 'new'","motivo":"update"}])
        assert saved and tarea=="pruebas"
        raise ia.IAConexionInterrumpida("test interrupted review")
    with patch.object(ia,"estructurado",side_effect=interrupted):
        try:await ex.ejecutar(h,before,lote=True,guardar=persist)
        except ia.IAConexionInterrumpida:pass
        else:raise AssertionError("expected interruption")
    assert saved["entrada"]==ex.hash_estado(before) and before["src/a.js"].endswith("'old'")
    async def review_only(tarea,system,prompt,schema,max_tokens):
        assert tarea=="pruebas"
        ctx=json.loads(prompt)
        assert ctx["despues"]["src/a.js"].endswith("'new'")
        # Reconstruct the original exactly from final text and original ranges.
        for r,t in ctx["despues"].items():
            lines=t.splitlines(keepends=True)
            for i,j,k,l,old in reversed(ctx["cambios_originales"][r]):
                lines[k-1:l]=[old]
            assert "".join(lines)==before[r]
        return schema(decision="aprobar",evidencia="Review after interruption")
    with patch.object(ia,"estructurado",side_effect=review_only):
        after,review,_=await ex.ejecutar(h,before,lote=True,borrador=saved)
    assert review["decision"]=="aprobar" and after["src/a.js"].endswith("'new'")
    assert ex.hash_estado(before)!=ex.hash_estado(after)
    calls=[]
    async def changed_input(tarea,system,prompt,schema,max_tokens):
        calls.append(tarea)
        return schema(decision="bloqueo",motivo="Changed input",cambios=[])
    with patch.object(ia,"estructurado",side_effect=changed_input):
        result=await ex.ejecutar(h,after,lote=True,borrador=saved)
    assert calls==["adaptacion"] and result[0] is None
    print("PASS durable draft resumes at reviewer only; changed input invalidates draft")
    print("PASS retained exact reads, renewed references, no-progress block, atomic cross-file review and scope rejection")
asyncio.run(run())
