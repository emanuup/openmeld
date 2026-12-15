# ADR: Catálogo de proveedores API locales

Estado: propuesto para revisión. Fecha: 2026-12-13.

OpenMeld permite seleccionar credenciales propias en modo local. Además de OpenAI, Claude y Gemini, se añaden OpenRouter, DeepSeek, Groq, Mistral AI, Grok (xAI) y Together AI. Se eligió reutilizar Chat Completions compatible con OpenAI, en vez de añadir seis SDKs. Los endpoints y enlaces están en app/ia/catalogo.py y no son personalizables por el cliente. Cada proveedor usa su propia clave, validación JSON/Pydantic, límite y contabilidad existentes. Los modelos se introducen según el catálogo oficial; no todos soportan JSON. Se verifica con una inferencia antes de conectar. Los secretos se mantienen en memoria o se cifran mediante DPAPI local opcional; no se envían a Git ni Supabase. No cambia la integración CLI ni las reglas deterministas de licencia/validación.

Referencias: https://openrouter.ai/docs/api/api-reference/chat/send-chat-completion-request ; https://api-docs.deepseek.com/api/create-chat-completion/ ; https://console.groq.com/docs/structured-outputs ; https://docs.mistral.ai/api/endpoint/chat ; https://docs.grok.com/developers/rest-api-reference/inference/chat-completions ; https://github.com/togethercomputer/skills/blob/main/skills/together-ai/domains/chat-completions.md

Pruebas: transporte HTTP controlado, esquema de salida, contabilidad, selección de proyecto, DPAPI y listado local. Las credenciales y modelos reales no se han probado.
