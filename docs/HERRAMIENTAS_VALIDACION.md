# Herramientas de validación (sin IA)

El **veredicto** (`funciona` / `funciona_con_avisos` / `no_funciona`) lo decide
`backend/app/agentes/tester.py` con **reglas fijas** sobre resultados del motor.
La IA solo explica; si no hay modelo, usa `_respaldo`.

## Qué corre el motor (`validacion/motor.py`)

| id | Herramienta | Rol | Critico? |
|---|---|---|---|
| licencia | archivo LICENSE | aviso de licencia | sí |
| pila | detección | solo Node/npm en MVP | sí |
| instalacion | `npm install --ignore-scripts` | deps | sí |
| eslint | `npm run lint` | calidad | no |
| build | `npm run build` | construye | sí |
| npm_audit | `npm audit` | vulns deps | no (aviso) |
| semgrep | Semgrep | patrones peligrosos | no |
| trivy | Trivy | vulns componentes | no |
| pruebas | `npm test` | tests del repo | no |
| humo | HTTP a `/preview/{id}/` | abre la app | sí |
| navegador | Playwright | recorrido cliente | no |

Criticos → `no_funciona` si fallan: `instalacion`, `build`, `humo`, `licencia`, `pila`.

Omitida ≠ superada. Si falta Semgrep/Trivy/Playwright, el informe lo dice.

## Instaladas en este entorno (`/agent`)

Necesarias para el motor (sí):

- **Playwright** + Chromium (venv backend)
- **Semgrep** (`~/.local/bin`)
- **Trivy** (`/tmp/trivy-bin`)

No instaladas a propósito (aún no cableadas al motor / pesadas):

- axe-core, jscpd, Knip, Gitleaks, ZAP

`OPENFORGE_FAST=1` (default): timeouts cortos + sin segundo build de deploy.

## Agentes usados al documentar/verificar

- Ningún subagente Task en esta pasada: lectura directa de código + `WebFetch` a
  `deskathon.deska.dev/premios` y `/preguntas`.
