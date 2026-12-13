"""A slow CLI response must not delay API providers, or duplicate on opening."""
import asyncio
from playwright.async_api import async_playwright, expect

async def main():
    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch()
        except Exception:
            browser = await p.chromium.launch(channel="chrome")
        page = await browser.new_page()
        cli_count = 0
        gate = asyncio.Event()
        async def cli(route):
            nonlocal cli_count
            cli_count += 1
            await gate.wait()
            await route.fulfill(json=[{"id":"codex","nombre":"Codex (ChatGPT)","instalado":True,"disponible":True,"conectado":False,"compatible":True}])
        await page.route("**/api/conexiones", cli)
        await page.route("**/api/conexiones/api-key", lambda route: route.fulfill(json=[{"id":"openai","nombre":"OpenAI","modelo":None,"conectado":False}]))
        await page.goto("http://localhost:5173/inicio")
        try:
            await page.get_by_role("button",name="Configurar IA",exact=True).click()
            dialog = page.get_by_role("dialog",name="Configurar IA",exact=True)
            await expect(dialog.get_by_text("OpenAI",exact=True)).to_be_visible(timeout=2000)
            assert cli_count == 1, cli_count
            await dialog.get_by_role("button",name="CLI",exact=True).click()
            await expect(dialog.get_by_text("Comprobando herramientas y sesiones CLI…",exact=True)).to_be_visible()
            gate.set()
            await expect(dialog.get_by_text("Codex (ChatGPT)",exact=True)).to_be_visible()
            await expect(dialog.get_by_text("Comprobando herramientas y sesiones CLI…",exact=True)).not_to_be_visible()
            print("API displayed before CLI completion; single in-flight refresh; CLI loading state verified.")
        finally:
            gate.set()
            await browser.close()

asyncio.run(main())
