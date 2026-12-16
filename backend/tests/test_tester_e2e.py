"""Adversarial browser acceptance fixtures, real Chromium, simulated role decisions."""
import asyncio,json,sys,tempfile,threading,copy
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import ia
from app.agentes import tester_e2e as t,tester_autonomo as ex
from app.validacion import interacciones as i

HTML="""<!doctype html><html><body><h1>Inventario</h1>
<table aria-label="Productos"><tbody>
<tr aria-label="Producto A"><td>A</td><td><button aria-label="Eliminar" id="a">Eliminar</button></td></tr>
<tr aria-label="Producto B"><td>B</td><td><button aria-label="Eliminar" id="b">Eliminar</button></td></tr>
</tbody></table><p id="mensaje"></p>
<script>
document.getElementById('a').onclick=()=>{
document.getElementById('mensaje').textContent='Eliminado';
document.querySelector('[aria-label="Producto A"]').remove();
};
</script></body></html>"""
modo="sin_funcion"
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        if modo=="sin_funcion":s="<html><body><h1>Inventario</h1><p>Productos: 3</p></body></html>"
        elif modo=="boton_noop":s=HTML.replace("document.querySelector('[aria-label=\"Producto A\"]').remove();","")
        elif modo=="equivocado":s=HTML.replace("document.querySelector('[aria-label=\"Producto A\"]').remove();","document.querySelector('[aria-label=\"Producto B\"]').remove();")
        else:s=HTML
        self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.end_headers();self.wfile.write(s.encode())
server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
threading.Thread(target=server.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_address[1]}/"
def p(accion,rol="texto",nombre="",valor="",dentro_rol=None,dentro_nombre=""):
    return i.Paso(accion=accion,rol=rol,nombre=nombre,valor=valor,dentro_rol=dentro_rol,dentro_nombre=dentro_nombre)
def historia(criterio):
    return {"id":"H001","criterio":criterio,"estado":"revisada","enfoque":"fixture",
            "comprobacion":{"tipo":"texto_visible","texto":"Inventario"}}
def plan(modo="flujo"):
    return t.PlanPruebas(accion="planificar",escenarios=[t.Escenario(id="eliminar",objetivo="Eliminar exactamente A",resultado="A deja de existir y B se conserva",modo=modo)])
pasos=[p("cantidad","row","Producto A","1"),p("cantidad","row","Producto B","1"),
       p("pulsar","button","Eliminar",dentro_rol="row",dentro_nombre="Producto A"),
       p("cantidad","row","Producto A","0"),p("cantidad","row","Producto B","1")]
caso=t.Caso(escenario="eliminar",pasos=pasos)

