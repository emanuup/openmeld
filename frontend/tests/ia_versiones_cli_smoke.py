"""Read-only automatic version monitor, without waiting 30 minutes."""
import re
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as p:
    try: browser=p.chromium.launch()
    except Exception: browser=p.chromium.launch(channel="chrome")
    page=browser.new_page(viewport={"width":390,"height":844})
    page.add_init_script("""(() => {
      const si=window.setInterval.bind(window),ci=window.clearInterval.bind(window);
      const st=window.setTimeout.bind(window),ct=window.clearTimeout.bind(window);
      let tick=null,init=null;
      window.setInterval=(fn,ms,...args)=>{if(ms===1800000){tick=()=>fn(...args);return 987654400;}return si(fn,ms,...args);};
      window.clearInterval=id=>{if(id===987654400)tick=null;else ci(id);};
      window.setTimeout=(fn,ms,...args)=>{if(ms===3000){init=()=>fn(...args);return 987654401;}return st(fn,ms,...args);};
      window.clearTimeout=id=>{if(id===987654401)init=null;else ct(id);};
      window.__startVersiones=()=>{const f=init;init=null;f?.();};
      window.__tickVersiones=()=>tick?.();
      window.__versionesReady=()=>!!tick&&!!init;
    })()""")
    page.route("**/api/conexiones",lambda r:r.fulfill(json=[{"id":"codex","nombre":"Codex (ChatGPT)","instalado":True,"disponible":True,"compatible":True,"conectado":True},{"id":"gemini","nombre":"Gemini CLI","instalado":False,"disponible":False,"conectado":False},{"id":"cursor","nombre":"Cursor","instalado":False,"disponible":False,"conectado":False}]))
    page.route("**/api/conexiones/api-key",lambda r:r.fulfill(json=[]))
    page.route("**/api/conexiones/codex/identidad",lambda r:r.fulfill(json={"conectado":True,"estado_identidad":"parcial"}))
    requests=[]; state={"version":"0.63.0"}
    def versions(r):
        requests.append(r.request.url)
        r.fulfill(json=[{"id":"codex","instalada":True,"version_instalada":state["version"],"version_estable":"0.177.4","estado":"actualizacion_disponible" if state["version"]=="0.63.0" else "al_dia","guia":"https://learn.chatgpt.com/docs/auth","actualizacion_automatica":False},{"id":"gemini","instalada":False,"version_estable":"0.73.0","estado":"no_instalada","guia":"https://geminicli.com/docs/get-started/installation/","actualizacion_automatica":False},{"id":"cursor","instalada":False,"version_estable":"2.0.21","estado":"no_instalada","guia":"https://docs.grok.com/build/whats-new","actualizacion_automatica":False}])
    page.route(re.compile(r"/api/conexiones/versiones-cli\?.*$"),versions)
    catalogs=[]
    def models(r):
        catalogs.append(state["version"])
        r.fulfill(json={"modelos":[{"id":"fixture-"+state["version"],"nombre":"Model "+state["version"]}],"actual":None,"fuente":"CLI oficial","estado":"listado"})
    page.route("**/api/conexiones/codex/modelos",models)
    page.goto("http://127.0.0.1:8000/inicio")
    page.wait_for_function("window.__versionesReady()")
    page.evaluate("window.__startVersiones()")
    page.wait_for_timeout(400)
    assert requests
    page.get_by_role("button",name="Configurar IA",exact=True).click()
    d=page.get_by_role("dialog",name="Configurar IA")
    d.get_by_role("button",name="CLI",exact=True).click()
    expect(d.get_by_text("Versión 0.63.0 · Estable 0.177.4")).to_be_visible()
    expect(d.get_by_text("Actualización disponible.",exact=False)).to_be_visible()
    expect(d.get_by_text("Versión estable disponible: 0.73.0")).to_be_visible()
    expect(d.get_by_text("Canal sucesor Grok Build: 2.0.21")).to_be_visible()
    page.keyboard.press("Escape")
    page.get_by_role("button",name="Motor de IA: Elegir IA").click()
    motor=page.get_by_role("dialog",name="Motor de IA")
    motor.get_by_role("button",name="Codex (ChatGPT) CLI Elegir").click()
    region=motor.get_by_role("region",name="Modelos disponibles")
    expect(region.get_by_role("button",name=re.compile("Model 0.63.0"))).to_be_visible()
    state["version"]="0.177.4"
    page.evaluate("window.__tickVersiones()")
    expect(region.get_by_role("button",name=re.compile("Model 0.177.4"))).to_be_visible(timeout=10000)
    assert catalogs[0]=="0.63.0" and catalogs[-1]=="0.177.4",catalogs
    browser.close()
    print("Automatic version check and catalogue refresh on installed version change OK")
