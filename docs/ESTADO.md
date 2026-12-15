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

## Orquestacion multi-repositorio: implementacion inicial

Ver [ADR-0010](adr/0010-orquestacion-multirepo-inicial.md) y [plan](PLAN_ORQUESTACION_MULTIREPO.md). Seleccion persistente, plan versionado, modelos por rol, montaje inicial de componentes web y checkpoints. Build Vite y navegador verificados con dos fuentes inocuas; API/SSO, paralelismo y piloto real GitHub/IA/Docker pendientes. No se certifica integracion universal.

## Orquestación V2 — 13 dic 2026

Implementación inicial de historias, revisión por rol, checkpoints, correcciones acotadas y pruebas de interfaz. Ver [ADR-0011](adr/0011-orquestacion-v2-historias-revision.md) y [plan V2](PLAN_ORQUESTACION_V2.md) para la evidencia actual, diferenciando fixtures de verificaciones reales. El paralelismo nativo, API/SSO y piloto completo siguen pendientes.

## Construcción e integración local — 13 dic 2026

[ADR-0012](adr/0012-integracion-nativa-y-entrega-local.md): composición npm exacta, montaje nativo explícito, API de registros simples sin autenticación, runtime Docker local, entrega versionada y QA. Fixture integral con Docker/npm audit/Chromium reales y modelos/escáneres simulados. APIs externas, SSO, integración universal, continuidad interna y piloto externo pendientes.

## Auditoría de entrega

[Auditoría y correcciones](AUDITORIA_ENTREGA_2026-12-13.md): apertura del panel, ZIP propietario y criterio de persistencia acotado. Regresión estricta en backend/tests/test_auditoria_entrega_ui.py. Piloto externo completo sigue pendiente.

## Detección de paquetes maliciosos

[ADR-0013](adr/0013-deteccion-paquetes-maliciosos.md): GuardDog 3.2.0 instalado por digest, OpenSSF vía OSV, preflight obligatorio y escaneo de dependencias instaladas antes de ejecutar scripts. Pruebas reales de análisis local y consulta OSV superadas; sin garantía absoluta de malware ni análisis dinámico.

Regresión integral con GuardDog de dependencias activo: bloqueada por hallazgos heurísticos. Diagnóstico sobre Vite/escape-html: 36 indicios, suspicious, sin errores; no prueba infección. No se ha reducido protección; pendiente revisión de precisión.

## Te protege

[ADR-0014](adr/0014-etapa-te-protege.md): ocho etapas, progreso real por escáner, resumen, reintento y recuperación. QA de interfaz y gates superado. GuardDog real vuelve a bloquear construcción del fixture (36 indicios, 13 asociaciones paquete/regla); P04 y cierre integral pendientes. No se han debilitado controles.

## Grill Me libre

[ADR-0015](adr/0015-grill-me-libertad-presupuesto-informe.md): sin límite fijo de preguntas ni presupuesto acumulado obligatorio. Presupuesto opcional, contador, preparación del contexto con originales conservados, recuperación e informe descargable. Pruebas cortas controladas; no se ejecutaron entrevistas largas ni IA real por decisión del usuario.

## Informe final de ejecución

[ADR-0016](adr/0016-informe-final-ejecucion.md): informe en pantalla y Markdown, evidencias reales por etapa, veredicto determinista, comentarios del Tester registrados y consumo por motor; informe parcial ante interrupción. QA con fixture y Chromium real superado. Piloto integral y precisión GuardDog pendientes.

## Investigador autónomo

[ADR-0017](adr/0017-investigador-autonomo.md): acciones de búsqueda, paginación, catálogo, lectura, clasificación y finalización elegidas por IA. Sin máximos previos de 3/6/8; evidencia estática por commit, recuperación y control del usuario. Herramientas GitHub reales y ciclo controlado comprobados; falta piloto IA real, etapa de calificación mantiene sus criterios y GuardDog sigue pendiente.

Actualizacion etapa 2 (13 dic 2026): lectura selectiva con ocultacion de posibles credenciales, conserva candidatos y codigo util; cuatro regresiones superadas. Sin cambios en seguridad posterior ni piloto IA real.

