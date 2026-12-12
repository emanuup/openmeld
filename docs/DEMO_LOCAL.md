# Demo local (la idea intacta, sin depender de Render free)

## Idea que mantenemos

Cada persona (o el presentador en el pitch) usa **su propia** suscripción de IA.
Lo pesado (CLI de Cursor/Gemini, builds, Playwright) corre en **la PC**, no en los 512 MB de Render.

- **Render (URL pública)** = respaldo en **modo prueba** si no hay laptop lista.
- **Laptop del equipo** = demo “de verdad” con Cursor/Gemini conectado.

## Arranque rápido (presentador / cualquier PC)

```bash
# Un solo proceso: API + web (recomendado)
./scripts/abrir-en-tu-pc.sh
# → http://127.0.0.1:8765
# Datos en ~/.openmeld/
```

Windows: `.\scripts\abrir-en-tu-pc.ps1`.

Alternativa con Vite en caliente: `./scripts/demo-local.sh` (API + front por separado).

En la UI: **Conectar → Cursor** (tu cuenta en esta PC) o Gemini. Si falla: **Modo de prueba**.
Opcional en `backend/.env`: `GITHUB_TOKEN`, `GEMINI_API_KEY`.

## Guion del pitch (2 min)

1. “OpenMeld descubre bases open source y las adapta.”
2. “En producción / en local, cada usuario conecta **su** Cursor o Google.”
3. Enseñas Conectar Cursor en **tu laptop** (proyector).
4. SportZone → agentes → candidatos.
5. Si el WiFi o la CLI fallan: mismo flujo en modo prueba (plan B).

## Qué se pierde vs qué se mantiene

Ver sección al final de este doc (también en el mensaje al equipo).

## Requisitos en la PC

- Node 22+, Python 3.12+, `pip install -r backend/requirements.txt`
- Playwright Chromium: `python -m playwright install chromium`
- Cursor CLI (`agent` / `cursor-agent`) **o** `CURSOR_API_KEY`
- Opcional: `gemini` CLI / `GEMINI_API_KEY`
