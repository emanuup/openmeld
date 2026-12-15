"""Actual local backend catalogue / UI; no real authentication or model calls."""
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    try:
        browser = p.chromium.launch()
    except Exception:
        browser = p.chromium.launch(channel="chrome")
    for width, height in [(1440, 900), (390, 844)]:
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto("http://localhost:5173/inicio")
        page.get_by_role("button", name="Configurar IA", exact=True).click()
        dialog = page.get_by_role("dialog", name="Configurar IA")
        dialog.get_by_role("button", name="CLI", exact=True).click()
        section = dialog.get_by_role("region", name="Proveedores CLI")
        for name in ("Codex (ChatGPT)", "Claude Code", "Gemini CLI", "Cursor", "GitHub Copilot CLI", "OpenCode", "Google Antigravity CLI", "Grok Build (xAI)", "Qwen Code", "Kimi Code CLI", "Kiro CLI (AWS)", "Auggie (Augment Code)", "Aider"):
            expect(section.get_by_text(name, exact=True)).to_be_visible()
        expect(section.locator('svg[aria-label="Cuenta sin conectar"]')).to_have_count(13)
        detected = section.get_by_role("region", name="CLI detectadas en tu equipo", exact=True)
        missing = section.get_by_role("region", name="No detectadas", exact=True)
        for name in ("Codex (ChatGPT)", "Claude Code", "OpenCode"):
            expect(detected.get_by_text(name, exact=True)).to_be_visible()
        # The VS Code Copilot shim on this PC is not the actual CLI.
        for name in ("Gemini CLI", "Cursor", "GitHub Copilot CLI"):
            expect(missing.get_by_text(name, exact=True)).to_be_visible()
        assert missing.get_by_role("button", name="Cómo instalar", exact=True).count() >= 2
        for name in ("Google Antigravity CLI", "Grok Build (xAI)", "Qwen Code", "Kimi Code CLI", "Kiro CLI (AWS)", "Auggie (Augment Code)", "Aider"):
            assert detected.get_by_text(name, exact=True).count() + missing.get_by_text(name, exact=True).count() == 1
        search = section.get_by_role("textbox", name="Buscar proveedor CLI")
        search.fill("Codex")
        expect(section.get_by_text("Cursor", exact=True)).not_to_be_visible()
        section.get_by_role("button", name="Configurar", exact=True).click()
        expect(section.get_by_role("link", name="Guía oficial de instalación y configuración")).to_be_visible()
        # Installed executable on this test machine; do not click login.
        expect(section.get_by_role("button", name="Conectar y comprobar")).to_be_enabled()
        expect(section.locator('svg[aria-label="Cuenta sin conectar"]')).to_have_count(1)
        assert dialog.evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")
        dialog.get_by_role("button", name="API Key", exact=True).click()
        expect(dialog.get_by_text("OpenRouter", exact=True)).to_be_visible()
        print(f"{width}x{height}: thirteen CLI providers, connection locks, search, installation/connection controls, API tab retained")
        page.close()
    browser.close()

