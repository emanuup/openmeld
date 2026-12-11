# ADR-0002: Hosting del Frontend en AWS Amplify

- **Estado:** Propuesto
- **Fecha:** 2026-12-11

## Contexto
El frontend de OpenMeld (`frontend/`, React 19 + Vite 8 + TypeScript + Tailwind CSS v4 + `shadcn/ui`) forma parte de un repositorio monorepo junto con el backend en FastAPI (`backend/`). Se necesita publicar la interfaz web de forma continua desde GitHub en AWS Amplify Hosting.

Además:
- `frontend/vite.config.ts` utiliza `import.meta.dirname`, disponible a partir de Node.js 20.11+ / Node 22.
- `frontend/src/main.tsx` emplea `BrowserRouter` con rutas del lado del cliente (`/`, `/inicio`, `/nosotros`, `/precio`, `/blog`, `/blog/:slug`, `/faq`, `/proyecto/:id`, `/ejemplo`), que requieren reescritura SPA hacia `/index.html`.

## Alternativas consideradas
1. **Vercel / Netlify:** Previstos inicialmente en la documentación histórica para despliegues rápidos.
2. **AWS Amplify Hosting conectado a GitHub (Monorepo):** Integración continua por rama con especificación declarativa en `amplify.yml` en la raíz del repositorio (`appRoot: frontend`).

## Decisión
Agregar `amplify.yml` en la raíz del repositorio con configuración de monorepo (`applications` → `appRoot: frontend`), forzando **Node.js 22** mediante `nvm` en `preBuild`, instalación reproducible con `npm ci` y artefactos estáticos en `dist`.

La conexión con el backend FastAPI queda desacoplada mediante la variable de entorno opcional `VITE_API_URL` en la consola de AWS Amplify, permitiendo desplegar primero únicamente la UI y enlazar la API posteriormente sin modificar código.

## Consecuencias
- Al conectar el repositorio en AWS Amplify Console se debe marcar **"My app is a monorepo"** e indicar `frontend` como directorio raíz (`AMPLIFY_MONOREPO_APP_ROOT=frontend`).
- En **Hosting → Rewrites and redirects** de Amplify se debe registrar la regla SPA (`</^[^.]+$|\.(?!(css|gif|ico|jpg|js|png|txt|svg|woff|woff2|ttf|map|json|webp)$)([^.]+$)/>` → `/index.html`, tipo `200 (Rewrite)`).
