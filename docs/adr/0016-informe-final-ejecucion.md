# ADR-0016 — Informe final de ejecución y entrega

Fecha: 2026-12-13. Estado: implementado y verificado con datos controlados; piloto integral externo no aprobado.

## Decisión

El informe de Grill Me conserva su función. Al finalizar la octava etapa aparece «Ver informe final» como acción secundaria de «Probar mi aplicación». Los proyectos interrumpidos o pausados pueden consultar «Ver informe de ejecución» con un veredicto parcial. No se inventa una entrega para mostrar el informe.

- Una sola proyección de evidencias en backend/app/informe_ejecucion.py alimenta la vista JSON y la descarga Markdown, mediante GET /api/projects/{pid}/execution-report, propietario local, no-store. No ejecuta escáneres, código de repositorios ni nuevas llamadas IA al abrir o descargar. No incluye credenciales, prompts ni la conversación íntegra. Las notas guardadas de pruebas siguen siendo datos del proyecto.
- Ocho secciones: preguntas registradas por ID y respuestas conservadas, criterios confirmados, resultados devueltos al flujo de GitHub (no total global de GitHub), calificación, revisión inicial de cada candidato (GuardDog separado del conjunto de controles), candidatos elegibles según reglas actuales y selección registrada, plan y tareas, stack declarado por manifiesto/lock de copia integrada, cambios y fuentes revisadas, pruebas ejecutadas y criterios exactos. Se explicita lo omitido, pendiente, no analizado o no registrado. Las fuentes sin revisar no se presentan como aprobadas.
- Se registra en nuevas ejecuciones el total de búsqueda, las llamadas completadas con proveedor/modelo/tarea y consumo, y evidencia de construcción asociada a la versión del plan. No atribuir motores históricos por configuración ni confundir roles con subagentes nativos. El contador es acumulado y orientativo, no factura del proveedor. No inferir versiones, bases de datos o frameworks no presentes en manifiestos; una librería declarada no demuestra uso.
- Veredicto general determinista: estado listo, requisitos confirmados, criterios exactos verificados y comprobaciones técnicas mínimas registradas sin fallo. Si falta evidencia, revisión pendiente; error/pausa nunca entrega aprobada. No reutilizar resultados de plan anterior para aprobar uno nuevo. Comentario y recomendaciones del Tester ya registrados, con procedencia modelo/reglas/desconocida. La interpretación IA no sustituye las pruebas.
- La vista es responsive, con métricas y detalles desplegables, descarga y cierre. Se mantienen puertas de seguridad, selección, presupuesto voluntario, entrega local y ZIP. No se añade dependencia ni nuevo agente.

## Evidencia

- backend/tests/test_informe_ejecucion.py: FastAPI TestClient real y Chromium 1440x900/390x844, fixture aislado. Conteos exactos, GuardDog distinto de protección completa, seleccionables y selección, atribución de llamadas, stack declarado, pruebas omitidas y criterios sin comprobar, estado parcial y datos históricos desconocidos, evidencia de plan anterior no reutilizada, propietario ajeno rechazado, Markdown equivalente, clic de abrir, detalle, descarga real y cierre, sin desbordamientos. Modelo y fuentes controlados, sin cuota real.
- Regresiones entrevista, rutas IA, presupuesto libre, orquestación multi-repo/V2 y Te protege superadas. Smoke UI de entrega, protección y Grill Me; npm build correcto. Backend local HTTP 200 con ruta registrada.
- No se realizó piloto GitHub + IA + construcción integral. El bloqueo de GuardDog sobre el fixture legítimo continúa según ADR-0014; el informe no lo oculta ni cambia ninguna regla. Los registros históricos pueden estar incompletos y se etiquetan como tales.

