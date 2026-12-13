# Reglas y Skills para Agentes — OpenMeld

Este repositorio soporta múltiples asistentes de IA con una sola fuente de verdad:

- **Antigravity / agentes con reglas y skills modulares:** carga automáticamente `.agents/rules/*.md` y descubre `.agents/skills/*/SKILL.md`.
- **Codex / Cursor / otros:** leen `AGENTS.md` en la raíz (que enlaza a `docs/`, `.agents/rules/` y `.agents/skills/`).
- **Claude Code:** lee `CLAUDE.md` en la raíz (que apunta a `AGENTS.md`, `.agents/rules/` y `.agents/skills/`).

## Reglas en `.agents/rules/`
- `01-metodologia.md` — Grill Me, ADRs, roles de desarrollo, ciclos de corrección y presupuesto.
- `02-frontend.md` — `shadcn/ui`, sistema visual, flujo del MVP y verificación en navegador.
- `03-motor-y-api.md` — FastAPI, agentes del producto, reglas deterministas de licencias, SSE y MCP.
- `04-validacion-y-seguridad.md` — Sandbox, `--ignore-scripts`, Playwright, secretos y evidencia real.
- `05-colaboracion.md` — Ramas, commits pequeños, sin sobrescribir trabajo ajeno ni renombrados masivos.

## Skills en `.agents/skills/`
- `grill-me/` — Entrevista corta de requisitos antes de diseñar o implementar.
- `ui-pro-max/` — Diseño de interfaces modernas con `React + Tailwind CSS v4 + shadcn/ui`.
- `impeccable-no-slop/` — Auditoría visual (Impeccable, Better UI, No AI Slop y pastillas limpias).
- `orquestacion-loops/` — Coordinación por roles y ciclos de validación acotados.

## Referencias externas en `.agents/references/`
- [Índice, commits y licencias](references/README.md).
- `orchestration-workflow/`, `subagent-orchestrator-skill/` y `opencode-ralph/`: fuentes completas para consulta local según la skill `orquestacion-loops`.
- No son skills activadas ni dependencias instaladas; no ejecutar sus scripts ni aplicar configuraciones globales sin autorización. Las reglas locales tienen prioridad.
