# Cómo poner OpenForge en línea

> **Estado de produccion (15 dic 2026):** esta receta alojada es historica. La API web puede estar sana sin que la construccion este disponible. El backend actual requiere Docker Linux real para ejecutar codigo de proyectos, y no tiene fallback local. El Dockerfile alojado con OPENFORGE_SANDBOX=local no habilita construccion; no expongas el socket Docker para desbloquearlo. La arquitectura de workers aislados, autenticacion multiusuario y despliegue alojado siguen pendientes de validacion. Para el modo escritorio utiliza el Docker local autorizado. Consulta ADR-0043 y el campo construccion de /api/health.

Dos piezas: la **API** (Python + Node + Chromium, construye y prueba proyectos) y la **web** (React,
estática). Opcional: **Supabase** para que los proyectos sobrevivan a un reinicio del servidor.
Ningún secreto va en el repositorio: todos se ponen en el panel de cada servicio.

## 1. Base de datos (opcional, 3 min)

1. supabase.com → New project (cualquier nombre, p. ej. `openforge`).
2. SQL Editor → pegar `supabase/schema.sql` → Run.
3. Project Settings → API: copiar **Project URL** y **service_role key**.
   - La `service_role` solo va en la API, nunca en la web.
   - La API escribe en `projects` (documento completo en `documento`) y en `project_events`.

Sin Supabase la API guarda en `data/db.json`: funciona, pero se borra si el servicio se reinicia.

## 2. API

Necesita un servicio que acepte **Docker** y unos **2 GB de RAM** para instalar y construir proyectos con
npm. El Dockerfile está en `backend/Dockerfile`.

**Render** (recomendado, ya hay blueprint):
1. render.com → New → **Blueprint** → elegir este repositorio. Lee `render.yaml`.
2. Llenar las variables marcadas (ver tabla). El plan gratis (512 MB) se queda corto al construir.
3. Al terminar: `https://openforge-api.onrender.com/api/health` debe responder `{"ok": true, …}`.

**Azure (GitHub Student Pack):** ver `docs/AZURE_HOSTING.md`. Mejor que Render free si necesitas
más de 512 MB de RAM (Playwright + npm).

**Railway / Fly.io / Hugging Face Spaces (Docker):** crear el servicio desde el repo con raíz
`backend/`. El contenedor escucha en `$PORT`. En Hugging Face hay que poner `PORT=7860`.

| Variable | Para qué | ¿Obligatoria? |
|---|---|---|
| `OPENFORGE_MOCK` | `1` = agentes por reglas, sin IA | sí, hasta tener clave |
| `ANTHROPIC_API_KEY` | agentes con Claude (quitar `OPENFORGE_MOCK`) | no |
| `GITHUB_TOKEN` | más búsquedas por minuto en GitHub (token de solo lectura) | no |
| `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY` | guardar proyectos en Supabase | no |
| `VERCEL_TOKEN` (+ `VERCEL_TEAM_ID`) | botón «Desplegar en Vercel» de cada proyecto | no |
| `CORS_ORIGINS` | URL de la web (o `*`) | no |
| `OPENFORGE_PROYECTOS_POR_HORA` | tope por visitante (10) | no |

## 3. Web

**Vercel:** New Project → este repositorio → Root Directory `frontend` → Environment Variable
`VITE_API_URL=https://<tu-api>` → Deploy. `frontend/vercel.json` ya resuelve las rutas internas.

## 4. Comprobar

1. `GET https://<tu-api>/api/health`: `ok: true`.
2. `https://<tu-api>/docs`: Swagger con todas las rutas.
3. Abrir la web, crear «tienda deportiva SportZone» y llegar hasta «Tu aplicación está lista».

## Todo en una máquina

```bash
docker compose up --build      # web :5173 · API :8000
```
