# Configuración de IA en /inicio

Actualizado: 2026-12-12.

El composer conserva el prompt y los controles personal/comercial. El motor elegido y el botón visible «Configurar IA» abren un diálogo nativo accesible, con foco, Escape y cierre explícito. Tema Neutral y Button/Input existentes de shadcn/ui; referencias: https://ui.shadcn.com/docs/components/dialog y /button. No se añaden dependencias.

- CLI: lista de `/api/conexiones`, autorización, comprobación, selección y desconexión mediante el contrato existente. Se explica cuando falta el ejecutable y se permite reintentar si la API falla.
- API: información de `/api/health` en modo solo lectura; modelo y presencia de configuración, nunca el valor de una clave. «Configurado» no implica llamada real validada.
- Motor sin CLI: «Prueba» si el servidor informa modo prueba; «Servidor» si no. No se cambia el contrato de creación.
- Fuera de alcance: edición de claves/modelos, persistencia de credenciales, activar Codex/Claude CLI, cliente MCP y cambios de arquitectura. Requieren diseño y revisión separados.

## Validación

- `cd frontend && npm run build`: aprobado.
- `python frontend/tests/ia_config_smoke.py`: aprobado en Chromium, 1440x900 y 390x844, contra frontend local en :8765. Respuestas API interceptadas: apertura, cierre por Escape y recuperación de foco, conservación del prompt, CLI no instalada, autorización simulada, selección, desconexión, error/reintento y ausencia de desbordamiento. Sin login real ni consumo de tokens.
