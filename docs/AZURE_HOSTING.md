# Hosting del backend en Azure (GitHub Student Pack)

Objetivo: sacar la API de Render free (512 MB) a Azure con más RAM para Playwright + npm.

## 1. Canjear Azure desde GitHub Students

1. https://education.github.com/pack → **Microsoft Azure** → Activate / Get access.
2. Copia el código de verificación.
3. Abre https://signup.azure.com/studentverification?offerType=1
4. **Sign in with GitHub** (usuario `emersonrodriguez1455-lang`, no el Gmail).
5. Elige **Verification code** y pega el código.
6. Comprueba en https://portal.azure.com → Subscriptions que exista *Azure for Students*.

No uses el “Start free” normal de azure.microsoft.com (pide tarjeta).

## 2. Desplegar la API (Container Apps o App Service)

Raíz del contenedor: carpeta `backend/` (Dockerfile ya escucha `$PORT`).

Variables mínimas (mismas que Render):

| Variable | Notas |
|---|---|
| `OPENFORGE_MOCK` | `1` hasta tener clave de IA |
| `OPENFORGE_SANDBOX` | `local` |
| `CORS_ORIGINS` | URL del frontend (o `*`) |
| `SUPABASE_URL` | del proyecto openmeld |
| `SUPABASE_SERVICE_ROLE_KEY` | secret |
| `API_URL` | URL pública de esta API |

Health check: `GET /api/health`.

## 3. Apuntar el frontend

En el static site / Vercel: `VITE_API_URL=<url-azure>` y redeploy.
SPA en Render: `frontend/public/_redirects` con `/* /index.html 200`.