async def run(trace_dir):
    global modo
    # The CLI previously produced a negative-case assertion with an empty
    # locator. Reject this in the wire contract, but preserve empty field values.
    from pydantic import ValidationError
    try:t.Generacion.model_validate({"casos":[{"escenario":"negativo","pasos":[{"accion":"ausente","rol":"texto","nombre":""}]}]})
    except ValidationError:pass
    else:raise AssertionError("Empty UI locator accepted")
    for paso in ({"accion":"rellenar","rol":"textbox","nombre":"Titulo","valor":""}, {"accion":"recargar"}, {"accion":"viewport_movil"}):
        dto=t.Generacion.model_validate({"casos":[{"escenario":"x","pasos":[paso]}]}).casos[0]
        t.Caso.model_validate(dto.model_dump())
    h=historia("Eliminar productos del inventario")
    # Exact audit reproducer: static text does not qualify for functional requirement,
    # even if the proposed reviewer would approve and explorer immediately finishes.
    async def insuficiente(tarea,system,prompt,schema,max_tokens):
        if schema==t.PlanPruebas:return plan("visual")
        if schema==t.Generacion:return schema(casos=[t.Caso(escenario="eliminar",pasos=[p("visible","heading","Inventario")])])
        raise AssertionError("A structural rejection must occur before approval.")
    with patch.object(ia,"estructurado",side_effect=insuficiente):
        r=await t.probar(url,[h])
    assert r[0]["estado"]=="pendiente_revision" and not h.get("suite_e2e"),r
    # Reject a toast-only test independently, then accept the actual state assertions.
    candidatos=[t.Caso(escenario="eliminar",pasos=[p("ausente",nombre="Eliminado"),pasos[2],p("visible",nombre="Eliminado")]),caso]
    revisiones=[]; guardadas=[]
    async def modelo(tarea,system,prompt,schema,max_tokens):
        ctx=json.loads(prompt)
        if schema==t.PlanPruebas:
            assert tarea=="planificacion"
            return plan()
        if schema==t.Generacion:
            assert tarea=="pruebas"
            return schema(casos=[candidatos[len(revisiones)]])
        if schema==t.Cobertura:
            assert tarea=="orquestacion"
            revisiones.append(ctx)
            return schema(suficiente=len(revisiones)>1,escenarios_cubiertos=["eliminar"] if len(revisiones)>1 else [],motivo="Comprobar estado real; un aviso no basta." if len(revisiones)==1 else "A desaparece y B se conserva.")
        if schema==ex.Decision:
            context=json.loads(prompt)
            assert context["e2e_verificada"]["casos_ejecutados"] and all(x["estado"]=="ok" for x in context["e2e_verificada"]["casos_ejecutados"])
            return schema(accion="finalizar",motivo="Exploracion concluida.")
        raise AssertionError(schema)
    async def guardar(h,suite):
        guardadas.append(copy.deepcopy(suite))
    with patch.object(ia,"estructurado",side_effect=modelo):
        r=await t.probar(url,[h],guardar=guardar,trace_dir=trace_dir)
    assert len(guardadas)==1 and len(revisiones)==2 and r[0]["estado"]=="fallida",r
    assert r[0]["e2e"]["casos"][0]["pasos"][0]["estado"]=="fallo"
    assert (trace_dir/r[0]["e2e"]["casos"][0]["traza"]).is_file()
    congelada=copy.deepcopy(h["suite_e2e"])
    async def no_regenerar(tarea,system,prompt,schema,max_tokens):
        assert schema==ex.Decision,"A frozen suite must not be regenerated."
        return schema(accion="finalizar",motivo="Exploracion concluida.")
    with patch.object(ia,"estructurado",side_effect=no_regenerar):
        for modo in ("boton_noop","equivocado"):
            r=await t.probar(url,[h],guardar=guardar)
            assert r[0]["estado"]=="fallida" and not t.resultado_completo(h,r[0]),(modo,r)
            assert h["suite_e2e"]==congelada
        modo="correcto"
        r=await t.probar(url,[h],guardar=guardar)
    assert r[0]["estado"]=="verificada" and t.resultado_completo(h,r[0]),r
    assert len(guardadas)==1 and h["suite_e2e"]==congelada
    falso=copy.deepcopy(r[0]);falso["e2e"]["casos"][0]["pasos"].pop()
    assert not t.resultado_completo(h,falso)
    otro=copy.deepcopy(h);otro["suite_e2e"]["casos"][0]["pasos"].pop()
    assert not t.resultado_completo(otro,r[0])
    # No unsupported claims can be upgraded by a visible label.
    sso=historia("Autenticación SSO")
    with patch.object(ia,"estructurado",side_effect=AssertionError("SSO requires a specific proof")):
        rr=await t.probar(url,[sso])
    assert rr[0]["estado"]=="pendiente_revision"
    # Reject typing a value and immediately reading the same input as business evidence.
    try:t.validar_flujo([p("valor","textbox","Nombre",""),p("rellenar","textbox","Nombre","Prueba"),p("valor","textbox","Nombre","Prueba")])
    except ValueError:pass
    else:raise AssertionError("Input echo is not functional evidence.")
    print("E2E: false static pass blocked; independent review rejects toast; absent control, no-op and wrong record fail; same frozen suite passes after correction; trace and final gate checked.")

try:
    with tempfile.TemporaryDirectory() as tmp:asyncio.run(run(Path(tmp)))
finally:server.shutdown();server.server_close()
