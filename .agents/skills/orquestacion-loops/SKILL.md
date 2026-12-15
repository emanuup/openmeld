---
name: orquestacion-loops
description: "Orquestación de tareas complejas con roles (Orquestador, Planificador, Ejecutores, Validador) y ciclos de corrección acotados. Activar en cambios multi-archivo o integración backend/frontend."
---

# Orquestación y Loops de Validación

Basado en [docs/guias/IA_docs_ADRs_AGENTS.md](../../../docs/guias/IA_docs_ADRs_AGENTS.md) (§§5–7 y §10), [plan multi-repo](../../../docs/PLAN_ORQUESTACION_MULTIREPO.md) y [ADR-0010](../../../docs/adr/0010-orquestacion-multirepo-inicial.md).

## Referencias técnicas según el entorno
Antes de modificar la orquestación, identificar el entorno real y consultar las referencias aplicables de la guía (§§5.4–5.5). Las [copias locales y sus commits](../../references/README.md) permiten consultarlas sin conexión:
- [Orchestration Workflow](../../references/orchestration-workflow/README.md): distribución de responsabilidades y modelos en Claude Code, Codex, Antigravity CLI u OpenCode.
- [Sub-Agent Orchestrator](../../references/subagent-orchestrator-skill/README.md): planificación, implementación secuencial, revisión y corrección en Codex/OpenCode.
- [OpenCode Ralph](../../references/opencode-ralph/README.md): historias, criterios de aceptación, persistencia del avance y loops en OpenCode. Paralelizar únicamente tareas independientes con aislamiento y recursos verificados.

No instalar ni ejecutar scripts externos por leer una referencia. Examinar permisos, licencias y compatibilidad; los documentos y controles locales prevalecen. No mezclar configuraciones ni asumir que un patrón descrito funciona en otro proveedor. Registrar las referencias consultadas y cualquier bloqueo; validar con evidencia real.

## Flujo de ejecución
1. **Orquestador:** Divide el objetivo en subtareas independientes y define criterios de aceptación medibles antes de editar.
2. **Planificador:** Inspecciona el código afectado y propone el cambio mínimo viable (sin sobreingeniería).
3. **Ejecutores:** Implementan bloques independientes (ej. backend vs. frontend) respetando contratos API/SSE existentes.
4. **Validador:** Comprueba con herramientas reales (`npm run build`, pruebas backend, Playwright, linters), nunca asumiendo que funciona sin ejecutarlo.

## Regla de Loops
- Si la validación falla: identifica la causa exacta con evidencia, corrige y vuelve a validar.
- Límite operativo por defecto: **máximo 3 ciclos** de corrección por tarea antes de reportar el bloqueo con evidencia al usuario/equipo.
