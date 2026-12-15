# API de OpenMeld

Base local: `http://localhost:8000` (desarrollo) o el puerto local asignado al escritorio. La documentación interactiva está en **`/docs`** (Swagger) y el esquema en **`/openapi.json`**.

Los endpoints de conexión y las operaciones del propietario requieren el header `X-Sesion` de la sesión local autorizada (identificador de 16 a 64 caracteres, no una clave del proveedor). El ID aleatorio del proyecto permite consultar determinadas vistas de lectura y eventos; no debe compartirse si el proyecto es privado. No autoriza publicar, modificar la selección, controlar el runtime ni descargar el ZIP. El modo local no es una arquitectura multiusuario de producción.

## Flujo de las ocho etapas

Conecta y verifica un motor de IA en OpenMeld, selecciona un identificador real de su catálogo y conserva el mismo `X-Sesion`. La creación comprueba la conexión y el modelo antes de iniciar el Entrevistador. Los siguientes ejemplos son plantillas: sustituye las variables por valores reales de tu sesión y de las respuestas de la API; no contienen claves ni proyectos activos.

```text
trabajando -> entrevista (una pregunta por turno) -> borrador confirmado
  -> investigacion -> calificacion -> Verificador -> esperando_aprobacion
  -> orquestacion (plan versionado) -> construccion -> pruebas -> listo
                                               |                  |
                                               +-> pausado/error <-+
```

```bash
API=http://localhost:8000
# SESION: identificador de la sesion autorizada; MOTOR y MODELO: seleccion vigente.
# 1. Crear; guarda el id devuelto como PID.
curl -s -X POST "$API/api/projects" -H "X-Sesion: $SESION" -H 'Content-Type: application/json' \
  -d "{\"descripcion\":\"Quiero un gestor de tareas local.\",\"conexion\":\"$MOTOR\",\"modelo\":\"$MODELO\",\"spari\":true,\"trasplante\":true}"
# 2. Consulta preguntas y responde exclusivamente sus IDs actuales. Repite si procede.
curl -s "$API/api/projects/$PID"
# Cuando revision_requisitos=true y el borrador este completo y confirmado por el usuario:
curl -s -X POST "$API/api/projects/$PID/answers" -H "X-Sesion: $SESION" -H 'Content-Type: application/json' \
  -d '{"respuestas":{}}'
# 3. Selecciona fuentes admisibles del resultado (REPO es un ID real devuelto).
curl -s -X PUT "$API/api/projects/$PID/selection" -H "X-Sesion: $SESION" -H 'Content-Type: application/json' \
  -d "{\"repos\":[\"$REPO\"]}"
curl -s -X POST "$API/api/projects/$PID/orchestration" -H "X-Sesion: $SESION"
# 4. Preparar plan; no ejecuta el codigo seleccionado.
curl -s -X POST "$API/api/projects/$PID/plan" -H "X-Sesion: $SESION" -H 'Content-Type: application/json' -d '{}'
# 5. Inspecciona el plan actual, sus bloqueos, historias y criterios. Solo tras autorizacion:
curl -s -X POST "$API/api/projects/$PID/confirm-plan" -H "X-Sesion: $SESION" -H 'Content-Type: application/json' \
  -d "{\"version\":\"$VERSION\"}"
# 6. Consulta el informe (tambien parcial). Descarga ZIP solo con entrega verificada.
curl -s "$API/api/projects/$PID/execution-report" -H "X-Sesion: $SESION"
curl -f -o proyecto.zip "$API/api/projects/$PID/entrega.zip" -H "X-Sesion: $SESION"
```

No hay una duración garantizada: la IA, GitHub, los escáneres y Docker pueden bloquear o interrumpir el flujo. Una respuesta HTTP 200 al iniciar una etapa no certifica que esta haya terminado.

**Cómo esperar:** consulta `GET /api/projects/{id}` cada 2 s, o escucha `GET /api/projects/{id}/events`
(Server-Sent Events). En el navegador:

```js
const es = new EventSource(`${API}/api/projects/${id}/events`);
es.onmessage = (m) => console.log(JSON.parse(m.data));          // un paso de un agente
es.addEventListener("fin", () => { es.close(); /* volver a pedir el proyecto */ });
```

El SSE se cierra solo (evento `fin`) cada vez que el proyecto deja de estar `trabajando`. Después de
responder o aprobar hay que volver a abrirlo.

## Rutas

