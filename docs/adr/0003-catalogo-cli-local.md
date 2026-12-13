# ADR 0003: Catálogo CLI y Codex local

Estado: propuesto para revisión. Fecha: 2026-12-13.

La interfaz CLI utiliza el mismo patrón de lista, búsqueda y configuración que API Key, sin iconos de proveedor. El catálogo distingue adaptador pendiente, instalación, compatibilidad con el sistema y autorización real. Codex, Cursor y Gemini tienen adaptadores; Claude Code, Copilot y OpenCode se muestran como pendientes, con guías oficiales, sin permitir selección como motor.

Codex se habilita solamente en Windows local. Se resuelve el ejecutable nativo, se abre la autorización oficial en una terminal con CODEX_HOME aislado por sesión, y se comprueba el estado mediante codex login status. No se copian credenciales de la cuenta habitual; el cierre de la sesión de OpenMeld no desautoriza la cuenta habitual. La API y la creación/continuación del proyecto comprueban origen local y sesión. Se solicita salida JSON, con sandbox read-only y sin aprobaciones automáticas de permisos adicionales. Esto no sustituye un entorno de aislamiento fuerte. No se promete compatibilidad con todas las versiones o modelos.

Cursor y Gemini conservan los adaptadores POSIX existentes. En Windows se muestra incompatibilidad y no se ofrece login con pexpect. Claude Code, Copilot y OpenCode requieren adaptadores y revisión de permisos/autenticación antes de habilitarse.

Referencias oficiales: https://learn.chatgpt.com/docs/auth?surface=cli ; https://learn.chatgpt.com/docs/developer-commands?surface=cli ; https://geminicli.com/docs/get-started/authentication/ ; https://docs.github.com/en/copilot/how-tos/copilot-cli/set-up-copilot-cli/authenticate-copilot-cli ; https://opencode.ai/docs/cli/providers

Pruebas: compilación TypeScript/Python, catálogo local y navegador escritorio/móvil. Sin iniciar sesión en ninguna cuenta ni consumir tokens.
