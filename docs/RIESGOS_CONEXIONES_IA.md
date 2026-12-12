# Riesgos de conectar suscripciones de IA (demo)

Resumen de la sección 6 de la guía del hackathon. **Esto es un prototipo:** en producción usar API keys u OAuth oficial de cada proveedor.

| Proveedor | Qué implica | En OpenForge |
|---|---|---|
| **Claude** | Anthropic no permite ofrecer login de Claude.ai a apps de terceros ni intermediár credenciales. | Botón solo para **cuentas del equipo**, con aviso. Opcional: `CLAUDE_CODE_OAUTH_TOKEN` (cuenta del equipo) sin login web. |
| **Gemini CLI** | Google ha sancionado cuentas por proxies/herramientas de terceros con cuotas. | Solo equipo, poco volumen. Riesgo medio en la UI. |
| **Codex / ChatGPT** | El más razonable para el demo; OpenAI advierte no exponer Codex en entornos públicos no confiables. | Sandbox `read-only`, sin herramientas. |
| **Cursor / Antigravity** | Doc / login headless incompletos. | Marcados como «Próximamente». |

**Persistencia:** las credenciales viven solo en `/tmp/openforge-sesiones/<sesión>/<proveedor>` (disco efímero). **No** se guardan en Supabase ni en git. Al reiniciar el servidor hay que volver a conectar.

**Respaldo:** `OPENFORGE_MOCK=1` o API keys (`GEMINI_API_KEY`, etc.) siguen funcionando si no hay conexión CLI.
