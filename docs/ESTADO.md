# Estado frente al plan maestro

**16 dic 2026 — Eliges en una sola lista.** El Verificador guarda el informe al cerrar la revisión inicial. Los proyectos anteriores muestran el resumen a partir de los registros disponibles. La acción opcional «Validar informe con IA» contrasta una vez las conclusiones con las evidencias. No vuelve a investigar ni a escanear fuentes. El dictamen queda junto al informe y las observaciones se muestran en las filas afectadas. La recomendación y la disponibilidad para elegir se distinguen en cada repositorio. La base y los complementos recomendados aparecen primero, incluso al recargar. Para seleccionar se exige una nota de 0 a 100 en la ficha del Evaluador y evidencia de código. La revisión inicial completa las notas de las fuentes que pasaron los controles. Si quedan notas pendientes, «Tu selección» permite solicitarlas antes de abrir Orquestación. Esta acción puede actualizar la recomendación. Recargar no consume tokens. El motivo de la recomendación se puede consultar sin seleccionar ni consumir tokens. El usuario revisa los repositorios guardados en «Tu selección», en el panel lateral o en la barra inferior del móvil, y elige la base antes de abrir Orquestación. Las fuentes con controles pendientes o bloqueos no están disponibles en la lista. Se conservan los controles del plan y de construcción. Sustituye la separación en dos pestañas y la repetición de auditoría desde Eliges.

**15 dic 2026 — Auditoría inteligente, primera implementación (ADR-0046).** Checkpoints por fuente, reanudación de diagnósticos vigentes, contraste del informe en Eliges y revisión IA opcional en la recomendación existente. Fixture aislado 42/9/14: 14 diagnósticos recuperados y 28 revisiones ejecutadas sin cuota IA real; controles bloqueantes conservados. Regresiones de verificación, recomendación e informe superadas. Pendientes: recuperación por control individual, consolidación histórica completa, reanudación de páginas CLI, cobertura de calificación y piloto real. Ver [ADR-0046](adr/0046-auditoria-inteligente-evidencias.md).

**16 dic 2026 - Revisión de evidencias de una sola ejecución en Eliges (ADR-0046).** Checkpoints persistidos por fuente; revisión con huella de requisitos, commits/SHA y política; informe persistente con veredicto, conclusión, cobertura, fuentes recuperadas/revisadas y delta de consumo. Tras completar, Eliges oculta el botón y muestra el informe sin IA ni escáneres al consultar o recargar; la cobertura incompleta no reactiva la acción. Los cambios relevantes o el vencimiento de 24 h marcan el informe como historico, pero no reactivan la reanudacion ni ejecutan agentes; el informe se conserva. Una revision interrumpida puede retomarse manualmente y actualizar un informe terminado requiere auditoria completa con confirmacion expresa. QA controlado: fixtures 42/9/14, verificador, informe, recomendación, protección, Playwright escritorio/móvil y build superados. No se ejecutó IA real ni TurnoFácil. Pendientes: reanudación granular de controles individuales dentro de fuentes interrumpidas, consolidación de historial de rondas, páginas CLI, cierre de cobertura de calificación y piloto real autorizado. Ver [ADR-0046](adr/0046-auditoria-inteligente-evidencias.md).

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

## Auditoria autonoma - 14 dic 2026 (ciclo 01)

Ver [informe del ciclo](../qa/reports/cycle-01.md) y [QA reproducible](../qa/README.md). Se corrigieron acceso local por puerto dinamico, autorizacion de despliegue, recuperacion de UI, limpieza de contenedores al interrumpir y cobertura de controles obligatorios de seguridad. Se preservaron categorias seguras de errores CLI sin revelar salida cruda. Las regresiones controladas y la integracion Docker con dos fuentes de fixture no certifican un piloto de IA real.

Piloto real Nivel 1: Codex nativo `gpt-6-sol`, entrevista con ocho criterios confirmada y GitHub real en investigacion; interrumpido a 551,2 s por error de CLI sin causa exacta demostrada. 25 llamadas utilizables y 17.756 tokens estimados registrados, presupuesto 60.000 no agotado. No se alcanzo seleccion ni entrega. Niveles 2-5 y certificacion integral pendientes. ALPHA, sin publicacion ni despliegue real.

## Investigador: decisiones agrupadas (ADR-0030), 14 dic 2026

Implementado y 9/9 regresiones focalizadas superadas. Fixture equivalente: 10 a 4 turnos de IA, mismas evidencias y cobertura. Piloto real stage 2 con Codex gpt-6-sol: 2 respuestas utilizables, 8 consultas GitHub, 91 repositorios unicos en 52,24 s, 3058 tokens estimados. El limite experimental de 25000 impidio reservar el tercer turno; no hubo inspeccion/clasificacion real ni cierre de etapa. No es certificacion de produccion. Ver docs/adr/0030-investigacion-decisiones-agrupadas.md y qa/reports/investigador-lotes-real.json.

## Etapa 2: cierre real verificado tras reanudaciones (14 dic 2026)

El piloto del gestor de tareas termino por decision del Investigador con Codex y GitHub reales, usando la API y el orquestador. Entrego 158 candidatos al limite de etapa 3 (interceptado solo para no ejecutarla), 5 pertinentes con 15 referencias citadas, 25 archivos y 74 rangos registrados; una relectura independiente coincidio con el fragmento fijado. 35 respuestas utiles, 35174 tokens estimados, presupuesto experimental 60000 no agotado. Se corrigieron proyeccion uniforme de contexto, registro de cobertura, duplicacion de prompt y reemplazo atomico temporalmente bloqueado en Windows. Duracion acumulada IA+herramientas 846,689 s; prueba reanudada, no benchmark limpio. Cinco de ocho criterios tienen indicios clasificados, no pruebas funcionales. Ver qa/reports/stage2-verification.md y stage2-complete-real.json. Repetibilidad y rendimiento pendientes; produccion no certificada.

