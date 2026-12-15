# Verificación Tester V4 — 14 dic 2026 (Colombia)

## Resultado

Implementado el incremento de preparación recuperable de pruebas con referencias nativas de Playwright para el constructor mini-SWE-agent. No se instalaron dependencias ni se consumió IA del piloto. Ver ADR-0037 para procedencia, alcance y límites.

| Job | Comando | Resultado y naturaleza |
|---|---|---|
| 94 | `backend\\.venv\\Scripts\\python.exe -u backend/tests/test_ensamblaje_v4_docker.py --mini` | Exit 0. Producto real con modelo/escáneres controlados; tres repositorios fixture, corrección de fallo de build, nueva preparación E2E, ZIP y reconstrucción independiente en Docker y Chromium reales. |
| 95 | `backend\\.venv\\Scripts\\python.exe -u backend/tests/test_tester_playwright_v4.py` | Exit 0, referencias nativas, caso parcial y pausa/recuperación, validación de borrador y suite. |
| 96 | Mismo comando tras agregar `csv_filas` | Exit 0. Chromium real; prueba CSV correcta y rechazo de tres variantes defectuosas. |
| 97 | `qa/verify_v4_multisource_independent.py --run 7d93a61f24bc508e --checkpoint-audit --retest-label tester-v4 --title-selector ".todo-form input:first-of-type" --add-button "Add task" --export-button "Export CSV" --csv-selector "#csv-output"` | Exit 0. Auditoría real sin IA, no entrega pública. |
| 98 | `backend/tests/test_tester_e2e.py` | Exit 0. Cobertura independiente, suite congelada, no-op, registro equivocado, reparación y gate. |
| 99 | `backend/tests/test_tester_autonomo.py` | Exit 0. Chromium real, caso negativo, SSO pendiente y bloqueo de redirect/POST externo. |

Job 94 precede a la incorporación de la aserción CSV; los jobs 96–99 validan esa incorporación y regresiones posteriores. No se confunde el ZIP fixture con un ZIP del piloto público.

## Medición controlada

Job 96: cuatro respuestas controladas (PlanPruebas, GeneracionReferenciada, GeneracionReferenciada, Cobertura), dos casos guardados y cinco escrituras de checkpoint. El primer generador devolvió un caso válido y otro inválido. Se interrumpió y recuperó conservando el plan y el caso válido, sin repetir Planner ni el positivo. Esquema anterior 2218 bytes; nuevo 1805 (18,62% menor). Bytes de sistema+prompt por llamada: 2590, 2966, 3167, 3267; bytes de esquemas: 2699, 1805, 1792, 365. Son bytes de contexto en fixture, no tokens reales, latencia ni coste ahorrados. Objetivo de 70% pendiente de medir.

## Checkpoint público

Informe separado: `qa/reports/v4-independent-7d93a61f24bc508e-checkpoint-tester-v4.json`.
- Estado `checkpoint_functional_only_stage8_not_certified`.
- H001 y H002 2/2; encabezado, comillas y comas exactos, rechazo de título vacío.
- 14 referencias nativas iniciales, incluidos Task title, Add task, Export CSV. `csv_filas` real OK.
- Donante `adapted_function_verified`. Inventario SHA-256 `e46671cd2e1d20954bee33314c74417581b63a911f7efd242c65f1a6f7abcc9f`.
- Licencia, cinco controles preflight, instalación, antivirus dependencias, npm audit, inventario licencias, build y antivirus dist OK; ESLint y npm test omitidos por no estar disponibles, no aprobados artificialmente.
- Reservas iniciales Planner estimadas por la fórmula vigente, H001 9483 y H002 9620. No se despachó IA y no se restableció `agotado`.

## Presupuestos y estado

Ambas bases de datos exactamente iguales antes y después:
- Piloto público: SHA-256 `ed5c5ed3800aa6aeba4265f9f98700db9fb4007d25eae6f433e0bbc53a4a7da2`, 107312/120000, agotado, desconectado.
- Piloto anterior: SHA-256 `c56d1b321966621f14c97d8b79b7ee5df8ca6c75f2cc43df7b49e29804f9bb43`, 105202/120000, agotado, desconectado.

No hay nuevas suites protegidas ni ZIP público. Propuesta condicionada a permiso explícito: aumentar únicamente el tope acumulado de este piloto de 120000 a 150000 estimados, conservando 107312 usados y el proveedor nativo previamente autorizado. No se ha aplicado ese cambio. La universalidad y el ahorro real aún no están certificados.


## Piloto publico con autorizacion acumulada de 150000 (14 dic 2026, Colombia)

