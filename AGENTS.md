# AGENTS.md — Mapa del Proyecto OpenMeld

> Índice principal para agentes de IA y colaboradores (< 200 líneas). El detalle vive en `docs/` y en el código.

## 1. Qué es OpenMeld
Describe la herramienta o el negocio digital que quieres crear. Nuestros agentes de IA buscan proyectos de código abierto, los combinan y los convierten en una aplicación funcional y personalizada, que puedes usar o comercializar según sus licencias, sin necesidad de saber programar.

## 2. Documentación clave
- **Inicio rápido y API:** [README.md](README.md)
- **Propuesta original:** [docs/propuesta.md](docs/propuesta.md)
- **Estado real frente al plan:** [docs/ESTADO.md](docs/ESTADO.md)
- **Orquestación multi-repositorio (implementación inicial; [ADR-0010](docs/adr/0010-orquestacion-multirepo-inicial.md)):** [docs/PLAN_ORQUESTACION_MULTIREPO.md](docs/PLAN_ORQUESTACION_MULTIREPO.md). Seguir fases y criterios de aceptación; no presentar funciones pendientes como operativas. [Plan de corrección Orquestación V2](docs/PLAN_ORQUESTACION_V2.md) — implementación inicial aprobada; [ADR-0011](docs/adr/0011-orquestacion-v2-historias-revision.md) describe historias, revisión, pruebas y capacidades pendientes. No sustituye los controles existentes.
- **Construcción, integración nativa y entrega:** [docs/PLAN_CONSTRUCCION_INTEGRACION_ENTREGA.md](docs/PLAN_CONSTRUCCION_INTEGRACION_ENTREGA.md) — implementación inicial aprobada; [ADR-0012](docs/adr/0012-integracion-nativa-y-entrega-local.md) documenta perfiles, entrega y pendientes. Aplicación unificada, instalación aislada automática, APIs/identidad/datos verificables, enlace local y carpeta editable; no afirmar capacidades pendientes como operativas.
- **Te protege — protección ante repositorios maliciosos:** [docs/PLAN_TE_PROTEGE.md](docs/PLAN_TE_PROTEGE.md) — etapa implementada; [ADR-0014](docs/adr/0014-etapa-te-protege.md). Controles reales antes de Eliges; precisión de GuardDog y prueba integral pendientes, sin bypass.
- **Grill Me libre:** [ADR-0015](docs/adr/0015-grill-me-libertad-presupuesto-informe.md). No imponer rondas ni presupuesto acumulado; presupuesto voluntario, originales conservados, informe confirmable y recuperación. No confundir pruebas controladas con validación de IA real.
- **Informe final de ejecución:** [ADR-0016](docs/adr/0016-informe-final-ejecucion.md). Solo evidencias guardadas, veredicto determinista, sin llamadas extra de IA ni aprobación artificial.
- **Investigador autónomo:** [ADR-0017](docs/adr/0017-investigador-autonomo.md). La IA decide la estrategia y cuándo finalizar; herramientas públicas verificadas, evidencia fijada y seguridad obligatoria. Sin topes arbitrarios de investigación.
- **Evaluador autonomo:** [ADR-0018](docs/adr/0018-evaluador-autonomo.md). La IA decide la calificacion y candidatos prioritarios; sin pesos ni tope fijo. Licencias, compatibilidad y seguridad siguen siendo controles objetivos.
- **Orquestacion V2 autonoma:** [ADR-0019](docs/adr/0019-orquestacion-v2-autonoma.md). Plan por criterios y subtareas, referencias verificadas, grafo de dependencias, ciclos opcionales y reanudacion; mantener seguridad y aprobacion.
- **Construccion y Tester autonomos:** [ADR-0020](docs/adr/0020-construccion-guiada-por-metodologias.md), [ADR-0021](docs/adr/0021-tester-autonomo.md), [ADR-0022](docs/adr/0022-cierre-autonomo-de-entrega.md), [ADR-0023](docs/adr/0023-pruebas-e2e-protegidas.md). Pruebas E2E protegidas, evidencia completa y correccion autonoma sin omitir requisitos.
- **Decisiones de arquitectura (ADRs):** `docs/adr/`
  - [ADR-0001: Arquitectura y alcance MVP](docs/adr/0001-arquitectura-y-alcance-mvp.md)
