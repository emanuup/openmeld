# API de OpenForge AI

Base local: `http://localhost:8000`. En línea: la URL que dé Render, Railway u otro servicio (ver
[DESPLIEGUE.md](DESPLIEGUE.md)). La documentación interactiva siempre está en **`/docs`** (Swagger)
y el esquema en **`/openapi.json`**.

No hay cuentas ni tokens. El `id` de cada proyecto es aleatorio y funciona como llave: quien lo tiene
puede verlo. Todas las respuestas son JSON salvo el `.zip`, la captura `.png`, la vista previa y el SSE.

## El flujo en 4 llamadas

Cada llamada que inicia trabajo responde al instante. Los agentes siguen en segundo plano y el campo
`status` del proyecto dice en qué punto está:

```
trabajando ──► entrevista ──(answers)──► trabajando ──► esperando_aprobacion ──(approve)──► trabajando ──► listo
                                                                                                        └─► error
```

```bash
API=http://localhost:8000

# 1. Crear: arranca el Entrevistador
curl -s -X POST $API/api/projects -H 'Content-Type: application/json' \
  -d '{"descripcion":"Quiero una tienda en línea para mi negocio de artículos deportivos llamado SportZone.","modo":"comercial"}'
# → {"id":"H8jgfnXCyBgTWtfl"}

# 2. Esperar status = "entrevista", leer "preguntas" y responder con sus id
curl -s $API/api/projects/H8jgfnXCyBgTWtfl
curl -s -X POST $API/api/projects/H8jgfnXCyBgTWtfl/answers -H 'Content-Type: application/json' \
  -d '{"respuestas":{"nombre":"SportZone","productos":"tenis, balones","estilo":"naranja y negro","publico":"jóvenes"}}'

# 3. Esperar status = "esperando_aprobacion", leer "candidatos" y "recomendado", aprobar uno
curl -s -X POST $API/api/projects/H8jgfnXCyBgTWtfl/approve -H 'Content-Type: application/json' \
  -d '{"repo":"alim1496/simple-react-ecommerce"}'

# 4. Esperar status = "listo" (≈ 30–60 s) y usar los resultados
curl -s $API/api/projects/H8jgfnXCyBgTWtfl/report
curl -s -o sportzone.zip $API/api/projects/H8jgfnXCyBgTWtfl/entrega.zip
```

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
| POST | `/api/projects` | Crea un proyecto `{descripcion, modo}` → `{id}` | 422 descripción < 10 caracteres · 429 límite por hora |
| GET | `/api/projects/{id}` | Documento completo del proyecto | 404 |
| POST | `/api/projects/{id}/answers` | `{respuestas: {id_pregunta: texto}}` | 409 si no está en `entrevista` |
| POST | `/api/projects/{id}/approve` | `{repo: "dueño/nombre"}` | 409 si no está en `esperando_aprobacion` · 422 no es candidato o está excluido |
| GET | `/api/projects/{id}/events` | Progreso en vivo (SSE) | 404 |
| GET | `/api/projects/{id}/report` | `{veredicto, informe, validacion, adaptacion, aislamiento, base, uso}` | 404 · 409 si no está listo |
| GET | `/api/projects/{id}/entrega.zip` | Código adaptado + `OPENFORGE_REPORTE.md` | 404 |
| GET | `/api/projects/{id}/captura.png` | Captura que tomó Playwright | 404 |
| POST | `/api/projects/{id}/deploy` | `{proveedor: "vercel"}` → `{id, estado, url}` | 412 sin `VERCEL_TOKEN` · 409 no listo · 501 Render/Netlify |
| GET | `/api/projects/{id}/deploy` | Estado del despliegue | 404 |
| GET | `/preview/{id}/` | La aplicación construida (para un iframe) | 404 |
| GET | `/api/github/search?q=` | Buscar repositorios en GitHub | — |
| GET | `/api/github/repo/{dueño}/{nombre}?modo=` | Análisis y puntaje del Evaluador | 404 |
| GET | `/api/github/license/{dueño}/{nombre}?modo=` | ¿Se puede usar esa licencia? | 404 |

Los errores siempre tienen la forma `{"detail": "mensaje en español"}`.

## El documento del proyecto

`GET /api/projects/{id}` devuelve un objeto que se va llenando por fases:

| Campo | Aparece en | Contenido |
|---|---|---|
| `id`, `descripcion`, `modo`, `status`, `creado` | siempre | — |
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
