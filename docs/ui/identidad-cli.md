# Identidad de cuentas CLI

La ficha de cualquier motor CLI usa el mismo contrato local de identidad. La instalación, la autorización de la cuenta y la identidad del usuario son tres verificaciones diferentes. No se infieren datos de Windows ni del dominio de un correo. Un candado abierto indica conexión, no necesariamente que el correo u organización estén disponibles.

Estados de identidad: sin conexión, integración pendiente, consulta de identidad pendiente, información no disponible, error, parcial y correo verificado. El endpoint requiere modo local y X-Sesion; responde Cache-Control: no-store. Solo devuelve los campos permitidos (correo, workspace de cuenta, plan, modelo, tipo y origen), nunca tokens, archivos de credenciales o salida sin filtrar. La ficha vuelve a verificar que la sesión siga autorizada antes de devolver datos.

Lectores implementados:
- Codex: protocolo oficial app-server account/read y accountSession/list opcional. Se mantiene el HOME aislado. Verificación real de cuenta aún pendiente.
- Antigravity: usa la función documentada statusLine en una terminal virtual Windows (pywinpty). Recibe metadata del proveedor sin enviar prompts. Se utiliza un perfil de OpenMeld y un directorio temporal, no se cambia la configuración habitual del usuario. Solo el correo, plan y modelo permitidos se extraen. El archivo temporal de identidad se elimina después de consultar. El workspace de cuenta no se deduce del directorio de ejecución. La CLI puede compartir la cuenta de Windows; desconectar OpenMeld no cierra esa cuenta. Prueba real local de correo verificado superada sin registrar su valor.
- Cursor y Gemini: adaptadores anteriores limitados a POSIX; lector de identidad pendiente.
- Claude Code, Copilot, OpenCode, Grok, Qwen, Kimi, Kiro, Auggie y Aider: adaptadores pendientes. No se consultan cuentas externas automáticamente.

Para un proveedor futuro: registrar su lector en identidad.LECTORES, consultar exclusivamente la sesión autorizada, devolver metadatos permitidos y probar identidad, desconexión y ausencia de credenciales. No se habilita una identidad a partir de detectar un ejecutable. La interfaz no distingue cuentas por nombre de usuario de Windows ni asume organización por dominio del correo.

Referencia oficial: https://antigravity.google/docs/cli/statusline/ ; https://antigravity.google/docs/ide/extensions/acp/ ; https://learn.chatgpt.com/docs/app-server .
