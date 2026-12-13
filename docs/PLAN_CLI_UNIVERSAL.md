# Plan maestro: OpenMeld Universal CLI (Local First)

> Documento historico de etapas previas. Para la arquitectura CLI vigente, consultar [Versiones y modelos de las CLI instaladas](ACTUALIZACION_CLI_ESTABLE.md).

Estado: implementación parcial en curso. Fecha: 2026-12-12. Véase [revisión de ejecución y evidencia](REVISION_CLI_UNIVERSAL.md) para el estado real de cada proveedor; la línea base histórica se conserva.
Decisión asociada: adr/0006-cli-local-first.md. No equivale a una certificación de seguridad ni a una integración terminada.

Prioridad P0: [plan de resolución del catálogo universal de modelos](PLAN_CATALOGO_MODELOS_UNIVERSAL.md), derivado de la auditoría del selector. Corregir exactitud y compatibilidad antes de ampliar adaptadores; conservar las puertas de seguridad de este plan.

## Objetivo y alcance

Aprovechar las CLI oficiales instaladas y autorizadas en el equipo, con consentimiento explícito por cuenta, sin copiar credenciales ni reducir las protecciones del proveedor. Mantener API Key y Sin IA independientes. Mantener React/shadcn, FastAPI, contratos de proyecto/SSE, reglas deterministas y flujo de creación existente. Windows local primero; Linux/macOS se califican por separado. No habilitar acceso remoto, proxy de suscripciones, ejecución arbitraria, instalación automática ni rotación para saltar cuotas.

## Línea base

- 13 herramientas en catalogo_cli.py; cuatro adaptadores registrados en proveedores/__init__.py: Codex, Antigravity, Cursor, Gemini.
- Antigravity: conexión y correo reales verificados anteriormente, modelo informado; inferencia de proyecto completa y aislamiento efectivo pendientes.
- Codex: perfil independiente y login reparado; sesión del sistema detectada en diagnóstico anterior; reutilización nativa e identidad real del motor aún pendientes.
- Cursor/Gemini: adaptadores POSIX existentes, sin soporte Windows validado.
- Nueve restantes: catálogo/detección, no adaptador operativo. No convertir presencia de un ejecutable en autorización.
- Hay cambios previos sin commit. Conservarlos y revisar diff antes de cada etapa.

## Etapa 0 — Inventario, condiciones de uso y línea base

Por cada proveedor y sistema operativo registrar: documentación oficial y fecha, versión instalada/soportada, mecanismo permitido de cuenta local, login oficial, identidad disponible, API/SDK/ACP o headless, límites y costos, permisos/sandbox/MCP/hooks, salida estructurada, cancelación, logout y alternativa autorizada. Diferenciar uso interactivo local de automatización y servicio público. Verificar ejecutable oficial y ruta absoluta confiable (no shims ambiguos o ejecutables del proyecto); no ejecutar binarios desconocidos para detectarlos. Si una condición no es clara, no habilitar ejecución de suscripción hasta resolverla. Inventariar estado real y medir latencia sin inferencia. Entregable: matriz por proveedor/versión/SO y riesgo, incluida evidencia y bloqueos.

## Etapa 1 — Contrato universal y seguridad local

Crear interfaz común de adaptador (nombres finales en revisión): detectar, capacidades, comprobar sesión nativa, solicitar autorización, identidad, ejecutar JSON, cancelar y revocar permiso de OpenMeld. Separar instalación, compatibilidad, autenticación nativa, consentimiento de OpenMeld, identidad y seguridad de ejecución. Estados independientes, no un booleano que oculte fallos. Registrar adaptadores y capacidades declarativas; no admitir comandos, flags o URL arbitrarios del cliente.

Crear broker local con entorno mínimo, directorio de trabajo controlado, argumentos fijos, procesos supervisados, timeout, límite de salida, concurrencia acotada y terminación de árbol de procesos. Evaluar ejecución asíncrona en Windows y cierre al cancelar/reiniciar. No heredar API keys/GitHub/cloud tokens ni proxies/configuración insegura por defecto. Auditar configuración nativa, hooks, MCP, plugins, instrucciones globales y reglas de aprobación antes de usar perfil del sistema. Usar overrides oficiales solo si preservan controles administrativos y garantizan que herramientas no autorizadas no se ejecuten; no editar config habitual. Si no se pueden neutralizar extensiones peligrosas o garantizar permisos de ejecución, bloquear el motor y ofrecer modo interactivo oficial o API Key permitida. No tratar carpeta temporal como sandbox. No usar yolo, bypass de sandbox ni skip permissions. Separar autenticación de autorización de herramientas.

