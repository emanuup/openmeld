# Ensamblaje V4: piloto publico con Codex real

Fecha: 14 dic 2026, Colombia. Proyecto aislado `qa-v4-real-7d93a61f24bc508e`; tope autorizado independiente 120000 tokens estimados. Modelo `gpt-6-sol` de Codex nativo, sin sustitucion. El piloto anterior no se modifica.

## Protocolo

Requisitos QA fijos, no nueva certificacion de etapa 1: gestor de tareas Vite, agregar titulo no vacio y exportar las tareas reales a una vista CSV con encabezado `titulo` y escape correcto de comas y comillas. El donante debe aportar serializacion existente, no una implementacion nueva que solo lo cite. El runner `qa/verify_v4_multisource_real.py` usa la API real de propietario, GitHub y escaneres reales; la observacion de eventos no sustituye inferencia, proteccion, plan ni constructor. Seleccion QA dirigida por resultados observados, no eleccion autonoma certificada. El auditor `qa/verify_v4_multisource_independent.py` esta preparado para ZIP real, reconstruccion Docker, procedencia y casos funcionales Chromium + csv.reader; aun no ejecutado sobre entrega.

## Primera ronda

10 respuestas reales (11050 tokens estimados), 45 candidatos, 25 operaciones GitHub, siete mapas, dos fuentes pertinentes. Primera ejecucion alcanzo el limite temporal durante calificacion; reanudacion del mismo estado y consumo, 15 respuestas acumuladas, 18020/120000 tokens estimados. Las tres etapas investigacion, calificacion y proteccion se ejecutaron; no hay pareja admisible.

- qafaraz/React-Todo-List, commit c06663eeb2fd2784db8886ce97b5d32c40c4241f, base: bloqueada por Trivy, 29 vulnerabilidades altas/criticas.
- vanwagonet/comma-separated, commit adbc6a53556937d9b4d69e48f493fcb311fefba7, donante: pendiente por lock npm no reproducible; no se completaron otros controles.

No se seleccionaron ni instalaron estas fuentes. El primer lanzamiento del harness fallo por campos de texto requeridos; corregido antes de inferencia. Una orientacion de alternativas mayor de 500 caracteres fue rechazada HTTP 422, reducida al limite sin modificar el API.

## Preseleccion independiente de alternativas (sin inferencia)

- ahmed62001/react-todo-app, commit 4a42a6171c522ca949a5ac70dd6d01875bebb8c8, SHA-256 2a287c39b447ad6067f26ffc642221ce3f4316699fddc189ef2f561e6a26f7a3, MIT, Vite. Seis controles reales OK otra vez, tres archivos JS/JSX de aplicacion sin menciones CSV; esta inspeccion estatica no sustituye prueba de comportamiento. Se usa el original publico, no el checkpoint anterior.
- JomsCode21/JSON-to-CSV-lite, commit 511be0a85be8240c538a46778f8e52596b65448e, SHA-256 5998b2136dad46196673639bdd7ad4a5fd5e7a57a7aa1ec7fb6d58dfdd24cffc, MIT, sin dependencias runtime declaradas. Manifiesto, antivirus, Semgrep, Trivy (0 altas/criticas, 1 restante), OSV (98 versiones, 0 MAL) OK; aviso GuardDog capability-network-outbound conservado, sin atribuirlo a una ruta no verificada. Codigo src/index.js: jsonToCsv y escapeCsvValue, duplicacion de comillas.
- code4fukui/StrictCSV, commit 676a866cff586edf7c991587f2d3e047f2eb3ced, SHA-256 69361036f6d9b49475aceddf28faa7aa685e650d2c6621b79f5bcbe99447f902, MIT, sin dependencias declaradas, controles obligatorios OK, GuardDog no disponible/advisory. Reserva, no seleccionado.

La orientacion QA se pasa por /investigation/alternatives; los resultados independientes no se inyectan en la aprobacion del motor.

## Cambios y regresiones

