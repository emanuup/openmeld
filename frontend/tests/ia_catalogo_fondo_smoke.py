"""Authorized API refresh while composer is visible and selector closed."""
import re
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as p:
    try: browser=p.chromium.launch()
    except Exception: browser=p.chromium.launch(channel="chrome")
    page=browser.new_page(viewport={"width":390,"height":844})
    page.add_init_script("""(() => {
      const si=window.setInterval.bind(window), ci=window.clearInterval.bind(window);
      const st=window.setTimeout.bind(window), ct=window.clearTimeout.bind(window);
      let tick=null, init=null, visibility="visible";
      const mark=987654330, start=987654331;
      window.setInterval=(fn,ms,...args)=>{if(ms===300000){tick=()=>fn(...args);return mark;}return si(fn,ms,...args);};
      window.clearInterval=id=>{if(id===mark)tick=null;else ci(id);};
      window.setTimeout=(fn,ms,...args)=>{if(ms===15000){init=()=>fn(...args);return start;}return st(fn,ms,...args);};
      window.clearTimeout=id=>{if(id===start)init=null;else ct(id);};
      Object.defineProperty(document,"visibilityState",{get:()=>visibility});
      window.__tickBackground=()=>tick?.();
      window.__startBackground=()=>{const cb=init;init=null;cb?.();};
      window.__backgroundReady=()=>!!tick&&!!init;
      window.__hide=()=>{visibility="hidden";document.dispatchEvent(new Event("visibilitychange"));};
      window.__show=()=>{visibility="visible";document.dispatchEvent(new Event("visibilitychange"));};
    })()""")
    page.route("**/api/conexiones",lambda r:r.fulfill(json=[{"id":"codex","nombre":"Codex (ChatGPT)","instalado":True,"disponible":True,"conectado":True,"compatible":True,"cuenta_compartida":True}]))
    page.route("**/api/conexiones/api-key",lambda r:r.fulfill(json=[{"id":"openai","nombre":"OpenAI","modelo":"fixture","conectado":True},{"id":"gemini","nombre":"Gemini","modelo":"fixture","conectado":True},{"id":"groq","nombre":"Groq","modelo":None,"conectado":False}]))
    requests=[]
    def models(r):
        provider=r.request.url.split("/")[-2]
        requests.append((provider,r.request.url.endswith("?forzar=false")))
        r.fulfill(json={"modelos":[{"id":"fixture","nombre":"Fixture"}],"actual":"fixture","fuente":"API oficial","estado":"listado"})
    page.route(re.compile(r"/api/conexiones/[^/]+/modelos(?:\?.*)?$"),models)
    page.goto("http://127.0.0.1:8000/inicio")
    page.wait_for_function("window.__backgroundReady()")
    assert not page.get_by_role("dialog").is_visible()
    page.evaluate("window.__startBackground()")
    page.wait_for_timeout(800)
    assert requests==[("api-gemini",True),("api-openai",True)],requests
    page.evaluate("window.__hide();window.__tickBackground()")
    page.wait_for_timeout(300)
    assert len(requests)==2,requests
    page.evaluate("window.__show()")
    page.wait_for_timeout(800)
    assert requests==[("api-gemini",True),("api-openai",True)]*2,requests
    page.evaluate("window.__tickBackground()")
    page.wait_for_timeout(800)
    assert len(requests)==6 and all(p in ("api-gemini","api-openai") and cached for p,cached in requests),requests
    browser.close()
    print("Background: authorized API only, closed selector, initial/periodic/focus refresh, hidden pause, cache hint")