El propietario autorizo exclusivamente el piloto `7d93a61f24bc508e`. Job 100: `PUT /budget` aplicado con sesion propietaria, tercero 404, preservacion exacta de consumo previo 107312, requisitos, seleccion, plan `mPt-x-VTmxFE2sfp` y checkpoint `checkpoint-39591ecb73b3e0960c001fcb`. No se modifico el proveedor Codex nativo `gpt-6-sol` ni el piloto anterior. `--authorized-cap 150000` queda restringido a este piloto de construccion.

La primera llamada batch de generacion agoto 180s, pero el Planner guardo tres escenarios H001 con IA real. GeneracionCompacta emite un caso por llamada, con pasos a/t/v, compilados al mismo Paso/Caso protegido. El ID del escenario se determina en servidor. Se rechazan referencias no observadas, objetivos vacios, roles no admitidos y parametros de infraestructura. Se conserva borrador firmado y no se cambian criterios ni suites congeladas. Esquema 2218 a 787 bytes (-64,52%) en prueba controlada, no equivale a ahorro real de tokens. Job 101 exit 0.

Job 102: caso negativo H001 correcto; primer caso fallo porque el modelo confundio texto literal con nombre accesible de listitem. Pausa propietaria. Diagnostico de localizador recupera prefijo en contexto limpio, exige texto exacto unico dentro del rol y ausencia del nombre accesible; devuelve evidencia y feedback solo para borrador, no altera expectativas ni certifica resultados ausentes. Job 103 exit 0: Chromium real y modelo controlado, error de nombre y ausencia funcional diferenciados.

Job 104: ensayos generados por IA real `agregar_tarea` y `rechazar_titulo_vacio` pasaron en Chromium. `conservar_tarea_tras_intento_vacio` alcanzo 3 intentos por objetivo sin nombre exacto. H002 genero los tres escenarios CSV, con prefijos funcionales, pero confundio el nombre de la region con el del campo que aparece despues de exportar. La revision independiente rechazo csv_tareas_reales (visibilidad no comprobada y confusion sobre orden de filas de csv_filas, que realmente compara multiconjunto). Se preservan borradores y dos casos exitosos; no se reinician intentos ni se sustituye una suite. Se solicito pausa propietaria antes de una correccion erronea del codigo de la aplicacion.

Estado posterior job 104: pausado/construccion, 111300/150000 tokens estimados acumulados (55650 entrada y salida), 101 respuestas reales totales, 14 adicionales desde el limite anterior, incremento registrado 3988, 38700 nominales restantes, agotado=false, desconectado, dos historias revisadas, sin suites E2E congeladas ni ZIP. El bloqueo es generacion/identidad de localizadores y limite de intentos, no presupuesto. No se ha completado ni certificado etapa 8. El piloto anterior conserva SHA-256 c56d1b321966621f14c97d8b79b7ee5df8ca6c75f2cc43df7b49e29804f9bb43.


Cierre de QA: job 105 exit 0, regresion integral posterior a GeneracionCompacta y diagnostico de localizador: mini-SWE-agent, fallo inducido y correccion real del build, suite protegida, ZIP fixture y reconstruccion independiente Docker/Chromium. IA y escaneres controlados en esta regresion. Job 106 exit 0, auditoria independiente del checkpoint publico sin IA, dos criterios 2/2, mismo inventario e46671cd2e1d20954bee33314c74417581b63a911f7efd242c65f1a6f7abcc9f, funcion donante verificada, campo real despues de exportar: rol textbox, nombre accesible CSV (no CSV export). Informe qa/reports/v4-independent-7d93a61f24bc508e-checkpoint-tester-v4-real-diagnosis.json. No se inyecto este localizador en el borrador del piloto ni se reiniciaron intentos. El Healer dinamico posterior a exportacion sigue pendiente. El checkpoint funciona, pero no hay ZIP publico ni certificacion etapa 8; trabajos cerrados.


## Healer: observacion dinamica y ronda de cierre autorizada

Se incorpora una recuperacion de localizadores de borrador mediante repeticion del prefijo real en un contexto limpio. Ante un campo inexistente cuyo supuesto nombre es el de una region/dialogo, se exige contenedor exacto unico, un solo textbox visible dentro de el, referencia nativa verificada y coincidencia del localizador estable con ese elemento. La reparacion conserva acciones, orden y valores esperados, retargeta las precondiciones y resultados del mismo campo y registra ensayo original y repeticion. No busca valores coincidentes para aprobar una expectativa, no repara campos ambiguos ni cambia suites congeladas. El generador recibe observaciones dinamicas y el revisor recibe la semantica de csv_filas (visibilidad y multiconjunto sin orden impuesto).

La asercion cantidad para row/listitem admite objetivo sin nombre para contar todos los elementos del rol, incluidas filas de estado vacio; no se admiten clicks ni otras acciones con objetivos vacios. Para la nueva ronda expresamente autorizada se registra la revision del Healer, los intentos acumulados previos, escenarios y feedback; no se reinician contadores. Se revisa nuevamente la cobertura completa, y al congelar se conserva el historial del borrador. El piloto anterior, proveedor y presupuesto acumulado autorizado siguen protegidos.