- Equivalencia Vite estatica con donantes ordinarios de solo lectura; rechazo de montajes, estrategias no reconocidas, servicios multiples, secretos, etc. `backend/tests/test_orquestacion_v3_runtime.py` exit 0, Chromium real.
- Instruccion de investigacion para usar `repo:propietario/nombre` ante referencias explicitas y respuesta correctiva para repositorios aun no observados. Consultas exactas verificadas independientemente en GitHub. `test_investigador_lotes.py` y `test_investigation_alternatives.py` exit 0. La ejecucion ya iniciada usa el codigo importado antes de la correccion.
- Sin nuevos proveedores, deps, cambios de presupuesto, permisos, publicacion o despliegue.

Informe estructurado: `qa/reports/v4-real-7d93a61f24bc508e.json`.

## Resultado de la segunda ronda y cierre de esta ejecucion

Segunda ronda dirigida mediante API: ambos repositorios alternativos clasificados pertinentes con commits exactos y referencias de codigo. Investigacion recuperada sin reiniciar requisitos ni consumo. Ultima ejecucion termino por limite temporal QA durante calificacion/proteccion: 1/2 calificaciones persistidas (donante), sin aprobacion oficial final de las dos fuentes, sin seleccion, plan, construccion, aceptacion ni ZIP. Estado recuperable `error` / `proteccion`. 40 respuestas reales contabilizadas, 40694/120000 tokens estimados, 79306 restantes; no agotado. Sesion QA desconectada, hash de DB anterior sin cambios.

Reanudar el mismo proyecto, sin crear otro piloto ni incrementar el tope:

```powershell
backend\.venv\Scripts\python.exe -u qa/verify_v4_multisource_real.py --run 7d93a61f24bc508e --phase discover --seconds 240
```

Solo si proteccion admite ambas fuentes, ejecutar fase build con los dos repositorios exactos y posteriormente el auditor independiente sobre el ZIP real. No hay certificacion integral multifuent?e real.


## Constructor universal: tercera ronda

Job 74 exit 0: proteccion completa, base sin hallazgos y donante con aviso GuardDog, 42 respuestas y 44044 tokens estimados. Job 75: seleccion por API, fallo de esquema CLI, seis referencias de codigo persistidas, 44 respuestas y 44574 tokens estimados. Job 78: reanudacion con perfil workspace-vite-v1 opt-in y esquema estatico reducido, exit 2 tras 129.61 s, mismo diagnostico de esquema. Estado final orquestacion/plan, no plan listo ni construccion, 75426 tokens estimados restantes de 120000, DB previa sin cambios, sin ZIP. Los intentos fallidos no certifican consumo real. No se modifico la aplicacion. ADR-0035 contiene decisiones, regresiones y bloqueos SDK. El siguiente intento debe recuperar el mismo piloto y resolver el transporte del plan sin ampliar presupuesto ni eludir gates.


## Construccion publica real con mini-SWE-agent y QA independiente (14 dic 2026, Colombia)

Piloto `7d93a61f24bc508e`, mismo presupuesto acumulado de 120000 tokens estimados, Codex nativo `gpt-6-sol`. Se recupero la planificacion mediante contrato compacto y referencias editables/donantes exactas, sin cambiar requisitos ni alcance. Plan `mPt-x-VTmxFE2sfp`, dos historias revisadas, checkpoint `checkpoint-39591ecb73b3e0960c001fcb`. Base `ahmed62001/react-todo-app` y donante `JomsCode21/JSON-to-CSV-lite`, commits y huellas fijados en el plan. H002 integra `escapeCsvValue` en `src/utils/csv.js` con adaptacion minima y vista CSV en `src/App.jsx`; no se reemplaza por una cita ni se modifica manualmente el codigo construido. H001 conserva la implementacion original admitida.

Auditoria independiente de solo lectura (`qa/reports/v4-independent-7d93a61f24bc508e-checkpoint.json`, job 89 exit 0): reconstruccion real Docker, 2/2 criterios funcionales en Chromium, encabezado y filas comprobados por `csv.reader`, comillas y comas correctas, titulo vacio rechazado, procedencia de la funcion donante comprobada contra el original. SHA-256 del inventario `e46671cd2e1d20954bee33314c74417581b63a911f7efd242c65f1a6f7abcc9f`. No se modifico el checkpoint. Manifiestos y lock conservados, controles obligatorios de seguridad superados con el aviso GuardDog del donante registrado. ESLint/npm test no disponibles en esta base; la auditoria funcional no los simula.