## Investigador v3 agnostico al proveedor (14 dic 2026)

Implementado: mapa de repositorio y simbolos (Tree-sitter opcional/fallback), localizacion exacta por commit, HTTPX por invocacion, cache local de datos saneados, canal CLI validado por turno y telemetria. ACP persistente para inferencia no activado: equivalencia de permisos, uso y cancelacion pendiente. 15/15 scripts de regresion satisfactorios al cierre, con retest de navegacion de informe documentado. Cuatro adaptadores registrados probados con respuestas controladas.

Dos corridas desde cero del mismo gestor de tareas, Codex gpt-6-sol, plazo experimental 360 s y presupuesto estimado 60000: referencia sin cierre en 360,06 s; v3 completo en 313,41 s con 63 candidatos, 2 pertinentes, 13 referencias citadas, 6/8 criterios con indicios estaticos, relectura independiente coincidente. 14 respuestas utilizables en ambas, 13128 vs 13952 tokens estimados; no se acredita ahorro comparable de tokens. Herramientas 15,111 vs 4,595 s en cargas distintas; microprueba real de lecturas iguales 1,547 vs 0,235 s (3 vs 1 peticiones). Antigravity nativo con modelo configurado gemini-4-hydrogen-high: intento estructurado interrumpido, causa indeterminada, sin respuesta utilizable. Cursor/Gemini CLI no disponibles; Claude no registrado. Objetivos 3-5 min/8-12 turnos/-50% tokens, repetibilidad y compatibilidad real multimotor no certificados. Sin publicacion/despliegue. Ver qa/reports/investigador-v3.md y docs/adr/0031-investigador-v3-multimotor.md.

## Etapa 3: calificacion con evidencia real (14 dic 2026)

ADR-0032. Se elimino la precarga de manifiestos (63 a 0 antes de evaluar), se incorporaron herramientas de lectura agrupada, referencias por commit, cache y dossier compacto de fragmentos presentados. Piloto real Nivel 1 desde el checkpoint v3 sin modificarlo: tras plazo inicial y reserva preventiva, reanudacion compacta con el mismo tope 60000, cierre autonomo de Evaluador en 71,44 s de reanudacion (no benchmark desde cero). 63 candidatos conservados, 2 valorados, 1 priorizado al limite de Proteccion: Nirmalkoswatta/Todo-app 65/100; zaidmukaddam/vif 48/100, complemento de referencia sin autorizacion. 17 respuestas IA utilizables en etapa 3, 19018 tokens estimados adicionales; total acumulado 32970/60000. Relectura independiente de 13 rangos citados, 8 coincidentes con cache; 10/10 scripts de regresion. Proteccion permanece pendiente, sin escaneres del piloto ni aprobacion. No se certifica compilacion, integracion, persistencia, licencia integral, compatibilidad multimotor o produccion. Ver qa/reports/stage3-verification.md.

## QA real Nivel 1: Verificador, seleccion y orquestacion

Etapas 4 y 5 verificadas con fuentes y controles reales: ahmed62001/react-todo-app, MIT, commit 4a42a6171c522ca949a5ac70dd6d01875bebb8c8, seis controles OK; seleccion autorizada. Recuperacion por alternativas, cache exacta de fragmentos y planificacion por lotes con regresiones correctas. Tras interrupciones de CLI, el ultimo intento obtuvo 8/8 coberturas y 9 referencias, pero agoto el plazo experimental antes de aprobar el plan. Construccion y entrega independientes correctas en fixture Docker/Chromium, no en el piloto real. Estado 5/8 etapas reales, 0/5 aplicaciones reales completas. Presupuesto de prueba ampliado solo en copia aislada de 60000 a 120000 sin reiniciar consumo. Sin publicacion o despliegue. Ver qa/reports/stages4-8-verification.md.

## Orquestacion V3: recuperacion real del plan (14 dic 2026)

ADR-0033: referencias locales de orquestacion, subagentes y Ralph fijadas e integradas como procedimientos agnosticos de roles. Identidad estable del plan, coordinacion compacta, recuperacion con comprobacion de permisos y hashes, preparacion de dependencias antes de aprobar. Para Vite estatico equivalente se verifico npm ci sin scripts, imagen fijada, antivirus, npm audit sin vulnerabilidades e inventario de 19 paquetes; el Docker general sin cache sigue pendiente. Etapa 6 real: 8 historias y 9 referencias recuperadas, cero bloqueos, 1 respuesta nueva de coordinacion, 48.547 s; nueva recuperacion autorizada en 22.813 s sin inferencia de planificacion. Nueve scripts de regresion satisfactorios, incluyendo ciclo real de recarga/reinicio y movil en Chromium sobre fixtures. Construccion real parcial: tras dos bloqueos en H001, la edicion atomica con revision multiarchivo permitio aprobar y persistir H001 con dos llamadas reales. Pausa controlada ante rechazos exactos de H008; 92 respuestas y 99412/120000 tokens estimados acumulados, sin elevar tope. Checkpoint `checkpoint-41dd10f437765ca804e8ba94` conservado, fuente original intacta, sesion QA desconectada. Estado 6/8 etapas reales completadas, 0/5 aplicaciones completas; no hay aceptacion funcional ni ZIP final del piloto. Ver `qa/reports/orquestacion-v3-verification.md` y `level1-orquestacion-v3-batch-real.json`. Sin publicacion ni despliegue.


## QA de construccion y aceptacion independiente (14 dic 2026, hora Colombia)

