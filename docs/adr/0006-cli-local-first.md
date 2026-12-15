# ADR 0006: CLI Local First y contrato universal de proveedores

Estado: aceptado para detección y consulta local por PATH; ejecución universal aún parcial. Fecha: 2026-12-12.

## Contexto

OpenMeld detecta trece CLI y registra cuatro adaptadores. El perfil independiente de Codex causó un login adicional y un fallo de preparación de CODEX_HOME. Antigravity permite comprobar una cuenta local mediante mecanismos oficiales. El objetivo es eliminar fricción sin comprometer credenciales o controles del proveedor. La aplicación usa FastAPI local y React; las reglas de licencia, seguridad y aprobación no se deben debilitar.

## Alternativas

1. Perfil aislado obligatorio para toda CLI: separa sesiones pero duplica autenticación y no se adapta a almacenes compartidos.
2. Heredar indiscriminadamente configuración y credenciales del host: cómodo pero puede heredar permisos, hooks, MCP, secretos o identidad equivocada; descartado.
3. Adaptadores con capacidades, cuenta nativa cuando autorizada y políticas verificables de ejecución; perfil adicional solo por solicitud y compatibilidad; API Key u otro método autorizado como alternativa. Preferida.

## Decisión propuesta

Separar detección, autenticación oficial, consentimiento de uso, identidad y permisos de ejecución. Mantener la CLI oficial como única responsable de sus credenciales. Broker local con controles de origen, sesión, proceso y herramientas; sin acceso público, copia de tokens, modificación global de configuración, bypass de sandbox o rotación por cuota. No habilitar un proveedor si sus términos o aislamiento no se pueden verificar. No presentar datos que el proveedor no informa. Codex app-server para experiencia de cliente local cuando proceda; autenticación programática acorde con documentación oficial. Mantener API Key y Sin IA independientes.

## Consecuencias

Se requiere refactor incremental y validación por proveedor, versión y SO. Menos logins donde existe sesión reutilizable. No se garantiza identidad completa o soporte universal; cada limitación se muestra. El perfil nativo no equivale a sandbox y requiere auditoría previa. Desconectar revoca el permiso local, no la cuenta habitual. Migración reversible, sin invalidar sesiones previas silenciosamente. No cambiar contrato de proyecto/SSE sin revisión.

Decisión vigente: el ejecutable detectado por PATH es la fuente principal para la versión, catálogo y ejecución. Se elimina el gestor de copias y los catálogos públicos de modelos CLI. La información remota de versiones es orientativa. Véase ../ACTUALIZACION_CLI_ESTABLE.md. Los planes anteriores se conservan como historial, no como descripción de la arquitectura vigente.
