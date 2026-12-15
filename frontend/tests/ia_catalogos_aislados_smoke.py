"""Regression: fixed lists survive independent failures; no real credentials or inference."""
import os
from playwright.sync_api import sync_playwright,expect
BASE=os.getenv("OPENMELD_TEST_URL","http://localhost:5173/inicio")
NAMES={
    "api":["OpenAI","Claude","Gemini","OpenRouter","DeepSeek","Groq","Mistral AI","Grok (xAI)","Together AI"],
    "cli":["Codex (ChatGPT)","Claude Code","Gemini CLI","Cursor","GitHub Copilot CLI","OpenCode","Google Antigravity CLI","Grok Build (xAI)","Qwen Code","Kimi Code CLI","Kiro CLI (AWS)","Auggie (Augment Code)","Aider"],
    "local":["Ollama","LM Studio"],
}
IDS={
    "api":["openai","claude","gemini","openrouter","deepseek","groq","mistral","xai","together"],
    "cli":["codex","claude","gemini","cursor","copilot","opencode","antigravity","grok","qwen","kimi","kiro","auggie","aider"],
    "local":["local-ollama","local-lmstudio"],
}
ROUTES={"api":"**/api/conexiones/api-key","cli":"**/api/conexiones","local":"**/api/conexiones/llm-locales"}
TABS={"api":"API Key","cli":"CLI","local":"LLM local"}
REGIONS={"api":"Proveedores por API","cli":"Proveedores CLI","local":"Motores LLM locales"}
with sync_playwright() as p:
    try:b=p.chromium.launch()
    except Exception:b=p.chromium.launch(channel="chrome")
    page=b.new_page(viewport={"width":1280,"height":900})
    failed=set()
    calls={k:0 for k in NAMES}
    def respond(route,k):
        calls[k]+=1
        if k in failed:return route.fulfill(status=503,json={"detail":"fixture failure"})
        rows=[]
        for id,name in zip(IDS[k],NAMES[k]):
            row={"id":id,"nombre":name}
            if k=="api":row.update(modelo=None,conectado=False,estado_consulta="verificado")
            elif k=="cli":row.update(riesgo="medio",conectado=False,disponible=False,instalado=False,estado_consulta="verificado")
            else:row.update(instalado=False,activo=False,version=None,estado="no_detectado",modelos=[])
            rows.append(row)
        route.fulfill(json=rows)
    def handler(k):
        return lambda route: respond(route,k)
    for k,pattern in ROUTES.items():
        page.route(pattern,handler(k))
    page.goto(BASE)
    page.get_by_role("button",name="Configurar IA",exact=True).click()
    d=page.get_by_role("dialog",name="Configurar IA")
    def tab(k):
        d.get_by_role("button",name=TABS[k],exact=True).click()
        region=d.get_by_role("region",name=REGIONS[k])
        for name in NAMES[k]:expect(region.get_by_text(name,exact=True)).to_be_visible()
        return region
    def refresh(k):
        r=tab(k)
        d.get_by_role("button",name="Actualizar conexiones",exact=True).click()
        return r
    for k in NAMES:tab(k)
    for k in NAMES:
        failed.add(k)
        r=refresh(k)
        expect(r.get_by_text("Conexión sin verificar",exact=True)).to_have_count(len(NAMES[k]),timeout=20000)
        if k=="api":expect(r.get_by_role("button",name="Configurar",exact=True).first).to_be_disabled()
        elif k=="cli":expect(r.get_by_role("button",name="Sin verificar",exact=True).first).to_be_disabled()
        for other in NAMES:
            if other!=k:
                r2=tab(other)
                expect(r2.get_by_text("Conexión sin verificar",exact=True)).to_have_count(0)
        failed.remove(k)
        r=refresh(k)
        expect(r.get_by_text("Conexión sin verificar",exact=True)).to_have_count(0,timeout=20000)
        print(k,"failure, visibility, isolation and recovery OK")
    failed.update(NAMES)
    for k in NAMES:
        r=refresh(k)
        expect(r.get_by_text("Conexión sin verificar",exact=True)).to_have_count(len(NAMES[k]),timeout=20000)
    print("Complete outage: 24 provider names remain visible, unavailable actions disabled")
    b.close()