El checkpoint `checkpoint-ccb378e008374185498b9bd9` del plan aprobado `dSZheJKDjV0cpDWU` compilo y supero 8/8 criterios funcionales mediante Docker y Chromium reales, sobre una copia temporal, sin inferencia adicional. Se reprodujo y corrigio WinError 1920: la inspeccion de fuentes Vite recorria node_modules y seguia enlaces Linux antes de excluir la carpeta; ahora se podan arboles generados antes de acceder a ellos y se rechazan enlaces en las fuentes. Se mantienen antivirus, licencias, npm audit, integridad y aislamiento. El auditor independiente ajusto dos localizadores a la interfaz observada, sin reducir las exigencias funcionales. Pruebas: `qa/reports/level1-v3-checkpoint-functional-retest.json`, `backend/tests/test_vite_windows_links.py`.

Regresiones nuevas: core 22/22, tres scripts focalizados (contexto V3, runtime V3 y enlaces Windows), integracion Docker de dos fuentes fixture 1/1 (157.28 s; modelo y escaneres controlados), y reserva/API 1/1. El piloto real conserva 95 respuestas y 105202/120000 tokens estimados. Las reservas actuales de H005 y H006 son 16832 y 19729 frente a 14798 disponibles; la API devuelve 409 al propietario con presupuesto agotado y 404 a una sesion ajena, sin ejecutar construccion. Ver `qa/reports/level1-v3-budget-gate-retest.json`. El checkpoint funcional no equivale a entrega: faltan cierre de historias, suites protegidas del motor, autorizacion nativa vigente y ZIP generado y reconstruido. No se ha ampliado el presupuesto, cambiado proveedor, ni modificado el checkpoint; 6/8 etapas certificadas integralmente y 0/5 aplicaciones reales entregadas.

Repeticion independiente adicional (`qa/reports/level1-v3-checkpoint-qa-repeat.json`): nueva compilacion y 8/8 criterios OK, exit 0, misma huella de fuente, sin IA. ESLint y npm test omitidos por ausencia de scripts. No sustituye la entrega definitiva.


## Ensamblaje V4: primer incremento multifuent?e (14 dic 2026, Colombia)

[ADR-0034](adr/0034-ensamblaje-v4-lotes-donantes.md). Se incorporo `backend/app/agentes/ensamblaje_v4.py` a la ruta V3+trasplante para historias pequenas con fuentes ordinarias autorizadas. Lee mapas rastreados y huellas exactas, permite archivos nuevos autorizados y copia literal resuelta en servidor, atribuye adaptaciones y conserva borrador privado vinculado a contrato/entrada/donantes/rechazos. Una revision conjunta precede el checkpoint de V2. Mapas parciales, incompatibilidades o paquetes grandes mantienen el bucle por fragmentos. Sin dependencias nuevas, cambio de proveedor ni permisos adicionales.

QA controlado con resultado identico: 12 a 2 respuestas simuladas, 53470 a 8577 bytes de entrada, no tokens reales. Job 66 exit 0 (88.936 s): base y dos donantes ordinarios de fixture, tres archivos copiados, Docker, Tester V3 protegido y Chromium reales, ZIP emitido por el producto y reconstruido independientemente desde sus fuentes con nueva interaccion correcta. Modelos y escaneres son fixtures. Primer intento fallo en parser del simulador de informe final, corregido sin reducir criterios. Regresiones V2/V3 y V4 focalizadas superadas. Ver `qa/reports/ensamblaje-v4-verification.md`.

El piloto externo anterior conserva una sola fuente admisible, plan aprobado, 95 respuestas y 105202/120000 tokens estimados agotados; no hay sesion QA vinculada ni ZIP. No se ha modificado ese piloto ni aumentado presupuesto. El caso publico multifuente requiere nueva prueba aislada con presupuesto autorizado, selecciones/contrato exactos, evidencia de funcionalidad donante ausente en la base y reconstruccion independiente. Niveles posteriores y publicacion del estudio permanecen pendientes.

Bateria reproducible `qa/run_regressions.py --suite v4`: 5/5 scripts superados (job 67, exit 0), segunda ejecucion integral Docker/Chromium/ZIP en 74.42 s, ver `qa/reports/regressions-v4.json`.


## Piloto publico V4 independiente (14 dic 2026, Colombia)

Primera pareja real rechazada por Trivy (29 altas/criticas en base) y lock npm no reproducible en donante. QA independiente localizo pareja MIT ahmed62001/react-todo-app + JomsCode21/JSON-to-CSV-lite con preflight real admisible, aviso GuardDog conservado en donante. Se corrigio equivalencia Vite para donantes de solo lectura y orientacion de busqueda exacta; regresiones focalizadas OK. Segunda ronda dirigida mediante API: ambos repositorios alternativos clasificados pertinentes con commits exactos y referencias de codigo. Investigacion recuperada sin reiniciar requisitos ni consumo. Ultima ejecucion termino por limite temporal QA durante calificacion/proteccion: 1/2 calificaciones persistidas (donante), sin aprobacion oficial final de las dos fuentes, sin seleccion, plan, construccion, aceptacion ni ZIP. Estado recuperable `error` / `proteccion`. 40 respuestas reales contabilizadas, 40694/120000 tokens estimados, 79306 restantes; no agotado. Sesion QA desconectada, hash de DB anterior sin cambios.

Informe: `qa/reports/v4-real-pilot-7d93a61f24bc508e.md` y `qa/reports/v4-real-7d93a61f24bc508e.json`. Sin publicacion/despliegue.


## Constructor comun: workspace experimental (14 dic 2026, Colombia)

