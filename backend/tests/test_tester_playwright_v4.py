"""Real Chromium, controlled model decisions; no external inference or pilot writes."""
import asyncio
import copy
import json
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
from pydantic import ValidationError
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import ia
from app.agentes import tester_playwright as v4, tester_e2e as e, tester_autonomo as ex
from app.validacion import interacciones as i
from playwright.async_api import async_playwright

HTML="""<!doctype html><html><body><h1>Records</h1><input aria-label="Title">
<button id="add">Add</button><p id="state">Empty</p><ul><li>Literal empty record</li></ul><section aria-label="CSV export"><button id="export">Export</button><div id="output"></div></section>
<section aria-label="Ambiguous export"><button id="ambiguous">Export ambiguous</button><div id="multiple"></div></section>
<div role="region" aria-label="First"><button>Remove</button></div>
<div role="region" aria-label="Second"><button>Remove</button></div>
<script>
const input=document.querySelector('input');
document.querySelector('#export').onclick=()=>{
  document.querySelector('#output').innerHTML='<textarea aria-label="CSV"></textarea>';
  document.querySelector('#output textarea').value='titulo\\nRecord\\n';
};
document.querySelector('#ambiguous').onclick=()=>{
  document.querySelector('#multiple').innerHTML='<textarea aria-label="A"></textarea><textarea aria-label="B"></textarea>';
};
document.querySelector('#add').onclick=()=>{
  if(input.value.trim())document.querySelector('#state').textContent=input.value.trim();
};
</script></body></html>"""
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(HTML.encode())
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_address[1]}/"
CRITERION="Add a non-empty record and reject an empty title."

def ref(vista,role,name):
    return re.search(r'- '+role+r' '+json.dumps(name)+r'.*?\[ref=(e[0-9]+)\]',vista).group(1)