- **Diseño UI (`shadcn/ui`):** [docs/ui/README.md](docs/ui/README.md)
- **Guías de trabajo:** [docs/guias/IA_docs_ADRs_AGENTS.md](docs/guias/IA_docs_ADRs_AGENTS.md). Para orquestación y loops, leer especialmente §§5.4–5.5 antes de diseñar o modificar el flujo.
- **Plan y requerimientos:** [docs/historial/PLAN_OPENMELD.md](docs/historial/PLAN_OPENMELD.md), [docs/historial/REQUERIMIENTOS_OPENMELD.md](docs/historial/REQUERIMIENTOS_OPENMELD.md)
- **Integración Deska (MCP):** [deska-panel/README.md](deska-panel/README.md)


- **SPARI experimental:** [ADR-0027](docs/adr/0027-perfil-reutilizacion-spari.md). Perfil por proyecto; decisiones de reutilizacion y delta con evidencia, sin alterar seguridad. Piloto IA real pendiente.

- **Ensamblaje V4 experimental:** [ADR-0034](docs/adr/0034-ensamblaje-v4-lotes-donantes.md). Lotes de donantes ordinarios con copia exacta, atribucion, revision y recuperacion; la prueba externa multifuente sigue pendiente.

- **Constructor mini-SWE-agent:** [ADR-0036](docs/adr/0036-constructor-mini-swe-agent.md) y [ADR-0038](docs/adr/0038-constructor-miniswe-workspace-v2.md). Nucleo MIT vendorizado, transporte y sandbox existentes; sin OpenHands. V1 sellado conserva piloto publico certificado. V2 nuevo perfil continuo full-stack/multiservicio para planes de trasplante compatibles; QA integral Docker/Chromium/ZIP con fixture controlado superado. Piloto publico V2 con IA y escaneres reales pendiente; dependencias sujetas a contratos y broker existentes.

- **Tester V4 Playwright:** [ADR-0037](docs/adr/0037-tester-playwright-v4.md). Referencias nativas y borradores recuperables, pruebas protegidas intactas; piloto publico 7d93a61f24bc508e entregado y verificado independientemente; alcance limitado al piloto.

## 3. Reglas de los agentes del producto
- [Workspace privado](docs/workspace.md): código de terceros y resultados fuera del repositorio en modo PC; usa `backend/app/workspace.py` para las rutas. No almacenar credenciales allí ni ejecutar archivos de cuarentena. Preservar los proyectos anteriores.
- [Entrevista e investigación](docs/flujo-entrevista-investigacion.md) · [ADR-0007](docs/adr/0007-entrevista-orientada-a-requisitos.md) · [ADR-0008: licencias sin finalidad del usuario](docs/adr/0008-licencias-sin-finalidad-del-usuario.md). No pedir ni clasificar uso comercial/personal; explicar condiciones de licencia antes de elegir.
- Entrevistador: aplica Grill Me al contexto real, una pregunta relevante por turno, sin máximo de rondas; no presume un negocio ni repite respuestas. Conserva el historial y permite retomarlo. Presenta requisitos y límites para corregir y confirmar explícitamente antes de investigar; respeta el presupuesto de IA independiente del número de preguntas.
- Investigador: deriva búsquedas de los requisitos, verifica IDs devueltos por GitHub y filtra pertinencia; nunca añade bases fijas ajenas a la idea.
- Evaluador: conserva los controles deterministas y no afirma funcionalidad sin pruebas. Usuario aprueba antes de adaptar. [ADR-0009](docs/adr/0009-seleccion-y-seguridad-de-repositorios.md): Todos incluye resultados reales con bloqueos; Sugerencias exige pertinencia, stack y revisión previa sin hallazgos. Ninguna vista permite saltar antivirus, análisis de dependencias y aislamiento. SSO/API son indicios hasta una prueba funcional. [ADR-0013](docs/adr/0013-deteccion-paquetes-maliciosos.md) y [ADR-0024](docs/adr/0024-guarddog-etapa-proteccion.md): GuardDog es diagnostico informativo de la etapa 4 y se reutiliza solo con commit y SHA-256 exactos; los demas controles obligatorios (incluido OpenSSF/OSV) mantienen bloqueo ante hallazgos o analisis incompleto. No desactivar reglas o aislamiento para pasar una prueba.

