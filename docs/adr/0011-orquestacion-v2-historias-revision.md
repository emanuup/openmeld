# ADR-0011: Orquestación V2 por historias, alcance y evidencia

Estado: implementación inicial aprobada por el usuario el 13 de diciembre de 2026. Validación de contratos y fixtures realizada; capacidades externas aún pendientes. Complementa ADR-0010 y PLAN_ORQUESTACION_V2.md.

## Decisión

Usar un solo motor OpenMeld. Las tres referencias locales aportan patrones (roles, planificación, revisión, persistencia y ciclos); no se instalan ni se ejecutan sus configuraciones. Los nuevos planes llevan esquema 2; planes anteriores conservan la ruta existente. El usuario confirma la versión del plan antes de ejecutar.

- Cada criterio confirmado se convierte en una historia estable H001, H002, etc., con fuentes, enfoque, alcance de archivos existentes inspeccionados, modelo autorizado, prueba propuesta y dependencias conservadoras. El planificador no puede inventar rutas/repositorios ni modificar dependencias del proyecto. Se genera docs/prd.json. Se conservan hasta tres versiones anteriores del plan.
- El ejecutor propone reemplazos exactos y acotados. Un validador separado revisa antes/después y decide aprobar, solicitar cambios o bloquear. Aprobar una revisión de código no certifica comportamiento. Los cambios se materializan únicamente tras la revisión y controles deterministas.
- Las historias se ejecutan secuencialmente sobre un árbol compartido. Las lecturas independientes de fuentes se solapan con un límite de dos. No se anuncia ejecución paralela de agentes nativos ni despacho CLI de subagentes. Las llamadas IA se serializan y usan el motor autorizado por rol, sin fallback silencioso.
- El consumo por tarea se registra cuando el adaptador lo devuelve. Reserva conservadora basada en bytes del prompt, esquema y máximo de salida; no representa conteo exacto del proveedor. Los intentos, huellas rechazadas, decisiones y checkpoints son persistentes. Un checkpoint nuevo solo se referencia cuando la copia y revisión están completas. No se restaura una base diferente si falta la copia aprobada.
- Validaciones de seguridad, licencias, fuentes fijadas y Docker continúan siendo obligatorias. El navegador ejecuta solamente comprobaciones de texto visible o botón con nuevo texto, en la vista previa local, sin selectores/código arbitrarios del modelo. Se restringen solicitudes de red a la vista previa. Un fallo observado permite volver a la historia con alcance autorizado y presupuesto de intentos disponible. Se vuelve a comprobar el conjunto. Si el fallo de compilación no se puede atribuir a una historia, se detiene y permite revisar el plan; no se aplican reparaciones generales fuera del alcance.
- Las comprobaciones UI no certifican API, SSO, persistencia, seguridad ni integraciones externas. Existe una exclusión conservadora por términos de requisitos complejos, que no equivale a análisis semántico completo. Los requisitos no verificables quedan pendientes. No hay ZIP definitivo ni publicación cuando quedan criterios sin comprobar. La vista previa es una construcción para revisión, no una entrega funcional aprobada. Desde error o revisión parcial se puede volver a selección/plan conservando entrevista, historial de versiones y copias previas.
- La interfaz mantiene Automática como opción inicial y Personalizada como opción avanzada; muestra por requisito la prueba prevista, estado, revisión y consumo disponible. Impeccable: detalles desplegables, sin progreso inventado.

## Evidencia de esta implementación

- test_orquestacion_v2.py: cambio real de archivo en fixture, rechazo del revisor, corrección, checkpoint, pausa/retoma sin duplicar tareas, ciclo por fallo funcional simulado y bloqueo de entrega parcial. Transportes IA, escáneres y build simulados en esa prueba.
- test_ensamblaje_navegador.py: compilación Vite real de dos fuentes inocuas propias, Chromium, interacción de botón y comprobaciones V2; prueba negativa y requisito SSO pendiente.
- test_orquestacion_multirepo.py, test_orquestacion_loops.py y test_rutas_ia_aisladas.py: regresiones de selección, autorización, versiones, aislamiento y motor anterior.
- frontend/tests/orquestacion_multirepo_smoke.py: UI en Chromium 1440x900 y 390x844 con API de fixture; selección persistente, modalidad, detalle de alcance, confirmación, pausa, revisión parcial y nueva planificación. npm run build correcto.

## Pendiente

Grafo dinámico no lineal con ramas realmente independientes, despacho nativo verificado por CLI, escritura concurrente aislada, reserva concurrente exacta y auditoría de consumo de proveedores, verificación funcional específica de servicios/API/SSO y piloto extremo a extremo con GitHub externo + IA real + Docker. No se ha medido ahorro de tokens ni se promete compatibilidad universal. Se mantiene el contrato inicial Vite/componente web. La revisión de código se realiza por una llamada separada al rol validador, no por un trabajador autónomo aislado verificado. No se cambian cuentas ni se consumen cuotas reales para estos fixtures.
