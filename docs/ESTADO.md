# Estado frente al plan maestro

Actualizado: vie 11 dic 2026, noche. «Probado» = corrido de punta a punta en local (modo de prueba sin
IA, GitHub real, construcción real). «Escrito» = el código existe pero falta una credencial para probarlo.

| Sección del plan | Estado | Dónde |
|---|---|---|
| Entrevista + requisitos estructurados | Probado (con respaldo sin IA) | `agentes/entrevistador.py` |
| Búsqueda real en GitHub | Probado | `agentes/investigador.py` |
| Evaluación (licencia, construcción, mantenimiento, tamaño, riesgos) | Probado | `agentes/evaluador.py` |
| Aprobación del usuario | Probado (excluidos → 422) | `main.py /approve` |
| Adaptación de un proyecto completo | Probado sin IA: marca, título, portada, colores de marca y ~65 textos de la interfaz en español. Con Claude: además textos libres | `agentes/adaptador.py`, `categorias/tiendas.json` |
| Construcción aislada | Probado con proceso local; Docker escrito, sin probar (no hay Docker aquí) | `validacion/sandbox.py` |
| ESLint, npm audit, build, prueba de humo | Probado | `validacion/motor.py` |
| Playwright: recorrido de un cliente | Probado: abre la tienda, cierra el anuncio, entra a un producto, pulsa «Agregar al carrito», sin errores de JS. Sabe fallar (nombre equivocado, 404) | `validacion/navegador.py` |
| Semgrep, Trivy | Se ejecutan si están instalados; si no, «omitida» | `validacion/motor.py` |
| Tester + corrección automática | Probado el informe; la reversión tras un fallo del modelo necesita la IA real | `agentes/tester.py`, `orquestador.py` |
| Vista previa + informe + .zip + captura | Probado | `/preview/{id}/`, `/report`, `/entrega.zip`, `/captura.png` |
| AI Provider Manager | Claude, OpenAI y Gemini escritos; **ninguno probado con clave** | `ia/` |
| Servidor MCP para Deska | Probado (llamadas directas a las herramientas) | `backend/mcp_server.py` |
| ¿Deska acepta MCP externo? | **Pendiente de confirmar** | `deska-panel/README.md` |
| Vercel | Escrito (construcción para la raíz + subida + despliegue); **falta un token para probarlo** | `despliegue/` |
| Render, Netlify | Pendientes | `despliegue/` |
| Supabase | Conectado de forma opcional: con `SUPABASE_URL` + `SUPABASE_SERVICE_ROLE_KEY` cada proyecto y cada evento se copian a `projects` / `project_events` y se recuperan al reiniciar. Probado contra un PostgREST falso (copia, recuperación sin `db.json` y flujo intacto con la base caída); **falta un proyecto real** | `store.py`, `supabase/schema.sql` |
| Documentación de la API | Swagger con secciones y ejemplos en `/docs`; guía en `docs/API.md` | `main.py`, `docs/API.md` |
| Despliegue en línea | Listo para que el equipo lo levante en sus cuentas: `render.yaml`, Dockerfile con `$PORT`, `frontend/vercel.json`, guía paso a paso | `docs/DESPLIEGUE.md` |
| Colas y workers | Tareas en segundo plano de FastAPI (suficiente para la demo) | `main.py` |

## Límites conocidos de la demo

- La tienda base (`alim1496/simple-react-ecommerce`) trae sus productos de una API de demostración
  (dummyjson.com): el catálogo no es deportivo y la foto de la portada es una laptop. Cambiar el
  catálogo es el siguiente paso del Adaptador.
- `npm audit` reporta vulnerabilidades del proyecto original (no las introduce OpenForge); el Tester lo
  señala como corrección pendiente.

## Para cerrar

1. Levantar API + Supabase + web siguiendo `docs/DESPLIEGUE.md`.
2. Clave de Claude → probar el flujo con IA real.
3. Token de Vercel → probar el despliegue.
4. Confirmar MCP en Deska.