ADR-0035: contrato Motor independiente del proveedor y MotorConectado sobre las conexiones autorizadas existentes. Ruta opt-in Vite estatica con donantes de lectura, imagen y lock verificados, operaciones dentro de alcance, build Docker y apertura Chromium de copia aislada antes de revision. Regresiones focalizadas superadas; aun sin ejecucion integral del nuevo motor. OpenHands/LiteLLM/ACP no instalados: resolucion de wheels bloqueada/timeout y permisos ACP pendientes de control.

Piloto 7d93a61f24bc508e: proteccion oficial y seleccion de dos repositorios reales completadas. Jobs 75 y 78 bloqueados por esquema CLI durante planificacion, seis referencias conservadas, 44 respuestas y 44574/120000 tokens estimados registrados, 75426 restantes. No hay plan listo, aceptacion ni ZIP. DB anterior intacta. Sin publicacion/despliegue. Ver qa/reports/v4-real-pilot-7d93a61f24bc508e.md.


## Constructor ligero mini-SWE-agent (14 dic 2026, Colombia)

ADR-0036 sustituye la propuesta OpenHands por el nucleo vendorizado MIT de mini-SWE-agent v2.4.6, commit a83fcae82d2a08f0ee0c688f9d137b3566c097f8. DefaultAgent async conectado al transporte y workspace existentes, un turno por intento persistido V2; sin nuevas dependencias ni plataforma externa. Perfil sellado workspace-miniswe-v1. Se conservan las licencias, huellas, aislamiento, presupuesto y revisor/Tester. La primera ruta sigue acotada a Vite estatico con lock admitido. Piloto publico 7d93a61f24bc508e permanece con dos fuentes seleccionadas y 44574/120000 tokens estimados; error de esquema CLI pendiente, sin plan aprobado ni ZIP.

QA: variante Docker --mini job 80 exit 0, fallo real de build y correccion controlada, dos donantes ordinarios de fixture, E2E protegido, ZIP y reconstruccion independiente en Chromium. Primer intento fallo por preview HTTP del harness, corregido sin cambiar criterios. Modelos y escaneres controlados; no certificacion publica. Ver qa/reports/constructor-miniswe-verification.md.


## Construccion publica real con mini-SWE-agent y QA independiente (14 dic 2026, Colombia)

Piloto `7d93a61f24bc508e`, mismo presupuesto acumulado de 120000 tokens estimados, Codex nativo `gpt-6-sol`. Se recupero la planificacion mediante contrato compacto y referencias editables/donantes exactas, sin cambiar requisitos ni alcance. Plan `mPt-x-VTmxFE2sfp`, dos historias revisadas, checkpoint `checkpoint-39591ecb73b3e0960c001fcb`. Base `ahmed62001/react-todo-app` y donante `JomsCode21/JSON-to-CSV-lite`, commits y huellas fijados en el plan. H002 integra `escapeCsvValue` en `src/utils/csv.js` con adaptacion minima y vista CSV en `src/App.jsx`; no se reemplaza por una cita ni se modifica manualmente el codigo construido. H001 conserva la implementacion original admitida.

Auditoria independiente de solo lectura (`qa/reports/v4-independent-7d93a61f24bc508e-checkpoint.json`, job 89 exit 0): reconstruccion real Docker, 2/2 criterios funcionales en Chromium, encabezado y filas comprobados por `csv.reader`, comillas y comas correctas, titulo vacio rechazado, procedencia de la funcion donante comprobada contra el original. SHA-256 del inventario `e46671cd2e1d20954bee33314c74417581b63a911f7efd242c65f1a6f7abcc9f`. No se modifico el checkpoint. Manifiestos y lock conservados, controles obligatorios de seguridad superados con el aviso GuardDog del donante registrado. ESLint/npm test no disponibles en esta base; la auditoria funcional no los simula.

Correcciones del motor: transporte CLI de respuesta final JSON exacta, esquemas de planificador/constructor restringidos a referencias y destinos autorizados, revision del delta real sin exigir cambios artificiales, generacion de pruebas con DTO y validacion previa a congelacion/ejecucion, separacion de localizadores no vacios y valores de formulario vacios, reutilizacion del plan de pruebas durante correcciones estructurales. Regresiones Tester E2E y autonomo en Chromium superadas (jobs 90, 91 y 93); no se redujeron las exigencias de cobertura ni se fabricaron suites o resultados de aceptacion. El job 86 se pauso por API de propietario para conservar el consumo: 81 respuestas, 102808 tokens estimados. La auditoria del checkpoint no sustituye suites protegidas ni ZIP final generado por el producto. Ver informe del piloto para el estado de cierre de la etapa 8.


### Cierre del ciclo real

Job 92, 187.34 s, `delivery_not_verified`: el guard de presupuesto rechazo la reserva de la siguiente tarea E2E. Total acumulado 87 respuestas CLI, 107312/120000 tokens estimados registrados (53656 entrada y 53656 salida; no son tokens facturados medidos), 12688 restantes insuficientes para la reserva conservadora; `agotado=true`. No se incremento el tope ni se sustituyo proveedor. H001 y H002 conservan estado `revisada`, sin suites E2E protegidas persistidas; estado del producto `error` / `construccion`, resultado funcional interno `revision`. Sin ZIP final. Conexion QA desconectada y piloto anterior sin cambios, segun el informe estructurado. El checkpoint funcional independiente 2/2 conserva toda la evidencia y no certifica etapa 8. El ultimo ciclo no alcanza el objetivo integral de entrega. No hay publicacion ni despliegue.


## Tester V4 Playwright (14 dic 2026, Colombia)