Correcciones del motor: transporte CLI de respuesta final JSON exacta, esquemas de planificador/constructor restringidos a referencias y destinos autorizados, revision del delta real sin exigir cambios artificiales, generacion de pruebas con DTO y validacion previa a congelacion/ejecucion, separacion de localizadores no vacios y valores de formulario vacios, reutilizacion del plan de pruebas durante correcciones estructurales. Regresiones Tester E2E y autonomo en Chromium superadas (jobs 90, 91 y 93); no se redujeron las exigencias de cobertura ni se fabricaron suites o resultados de aceptacion. El job 86 se pauso por API de propietario para conservar el consumo: 81 respuestas, 102808 tokens estimados. La auditoria del checkpoint no sustituye suites protegidas ni ZIP final generado por el producto. Ver informe del piloto para el estado de cierre de la etapa 8.


### Cierre del ciclo real

Job 92, 187.34 s, `delivery_not_verified`: el guard de presupuesto rechazo la reserva de la siguiente tarea E2E. Total acumulado 87 respuestas CLI, 107312/120000 tokens estimados registrados (53656 entrada y 53656 salida; no son tokens facturados medidos), 12688 restantes insuficientes para la reserva conservadora; `agotado=true`. No se incremento el tope ni se sustituyo proveedor. H001 y H002 conservan estado `revisada`, sin suites E2E protegidas persistidas; estado del producto `error` / `construccion`, resultado funcional interno `revision`. Sin ZIP final. Conexion QA desconectada y piloto anterior sin cambios, segun el informe estructurado. El checkpoint funcional independiente 2/2 conserva toda la evidencia y no certifica etapa 8. El ultimo ciclo no alcanza el objetivo integral de entrega. No hay publicacion ni despliegue.


## Tester V4 Playwright

ADR-0037 integrado y probado en fixture integral con ZIP real y reconstruccion. Auditoria independiente posterior job 97 exit 0: checkpoint real intacto, 2/2 criterios, 14 referencias nativas, CSV determinista y parser independiente, procedencia adaptada verificada; H001/H002 reservas iniciales 9483/9620 estimadas. Sin inferencia adicional, 107312/120000, agotado=true, ninguna suite protegida ni ZIP de este piloto. DB previa y actual hashes sin cambios. No se restablecio el guard. Propuesta de tope 150000 acumulado exclusivamente para completar etapa 8, no autorizada ni aplicada. Informe qa/reports/tester-playwright-v4-verification.md.


## Piloto publico con autorizacion acumulada de 150000 (14 dic 2026, Colombia)

El propietario autorizo exclusivamente el piloto `7d93a61f24bc508e`. Job 100: `PUT /budget` aplicado con sesion propietaria, tercero 404, preservacion exacta de consumo previo 107312, requisitos, seleccion, plan `mPt-x-VTmxFE2sfp` y checkpoint `checkpoint-39591ecb73b3e0960c001fcb`. No se modifico el proveedor Codex nativo `gpt-6-sol` ni el piloto anterior. `--authorized-cap 150000` queda restringido a este piloto de construccion.

La primera llamada batch de generacion agoto 180s, pero el Planner guardo tres escenarios H001 con IA real. GeneracionCompacta emite un caso por llamada, con pasos a/t/v, compilados al mismo Paso/Caso protegido. El ID del escenario se determina en servidor. Se rechazan referencias no observadas, objetivos vacios, roles no admitidos y parametros de infraestructura. Se conserva borrador firmado y no se cambian criterios ni suites congeladas. Esquema 2218 a 787 bytes (-64,52%) en prueba controlada, no equivale a ahorro real de tokens. Job 101 exit 0.

Job 102: caso negativo H001 correcto; primer caso fallo porque el modelo confundio texto literal con nombre accesible de listitem. Pausa propietaria. Diagnostico de localizador recupera prefijo en contexto limpio, exige texto exacto unico dentro del rol y ausencia del nombre accesible; devuelve evidencia y feedback solo para borrador, no altera expectativas ni certifica resultados ausentes. Job 103 exit 0: Chromium real y modelo controlado, error de nombre y ausencia funcional diferenciados.

