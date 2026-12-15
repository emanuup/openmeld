# LLM local

Configurar IA tiene tres pestañas: API Key, CLI y LLM local. El modo Prueba permanece en el selector de motores y como respaldo explícito, nunca como sustitución automática de un modelo local.

- Ollama: detección de `ollama` en PATH o instalación habitual en Windows, versión y catálogo desde la API local (/api/version, /api/tags, /api/ps). Puerto 11434.
- LM Studio: detección de `lms`, versión informada por la CLI, inventario de LLM descargados (`lms ls --llm --json`), modelos cargados (`lms ps --json`) y disponibilidad de ejecución (/v1/models). Puerto 1234.
- Un modelo descargado no se confunde con uno cargado o disponible. Si el servidor está apagado, no se permite seleccionarlo. Si LM Studio informa que el servidor está activo pero la API no responde, se indica que no hay acceso.
- Consulta local al abrir el diálogo, volver al foco y cada cinco minutos mientras está abierto y visible. Actualización manual disponible.
- No se descargan modelos, no se instalan motores ni se inicia un servidor automáticamente. El usuario conserva el control.
- Los endpoints de OpenMeld requieren modo local y sesión de navegador válida. Las llamadas de inferencia usan exclusivamente HTTP de loopback en los puertos indicados, sin proxies ambientales ni redirecciones. No se proporcionan claves externas ni URLs arbitrarias. Se rechazan modelos remotos conocidos en Ollama y modelos de LM Studio sin evidencia del catálogo local.
- Cada proyecto fija proveedor y modelo explícitos. Se confirma disponibilidad antes de ejecutar y se valida la respuesta contra el esquema Pydantic existente. Sin sustitución silenciosa. Los agentes contabilizan los tokens informados por el motor.
- Autenticación personalizada de LM Studio y puertos no estándar no están integrados: el acceso se bloquea sin modificar la configuración del usuario.

## Pruebas

`backend/tests/test_llm_locales.py`: descubrimiento simulado, catálogo, validación, ejecución, presupuesto y perímetro local.
`backend/tests/ia_llm_local_real.py`: inferencia real opt-in con servidor activo, motor y modelo explícitos.
`frontend/tests/ia_llm_locales_smoke.py`: inventario real de LM Studio en este equipo y selección/retirada simuladas.

Referencias oficiales: https://lmstudio.ai/docs/developer/openai-compat/structured-output y https://docs.ollama.com/api/chat.