QA controlado: job 107 exit 0 (Chromium real; campo dinamico, localizador ambiguo no reparado, expectativa CSV incorrecta sigue fallando, conteo, preservacion de ronda e historial), 109 exit 0 (mini-SWE-agent, build, correccion, ZIP fixture, reconstruccion independiente en Docker y Chromium; modelos y escaneres controlados), 110/111 exit 0 (regresiones E2E y explorador). Esquema compacto 787 bytes frente a esquema legado actualizado 2940 bytes (-73,23% de tamano del esquema, no medicion de ahorro real de tokens). La certificacion del piloto real requiere su propio ZIP.


En el primer intento de cierre real (job 108) se superaron los tres recorridos H001 en Chromium. La revision independiente rechazo primero una comprobacion ajena al criterio, y despues exigio demostrar que el titulo estaba dentro de un elemento de lista y no en texto global. Se pauso mediante API propietaria con 113980/150000 estimados y 111 respuestas acumuladas, sin modificar la aplicacion ni emitir ZIP. Se incorpora un ambito de lectura de texto exacto en row/listitem sin nombre accesible, solo para visible/ausente/cantidad, nunca para acciones. La recuperacion del ultimo borrador revisado reejecuta las expectativas originales y agrega comprobaciones de pertenencia observada (no reemplaza datos ni aserciones). La revision independiente debe aprobar nuevamente todos los casos. Los contadores y rechazos anteriores se conservan; el planificador ya no se repite innecesariamente cuando el revisor identifica casos concretos insuficientes. Job 112 exit 0 con Chromium real: texto dentro de fila comprobado, texto externo rechazado, ambito de accion vacio rechazado y demas regresiones.


Job 113: dos suites E2E protegidas aprobadas por IA real, tres escenarios por historia, seis ejecuciones Chromium correctas. Se recuperaron tres casos H001 mediante refuerzo de pertenencia; H002 recupero dos localizadores dinamicos y genero el caso pendiente. La exploracion adicional de H001 repitio decisiones sin avance; se pauso antes de terminar H002, 118614/150000 estimados, 129 respuestas. Evidencia completa preservada en qa/reports/v4-real-7d93a61f24bc508e-protected-suites.json. No se sustituyeron las suites. El explorador ahora recibe los escenarios de la suite efectivamente ejecutada y los resultados observados, junto con su propio historial, para concentrarse en riesgos complementarios. Sigue siendo una decision independiente y los fallos, repeticion y requisitos no comprobados siguen bloqueando. Jobs 114 y 115 exit 0, regresiones E2E y explorador en Chromium con modelo controlado.


## Cierre certificado del piloto publico 7d93a61f24bc508e

Jobs 116 y 117/118: exploracion adicional inicialmente repitio el localizador incorrecto; se integro resolucion observada en vivo para aserciones de borrador/exploracion, con nombre exacto y ambito unico, sin alterar expectativas ni suites protegidas. Una repeticion recibe feedback y un fallo real sigue bloqueando. Regresiones Chromium y E2E exit 0. Job 119 exit 0: ambas suites E2E reales conservadas, 6/6 casos ejecutados correctamente y dos exploraciones complementarias aprobadas (rechazo de titulos compuestos de espacios; exportacion de todas las tareas incluso con filtro de busqueda activo). OpenMeld status listo, resultado funcional verificado. Entrega real generada por el flujo del producto: `.openmeld/qa-v4-real/7d93a61f24bc508e/delivery.zip`, 110937 bytes, SHA-256 `2b3ed313b8ac2354b5ab124c147fc2faf079d91ed9fe3d47f4623daad44dbd6e`. Consumo acumulado estimado 125682/150000, 153 respuestas utilizables, 14382 estimados adicionales en la ronda de cierre; no se amplio el presupuesto ni se cambio el proveedor.

Job 120 exit 0: auditoria independiente del ZIP real (sin IA), extraccion limpia, dependencias, seguridad, build y Chromium; 2/2 criterios superados con parser CSV independiente, procedencia donante adaptada verificada. Licencias y controles preflight 0-4, instalacion, antivirus dependencias, npm audit, licencias dependencias, build y antivirus dist correctos. ESLint y npm test omitidos por scripts no disponibles, no aprobados artificialmente. Informe `qa/reports/v4-independent-7d93a61f24bc508e.json` con estado `independent_zip_functional_and_provenance_passed`. Etapa 8 certificada para este piloto, no certificacion universal de otros proyectos, proveedores o produccion. El piloto anterior permanece intacto, no conexiones de QA activas, no commit ni despliegue.