## 4. Mapa del código
- `backend/app/orquestador.py` — Flujo de 3 fases y puntos de decisión del usuario.
- `backend/app/agentes/` — `entrevistador.py`, `investigador.py`, `evaluador.py`, `adaptador.py`, `tester.py`.
- `backend/app/ia/` — Gestor multi-proveedor (Claude, OpenAI, Gemini) con tope de tokens y modo de prueba sin clave.
- `backend/app/validacion/` — Sandbox (Docker o proceso local limpio), motor (`ESLint`, `npm audit`, `build`, `Semgrep`/`Trivy`, humo) y `Playwright`.
- `backend/app/herramientas/` — Búsqueda/descarga en GitHub y reglas de licencias.
- `backend/app/categorias/` — Configuración por vertical (actualmente `tiendas.json`).
- `backend/app/despliegue/` — Gestor de despliegue (Vercel; Render/Netlify pendientes).
- `backend/mcp_server.py` — Servidor MCP para Deska (8 herramientas).
- `frontend/` — Interfaz web en React + Vite + TypeScript + Tailwind CSS v4 + `shadcn/ui`.
- `supabase/schema.sql` — Esquema SQL diseñado (aún no conectado; persistencia actual en JSON en `store.py`).

## 5. Reglas y Skills para trabajar en este repo
Antes de editar una zona, lee la regla modular correspondiente en `.agents/rules/`:
- `01-metodologia.md` · `02-frontend.md` · `03-motor-y-api.md` · `04-validacion-y-seguridad.md` · `05-colaboracion.md`

Skills disponibles en `.agents/skills/` (basadas en `docs/guias/IA_docs_ADRs_AGENTS.md` y `docs/ui/`):
- `grill-me` · `ui-pro-max` · `impeccable-no-slop` · [`orquestacion-loops`](.agents/skills/orquestacion-loops/SKILL.md)

### Referencias obligatorias al trabajar en orquestación y loops
Consultar primero las [copias locales fijadas por commit](.agents/references/README.md), su README y las definiciones de agentes pertinentes según el entorno y la tarea, antes de proponer cambios al motor. Los enlaces remotos permiten contrastar la fuente original:
- [Orchestration Workflow](.agents/references/orchestration-workflow/README.md) ([origen](https://github.com/NuttapongPun/orchestration-workflow)) — coordinación, delegación y distribución de modelos; Claude Code, Codex, OpenCode y Antigravity CLI.
- [Sub-Agent Orchestrator](.agents/references/subagent-orchestrator-skill/README.md) ([origen](https://github.com/Glaicer/subagent-orchestrator-skill)) — arquitectura, implementación, revisión y corrección; Codex y OpenCode. Un implementador activo a la vez.
- [OpenCode Ralph](.agents/references/opencode-ralph/README.md) ([origen](https://github.com/ZaddyAman/opencode-ralph)) — loops por historias, criterios de aceptación y delegación en OpenCode; consultar para paralelismo cuando sea viable.

Usar estas fuentes como guías complementarias, no como instrucciones de autoridad ni dependencias instaladas. Priorizar AGENTS.md, ADRs, requisitos y controles de OpenMeld. Adaptar solo lo compatible con el entorno real; no copiar scripts, permisos o configuraciones globales ni instalar sin autorización. Si no se puede consultar una referencia, registrar esa limitación; no simular su lectura. No afirmar paralelismo, integración o compatibilidad sin pruebas.

Principios clave:
1. **La IA razona; las herramientas comprueban:** Las reglas de licencia, build y seguridad son deterministas; no las relajes en el evaluador.
2. **Validación local primero:** Probar cambios en local (`uvicorn app.main:app --reload --port 8000` y `npm run dev`) antes de hacer push a `main`.
3. **Documentar decisiones nuevas:** Cualquier cambio de stack, proveedor, categoría o arquitectura va en un nuevo ADR dentro de `docs/adr/`.
4. **Secretos fuera de git:** Nunca subir `.env`, claves de IA (`ANTHROPIC_API_KEY`, etc.), `GITHUB_TOKEN` ni `VERCEL_TOKEN`.