Job 104: ensayos generados por IA real `agregar_tarea` y `rechazar_titulo_vacio` pasaron en Chromium. `conservar_tarea_tras_intento_vacio` alcanzo 3 intentos por objetivo sin nombre exacto. H002 genero los tres escenarios CSV, con prefijos funcionales, pero confundio el nombre de la region con el del campo que aparece despues de exportar. La revision independiente rechazo csv_tareas_reales (visibilidad no comprobada y confusion sobre orden de filas de csv_filas, que realmente compara multiconjunto). Se preservan borradores y dos casos exitosos; no se reinician intentos ni se sustituye una suite. Se solicito pausa propietaria antes de una correccion erronea del codigo de la aplicacion.

Estado posterior job 104: pausado/construccion, 111300/150000 tokens estimados acumulados (55650 entrada y salida), 101 respuestas reales totales, 14 adicionales desde el limite anterior, incremento registrado 3988, 38700 nominales restantes, agotado=false, desconectado, dos historias revisadas, sin suites E2E congeladas ni ZIP. El bloqueo es generacion/identidad de localizadores y limite de intentos, no presupuesto. No se ha completado ni certificado etapa 8. El piloto anterior conserva SHA-256 c56d1b321966621f14c97d8b79b7ee5df8ca6c75f2cc43df7b49e29804f9bb43.


Cierre de QA: job 105 exit 0, regresion integral posterior a GeneracionCompacta y diagnostico de localizador: mini-SWE-agent, fallo inducido y correccion real del build, suite protegida, ZIP fixture y reconstruccion independiente Docker/Chromium. IA y escaneres controlados en esta regresion. Job 106 exit 0, auditoria independiente del checkpoint publico sin IA, dos criterios 2/2, mismo inventario e46671cd2e1d20954bee33314c74417581b63a911f7efd242c65f1a6f7abcc9f, funcion donante verificada, campo real despues de exportar: rol textbox, nombre accesible CSV (no CSV export). Informe qa/reports/v4-independent-7d93a61f24bc508e-checkpoint-tester-v4-real-diagnosis.json. No se inyecto este localizador en el borrador del piloto ni se reiniciaron intentos. El Healer dinamico posterior a exportacion sigue pendiente. El checkpoint funciona, pero no hay ZIP publico ni certificacion etapa 8; trabajos cerrados.


## Cierre certificado del piloto publico 7d93a61f24bc508e

Jobs 116 y 117/118: exploracion adicional inicialmente repitio el localizador incorrecto; se integro resolucion observada en vivo para aserciones de borrador/exploracion, con nombre exacto y ambito unico, sin alterar expectativas ni suites protegidas. Una repeticion recibe feedback y un fallo real sigue bloqueando. Regresiones Chromium y E2E exit 0. Job 119 exit 0: ambas suites E2E reales conservadas, 6/6 casos ejecutados correctamente y dos exploraciones complementarias aprobadas (rechazo de titulos compuestos de espacios; exportacion de todas las tareas incluso con filtro de busqueda activo). OpenMeld status listo, resultado funcional verificado. Entrega real generada por el flujo del producto: `.openmeld/qa-v4-real/7d93a61f24bc508e/delivery.zip`, 110937 bytes, SHA-256 `2b3ed313b8ac2354b5ab124c147fc2faf079d91ed9fe3d47f4623daad44dbd6e`. Consumo acumulado estimado 125682/150000, 153 respuestas utilizables, 14382 estimados adicionales en la ronda de cierre; no se amplio el presupuesto ni se cambio el proveedor.

Job 120 exit 0: auditoria independiente del ZIP real (sin IA), extraccion limpia, dependencias, seguridad, build y Chromium; 2/2 criterios superados con parser CSV independiente, procedencia donante adaptada verificada. Licencias y controles preflight 0-4, instalacion, antivirus dependencias, npm audit, licencias dependencias, build y antivirus dist correctos. ESLint y npm test omitidos por scripts no disponibles, no aprobados artificialmente. Informe `qa/reports/v4-independent-7d93a61f24bc508e.json` con estado `independent_zip_functional_and_provenance_passed`. Etapa 8 certificada para este piloto, no certificacion universal de otros proyectos, proveedores o produccion. El piloto anterior permanece intacto, no conexiones de QA activas, no commit ni despliegue.