Actualizacion etapa 3 (13 dic 2026): evaluador autonomo, sin pesos fijos ni tope de tres candidatos; seis criterios, evidencias, complementos, reanudacion y seguridad obligatoria. ADR-0018; piloto real pendiente.

Actualizacion etapa 4 (13 dic 2026): diagnostico tipo antivirus, con identificadores de deteccion cuando estan disponibles, reglas Semgrep y GuardDog, recuentos y CVE/GHSA de Trivy y avisos MAL de OSV. Sin valores de secretos ni salida cruda. Todos conserva los candidatos; la eleccion no omite controles previos a instalar. No cambia la politica de bloqueo ni se crean excepciones. Cuatro regresiones backend (incluida test_diagnostico_proteccion.py), Chromium escritorio/movil y build frontend superados con fixtures. Precision GuardDog y construccion integral siguen pendientes.

Actualizacion etapa 5 (13 dic 2026): eliminada cuota fija de 30 repositorios en SeleccionRepos, conserva validacion de identificadores, duplicados, licencia, seguridad, propietario y estado. Prueba API controlada con 35 candidatos, orden exacto, pendiente para revision, transicion a Orquestacion sin descargar ni construir. Regresiones de seleccion, proteccion, diagnostico y sugerencias superadas; Chromium 1440x900 y 390x844 superados antes del cambio de esquema. No implica compatibilidad de integracion de 35 repositorios ni resolucion de GuardDog.

Actualizacion etapa 6 (13 dic 2026): ADR-0019, planificador autonomo con catalogo/fragmentos y subtareas verificadas, dependencias propuestas por IA, ciclos opcionales y checkpoint. Cinco pruebas backend, Chromium escritorio/movil y build frontend superados con fixtures. Se conservan permisos y seguridad; piloto IA real y precision GuardDog pendientes.

Actualizacion etapa 7 (13 dic 2026): ADR-0020, metodologias de confianza en prompts de orquestacion/ejecucion/revision, lectura actual por fragmentos, nuevos archivos autorizados, correccion tecnica por historia, fuentes ordinarias complementarias de lectura con atribucion y referencias asociadas a cambios revisados. Ocho scripts backend controlados, build frontend y Chromium escritorio/movil superados. Sin IA real, sin cambios de politica de seguridad; piloto integral y compatibilidad amplia pendientes.

Actualizacion etapa 8 (13 dic 2026): ADR-0021, Tester autonomo con Playwright, observacion accesible paginada y acciones estructuradas, recorridos de aceptacion aprobados con transiciones verificadas, exploracion y evidencia por requisito, navegador con restricciones comunes. Pruebas controladas y Chromium real, compilacion frontend y smoke escritorio/movil correctos. Piloto IA real y GuardDog pendientes; sin cambios en politica de bloqueo.

Cierre autonomo etapa 8 (13 dic 2026): ADR-0022, tester-v2, defectos exploratorios reproducidos y revisados, regresiones guardadas y repetidas despues de cada correccion, entrega estricta para planes nuevos. Chromium real en fixture benigno, orquestacion simulada, bloqueo de entrega pendiente, regresiones y frontend correctos. Sin IA real ni cambios de seguridad. Piloto integral pendiente.

Etapa 8 E2E (13 dic 2026): ADR-0023, tester-v3, metodologia Playwright Test Agents adaptada al motor restringido, suite protegida, evidencia completa por criterio y vista previa privada. Chromium real rechazo funciones ausentes, botones sin efecto y eliminacion incorrecta; prueba correcta paso. Orquestacion e IA simuladas, frontend y API correctos. Piloto real pendiente; GuardDog sin cambios.

## Perfil experimental SPARI - 14 dic 2026

Implementado en rama `feature/spari-integration`. Selector en Inicio, perfil persistido, investigacion por capacidades, decisiones de reutilizacion, delta de orquestacion, revision y diagnostico con evidencia. [ADR-0027](adr/0027-perfil-reutilizacion-spari.md). Pruebas controladas de agentes/API, Node real, Chromium escritorio/movil y regresiones incluyendo entrega Docker de dos fuentes de fixture superadas. No se consumio IA real; piloto comparativo con fuentes externas e IA real pendiente. No se modificaron controles de seguridad.

