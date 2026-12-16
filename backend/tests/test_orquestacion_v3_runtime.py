"""Independent structural and real Chromium regressions for V3.

The UI fixture is local, trusted and synthetic. The restart is a real subprocess
restart at the same origin, not a mock, with a fresh browser context per case.
"""
import asyncio,sys,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app import orquestacion_v3 as v3
from app.agentes import planificador as p,tester_e2e as t
from app.validacion import interacciones as i,preview_reiniciable as server
from app.dependencias_integracion import _herramienta_mpl,LICENCIAS
from playwright.async_api import async_playwright
import httpx

def fails(fn):
    try:fn()
    except ValueError:return
    raise AssertionError("expected rejection")

def structural():
    pr={"requisitos":{"criterios_aceptacion":["A","B"]},"spari":False,"trasplante":False}
    cs=[{"repo":"sample/app","commit":"a"*40,"sha256":"b"*64,"licencia":"MIT","estrategia":"base"}]
    cfg={"proveedor":"codex","modelo":"m","sesion":"s1","revision":"r1","roles":{}}
    k=v3.identidad(pr,cs,"",cfg,None)
    assert k==v3.identidad(pr,cs,"",{**cfg,"sesion":"s2","revision":"r2"},None)
    assert k!=v3.identidad(pr,cs,"",{**cfg,"modelo":"other"},None)
    assert k!=v3.identidad(pr,[{**cs[0],"sha256":"c"*64}],"",cfg,None)
    assert k!=v3.identidad(pr,cs,"changed",cfg,None)
    assert k!=v3.identidad({**pr,"requisitos":{"criterios_aceptacion":["C"]}},cs,"",cfg,None)
    old={"version":v3.VERSION,"clave":k,"fase":"contrato","estado":{"final":{"x":1}}}
    saved,origin=v3.recuperar({**pr,"estado_planificacion":old},cs,"",cfg,None)
    assert saved==old and saved is not old and origin=="v3"
    proposal={"cobertura":[{"requisito":"A"},{"requisito":"B"}]}
    assert v3.validar_coordinacion(p.Coordinacion(resumen="ok",dependencias={"A":[],"B":["A"]}),proposal)
    for ds in (None,{"A":[]},{"A":["B"],"B":["A"]},{"A":[],"B":["C"]},{"A":[],"B":["A","A"]}):
        fails(lambda:v3.validar_coordinacion(p.Coordinacion(resumen="bad",dependencias=ds),proposal))
    # Static Vite + read-only donor is the same base build/lock, not a
    # multi-runtime conversion. Native mounts or services remain ineligible.
    base={"estrategia":"base","evidencia":{"host_vite":True}}
    donor={"estrategia":"fuente","evidencia":{"componente":None}}
    service={"nombre":"web","codigo":True,"comando":["node","node_modules/vite/bin/vite.js","preview","--host","0.0.0.0","--port","4173"]}
    infra={"perfil":"docker-general-v1","servicios":[service],"entrada":"web","puerto":4173,
           "build":[{"servicio":"web","comando":["npm","ci","--offline"]},{"servicio":"web","comando":["npm","run","build"]}]}
    q={"infraestructura":infra}
    assert v3._equivalente_vite(q,[base])
    assert v3._equivalente_vite(q,[base,donor])
    assert not v3._equivalente_vite(q,[base,{**donor,"estrategia":"montaje"}])
    assert not v3._equivalente_vite(q,[base,{**donor,"evidencia":{"componente":{"tag":"x"}}}])
    assert not v3._equivalente_vite(q,[base,{"evidencia":{}}])
    assert not v3._equivalente_vite({"infraestructura":{**infra,"servicios":[{**service,"secretos":["KEY"]}]}},[base,donor])
    assert not v3._equivalente_vite({"infraestructura":{**infra,"servicios":[service,{"nombre":"api"}]}},[base,donor])
    print("PASS static Vite equivalence with read-only donor; mounts and runtimes excluded")
    meta={"name":"lightningcss","version":"1.33.0","license":"MPL-2.0","repository":{"type":"git","url":"https://github.com/parcel-bundler/lightningcss.git"}}
    lock={"version":"1.33.0","license":"MPL-2.0","dev":True,"resolved":"https://registry.npmjs.org/lightningcss/-/lightningcss-1.33.0.tgz"}
    assert _herramienta_mpl("node_modules/lightningcss",lock,meta,True)
    assert not _herramienta_mpl("node_modules/lightningcss",lock,meta,False)
    assert not _herramienta_mpl("node_modules/lightningcss",{**lock,"dev":False},meta,True)
    assert not _herramienta_mpl("node_modules/lightningcss",lock,{**meta,"version":"1.33.1"},True)
    assert "MPL-2.0" not in LICENCIAS
    print("PASS stable phase identity, changed content/model invalidation, exact DAG, scoped MPL tool policy")

