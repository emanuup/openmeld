

<div align="center">
  <img src="frontend/public/openmeld.svg" alt="Logo de OpenMeld" width="80" height="80" />
  <h1>OpenMeld</h1>
  <p><strong>El mundo ya escribió el código. Ahora es tu turno de crear.</strong></p>
  <p>
    <a href="https://openmeld.amplify.app/">
      <img src="https://img.shields.io/badge/Probar-OpenMeld-18181b?style=for-the-badge" alt="Probar OpenMeld" />
    </a>
    <a href="https://youtu.be/61psDDFVpGA">
      <img src="https://img.shields.io/badge/YouTube-Ver_presentación-red?style=for-the-badge&logo=youtube" alt="Ver presentación" />
    </a>
  </p>
</div>


> Describe la herramienta o el negocio digital que quieres crear. Nuestros agentes de IA buscan proyectos de código abierto, los combinan y los convierten en una aplicación funcional y personalizada, que puedes usar o comercializar según sus licencias, sin necesidad de saber programar.

**De una idea a una aplicación que funciona.** Un equipo de agentes busca en GitHub proyectos open source, revisa su licencia, los adapta a ti, los instala y construye en un entorno aislado, los revisa con herramientas reales y te entrega una vista previa, un informe de validación y el código (`.zip`).

