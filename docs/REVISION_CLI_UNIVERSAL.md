# Revisión de ejecución del plan CLI universal — 2026-12-12

> Documento historico de etapas previas. Para la arquitectura CLI vigente, consultar [Versiones y modelos de las CLI instaladas](ACTUALIZACION_CLI_ESTABLE.md).

Base revisada: PLAN_CLI_UNIVERSAL.md, ADR 0006 y ui/modelos-ia.md. No se marca completa ninguna etapa sin todas sus puertas de aceptación.

## Selector común (API y CLI)

- API Key: nueve proveedores implementan consulta previa de modelos con la clave temporal (POST /api/conexiones/api-key/{proveedor}/modelos). No guarda credenciales ni ejecuta inferencia; permite elegir desde el catálogo o introducir el ID si no se puede listar. La conexión sigue validando la clave/modelo.
- Conexión ya autorizada: GET /api/conexiones/{proveedor}/modelos y una única interfaz del botón negro para los dos tipos de conexión. La elección explícita queda en el proyecto, pasa al agente y no modifica la configuración global. Sin IA rechaza modelo.
- CLI: interfaz base modelos, bloqueo_modelo, bloqueo_ejecucion, compatible_local y cuenta_compartida. Rutas y creación de proyectos ya no deciden compatibilidad por nombres Codex/Antigravity. Cada adaptador puede declarar restricciones. El catálogo no se inventa para adaptadores sin soporte.
- Transporte: todas las rutas CLI de conexión se limitan al modo local, como API Key; origen HTTP exacto en localhost/127.0.0.1/::1, puertos 8000 y 5173. No es una implementación completa del broker ni de todas las puertas de seguridad del ADR (capacidad local, cancelación del árbol, pruebas de MCP/hooks y aislamiento fuerte pendientes).

## Inventario Windows real

| CLI | Ejecutable detectado | Adaptador | Catálogo/estado |
|---|---|---|---|
| Codex | Sí | Windows | Conexión nativa y catálogo reales: 4 modelos, 2 seleccionables con la revisión actual. Inferencia real pendiente. |
| Antigravity | Sí | Windows | Conexión nativa y catálogo reales: 4 modelos seleccionables. Inferencia real pendiente. |
| Claude Code | Sí | No | Revisar términos y ruta autorizada; no se habilita intermediación de suscripción. |
| GitHub Copilot | Sí | No | Distinguir shim de binario oficial; revisar login, modelo y permisos. |
| OpenCode | Sí | No | Revisar credenciales de cada proveedor, configuración y permisos. |
| Gemini CLI | No | POSIX heredado | Windows no habilitado; autorización y catálogo pendientes de revisión. |
| Cursor | No | POSIX heredado | Windows no habilitado; autorización y catálogo pendientes de revisión. |
| Grok Build | No | No | Pendiente |
| Qwen Code | No | No | Pendiente |
| Kimi Code | No | No | Pendiente |
| Kiro CLI | No | No | Pendiente |
| Auggie | No | No | Pendiente |
| Aider | No | No | Pendiente |

La detección no demuestra autenticación ni compatibilidad. Cursor documenta agent models/--list-models; Gemini documenta models/--list-models en versiones recientes; OpenCode documenta models y --model; Copilot documenta /model y disponibilidad según cuenta. Son rutas de investigación para adaptar una vez superadas las puertas de seguridad y autorización, no funcionalidad probada en este PC.

Referencias:
- https://cursor.com/es/changelog/cli-jan-08-2026
- https://geminicli.com/docs/changelogs/
- https://opencode.ai/docs/cli/commands/
- https://opencode.ai/docs/models/
- https://docs.github.com/en/copilot/how-tos/copilot-cli/use-copilot-cli/choose-a-model

## Evidencia reproducible

- backend/tests/test_modelos_api_previa.py: las 9 API, no persistencia ni inferencia, rechazo de origen remoto/puerto local no permitido, mismo límite local para las 13 CLI.
- backend/tests/test_modelos_api_transport.py: 9 endpoints y cabeceras con transporte simulado, paginación donde corresponde.
- backend/tests/test_modelos_disponibles.py: pin de modelo al proyecto/agente, rechazo de modelo manipulado/bloqueado, flags CLI, aislamiento de claves.
- frontend/tests/ia_modelos_previa_smoke.py: las 9 API, selección previa en móvil, respuestas simuladas.
- frontend/tests/ia_modelos_smoke.py: selector común escritorio/móvil, elección enviada al proyecto, restricciones.
- frontend/tests/ia_modelos_cli_real.py: catálogos reales Codex/Antigravity en http://127.0.0.1:8000, selección y revocación del permiso temporal sin inferencia.
- ia_cli_visible.py, ia_autorizacion_smoke.py, ia_motor_smoke.py, test_claves_locales.py y npm run build: correctos en esta revisión.

## Estado del plan

Etapa 0: inventario local realizado, revisión completa de condiciones/versiones por proveedor pendiente. Etapas 1/2: contrato y experiencia común parcialmente implementados; seguridad y rendimiento completos aún pendientes. Etapa 3: oleada A conexión/catálogo reales; B, C y D pendientes. Etapa 4: pruebas de catálogo/selección realizadas; inferencia real y proyecto completo por proveedor requieren autorización y pruebas. Etapa 5: documentación parcial, sin certificación general. No se cambian ramas, credenciales, configuraciones de usuario ni se realizan instalaciones o llamadas de inferencia en esta revisión.