Seguridad del transporte: loopback exclusivo, lista exacta de orígenes/hosts/puertos admitidos, protección CSRF y DNS rebinding, capacidad local aleatoria entregada por canal local seguro, sesión vinculada a usuario y proyecto, no confiar solo en X-Sesion o CORS. Verificar todas las rutas que crean, reanudan, consultan identidad, cancelan o desconectan; no exposición pública ni a LAN. Evitar secretos/PII en logs, URL, proyectos, SSE, Git y almacenamiento remoto. Metadata mínima, Cache-Control no-store. Revocar consentimiento sin borrar credenciales globales. Migración reversible de sesiones existentes; nunca borrar archivos de usuario.

Puerta de aceptación: pruebas negativas de origen remoto, sesión cruzada, manipulación de argumentos, binario falso, hooks/MCP maliciosos, cancelación y filtración de secretos. Si falla, no habilitar ningún adaptador nuevo.

## Etapa 2 — Reutilización nativa y experiencia común

Detectar instalaciones de forma rápida sin autenticarse ni consumir inferencia; comprobar sesión nativa con método oficial de solo lectura cuando sea seguro, con consentimiento antes de consultar datos personales o usar la cuenta. Preferir cuenta existente mediante la CLI oficial; login nuevo solo si falta sesión válida o usuario pide otro perfil y el proveedor lo permite. Mantener el almacén de credenciales bajo control del proveedor. No copiar auth.json ni tokens, ni imponer un método de almacenamiento que invalide keyring o políticas de organización.

UI: conservar API Key / CLI / Sin IA, búsqueda, grupos detectadas/no detectadas, sin logos. Estado "Cuenta local autorizada" diferenciado de "Conectada a OpenMeld": candado abierto únicamente tras consentimiento y comprobación de conexión. Botón "Utilizar cuenta" para sesión existente; "Iniciar sesión" si no hay sesión; "Cómo instalar" si falta; explicación y alternativa si no compatible. Ficha del motor negro con correo, workspace, plan, modelo, origen y fuente cuando se informen. No deducir correo de Windows, organización del dominio o workspace de ruta; indicar dato no expuesto. Si cambia la identidad o workspace, pausar y pedir nuevo consentimiento; si no se puede comprobar la identidad requerida para fijar la cuenta, no afirmar identidad ni ejecutar automáticamente en escenarios que la requieran. No cambiar cuenta en proyecto activo sin autorización; cancelar/revocar solo procesos propios. No cerrar sesión habitual al desconectar.

Objetivos iniciales medibles (no resultados): diálogo interactivo inmediatamente, catálogo en caché p95 <= 500 ms, detección en frío p95 <= 2 s en Windows de referencia, verificación de sesión/identidad independiente con timeout de 15 s por consulta salvo excepción documentada, pausa de polling a 120 s. Medir 20 repeticiones sin inferencia, distinguir frío/caliente. Mantener resultados parciales, deduplicación, cancelación, caché breve sin almacenar PII en navegador. Revisar accesibilidad, móvil y tema Neutral según Impeccable.

## Etapa 3 — Adaptadores por oleadas

No se da por aprobado un mecanismo solo porque Orca u otra app lo utilice. Verificar documentación y pruebas de versión concreta antes de implementar. Cada fila debe completar la ficha de Etapa 0 y las puertas de Etapa 4.

| Oleada | CLI | Trabajo específico |
|---|---|---|
| A | Codex | Sesión habitual mediante binario/app-server oficial si permitido; distinguir cliente local interactivo de automatización programática (API key o credencial de automatización autorizada); identidad y workspace; comprobar overrides sin heredar herramientas peligrosas. |
| A | Antigravity | Conservar ACP/statusLine probados, validar cuenta nativa y cambio de cuenta, permisos estrictos, ejecución JSON real y límites. |
| B | OpenCode | Revisar proveedores/modelos y credenciales nativas; no asumir que tiene una sola cuenta o un correo universal; validar ejecución restringida. |
| B | GitHub Copilot CLI | Distinguir shim de VS Code de CLI oficial; verificar login, organización/entitlement, opciones de permisos y salida. |
| B | Claude Code | Revisar términos comerciales y uso de binario sin modificar; no implementar login Claude.ai dentro de OpenMeld ni intermediación de suscripciones restringidas. API Key/credencial admitida como ruta programática. |
| C | Gemini CLI | Sustituir detección por archivos de credenciales por mecanismo oficial verificable; revisar modo headless con sesión existente, sandbox y políticas de herramientas; Windows. |
| C | Cursor | Verificar binario y soporte Windows real, autenticación oficial, permisos y salida; eliminar lectura de tokens como indicador de autorización. |
| D | Grok Build | Verificar versión, plataforma, login/identidad y modo de ejecución restringida oficiales. |
| D | Qwen Code | Verificar flujos OAuth/API admitidos, modelo, políticas de herramientas y disponibilidad local. |
| D | Kimi Code CLI | Verificar login, identidad disponible, límites y salida estructurada. |
| D | Kiro CLI | Verificar distribución/Windows o plataforma soportada, identidad y ejecución oficial. |
| D | Auggie | Verificar sesión, políticas de herramientas, modalidad no interactiva y límites. |
| D | Aider | Revisar configuración de proveedor y claves administradas por el propio usuario; identidad depende del proveedor subyacente, no inventar cuenta Aider. |