def step(a,rol="texto",nombre="",valor=""):
    return i.Paso(accion=a,rol=rol,nombre=nombre,valor=valor)
persist="Los datos se conservan al recargar y reiniciar la aplicacion local."
mobile="La interfaz funciona en pantalla movil."
state=[step("cantidad","heading","Guardado","0"),step("pulsar","button","Guardar"),step("cantidad","heading","Guardado","1")]
reload=step("recargar")
restart=step("reiniciar")
assert_saved=step("cantidad","heading","Guardado","1")
seq=state+[reload,assert_saved,restart,assert_saved]
mob=[step("viewport_movil")]+state+[step("sin_desbordamiento")]
def caso(pasos):return t.Caso(escenario="estado",pasos=pasos)

def validation():
    assert t.validar_obligaciones(persist,[caso(seq)])
    assert t.validar_obligaciones(mobile,[caso(mob)])
    fails(lambda:t.validar_obligaciones(persist,[caso(state+[reload,assert_saved])]))
    fails(lambda:t.validar_obligaciones(persist,[caso([step("visible","heading","App"),step("pulsar","button","Guardar"),step("visible","heading","App"),reload,step("visible","heading","App"),restart,step("visible","heading","App")])]))
    fails(lambda:t.validar_obligaciones(mobile,[caso(state)]))
    fails(lambda:i.Paso(accion="reiniciar",nombre="external"))
    assert t.persistencia_web(persist)
    assert not t.persistencia_web("La base de datos conserva registros al reiniciar")
    print("PASS missing restart, unchanged title, missing mobile and model parameters rejected")

HTML="""<!doctype html><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><body><h1>App</h1><button>Guardar</button><div id="state"></div><script>const s=document.querySelector('#state');function mostrar(){s.innerHTML='<h2>Guardado</h2>'}if(localStorage.getItem('qa'))mostrar();document.querySelector('button').onclick=()=>{localStorage.setItem('qa','1');mostrar()}</script></body>"""
async def browser_tests(root):
    async with async_playwright() as pw:
        b=await pw.chromium.launch()
        try:
            for label,html,steps,ok in [
                ("persistencia",HTML,seq,True),
                ("memoria",HTML.replace("if(localStorage.getItem('qa'))mostrar();","").replace("localStorage.setItem('qa','1');",""),seq,False),
                ("movil",HTML,mob,True),
                ("desborde",HTML.replace("<body>","<body style='width:1500px'>"),mob,False)]:
                (root/"index.html").write_text(html,encoding="utf-8")
                async with server.servir("qa-static",root,"http://127.0.0.1:8080/previa/") as url:
                    async with httpx.AsyncClient(trust_env=False) as http:
                        r=await http.get(url)
                        assert r.status_code==404
                    ctx=await i.contexto(b,url)
                    page,_=await i.abrir(ctx,url)
                    actual=True
                    try:
                        for s in steps:await i.ejecutar(page,s)
                    except Exception as exc:
                        actual=False
                        if ok:raise
                    finally:await ctx.close()
                    assert actual==ok,(label,actual,ok)
                    print("PASS",label, "accepted" if ok else "rejected")
        finally:await b.close()

if __name__=="__main__":
    structural();validation()
    with tempfile.TemporaryDirectory(prefix="qa-v3-runtime-") as d:
        asyncio.run(browser_tests(Path(d)))