ADR-0037: referencias ARIA nativas de Playwright 1.66.0, plan y casos recuperables con identidad de fuente, correccion por caso pendiente, ensayo real y congelacion tras revision independiente. CSV determinista con encabezado y multiconjunto de filas. Se conserva mini-SWE-agent, sandbox, proveedor y guard de presupuesto; perfil workspace-miniswe-v1, sin instalar MCP ni otras dependencias. Definiciones y licencias originales fijadas en .agents/references/playwright-test-agents. QA: jobs 94-99 exit 0 (producto/ZIP con modelos y escaneres controlados; Chromium y Docker reales), nueva auditoria publica del checkpoint 2/2, 14 referencias reales y CSV correcto sin IA, misma huella. Esquema fixture 2218 a 1805 bytes (-18.62%); ahorro real de tokens 70% no medido. Piloto publico 107312/120000 agotado, sin suites ni ZIP; DB y piloto anterior intactos. No se aumento presupuesto. Propuesta separada: tope acumulado 150000 (+30000 maximo), pendiente de autorizacion. Ver qa/reports/tester-playwright-v4-verification.md y qa/reports/v4-independent-7d93a61f24bc508e-checkpoint-tester-v4.json.


## Piloto publico con autorizacion acumulada de 150000 (14 dic 2026, Colombia)

El propietario autorizo exclusivamente el piloto `7d93a61f24bc508e`. Job 100: `PUT /budget` aplicado con sesion propietaria, tercero 404, preservacion exacta de consumo previo 107312, requisitos, seleccion, plan `mPt-x-VTmxFE2sfp` y checkpoint `checkpoint-39591ecb73b3e0960c001fcb`. No se modifico el proveedor Codex nativo `gpt-6-sol` ni el piloto anterior. `--authorized-cap 150000` queda restringido a este piloto de construccion.

La primera llamada batch de generacion agoto 180s, pero el Planner guardo tres escenarios H001 con IA real. GeneracionCompacta emite un caso por llamada, con pasos a/t/v, compilados al mismo Paso/Caso protegido. El ID del escenario se determina en servidor. Se rechazan referencias no observadas, objetivos vacios, roles no admitidos y parametros de infraestructura. Se conserva borrador firmado y no se cambian criterios ni suites congeladas. Esquema 2218 a 787 bytes (-64,52%) en prueba controlada, no equivale a ahorro real de tokens. Job 101 exit 0.

Job 102: caso negativo H001 correcto; primer caso fallo porque el modelo confundio texto literal con nombre accesible de listitem. Pausa propietaria. Diagnostico de localizador recupera prefijo en contexto limpio, exige texto exacto unico dentro del rol y ausencia del nombre accesible; devuelve evidencia y feedback solo para borrador, no altera expectativas ni certifica resultados ausentes. Job 103 exit 0: Chromium real y modelo controlado, error de nombre y ausencia funcional diferenciados.

Job 104: ensayos generados por IA real `agregar_tarea` y `rechazar_titulo_vacio` pasaron en Chromium. `conservar_tarea_tras_intento_vacio` alcanzo 3 intentos por objetivo sin nombre exacto. H002 genero los tres escenarios CSV, con prefijos funcionales, pero confundio el nombre de la region con el del campo que aparece despues de exportar. La revision independiente rechazo csv_tareas_reales (visibilidad no comprobada y confusion sobre orden de filas de csv_filas, que realmente compara multiconjunto). Se preservan borradores y dos casos exitosos; no se reinician intentos ni se sustituye una suite. Se solicito pausa propietaria antes de una correccion erronea del codigo de la aplicacion.

Estado posterior job 104: pausado/construccion, 111300/150000 tokens estimados acumulados (55650 entrada y salida), 101 respuestas reales totales, 14 adicionales desde el limite anterior, incremento registrado 3988, 38700 nominales restantes, agotado=false, desconectado, dos historias revisadas, sin suites E2E congeladas ni ZIP. El bloqueo es generacion/identidad de localizadores y limite de intentos, no presupuesto. No se ha completado ni certificado etapa 8. El piloto anterior conserva SHA-256 c56d1b321966621f14c97d8b79b7ee5df8ca6c75f2cc43df7b49e29804f9bb43.


Cierre de QA: job 105 exit 0, regresion integral posterior a GeneracionCompacta y diagnostico de localizador: mini-SWE-agent, fallo inducido y correccion real del build, suite protegida, ZIP fixture y reconstruccion independiente Docker/Chromium. IA y escaneres controlados en esta regresion. Job 106 exit 0, auditoria independiente del checkpoint publico sin IA, dos criterios 2/2, mismo inventario e46671cd2e1d20954bee33314c74417581b63a911f7efd242c65f1a6f7abcc9f, funcion donante verificada, campo real despues de exportar: rol textbox, nombre accesible CSV (no CSV export). Informe qa/reports/v4-independent-7d93a61f24bc508e-checkpoint-tester-v4-real-diagnosis.json. No se inyecto este localizador en el borrador del piloto ni se reiniciaron intentos. El Healer dinamico posterior a exportacion sigue pendiente. El checkpoint funciona, pero no hay ZIP publico ni certificacion etapa 8; trabajos cerrados.


## Ajuste posterior: tope global por llamada opcional

Por solicitud expresa del usuario, el recorte global de 8000 tokens por llamada deja de ser obligatorio. `OPENFORGE_TOKENS_POR_LLAMADA` vacio o ausente no recorta el maximo solicitado por la tarea. Un valor positivo explicito sigue siendo una configuracion voluntaria. El valor de solicitud predeterminado y los limites reales del proveedor no son un presupuesto acumulado. La reserva y el transporte usan `tokens_respuesta` para calcular el mismo valor efectivo. Los presupuestos elegidos por propietarios, el registro de consumo, las restricciones del sandbox y los controles de entrega permanecen intactos. Se actualizo solo la variable correspondiente en la configuracion local y su ejemplo. `test_grill_libertad.py` pasa con transporte controlado: solicitud de 16000 sin recorte, configuracion explicita de 6000, bloqueo de presupuesto voluntario y conservacion del consumo. Sin inferencia real ni cambios de presupuesto del piloto; el cambio se aplica al cargar de nuevo el backend.