- **MVP del Deskathon 2026:** sitios para pequeños negocios de Latinoamérica: tiendas en línea, cafeterías, restaurantes y servicios (ej. *Café El Portal*). La entrevista cambia según el negocio y los precios van en tu moneda.
- **Integrado a Deska:** dos community panels, *OpenMeld Estado* (en qué paso va tu proyecto) y *OpenMeld Licencias* (si una licencia se puede usar y vender; su acción la pueden llamar otros agentes). Instalación: [deska-panel/README.md](deska-panel/README.md).
- **Video (menos de 2 min):** [youtu.be/61psDDFVpGA](https://youtu.be/61psDDFVpGA)
- **Mapa del proyecto para agentes y equipo:** [AGENTS.md](AGENTS.md)
- **Estado actual:** [docs/ESTADO.md](docs/ESTADO.md)
- **Decisiones de arquitectura (ADRs):** [docs/adr/](docs/adr/)
- **Plan y requerimientos históricos:** [docs/historial/](docs/historial/)

> **Para consumir la API:** [docs/API.md](docs/API.md) (y `/docs` en el servidor).
> **Para ponerla en línea:** [docs/DESPLIEGUE.md](docs/DESPLIEGUE.md) (Render + Supabase + Vercel).
> **Modo recomendado (Deskathon):** corre en **tu PC** — cada persona su backend, su Cursor, su GitHub. Ver abajo.

## En tu PC (sin depender de un servidor)

Cada quien clona el repo y arranca **su** OpenMeld. El backend, la “db”, Cursor/Gemini y las búsquedas en GitHub viven en esa máquina. Nadie comparte tokens.

```bash
# App de escritorio (ventana propia, puerto dinámico)
cd desktop && npm install && npm start

# O solo terminal (API + web en un puerto)
./scripts/abrir-en-tu-pc.sh          # Linux/macOS → http://127.0.0.1:8765
.\scripts\abrir-en-tu-pc.ps1         # Windows
```

Detalle Desktop: [desktop/README.md](desktop/README.md).  
Opcional en `backend/.env`: `GITHUB_TOKEN`, `GEMINI_API_KEY`. Conecta **tu** Cursor.  
Demo pública (mock): [openforge-web](https://openforge-web-rl1g.onrender.com) · API [openforge-api](https://openforge-api.onrender.com).  
Paneles Deska (+10): [deska-panel/README.md](deska-panel/README.md).

## Cómo funciona

```
Descripción ─► Entrevistador ─► TÚ RESPONDES ─► Entrevistador ─► Investigador ─► Evaluador ─► TÚ ELIGES
                 preguntas                        requisitos      búsqueda real    licencia,      la base
                                                  estructurados   en GitHub        construcción,
                                                                                   mantenimiento,
                                                                                   riesgos
           ─► Adaptador ─────────► Motor de validación ──────────────► Tester ──────────► Entrega
              copia del repo,       npm install --ignore-scripts,      interpreta,         vista previa,
              cambios «buscar →     ESLint, build, npm audit,          propone             informe y .zip
              reemplazar» seguros   Semgrep/Trivy*, npm test, humo,     correcciones
                                    recorrido con Playwright
```

\* Semgrep y Trivy corren si están instalados en el servidor; si no, el informe dice «omitida», nunca
«superada».

**La IA razona; las herramientas comprueban.** Qué base se puede usar lo deciden reglas fijas
(licencia, que construya, tamaño); el modelo solo explica y propone. Si la construcción falla tras los
cambios del modelo, el Tester los revierte y reconstruye con cambios por reglas.

## Estructura

| Carpeta | Qué hay |
|---|---|
| `backend/app/orquestador.py` | Orquestador: las tres fases y los puntos donde decide el usuario |
| `backend/app/agentes/` | Entrevistador, Investigador, Evaluador, Adaptador, Tester |
| `backend/app/ia/` | AI Provider Manager: proveedor por tarea, tope de tokens, modo de prueba. Claude, OpenAI y Gemini |
| `backend/app/validacion/` | Motor de validación y ejecución aislada (Docker si existe; si no, proceso local con entorno limpio) |
| `backend/app/herramientas/` | GitHub (búsqueda, descarga, licencias) y reglas de licencias |
| `backend/app/categorias/` | Lo que cambia por tipo de app (hoy `tiendas.json`): búsquedas, riesgos, archivos a adaptar |
| `backend/app/despliegue/` | Deployment Manager: Vercel (Render y Netlify pendientes) |
| `backend/mcp_server.py` | Servidor MCP para Deska con 8 herramientas |
| `supabase/schema.sql` | Esquema de las 8 tablas (diseñado, aún no conectado) |
| `frontend/` | Web en React + Vite + TypeScript + Tailwind CSS v4 + shadcn/ui |
| `AGENTS.md` · `CLAUDE.md` · `.agents/rules/` | Mapa del proyecto y reglas modulares para agentes de IA |
| `docs/` | Estado (`ESTADO.md`), propuesta, ADRs (`adr/`), diseño UI (`ui/`) y guías (`guias/`) |

## Correrlo en tu máquina

Necesitas Python 3.11+ y Node 20+.

```bash
# API
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
python -m playwright install chromium   # para la prueba de navegador
cp .env.example .env            # sin ANTHROPIC_API_KEY corre en modo de prueba; en local descomenta OPENFORGE_LOCAL=1
uvicorn app.main:app --reload --port 8000

# Web (otra terminal)
cd frontend
npm install
npm run dev                     # http://localhost:5173
```

Con Docker, todo junto: `docker compose up --build` (web en :5173, API en :8000).

Pon un `GITHUB_TOKEN` en el `.env` para no chocar con el límite de 60 consultas por hora.
**Nunca subas el `.env`.**

### Servidor MCP

```bash
cd backend
python mcp_server.py                   # stdio
python mcp_server.py streamable-http   # http://localhost:8001/mcp
```

Herramientas: `buscar_proyectos`, `analizar_repositorio`, `consultar_licencia`, `iniciar_construccion`,
`responder_entrevista`, `aprobar_repositorio`, `consultar_estado`, `obtener_resultado_pruebas`.

## API

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/api/health` | Proveedores de IA, aislamiento, hosting y categorías |
| POST | `/api/projects` | Crea un proyecto (`{descripcion, conexion, modelo}`) y arranca la entrevista |
| GET | `/api/projects/{id}` | Estado completo |
| GET | `/api/projects/{id}/events` | Progreso en vivo (SSE) |
| POST | `/api/projects/{id}/answers` | Respuestas a la entrevista (`{respuestas: {id: texto}}`) |
| POST | `/api/projects/{id}/approve` | Elige la base (`{repo}`); las excluidas dan 422 |
| GET | `/api/projects/{id}/report` | Informe de validación |
| GET | `/api/projects/{id}/entrega.zip` | Código adaptado + `OPENFORGE_REPORTE.md` |
| POST | `/api/projects/{id}/deploy` | Despliega en Vercel (`{proveedor}`; necesita `VERCEL_TOKEN`) |
| GET | `/api/projects/{id}/deploy` | Estado del despliegue |
| GET | `/api/projects/{id}/captura.png` | Captura que tomó Playwright |
| GET | `/preview/{id}/` | Vista previa de la app construida |
| GET | `/api/github/search?q=` · `/api/github/repo/{o}/{n}` · `/api/github/license/{o}/{n}` | Herramientas sueltas |

## Seguridad

- El código de terceros se instala con `--ignore-scripts` y corre sin las claves del servidor, con
  tiempo límite (y en contenedor con CPU/memoria/red limitadas cuando hay Docker).
- El Adaptador solo edita `src/` e `index.html`; nunca `package.json`, lockfiles, configuración ni CI, y
  rechaza reemplazos que agreguen scripts, URLs, `eval` o acceso a cookies/almacenamiento.
- El .zip se extrae verificando que ninguna ruta salga de la carpeta de trabajo.
- Las credenciales solo viven en variables de entorno del backend y nunca se envían a los modelos.
- Tope de tokens por proyecto y por llamada, y de proyectos por visitante.

## Historial de estrellas

<a href="https://www.star-history.com/#felipevillamil200/openmeld&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=felipevillamil200/openmeld&type=Date&theme=dark" />
    <source media="(prefers-color-scheme: light)" srcset="https://api.star-history.com/svg?repos=felipevillamil200/openmeld&type=Date" />
    <img alt="Star History Chart" src="https://api.star-history.com/svg?repos=felipevillamil200/openmeld&type=Date" />
  </picture>
</a>

## Equipo

Felvill · Emma [MIAU] · EmerPG · EEY TM

### Reutilizacion inteligente (SPARI, experimental)

En Inicio puedes activar o desactivar el perfil SPARI para cada proyecto nuevo. Con el perfil activo, OpenMeld orienta la investigacion por capacidades, registra decisiones de reutilizacion con evidencias y planifica el codigo faltante. No instala SPARI externamente ni reemplaza las revisiones de licencia, seguridad o pruebas. Ver [ADR-0027](docs/adr/0027-perfil-reutilizacion-spari.md) para alcance, pruebas y piloto A/B pendiente.
### Trasplante de funcionalidades (experimental)

Activa SPARI y Trasplante de funcionalidades al crear un proyecto. El perfil analiza dependencias, fija un contrato revisable, verifica el alcance y la procedencia de los cambios, y vincula la entrega a las pruebas realizadas. El flujo Docker de dos fuentes y el arranque independiente desde el ZIP fueron comprobados con fixtures controlados. Consulta [ADR-0028](docs/adr/0028-perfil-trasplante.md) para alcance y limites; el piloto con repositorios externos e IA real sigue pendiente.
