# Catálogo universal — ejecución 02

> Documento historico de etapas previas. Para la arquitectura CLI vigente, consultar [Versiones y modelos de las CLI instaladas](ACTUALIZACION_CLI_ESTABLE.md).
Fecha local: 2026-12-12. Continuación de PLAN_CATALOGO_MODELOS_UNIVERSAL.md y EJECUCION_CATALOGO_MODELOS_UNIVERSAL.md. Evidencia de implementación parcial; no certificación de las 22 conexiones.

## Metadatos públicos
- backend/app/ia/metadatos_modelos.py consulta https://models.dev/api.json mediante HTTPS fijo, sin credenciales, cookies, parámetros de la cuenta ni identificadores de los modelos solicitados. No usa configuración ambiental del transporte; no sigue redirects. Límite de cuerpo decodificado 16 MiB, timeout, caché 12 h y reintento de 5 min.
- Normaliza exclusivamente campos declarativos (modalidades, razonamiento, herramientas, JSON, límites, fechas), descarta endpoints y campos desconocidos. Unión exacta proveedor/ID con el snapshot autorizado. Los modelos públicos ausentes de la cuenta no se ofrecen ni se validan. Los metadatos no autorizan, bloquean ni certifican ejecución.
- GET /api/conexiones/api-key/{proveedor}/metadatos es local, requiere clave ya autorizada y verifica revisión. Interfaz: detalle opcional del modelo seleccionado; una falla de Models.dev no impide usar el catálogo oficial. Las CLI no heredan metadatos de API de forma ambigua; falta identificar proveedor subyacente de las futuras CLI.
- Red real: documento v1 de 6.95 MB y 330 proveedores observado durante diagnóstico; nueve IDs correspondientes presentes. Consulta real por el nuevo módulo confirmó coincidencia OpenAI gpt-5.1 sin credenciales. Pruebas test_metadatos_modelos.py e ia_metadatos_smoke.py aprobadas con fixtures y prueba de rechazo de modelo solo público.

## Vínculo CLI y catálogo ACP
- vinculo_cli.py conserva revisión aleatoria opaca y huella de identidad reportada, no correo en claro. Cada proyecto CLI nuevo guarda revisión; el catálogo verifica la misma autorización antes y después de listar, y la ejecución vuelve a comprobarla. Revocar/reconectar crea una revisión distinta. Cambio de correo o workspace informado rechaza ejecución; plan opcional no se usa como identidad. La identidad no fija necesariamente cambios de organización con el mismo correo cuando la herramienta no informa workspace, ni convierte el chequeo y la ejecución en una operación atómica del proveedor.
- Codex migra el permiso nativo existente solo cuando la identidad verificada coincide con el consentimiento previo. Las versiones/configuraciones no revisadas siguen bloqueadas, también en perfiles aislados. Antigravity necesita reconfirmar una vez el consentimiento anterior si su marcador era vacío; si la cuenta nativa existe, no solicita otro login. Proyectos CLI anteriores sin revisión no se reautorizan silenciosamente. El usuario puede volver al inicio y crear un proyecto con la cuenta actual.
- Regresión real: statusLine de Antigravity reporta el plan intermitentemente y winpty puede recibir acceso denegado si el proceso ya salió. Se excluyó el plan de la nueva huella y se maneja el caso de cierre solo si el proceso terminó. Tres pruebas de identidad sucesivas coincidieron aunque el plan variara. No se suprime un error de terminación de un proceso vivo.
- acp_catalogo.py implementa descubrimiento ACP v1 por initialize y session/new sin prompt, con MCP vacío y rechazo de peticiones entrantes, límites y cierre del hijo propio. Normalizador soporta configOptions y models legacy, sin adivinar variantes. ACP no es aislamiento fuerte; cada adaptador requiere revisión individual.
- Antigravity real expone un selector de modelo base en configOptions y cuatro variantes en models. Se utilizan los IDs de variante que coinciden con agy models y --model; el default real de la sesión ACP se fija por ID. Catálogo textual anterior sustituido por ACP estructurado. Codex conserva App Server. No se copia la autenticación.
- Se quitó la lista duplicada de proveedores del esquema NuevoProyecto y del borrador React. El registro de catálogos y adaptadores es la autoridad; aceptar un ID conocido en el esquema no activa el proveedor ni le concede permisos.