## Healer: observacion dinamica y ronda de cierre autorizada

Se incorpora una recuperacion de localizadores de borrador mediante repeticion del prefijo real en un contexto limpio. Ante un campo inexistente cuyo supuesto nombre es el de una region/dialogo, se exige contenedor exacto unico, un solo textbox visible dentro de el, referencia nativa verificada y coincidencia del localizador estable con ese elemento. La reparacion conserva acciones, orden y valores esperados, retargeta las precondiciones y resultados del mismo campo y registra ensayo original y repeticion. No busca valores coincidentes para aprobar una expectativa, no repara campos ambiguos ni cambia suites congeladas. El generador recibe observaciones dinamicas y el revisor recibe la semantica de csv_filas (visibilidad y multiconjunto sin orden impuesto).

La asercion cantidad para row/listitem admite objetivo sin nombre para contar todos los elementos del rol, incluidas filas de estado vacio; no se admiten clicks ni otras acciones con objetivos vacios. Para la nueva ronda expresamente autorizada se registra la revision del Healer, los intentos acumulados previos, escenarios y feedback; no se reinician contadores. Se revisa nuevamente la cobertura completa, y al congelar se conserva el historial del borrador. El piloto anterior, proveedor y presupuesto acumulado autorizado siguen protegidos.

QA controlado: job 107 exit 0 (Chromium real; campo dinamico, localizador ambiguo no reparado, expectativa CSV incorrecta sigue fallando, conteo, preservacion de ronda e historial), 109 exit 0 (mini-SWE-agent, build, correccion, ZIP fixture, reconstruccion independiente en Docker y Chromium; modelos y escaneres controlados), 110/111 exit 0 (regresiones E2E y explorador). Esquema compacto 787 bytes frente a esquema legado actualizado 2940 bytes (-73,23% de tamano del esquema, no medicion de ahorro real de tokens). La certificacion del piloto real requiere su propio ZIP.


Job 113: dos suites E2E protegidas aprobadas por IA real, tres escenarios por historia, seis ejecuciones Chromium correctas. Se recuperaron tres casos H001 mediante refuerzo de pertenencia; H002 recupero dos localizadores dinamicos y genero el caso pendiente. La exploracion adicional de H001 repitio decisiones sin avance; se pauso antes de terminar H002, 118614/150000 estimados, 129 respuestas. Evidencia completa preservada en qa/reports/v4-real-7d93a61f24bc508e-protected-suites.json. No se sustituyeron las suites. El explorador ahora recibe los escenarios de la suite efectivamente ejecutada y los resultados observados, junto con su propio historial, para concentrarse en riesgos complementarios. Sigue siendo una decision independiente y los fallos, repeticion y requisitos no comprobados siguen bloqueando. Jobs 114 y 115 exit 0, regresiones E2E y explorador en Chromium con modelo controlado.


## Cierre certificado del piloto publico 7d93a61f24bc508e

Jobs 116 y 117/118: exploracion adicional inicialmente repitio el localizador incorrecto; se integro resolucion observada en vivo para aserciones de borrador/exploracion, con nombre exacto y ambito unico, sin alterar expectativas ni suites protegidas. Una repeticion recibe feedback y un fallo real sigue bloqueando. Regresiones Chromium y E2E exit 0. Job 119 exit 0: ambas suites E2E reales conservadas, 6/6 casos ejecutados correctamente y dos exploraciones complementarias aprobadas (rechazo de titulos compuestos de espacios; exportacion de todas las tareas incluso con filtro de busqueda activo). OpenMeld status listo, resultado funcional verificado. Entrega real generada por el flujo del producto: `.openmeld/qa-v4-real/7d93a61f24bc508e/delivery.zip`, 110937 bytes, SHA-256 `2b3ed313b8ac2354b5ab124c147fc2faf079d91ed9fe3d47f4623daad44dbd6e`. Consumo acumulado estimado 125682/150000, 153 respuestas utilizables, 14382 estimados adicionales en la ronda de cierre; no se amplio el presupuesto ni se cambio el proveedor.

Job 120 exit 0: auditoria independiente del ZIP real (sin IA), extraccion limpia, dependencias, seguridad, build y Chromium; 2/2 criterios superados con parser CSV independiente, procedencia donante adaptada verificada. Licencias y controles preflight 0-4, instalacion, antivirus dependencias, npm audit, licencias dependencias, build y antivirus dist correctos. ESLint y npm test omitidos por scripts no disponibles, no aprobados artificialmente. Informe `qa/reports/v4-independent-7d93a61f24bc508e.json` con estado `independent_zip_functional_and_provenance_passed`. Etapa 8 certificada para este piloto, no certificacion universal de otros proyectos, proveedores o produccion. El piloto anterior permanece intacto, no conexiones de QA activas, no commit ni despliegue.

## Constructor Universal V2 (15 dic 2026)