| Método | Ruta | Qué hace | Errores |
|---|---|---|---|
| GET | `/api/health` | Modo de prueba o IA real, proveedores, aislamiento, hosting, categorías | — |
| POST | `/api/projects` | Crea un proyecto `{descripcion, conexion, modelo, presupuesto_tokens?, spari?, trasplante?}` → `{id}` | 400 sin motor/sesión · 409 modelo/conexión no confirmado · 422 entrada inválida · 429 límite por hora |
| GET | `/api/projects/{id}` | Documento completo del proyecto | 404 |
| POST | `/api/projects/{id}/answers` | `{respuestas: {id_pregunta: texto}}` | 409 si no está en `entrevista` |
| PUT | `/api/projects/{id}/selection` | Selección de fuentes del propietario | 404 otra sesión · 409 etapa incorrecta · 422 excluida |
| POST | `/api/projects/{id}/orchestration` | Abre la configuración del plan | 409 sin selección |
| POST | `/api/projects/{id}/plan` | Genera plan, roles, ciclos y ajuste | 409 operación en curso |
| POST | `/api/projects/{id}/confirm-plan` | Aprueba la versión exacta del plan | 409 versión obsoleta · 422 bloqueos |
| GET | `/api/projects/{id}/execution-report` | Informe del propietario, JSON o Markdown (incluye parcial) | 404 otra sesión |
| POST | `/api/projects/{id}/approve` | `{repo: "dueño/nombre"}` (compatibilidad: prepara el plan, no lo ejecuta) | 409 etapa incorrecta · 422 excluido |
| GET | `/api/projects/{id}/events` | Progreso en vivo (SSE) | 404 |
| GET | `/api/projects/{id}/report` | `{veredicto, informe, validacion, adaptacion, aislamiento, base, uso}` | 404 · 409 si no está listo |
| GET | `/api/projects/{id}/entrega.zip` | Código adaptado + `OPENFORGE_REPORTE.md` | 404 |
| GET | `/api/projects/{id}/captura.png` | Captura que tomó Playwright | 404 |
| POST | `/api/projects/{id}/deploy` | `{proveedor: "vercel"}` → `{id, estado, url}` (sesión propietaria) | 400/404 sin sesión propietaria · 403 origen no local · 412 sin `VERCEL_TOKEN` · 409 no listo · 501 Render/Netlify |
| GET | `/api/projects/{id}/deploy` | Estado del despliegue (sesión propietaria) | 400/403/404 |
| GET | `/preview/{id}/` | La aplicación construida (para un iframe) | 404 |
| GET | `/api/github/search?q=` | Buscar repositorios en GitHub | — |
| GET | `/api/github/repo/{dueño}/{nombre}` | Análisis y puntaje del Evaluador | 404 |
| GET | `/api/github/license/{dueño}/{nombre}` | ¿Se puede usar esa licencia? | 404 |

Los errores de aplicación suelen incluir `{"detail": "mensaje en español"}`; la validación de FastAPI también puede devolver una lista de detalles.

## El documento del proyecto

`GET /api/projects/{id}` devuelve un objeto que se va llenando por fases:

| Campo | Aparece en | Contenido |
|---|---|---|
| `id`, `descripcion`, `status`, `creado` | siempre | — |
| `events[]` | siempre | `{t, agente, estado, mensaje, datos}`; `estado` = `trabajando` · `listo` · `pregunta` · `esperando` · `error` |
| `uso` | siempre | tokens `{entrada, salida, llamadas, tope, agotado}` (0 en modo de prueba) |
| `preguntas[]` | `entrevista` | `{id, pregunta, ejemplo}`: las claves de `answers` son estos `id` |
| `requisitos` | `esperando_aprobacion` | `{nombre_negocio, tipo, productos[], publico, colores[], tono, funcionalidades[], textos{…}, fuera_de_alcance[]}` |
| `candidatos[]` | `esperando_aprobacion` | `{repo, url, descripcion, estrellas, licencia, ultimo_cambio, constructor, criterios[{nombre, ok, detalle}], puntos (0–100), excluido, razon_exclusion, recomendado, verificada}` |
| `recomendado`, `por_que` | `esperando_aprobacion` | repo sugerido y la razón |
| `base`, `adaptacion` | `listo` | `adaptacion.cambios[] = {archivo, motivo, aplicado, razon?}` |
| `validacion[]` | `listo` | `{id, nombre, categoria, herramienta, estado: ok·aviso·fallo·omitida, detalle, segundos}` |
| `informe` | `listo` | `{resumen, problemas[{gravedad, problema, correccion}]}` |
| `veredicto` | `listo` | `funciona` · `funciona_con_avisos` · `no_funciona` |
| `vista_previa` | `listo` | ruta relativa (`/preview/{id}/`): anteponer la URL de la API |
| `entrega`, `captura` | `listo` | `true` si hay `.zip` / `.png` |
| `despliegue` | tras `deploy` | `{proveedor, id, estado, url}` |
| `error` | `error` | mensaje |

Las validaciones que corre hoy: licencia, instalación (`npm install --ignore-scripts`), ESLint,
construcción, `npm audit`, Semgrep y Trivy (si están instalados), `npm test`, prueba de humo HTTP y el
recorrido de un cliente con Playwright (abre la tienda, cierra anuncios, entra a un producto y pulsa
«Agregar al carrito»).

## Servidor MCP (para Deska)

`backend/mcp_server.py` expone el mismo flujo como herramientas MCP: `buscar_proyectos`,
`analizar_repositorio`, `consultar_licencia`, `iniciar_construccion`, `responder_entrevista`,
`aprobar_repositorio`, `consultar_estado` y `obtener_resultado_pruebas`. Llama a esta API; apúntalo con
`OPENFORGE_API=https://tu-api`.

```bash
python backend/mcp_server.py                 # stdio
python backend/mcp_server.py streamable-http  # HTTP en http://localhost:8001/mcp
```

## Recuperacion de alternativas antes de aprobar

`POST /api/projects/{pid}/investigation/alternatives` con cuerpo JSON `{"orientacion":"Preferir una base MIT con lock reproducible"}` (orientacion opcional, maximo 500 caracteres). Requiere propietario y origen autorizado, requisitos confirmados, estado esperando_aprobacion u orquestacion y plan no aprobado. Responde 409 si la etapa o el presupuesto no permiten continuar. Conserva requisitos y uso acumulado; archiva investigacion, evaluacion, controles y plan previos; reinicia la busqueda incluyendo como datos los commits descartados y nombres/estados de controles. La nueva fuente pasa nuevamente por calificacion, proteccion y seleccion: no autoriza instalaciones. El historial privado no se expone por GET.