Prueba integral adicional con SPARI activo: `backend/tests/test_construccion_entrega_docker.py --spari` superada. Plan con referencias de dos fuentes, delta aplicado y revisado, Docker real, persistencia y clic real, entrega ZIP/carpeta y reinicio. Modelo y escaneres de fixture.
### 14 dic 2026 - Perfil experimental de trasplante

Implementado en feature/spari-integration, sin instalar el MCP externo. Analisis TS/JS y Python, contrato por criterio y huella de aprobacion, control de alcance y procedencia, evidencia ligada al artefacto, interfaz y entrega independiente. ADR: [0028](adr/0028-perfil-trasplante.md).

Verificacion: test_spari.py con y sin --trasplante, test_trasplante.py, test_planificacion_autonoma.py, test_construccion_autonoma.py, test_orquestacion_v2.py y test_tester_e2e.py, build frontend y smoke Chromium escritorio/movil superados. test_construccion_entrega_docker.py --trasplante termino con codigo 0: dos fuentes integradas, Docker real, API, navegador, persistencia, huellas, auditoria, ZIP independiente construido y ejecutado con persistencia tras reinicio. La comprobacion inicial del reinicio independiente fallo; se corrigio la consulta del puerto y se repitio la prueba completa. Los modelos y escaneres de las pruebas integrales son fixtures; no se gasto cuota de IA. Pendiente: piloto comparativo con fuentes externas, modelo y escaneres reales. No se afirma compatibilidad universal.

### 14 dic 2026 - Optimizacion de la orquestacion SPARI + trasplante

Implementado avance-v5 (ADR-0029): registro de avance del servidor con fuentes, referencias P, rastreos y criterios pendientes; indice de busqueda reutilizable y paginado, inspeccion compuesta, supresion de lecturas redundantes, persistencia ligada a fuentes/requisitos, esquema de propuesta sin campos internos y particion segura de referencias por subtarea. Sin cambios en Verificador, licencias, sello de aprobacion ni puertas de entrega.

Regresiones: test_planificador_avance.py (incluye esquema protegido, reanudacion y particion de rangos exactos), test_spari.py con y sin --trasplante, test_trasplante.py y test_planificacion_autonoma.py superadas con avance-v5. Construccion autonoma, V2 y Tester E2E superados durante esta iteracion. test_construccion_entrega_docker.py --trasplante superado en avance-v4: Docker, navegador, API, persistencia, procedencia y ZIP ejecutable independiente, con fixtures controlados; no equivale a un piloto externo completo.

Pilotos comparables con Codex gpt-6-sol y repositorios MIT taniarascia/mvc (b4d5992a03efeaaac0d49bfe71d63ed3e0b85555) y Ayushgautam16/Keep-your-records (744bcaff2dfc7f4e98aa48421a279e3d1dff3e98). Defender, Semgrep, Trivy y OpenSSF/OSV completados; GuardDog pendiente por ausencia de manifiestos compatibles, fuentes con_avisos conforme a politica existente. Benchmark de planificacion de 180 segundos y presupuesto de prueba 35000 (no limites del producto).

| Intento | Llamadas (incluye prueba de conexion) | Tokens registrados | Tiempo planificacion | Resultado |
|---|---:|---:|---:|---|
| Baseline anterior | 12 | 3810 | 180 s | Sin contrato |
| Registro/lectura inicial | 3 | 574 | 43.5 s | Reserva estimada insuficiente |
| Fragmentos compactos | 6 | 1610 | 107.9 s | Reserva estimada insuficiente |
| avance-v3 | 7 | 3160 | 180.1 s | Ocho referencias; campos derivados rechazados |
| avance-v4 | 8 | 2342 | 180.0 s | Siete referencias; varios fragmentos del mismo archivo rechazados |

El ultimo bloqueo se corrige en avance-v5 y se comprueba con regresion controlada, no con un nuevo piloto completo. El benchmark de avance-v4 registra menos llamadas y tokens pero no completa el contrato: no se demuestra mejora de tiempo hasta un plan valido. Construccion y entrega con repositorios externos e IA real quedan pendientes. Los cuatro espacios temporales, sesiones aisladas y scripts de piloto de esta iteracion se eliminaron; no se tocaron proyectos existentes ni se hizo commit/push. Se conservan pruebas de regresion permanentes. Seis hitos de ocho completados; validacion externa integral pendiente.