ADR-0038 implementado. Perfil workspace-miniswe-v2 para nuevos planes de trasplante compatibles, sin migración de V1. Mismo mini-SWE-agent, ciclo continuo, lectura paginada, edición incremental, revisión independiente, atribución, borrador y acción pendiente recuperables. Diagnóstico real Docker estricto offline/no root, copia desechable; presupuesto voluntario y aislamiento conservados. Integración runtime general/multiservicio y Tester V4 sin modificar suites protegidas. Regresiones V2, V1, orquestación y presupuesto exit 0. Jobs 3/4 exit 0: fixture Python/Redis, reparación de fallo real de build, 10 operaciones, 2/2 historias, CRUD y persistencia tras reinicio, Playwright, ZIP y reconstrucción independiente reales. Informe `qa/reports/constructor-v2-fixture-7d542a1580c0d26e.json`; ZIP `.openmeld/qa-constructor-v2/7d542a1580c0d26e/delivery.zip`, 34052 bytes, SHA-256 `5ed1d8c98faadd610df5bde92358046f2a4bd4c97a41a9f42727bd87ffeaaf13`. Job 5 exit 0: runtime Node/PostgreSQL, CRUD, persistencia, Chromium y datos QA aislados; timeout previo de la regresión no aprobado, recursos del fixture limpiados antes de repetir. Modelo/escáneres controlados, no piloto público nuevo ni consumo IA pagado. Dependencias según contratos/broker existentes; adquisición general arbitraria no habilitada. Piloto hotelero con IA real pendiente de autorización de consumo aplicable. ZIP y DB certificados anteriores y DB Level1 conservan huellas idénticas. Sin commit, push, despliegue ni publicación.

### Cierre de dependencias y alcance del plan

Job 6, `test_entrega_multiservicio_docker.py`, exit 1: el control de avisos de licencia bloqueó `node_modules/postgres` (dependencia aprobada `postgres@3.4.7`): `Falta aviso de licencia de dependencia: node_modules/postgres`. No se desactivó el control ni se sustituyó el aviso por una licencia supuesta. El runtime Node/PostgreSQL separado pasó en job 5; la entrega con esta dependencia concreta no está certificada. Etapa 4 parcial: aislamiento Docker y ruta de broker integrada, aceptación integral de esta dependencia pendiente. Etapa 7 parcial: QA real sobre fixture superado; piloto público con IA y escáneres reales pendiente de autorización de consumo independiente. Etapas 1, 2, 3, 5, 6 y 8 completadas dentro del alcance de implementación y fixture. No hay jobs de QA activos. No commit, push ni despliegue.


## ADR-0040 - Aprovisionamiento nativo Docker

Implementacion local: gestores nativos, volumenes Docker persistentes verificados de solo lectura, resolucion de declaraciones por mini-SWE-agent V2 con revision y receta portable Compose. Evidencia en `docs/adr/0040-aprovisionamiento-nativo-docker.md`. QA final pip: 13/13 controles reales, reutilizacion y ZIP reconstruido con volumen vacio (`qa/reports/qa-pip-portable-df19b247a151cf16.json`). Resolucion V2 y diagnostico offline aprobados con revisor controlado y escaneres reales (`qa/reports/native-lock-v2.json`). Go Modules: mecanismo funcional real verificado inicialmente, pero certificacion con imagen bloqueada por vulnerabilidades altas; no se han desactivado controles. Regresiones de seleccion humana y Node/PostgreSQL superadas. No nuevo piloto publico ni IA pagada. HEAD y entregas anteriores conservados; sin commit, push ni despliegue.


## ADR-0041 - Libertad tecnologica general (fase inicial parcial)

Politica extensible de imagenes publicas y recursos por servicio implementada, conservando contratos antiguos, seleccion humana, aislamiento y escaneos obligatorios. MCR .NET admitido por contrato; otros editores publicos exactos configurables. Registros HTTPS adicionales y politica efectiva visible al planificador. Regresiones de planificador y V2 superadas; pip real 13/13 controles y reconstruccion Compose desde ZIP (qa/reports/qa-pip-portable-b4d975561935c552.json). 18 artefactos e informes previos conservan SHA-256. Maven descargado pero bloqueado por 4 hallazgos criticos y 24 altos; GCC sin analisis completo; descarga MCR detenida. No se ejecutaron esas imagenes. Etapa 1 completa; etapas 2, 3, 5 y 7 parciales; etapas 4, 6 y 8 pendientes. No certificar BuildKit, dependencias dinamicas, activos nuevos, GUI, GPU ni otros ecosistemas. Evidencia y configuracion en docs/adr/0041-libertad-tecnologica-general.md y qa/reports/libertad-tecnologica-fase1-20261215.json. Sin IA pagada, commit, push ni despliegue.


## ADR-0042 - Autonomia de dependencias y QA de artefactos (fase 2 parcial)

Politica opt-in de dependencias dinamicas con evidencia nativa wheel METADATA/RECORD y licencias aprobadas; tester de archivos por texto/hash exacto en Docker; trazas C/C++/Java y lector de avisos JAR. Job 25 exit 0: 12 controles reales, CSV/binario, expectativa incorrecta rechazada y ZIP independiente (qa/reports/qa-artifacts-616c0521daa530d8.json). Job 26 exit 0: 13 controles reales, colorama resuelta despues de aprobar plan sin PURL fijo, cache y ZIP con volumen nuevo, rechazo de evidencia alterada/no asociada (qa/reports/qa-dynamic-deps-321468f24dc009c3.json). Jobs 31/32 Maven exit 1: descarga TLS y lock SHA-256 de resolucion, inventario de cache sin PURLs; sigue bloqueado. V2, planificador, trasplante, Tester y frontend pasan regresiones/build. No nuevo piloto IA real. 18 artefactos previos intactos. Etapa 1 completa, etapas 2-7 parciales, etapa 8 pendiente. No BuildKit certificado, evidencia completa de otros gestores, trasplante binario donante, GUI/GPU/runners ni seis pruebas transversales. Ver docs/adr/0042-autonomia-dependencias-y-qa-artefactos.md y qa/reports/libertad-tecnologica-fase2-20261215.json. Sin IA pagada, commit, push ni despliegue.


