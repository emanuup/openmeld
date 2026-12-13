# Codex: reutilización de cuenta local en Windows

Estado: conexión e identidad nativas verificadas en el entorno local (Codex CLI 0.63.0). Prueba real de navegador: frontend/tests/ia_codex_nativo_real.py. La conexión reutiliza la autenticación oficial del usuario al pulsar Conectar y comprobar; no copia auth.json ni tokens, ni inicia otra terminal si la sesión nativa es válida y su identidad se puede verificar. El permiso de OpenMeld se guarda únicamente para esa sesión de navegador con una huella de los datos de identidad informados, no el correo en texto plano. La desconexión elimina ese permiso, nunca ejecuta logout global. Si el proveedor no informa el workspace, no se garantiza detectar un cambio de organización con el mismo correo.

Se conservan perfiles independientes anteriores y login oficial como alternativa si no existe una sesión nativa. El proceso consulta la identidad mediante app-server y aplica restricciones por comando para la versión revisada: MCP vacío, notificaciones externas deshabilitadas, sin shell, búsqueda web ni herramientas de imagen, sandbox solo lectura. No modifica el config.toml habitual ni fuerza el almacén de credenciales nativo. Los perfiles personalizados y versiones no revisadas quedan bloqueados para reutilización. No se considera esto una auditoría completa de aislamiento.

La conexión real y la identidad se verificaron sin enviar prompts. El modelo configurado actualmente no pertenece a las familias revisadas de esta versión antigua; se bloquea la ejecución de proyectos con la cuenta compartida hasta validar compatibilidad y seguridad. No se cambia de modelo ni se actualiza Codex automáticamente. El campo bloqueo_ejecucion del catálogo explica esa diferencia en la interfaz y la API rechaza crear un proyecto cuando existe ese bloqueo.

Validaciones: prueba real de CLI y browser (con sesión temporal de diagnóstico, no la del usuario), correo y plan informados, workspace no informado; desconexión y permanencia del login nativo verificadas. Pruebas de login aislado controladas, identidad, API keys, catálogo, selector desktop/móvil y compilación correctas. No se ha probado inferencia real ni proyecto completo de Codex. Continúan pendientes el resto de adaptadores y la auditoría universal del plan.

Fuentes de referencia:
- https://github.com/openai/codex/blob/rust-v0.63.0/codex-rs/core/src/config/mod.rs
- https://github.com/openai/codex/blob/rust-v0.63.0/codex-rs/core/src/tools/spec.rs
- https://developers.openai.com/blog/codex-as-a-platform