## Inventario real y calificación
| CLI | Estado local | Fuente candidata y bloqueo |
|---|---|---|
| Codex | Instalado 0.63.0; catálogo real 4/4 | App Server; revisión de versión/aislamiento e inferencia real pendientes |
| Antigravity | Instalado; catálogo ACP real 4/4 | ACP v1; identidad parcial, inferencia real y aislamiento pendientes |
| OpenCode | Instalado 1.19.6 | models [provider], --refresh, --pure constatados en --help. Fuente v1.19.6 confirma que models usa provider.list() y --pure suprime plugins externos, no los internos. Falta delimitar cuenta/proveedor subyacente, config/credenciales y permisos efectivos antes de habilitar ejecución. No se leyó auth ni lanzó prompt. |
| Claude Code | Instalado 2.1.76 | Términos oficiales permiten binario no modificado en condiciones específicas; no permiten login Claude.ai intermediado ni routing de suscripción personal en aplicaciones de terceros. Para este workflow usar API propia o proveedor cloud autorizado; falta validar mecanismo CLI permitido. |
| Copilot | No instalado verificable | VS Code incluye copilot-shim, pero --version informó que la CLI no se encontró. Se excluye el shim de detección; SDK oficial listModels() con capacidades y políticas. |
| Gemini CLI | No detectado | CLI moderna documenta ACP y catálogo de modelos por versión; POSIX heredado no habilitado en Windows. |
| Cursor | No detectado | agent models/--list-models en versiones anteriores. Actual migración hacia Grok Build; verificar binario, versión y política. |
| Grok Build | No detectado | Documentación de CLI unificada 2.x anuncia migración de grok y agent, instalación macOS/Linux y selector /model según plan. Código de versiones anteriores documenta grok models; no asumir misma interfaz en nueva versión ni soporte Windows. |
| Qwen Code | No detectado | Repositorio oficial documenta qwen --acp; validar session/new y opciones, autenticación, políticas y ejecución. |
| Kimi Code | No detectado | Documentación oficial publica IDs; no se verificó catálogo de cuenta consultable de su CLI concreta. |
| Kiro | No detectado | Documentación de modelos y /model según plan/región/organización; no se verificó catálogo programático autorizado. |
| Auggie | No detectado | Mecanismo oficial por versión aún no confirmado. |
| Aider | No detectado | --list-models MODEL lista modelos conocidos, no derechos de una cuenta. Requiere calificar proveedor subyacente, autenticación y ejecución. |

Fuentes externas:
- https://github.com/anomalyco/models.dev/blob/dev/README.md
- https://github.com/anomalyco/models.dev/blob/dev/AGENTS.md
- https://opencode.ai/docs/models
- https://github.com/anomalyco/opencode/blob/v1.19.6/packages/opencode/src/cli/cmd/models.ts
- https://github.com/anomalyco/opencode/blob/v1.19.6/packages/opencode/src/plugin/index.ts
- https://docs.github.com/en/copilot/how-tos/copilot-sdk/troubleshooting/compatibility
- https://code.claude.com/docs/en/legal-and-compliance
- https://agentclientprotocol.com/protocol/v1/session-setup
- https://agentclientprotocol.com/protocol/v1/session-config-options
- https://docs.grok.com/build/whats-new
- https://github.com/xai-org/grok-build/blob/main/crates/codegen/xai-grok-pager/docs/user-guide/11-custom-models.md
- https://github.com/QwenLM/qwen-code/blob/main/packages/qwen-live/README.md
- https://www.kimi.ai/help/kimi-code/models
- https://kiro.dev/docs/cli/models/
- https://aider.chat/docs/config/options

## Validación y límites
Aprobados: test_metadatos_modelos.py, test_vinculo_cli.py, test_acp_catalogo.py, test_modelos_disponibles.py, test_catalogo_cache.py, test_modelos_api_transport.py, test_modelos_api_previa.py, test_claves_locales.py, test_antigravity_local.py, test_codex_login_local.py; diagnóstico real de catálogos Codex y Antigravity; ia_modelos_cli_real.py, ia_cli_visible.py, ia_metadatos_smoke.py, ia_modelos_smoke.py, ia_motor_smoke.py, ia_catalogo_fondo_smoke.py y build. La prueba de detección se corrigió para no esperar el shim como instalación. No se enviaron prompts de inferencia. No se instalaron binarios, cambiaron cuentas ni publicaron cambios.

P0 avanzó: exactitud y metadatos públicos, vínculo opaco de cuenta y descubrimiento ACP reutilizable, registro sin lista duplicada. No activar sondeo CLI con selector cerrado hasta confirmar identidad/workspace por proveedor. No habilitada ninguna otra CLI; quedan 11 integraciones. Nueve API siguen con pruebas de transporte simuladas; prueba real autorizada y proyecto completo pendiente por conexión. El broker local integral, perfiles de ejecución segura, cancelación de árbol, mediciones de rendimiento y matriz de certificación completa siguen abiertos. La instalación oficial de herramientas ausentes y las pruebas de cuenta/inferencia requieren autorización y credenciales válidas; no se presenta el plan completo como finalizado.