## ADR-0043 - Capacidad, aislamiento y recuperacion operativa (fase 3)

Se valida capacidad Docker Linux real incluso en contratos anteriores, admision por limites de contenedores OpenMeld activos y reservas pendientes en un worker local, sin fallback host. QA de archivos con tmpfs de cuota dura y ayudante auditado, sin montaje escribible del host; rechazo de enlaces antes de copia, antivirus y hash. Margen de espacio para copias relevantes, checkpoints nuevos y restauracion staging, fsync de DB, bloqueo de reanudar hasta limpieza confirmada. /api/health distingue API y motor Docker; receta alojada historica no certificada. test_capacidad_operativa.py --docker y test_recuperacion_operativa.py exit 0, prueba real cuota 1 MiB vs 2 MiB; test_store_atomic_windows y V2 exit 0. Job 33 exit 0: Python/Redis, Node, Node/PostgreSQL, runtime local, Chromium y persistencia; timeout/cancelacion Docker y constructor V2. Job 34 exit 0: QA artefactos 12/12 y dependencias dinamicas 13/13 con ZIP reconstruido (qa/reports/qa-artifacts-bf7c7ee854ef6ea5.json, qa/reports/qa-dynamic-deps-99c373a6c8dd3538.json). Job 35 Maven sigue bloqueado: Trivy cache sin PURLs y rootfs exit 1. Ver docs/adr/0043-capacidad-aislamiento-recuperacion.md y qa/reports/libertad-tecnologica-fase3-20261215.json. Plan integral abierto: toolchains personalizadas, otros ecosistemas, activos donantes, cuotas persistentes/build, recuperacion abrupta completa, GUI/GPU, despliegue multiusuario y seis pilotos pendientes. 18 artefactos previos intactos. Sin IA pagada, commit, push ni despliegue.

Job 36 exit 0: regresion final de runtime general, archivos 12/12 (qa/reports/qa-artifacts-ec1d1e504e3e723a.json) y dependencias dinamicas pip 13/13 (qa/reports/qa-dynamic-deps-961913d0798fdc15.json), ZIP reconstruidos.


## ADR-0044 - Inventario JAR y activos donantes (fase 4 parcial)

Corregido el inventario Trivy de JAR instalados; fs + rootfs con opciones compatibles. Jobs 41 y 47 exit 0: adquisicion real JAR fija y dinamica, PURL, lock SHA-256, aviso y auditorias, sin compilador Maven certificado. Job 43 exit 0: PNG/WAV/GLB de fixtures donantes, 12/12 controles y ZIP independiente; seleccion y contrato sellados. Jobs 42, 44 y 48 exit 0: pip fijo/dinamico 13/13, regresiones V2, planificador y frontend. JDK Alpine/Noble bloqueados por hallazgos altos; no se ejecutaron. BuildKit sin admision acotada certificada. GPU probe exit 125 WSL sin adaptadores; GUI nativa no certificada. Etapa 1 completa, 2/4/6 parciales, 3/5 bloqueadas, 7 pendiente. Ver docs/adr/0044-inventario-jar-y-activos-donantes.md y qa/reports/libertad-tecnologica-fase4-20261215.json. 18 artefactos anteriores y HEAD intactos. Sin IA pagada, commit, push ni despliegue.


## ADR-0045 - Capacidad Docker adaptativa (fase 5)

El motor general consulta CPU/RAM Docker real y ajusta defaults omitidos antes de aprobar; topes de operador opcionales, espera acotada de contencion y pausa con diagnostico de capacidad. Cinco perfiles simulados y solicitud grande validados; prueba real de dependencias con limites de perfil pequeno. Job49 paso resolucion, auditoria, CLI y cache; fallo ZIP por agotamiento de subredes. Se identificaron y retiraron 20 redes QA propias vacias; el mismo ZIP reconstruido exit 0 y limpieza completa. Recetas nuevas y QA liberan redes del perfil preparar sin borrar cache al terminar adquisicion. Regresiones politica, admision, recuperacion, planificador, V2 y frontend exit 0. Ver docs/adr/0045-capacidad-docker-adaptativa.md y qa/reports/libertad-tecnologica-fase5-20261215.json. No se certifican PCs fisicas adicionales ni BuildKit/GUI/GPU; no se modificaron configuraciones del host. 18 artefactos baseline y ZIP fase4 intactos, sin IA pagada, commit, push ni despliegue.


## Politica global de seleccion de fuentes (ADR-0047) - 16 dic 2026

Eliges bloquea exclusivamente malware confirmado, virus confirmado y redirecciones/enlaces externos indebidos. Licencias desconocidas o restrictivas, vulnerabilidades, GuardDog heuristico, credenciales, incompatibilidad, score bajo, diagnostico pendiente y escaner no disponible se conservan como advertencias/revision. Enlaces externos normales son permitidos; symlinks internos se omiten sin seguirlos. Seleccion no autoriza ejecucion, instalacion, copia ni distribucion: los gates de seguridad y licencia de ensamblaje permanecen. Los proyectos existentes se migran de forma idempotente y sin IA, preservando requisitos, evidencias e investigacion. TurnoFacil (42 candidatos) migrado; franwer-ranger/agendao queda seleccionable y sugerido, con licencia NOASSERTION pendiente de resolver para reutilizacion. Backend: pruebas de politica, preflight, licencias, recomendacion y orquestacion superadas; frontend `npm run build` superado. Ver [ADR-0047](adr/0047-politica-global-seleccion-fuentes.md).
