"""Real Chromium, a benign local form and simulated model decisions; no external execution."""
import asyncio,json,os,sys,threading
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import ia
from app.agentes import tester_autonomo as tester
from app.validacion import navegador,interacciones as i
from app.orquestacion_v2 import Comprobacion

HTML="""<!doctype html><html lang="es"><body><h1>Inventario de prueba</h1>
<label>Producto <input id="producto"></label>
<label>Cantidad <input id="cantidad" type="number"></label>
<button id="agregar">Agregar</button><section id="resultado"></section>
<a href="/preview/test/redirect">Salida</a>
<button id="post">Solicitud no autorizada</button>
<script>
document.querySelector('#agregar').onclick=()=>{
 const n=Number(document.querySelector('#cantidad').value);
 document.querySelector('#resultado').textContent=n>0
 ?document.querySelector('#producto').value+' registrado'
 :'Cantidad inválida';
};
document.querySelector('#post').onclick=()=>fetch('/preview/test/write',{method:'POST'}).catch(()=>{});
</script></body></html>"""
externos=[]; escrituras=[]
class Externo(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        externos.append(self.path);self.send_response(200);self.end_headers();self.wfile.write(b"outside")
outside=ThreadingHTTPServer(("127.0.0.1",0),Externo)
class App(BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_GET(self):
        if self.path=="/preview/test/redirect":
            self.send_response(302);self.send_header("Location",f"http://127.0.0.1:{outside.server_address[1]}/external");self.end_headers();return
        self.send_response(200);self.send_header("Content-Type","text/html; charset=utf-8");self.end_headers();self.wfile.write(HTML.encode())
    def do_POST(self):
        escrituras.append(self.path);self.send_response(200);self.end_headers()
server=ThreadingHTTPServer(("127.0.0.1",0),App)
for s in (server,outside):threading.Thread(target=s.serve_forever,daemon=True).start()
url=f"http://127.0.0.1:{server.server_address[1]}/preview/test/"
def paso(accion,rol="texto",nombre="",valor=""):
    return {"accion":accion,"rol":rol,"nombre":nombre,"valor":valor}
validos=[paso("ausente",nombre="Prueba A registrado"),paso("rellenar","label","Producto","Prueba A"),
         paso("rellenar","label","Cantidad","2"),paso("pulsar","button","Agregar"),paso("visible",nombre="Prueba A registrado")]
invalidos=[paso("ausente",nombre="Cantidad inválida"),paso("rellenar","label","Cantidad","0"),paso("pulsar","button","Agregar"),paso("visible",nombre="Cantidad inválida")]
def historia(id,criterio,pasos=None):
    return {"id":id,"criterio":criterio,"estado":"revisada","enfoque":"fixture","comprobacion":Comprobacion(tipo="recorrido",pasos=pasos).model_dump() if pasos else None}

async def run():
    h=[historia("H001","Crear producto en la interfaz",validos),historia("H002","Rechazar cantidad inválida",invalidos),
       historia("H003","Autenticación SSO"),historia("H004","Comprobar un resultado inexistente",[paso("ausente",nombre="Nunca existe"),paso("pulsar","button","Agregar"),paso("visible",nombre="Nunca existe")])]
    # No static label alone may satisfy a journey.
    try:Comprobacion(tipo="recorrido",pasos=[paso("pulsar","button","Agregar"),paso("visible",nombre="Inventario de prueba")])
    except ValueError:pass
    else:raise AssertionError("static proof accepted")
    scripts={
        h[0]["criterio"]:iter([*({"accion":"interactuar","paso":p} for p in validos),{"accion":"finalizar","motivo":"Se probó el formulario de prueba."}]),
        h[1]["criterio"]:iter([*({"accion":"interactuar","paso":p} for p in invalidos),{"accion":"finalizar","motivo":"Se comprobó el caso inválido."}]),
        h[2]["criterio"]:iter([{"accion":"interactuar","paso":paso("visible",nombre="Inventario de prueba")},{"accion":"finalizar","motivo":"La pantalla no demuestra SSO."}])
    }
    observaciones=[]
    async def modelo(tarea,system,prompt,schema,max_tokens):
        assert tarea=="pruebas" and schema==tester.Decision
        c=json.loads(prompt);observaciones.append(c)
        assert "Grill Me" in system and "Inventario de prueba" in c["observacion"]["vista"]
        return schema.model_validate(next(scripts[c["criterio"]]))
    with patch.object(ia,"estructurado",side_effect=modelo):
        r=await tester.probar(url,h)
    assert [x["estado"] for x in r]==["verificada","verificada","pendiente_revision","fallida"],r
    assert len(r[0]["pasos"])==5 and all(x["estado"]=="ok" for x in r[0]["exploracion"]["pasos"])
    assert any("Prueba A registrado" in x["observacion"]["vista"] for x in observaciones)
    assert any("Cantidad inválida" in x["observacion"]["vista"] for x in observaciones)
    assert r[3]["pasos"][-1]["estado"]=="fallo"
    # Agent cannot override a failed test; exploratory failure is pending, not certified.
    seq=iter([{"accion":"interactuar","paso":paso("visible",nombre="No aparece")},{"accion":"finalizar","motivo":"Exploración terminada"}])
    async def model2(*a,**k):return tester.Decision.model_validate(next(seq))
    with patch.object(ia,"estructurado",side_effect=model2):
        pending=await tester.probar(url,[h[0]])
    assert pending[0]["estado"]=="pendiente_revision"
    # A real defect found beyond the approved zero test: negatives were accepted.
    global HTML
    original=HTML
    negative=historia("H005","Rechazar cantidades cero y negativas",invalidos)
    secuencia=[{**p,"valor":"-1"} if p["accion"]=="rellenar" else p for p in invalidos]
    decisiones=iter({"accion":"interactuar","paso":p} for p in secuencia)
    async def revisar(tarea,system,prompt,schema,max_tokens):
        if schema==tester.RevisionHallazgo:
            ctx=json.loads(prompt)
            assert ctx["reproduccion"][-1]["estado"]=="fallo"
            assert len(ctx["reproduccion"])==len(secuencia)
            return schema(pertinente=True,motivo="La cantidad negativa debe rechazarse.")
        return schema.model_validate(next(decisiones))
    HTML=original.replace("textContent=n>0","textContent=n!==0")
    try:
        with patch.object(ia,"estructurado",side_effect=revisar):
            fallo=await tester.probar(url,[negative])
        assert fallo[0]["estado"]=="fallida",fallo
        caso=fallo[0]["nuevo_caso"]
        assert [i.Paso.model_validate(p) for p in caso["pasos"]]==[i.Paso.model_validate(p) for p in secuencia]
        negative["regresiones_exploratorias"]=[caso]
        with patch.object(ia,"estructurado",side_effect=AssertionError("No se puede omitir una regresion fallida")):
            otra=await tester.probar(url,[negative])
        assert otra[0]["estado"]=="fallida" and otra[0]["regresiones"][0]["estado"]=="fallo"
    finally:HTML=original
    async def terminado(*a,**k):
        return tester.Decision(accion="finalizar",motivo="Regresion corregida.")
    with patch.object(ia,"estructurado",side_effect=terminado):
        corregido=await tester.probar(url,[negative])
    assert corregido[0]["estado"]=="verificada" and corregido[0]["regresiones"][0]["estado"]=="ok",corregido
    from playwright.async_api import async_playwright
    async with async_playwright() as pw:
        b=await pw.chromium.launch()
        try:
            ctx=await i.contexto(b,url);page,_=await i.abrir(ctx,url)
            await page.get_by_role("button",name="Solicitud no autorizada").click()
            await page.wait_for_timeout(250)
            try:await page.get_by_role("link",name="Salida").click(timeout=1500)
            except Exception:pass
            await ctx.close()
        finally:await b.close()
    assert not externos and not escrituras,(externos,escrituras)
    print("Tester: real Chromium, approved multi-step form and negative case, autonomous observations, failed assertion, unsupported SSO stays pending, external redirect/POST blocked")
try:asyncio.run(run())
finally:
    for s in (server,outside):s.shutdown();s.server_close()
