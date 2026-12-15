"""Allowlisted provider metadata. Never accept an arbitrary upstream URL from the UI."""
PROVEEDORES = {
    "openai": {"nombre": "OpenAI", "url_clave": "https://platform.openai.com/api-keys", "url_modelos": "https://platform.openai.com/docs/models"},
    "claude": {"nombre": "Claude", "url_clave": "https://console.anthropic.com/settings/keys", "url_modelos": "https://docs.anthropic.com/en/docs/about-claude/models"},
    "gemini": {"nombre": "Gemini", "url_clave": "https://aistudio.google.com/apikey", "url_modelos": "https://ai.google.dev/gemini-api/docs/models"},
    "openrouter": {"nombre": "OpenRouter", "url_clave": "https://openrouter.ai/keys", "url_modelos": "https://openrouter.ai/models"},
    "deepseek": {"nombre": "DeepSeek", "url_clave": "https://platform.deepseek.com/api_keys", "url_modelos": "https://api-docs.deepseek.com/quick_start/pricing"},
    "groq": {"nombre": "Groq", "url_clave": "https://console.groq.com/keys", "url_modelos": "https://console.groq.com/docs/models"},
    "mistral": {"nombre": "Mistral AI", "url_clave": "https://console.mistral.ai/api-keys", "url_modelos": "https://docs.mistral.ai/getting-started/models/models_overview/"},
    "xai": {"nombre": "Grok (xAI)", "url_clave": "https://console.x.ai/", "url_modelos": "https://docs.grok.com/developers"},
    "together": {"nombre": "Together AI", "url_clave": "https://api.together.ai/settings/api-keys", "url_modelos": "https://api.together.ai/models"},
}

COMPATIBLES = {
    "openrouter": "https://openrouter.ai/api/v1/chat/completions",
    "deepseek": "https://api.deepseek.com/chat/completions",
    "groq": "https://api.groq.com/openai/v1/chat/completions",
    "mistral": "https://api.mistral.ai/v1/chat/completions",
    "xai": "https://api.x.ai/v1/chat/completions",
    "together": "https://api.together.xyz/v1/chat/completions",
}