Si no hay permiso, soporte o aislamiento suficiente: indicar "No compatible en este modo" con motivo y alternativa legítima; no presentar integración falsa ni degradar seguridad. Instalaciones/actualizaciones y pruebas que gasten créditos requieren aprobación. No rotación automática de cuentas, reintentos para evadir límites ni cambio silencioso a otro proveedor.

## Etapa 4 — Certificación funcional por proveedor

1. Detección de versión oficial en SO soportado; no instalado/shim ambiguo/version incompatible.
2. Cuenta previamente autorizada: reutilización sin login duplicado cuando esté permitido; sin sesión: flujo oficial y errores/reintentos; rechazo de consentimiento no inicia inferencia.
3. Identidad real por mecanismo oficial cuando disponible, fuente y estado explícito; desconexión y cambio de cuenta invalidan caché y permiso.
4. Prueba real mínima de JSON con Pydantic, consumo medido si disponible (distinguir estimado/no disponible), límite de uso, timeout, cancelación y errores de red/cuota; solo tras autorización del usuario.
5. Pruebas de seguridad: instrucciones no confiables, acceso a archivos fuera de alcance, escritura, red, MCP/hooks, secretos, sesión cruzada, cuenta modificada, CLI alterada y proceso huérfano. Denegar o pedir aprobación legítima según modo, nunca bypass.
6. Proyecto completo autorizado de prueba: idea, entrevista, búsqueda, evaluación/licencia, aprobación, adaptación, build, navegación/carrito, informe y ZIP. Mantener reglas deterministas y validación existentes. No aceptar fallback de reglas como evidencia de inferencia real; UI debe informar fallback y pedir decisión antes de continuar si cambia motor.
7. Build frontend, pruebas backend, Playwright escritorio/móvil, regresiones API Key y Sin IA. Registrar resultados reales, versión, SO, método y fecha, sin PII ni secretos.

Estados de entrega: catalogada, detectada, adaptador experimental, conexión real verificada, inferencia real verificada, integración validada (todas las puertas aplicables aprobadas). Bloqueada/no compatible y motivo cuando corresponda. Pruebas simuladas no equivalen a real. Máximo tres ciclos de corrección por tarea según orquestacion-loops; documentar bloqueos, no repetir sin evidencia.

## Etapa 5 — Consolidación y entrega

Centralizar matriz de capacidades y evidencia en docs, actualizar docs/ESTADO.md y ADR tras revisión. Migrar sin pérdida de proyectos/API keys, feature flags por proveedor, rollback probado. Mantener DESARROLLO.cmd como único arranque local. No desplegar, publicar, commit/push ni cambiar rama sin permiso. Entregar checklist por 13 CLI con versión/SO/limitación, no prometer compatibilidad universal de todas las versiones ni ausencia de sanciones. Las restricciones del proveedor prevalecen.

## Fuentes de partida (consultadas para el plan)

- OpenAI: https://learn.chatgpt.com/docs/auth ; https://learn.chatgpt.com/docs/app-server ; https://learn.chatgpt.com/docs/codex-sdk . El app-server se documenta para clientes integrados; para workflows programáticos se recomienda autenticación API key, y existen credenciales de automatización autorizadas por workspace cuando corresponda.
- Orca: https://orca.dev/docs/agents/codex ; https://orca.dev/docs/agents/codex-hot-swap . Referencia de UX de cuenta nativa por defecto, no de rotación para cuotas, copia de credenciales ni permisos.
- Anthropic: https://code.claude.com/docs/en/legal-and-compliance . Diferenciar binario oficial y login/uso de credenciales de terceros; no asumir autorización para intermediación.
- Gemini: https://geminicli.com/docs/get-started/authentication/ ; https://geminicli.com/docs/cli/headless/ ; https://geminicli.com/docs/cli/sandbox/ . Sesión existente en headless cuando permitida, controles de sandbox explícitos.
- Antigravity: referencias de adr/0005-antigravity-local.md y ui/identidad-cli.md; validar versión y permisos antes de ejecución real.
- Las demás fuentes oficiales por proveedor se validarán en etapa 0; los enlaces del catálogo son puntos de partida, no prueba de compatibilidad.

## Decisión de alcance de este plan

Se prioriza Windows local porque es el entorno actual. Las trece CLI son el objetivo de evaluación; no se promete que todas tengan correo, workspace o una modalidad de suscripción compatible. El resultado aceptable es funcionalidad real donde esté autorizada y un bloqueo explícito donde no lo esté. En esta entrega solo se documenta y organiza el plan; no se cambia código, credenciales ni servidores.