async def run():
    async with async_playwright() as pw:
        b=await pw.chromium.launch()
        try:
            ctx=await i.contexto(b,url)
            try:
                page,_=await i.abrir(ctx,url)
                snap=await v4.capturar(page)
                assert ref(snap["vista"],"button","Add") in snap["referencias"]
                scoped=[x for x in snap["referencias"].values() if x["nombre"]=="Remove"]
                assert len(scoped)==2 and {x["dentro_nombre"] for x in scoped}=={"First","Second"},scoped
                # Deterministic CSV assertions, including embedded commas/quotes,
                # extra records and malformed quoting. The DOM fixture is trusted.
                await page.locator("body").evaluate("e => {const t=document.createElement('textarea');t.setAttribute('aria-label','CSV');e.append(t);}")
                expected=json.dumps([["titulo"],['QA, "quotes"'],["Second"]])
                value='titulo\n"QA, ""quotes"""\nSecond\n'
                await page.get_by_role("textbox",name="CSV").fill(value)
                csv_step=i.Paso(accion="csv_filas",rol="textbox",nombre="CSV",valor=expected)
                await i.ejecutar(page,csv_step)
                for wrong in ('titulo\n"QA, "quotes""\nSecond\n',value+"Extra\n",value.replace("titulo","title")):
                    await page.get_by_role("textbox",name="CSV").fill(wrong)
                    try:await i.ejecutar(page,csv_step)
                    except ValueError:pass
                    else:raise AssertionError("Incorrect CSV accepted")
                reordered=i.Paso(accion="csv_filas",rol="textbox",nombre="CSV",valor=json.dumps([["titulo"],["Second"],['QA, "quotes"']]))
                assert reordered.valor==csv_step.valor
                # Invented native ref, conflicting literal target, stale mapping.
                schema=v4.esquema_generacion(["one"],snap["referencias"])
                for step in ({"accion":"pulsar","ref":"e999999"},{"accion":"pulsar","ref":ref(snap["vista"],"button","Add"),"nombre":"Remove"}):
                    try:
                        g=schema.model_validate({"casos":[{"escenario":"one","pasos":[step]}]})
                        v4.compilar(g.casos[0],snap["referencias"],snap["referencias"])
                    except (ValueError,ValidationError):pass
                    else:raise AssertionError("Forged or conflicting ref accepted")
                target=ref(snap["vista"],"button","Add")
                g=schema.model_validate({"casos":[{"escenario":"one","pasos":[{"accion":"pulsar","ref":target}]}]})
                # Trusted fixture changes the DOM; old snapshot must not bind to
                # a different accessible identity.
                await page.locator("#add").evaluate("(e) => e.textContent='Another'")
                new=await v4.capturar(page)
                try:v4.compilar(g.casos[0],snap["referencias"],new["referencias"])
                except ValueError:pass
                else:raise AssertionError("Stale reference accepted")
            finally:await ctx.close()

            # A visible literal within an unnamed listitem is not an accessible
            # name. Diagnose only exact, unique, demonstrable locator mistakes.
            for literal,expected in [("Literal empty record",True),("Missing required result",False)]:
                bad=e.Caso(escenario="locator",pasos=[i.Paso(accion="visible",rol="listitem",nombre=literal)])
                hecho=await e.ejecutar_caso(b,url,bad)
                assert hecho["estado"]=="fallo"
                diag=await v4.diagnostico_localizador(b,url,bad,hecho)
                assert bool(diag)==expected,diag
            # Role count includes unnamed listitems, but unnamed clicks and
            # arbitrary empty targets remain forbidden.
            ctx=await i.contexto(b,url)
            try:
                page,_=await i.abrir(ctx,url)
                count=i.Paso(accion="cantidad",rol="listitem",nombre="",valor="1")
                await i.ejecutar(page,count)
                assert v4.compilar_compacto("count",v4.GeneracionCompacta(pasos=[{"a":"cantidad","t":["listitem"],"v":"1"}]),{},{}).pasos==[count]
                for action,role in [("pulsar","button"),("visible","listitem"),("cantidad","button")]:
                    try:i.Paso(accion=action,rol=role,nombre="",valor="1")
                    except ValueError:pass
                    else:raise AssertionError("Empty target accepted outside role count")
            finally:await ctx.close()
            # Exact row membership is a read-only scope, not a free selector.
            ctx=await i.contexto(b,url)
            try:
                page,_=await i.abrir(ctx,url)
                await i.ejecutar(page,i.Paso(accion="visible",rol="texto",nombre="Literal empty record",dentro_rol="listitem",dentro_nombre=""))
                await i.ejecutar(page,i.Paso(accion="ausente",rol="texto",nombre="Records",dentro_rol="listitem",dentro_nombre=""))
                try:i.Paso(accion="pulsar",rol="button",nombre="Add",dentro_rol="listitem",dentro_nombre="")
                except ValueError:pass
                else:raise AssertionError("Unnamed scope used for action")
            finally:await ctx.close()
            old=e.Caso(escenario="scope",pasos=[i.Paso(accion="visible",rol="texto",nombre="Literal empty record")])
            fixed,proof=await v4.reforzar_pertenencia(b,url,old)
            assert fixed and proof and fixed.pasos[0]==old.pasos[0] and fixed.pasos[1].dentro_rol=="listitem"
            outside=e.Caso(escenario="scope",pasos=[i.Paso(accion="visible",rol="texto",nombre="Records")])
            fixed,proof=await v4.reforzar_pertenencia(b,url,outside)
            assert fixed is None and not proof
            # The complementary explorer must use the same proven repair,
            # and it must still block a genuinely missing expected result.
            for literal,expected in [("Literal empty record","explorada"),("Missing expected record","pendiente_revision")]:
                seq=iter([{"accion":"interactuar","paso":{"accion":"visible","rol":"listitem","nombre":literal}},{"accion":"finalizar","motivo":"Fixture exploration finished"}])
                async def modelo_ex(tarea,system,prompt,schema,max_tokens):
                    assert schema==ex.Decision and json.loads(prompt)["referencias_verificadas"]
                    return schema.model_validate(next(seq))
                with patch.object(ia,"estructurado",side_effect=modelo_ex):
                    rr=await ex.explorar(b,url,{"criterio":"Fixture observed record"},contexto_verificado={"suite":"fixture","casos_ejecutados":[{"estado":"ok"}]})
                assert rr["estado"]==expected,rr
                if expected=="explorada":assert rr["reparaciones_localizador"] and rr["pasos"][0]["estado"]=="ok"
                else:assert not rr["reparaciones_localizador"] and rr["pasos"][0]["estado"]=="fallo"
            # Recover from a genuinely dynamic field. Wrong CSV expectations
            # must remain failures, and multiple candidates must not heal.
            def csv_case(scope,button,expected):
                return e.Caso(escenario="csv",pasos=[i.Paso(accion="ausente",rol="textbox",nombre=scope),i.Paso(accion="pulsar",rol="button",nombre=button),i.Paso(accion="visible",rol="textbox",nombre=scope),i.Paso(accion="csv_filas",rol="textbox",nombre=scope,valor=json.dumps([["titulo"],[expected]]))])
            for scope,button,expected,should_heal,should_pass in [("CSV export","Export","Record",True,True),("CSV export","Export","Wrong",True,False),("Ambiguous export","Export ambiguous","Record",False,False)]:
                bad=csv_case(scope,button,expected)
                hecho=await e.ejecutar_caso(b,url,bad)
                assert hecho["estado"]=="fallo",hecho
                fixed,diag,obs=await v4.reparar_dinamico(b,url,bad,hecho)
                assert bool(fixed)==should_heal,(diag,obs)
                if fixed:
                    assert [x.accion for x in fixed.pasos]==[x.accion for x in bad.pasos]
                    assert [x.valor for x in fixed.pasos]==[x.valor for x in bad.pasos]
                    e.validar_flujo(fixed.pasos)
                    result=await e.ejecutar_caso(b,url,fixed)
                    assert (result["estado"]=="ok")==should_pass,result
            import os
            d={"escenarios":[{"id":"one"}],"intentos":{"one":3},"revision":1,"feedback":{"one":"previous rejection"},"replanificar":True}
            with patch.dict(os.environ,{"OPENMELD_TESTER_REPAIR_ROUND":v4.REVISION_HEALER}):
                assert v4.abrir_ronda_reparacion(d) and d["intentos"]["one"]==3 and d["revision"]==1
                assert v4._intentos_ronda(d,"one")==0 and v4._revision_ronda(d)==0
                d["intentos"]["one"]+=1
                assert not v4.abrir_ronda_reparacion(d) and v4._intentos_ronda(d,"one")==1
            h={"id":"H001","criterio":CRITERION,"estado":"revisada","enfoque":"Records","comprobacion":None}
            calls=[]
            prompt_bytes=[]
            schema_bytes=[]
            persisted=[]
            pause=False
            async def guardar(historia,data):
                nonlocal pause
                persisted.append(copy.deepcopy(data))
                if set(data["casos"])=={"positive"}:
                    pause=True
            async def pausa():return pause
            def scenarios():
                return [{"id":"positive","objetivo":"Add a real record","resultado":"QA title exists","modo":"flujo"},
                        {"id":"negative","objetivo":"Reject empty title after a real add","resultado":"QA title persists","modo":"flujo"}]
            def positive(v):
                return [{"accion":"ausente","rol":"texto","nombre":"QA title"},
                        {"accion":"rellenar","ref":ref(v,"textbox","Title"),"valor":"QA title"},
                        {"accion":"pulsar","ref":ref(v,"button","Add")},
                        {"accion":"visible","rol":"texto","nombre":"QA title"}]
            async def model(tarea,system,prompt,schema,max_tokens):
                c=json.loads(prompt)
                calls.append(schema.__name__)
                prompt_bytes.append(len((system+prompt).encode("utf-8")))
                schema_bytes.append(len(json.dumps(schema.model_json_schema()).encode("utf-8")))
                if schema==e.PlanPruebas:
                    return schema(accion="planificar",escenarios=scenarios())
                if schema==v4.GeneracionCompacta:
                    k=c["escenario"]["id"]
                    def compact(steps):
                        return [{"a":x["accion"],"t":[x["ref"]] if x.get("ref") else [x["rol"],x["nombre"]],"v":x.get("valor","")} for x in steps]
                    if k=="positive":
                        return schema(pasos=compact(positive(c["vista_real"])))
                    assert k=="negative",c
                    if "negative" not in c["feedback"]:
                        return schema(pasos=[{"a":"visible","t":["heading","Records"],"v":""}])
                    steps=positive(c["vista_real"])+[
                        {"accion":"rellenar","ref":ref(c["vista_real"],"textbox","Title"),"valor":""},
                        {"accion":"pulsar","ref":ref(c["vista_real"],"button","Add")},
                        {"accion":"visible","rol":"texto","nombre":"QA title"},
                        {"accion":"ausente","rol":"texto","nombre":"Empty"}]
                    return schema(pasos=compact(steps))
                if schema==e.Cobertura:
                    assert set(x["escenario"] for x in c["casos"])=={"positive","negative"}
                    assert all(x["estado"]=="ok" for x in c["ensayo"].values())
                    return schema(suficiente=True,escenarios_cubiertos=["positive","negative"],motivo="Both transitions and rejection checked.")
                raise AssertionError(schema)
            with patch.object(ia,"estructurado",side_effect=model):
                result=await v4.preparar(b,url,h,pausa,guardar,"verified-tree-A")
                assert result==(None,"pausa"),result
                assert calls==["PlanPruebas","GeneracionCompacta"],calls
                assert set(h["borrador_e2e_v4"]["casos"])=={"positive"}
                # Simulate process reload: only persistent story data survives.
                h=copy.deepcopy(h);pause=False
                async def save_resume(historia,data):persisted.append(copy.deepcopy(data))
                suite,motivo=await v4.preparar(b,url,h,lambda: asyncio.sleep(0,result=False),save_resume,"verified-tree-A")
            assert suite and not motivo,motivo
            assert calls==["PlanPruebas","GeneracionCompacta","GeneracionCompacta","GeneracionCompacta","Cobertura"],calls
            casos=e.suite_valida(h,suite)
            for c in casos:
                hecho=await e.ejecutar_caso(b,url,c)
                assert hecho["estado"]=="ok",hecho
            assert "ref" not in json.dumps(suite),suite
            # Frozen suite mutations fail, and source revisions invalidate drafts.
            frozen=copy.deepcopy(suite);frozen["casos"][0]["pasos"].pop()
            try:e.suite_valida(h,frozen)
            except ValueError:pass
            else:raise AssertionError("Altered frozen suite accepted")
            assert not v4._recuperar(h,"verified-tree-B")["casos"]
            tampered=copy.deepcopy(h);tampered["borrador_e2e_v4"]["casos"].clear()
            try:v4._recuperar(tampered,"verified-tree-A")
            except ValueError:pass
            else:raise AssertionError("Altered draft accepted")
            # Actual failed assertion stays failed; no automatic healing of the
            # expected outcome. Rebuild a fresh test with a wrong expectation.
            wrong=copy.deepcopy(casos[0])
            wrong.pasos[-1]=i.Paso(accion="visible",nombre="Wrong expected title")
            res=await e.ejecutar_caso(b,url,wrong)
            assert res["estado"]=="fallo"
            old=len(json.dumps(e.Generacion.model_json_schema()).encode())
            new=len(json.dumps(v4.GeneracionCompacta.model_json_schema()).encode())
            report={"mode":"controlled_model_real_chromium","calls":calls,"legacy_schema_bytes":old,"v4_schema_bytes":new,
                    "schema_reduction_percent":round(100*(1-new/old),2),"prompt_bytes_by_call":prompt_bytes,
                    "schema_bytes_by_call":schema_bytes,"saved_cases":len(casos),"checkpoint_writes":len(persisted),
                    "assertions":["native refs","scoped duplicate","forged ref","stale ref","single-case retry","resume without planner","frozen suite tamper","draft tamper","source identity","real assertion failure"]}
            print(json.dumps(report,ensure_ascii=True),flush=True)
        finally:await b.close()
if __name__=="__main__":
    try:asyncio.run(run())
    finally:server.shutdown();server.server_close()
