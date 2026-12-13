# ADR-0014 — Etapa Te protege

Fecha: 2026-12-13. Estado: implementación inicial aprobada; precisión de GuardDog y regresión integral de construcción pendientes.

## Decisión

Separar visualmente la calificación de metadatos de la protección automática, sin duplicar el evaluador ni crear otro agente IA. Ocho pasos: Te entiende, Busca lo que ya existe, Califica, Te protege, Eliges, Orquestación, Construye e integra, Lo prueba como cliente.

- Los filtros, puntajes y máximo de tres candidatos iniciales permanecen iguales. El evaluador usa el mismo preflight por commit; los callbacks publican el inicio y resultado de cada control real (manifiesto, antivirus, Semgrep, Trivy, GuardDog, OpenSSF). Los no ejecutados se muestran como no analizados. Los eventos persistidos incluyen un resumen acotado de los candidatos, commits, estados y resultados sanitizados, no salida cruda.
- No hay elección mientras el estado de trabajo permanezca activo. Se exige un resumen final real antes de publicar los candidatos. Los resultados mixtos conservan sus bloqueos y pendientes; solo se recomiendan candidatos que superan controles y compatibilidad. Todos conserva los resultados reales: seleccionar para revisión no autoriza instalar. El plan y la construcción repiten sus comprobaciones existentes.
- La recuperación de una protección incompleta usa la sesión propietaria y una transición atómica a trabajando; reintenta las fuentes guardadas sin nuevas llamadas de IA. No permite duplicar la tarea ni reiniciar una construcción aprobada. Se conservan selecciones que sigan siendo elegibles. El inicio del backend reconoce una etapa de protección interrumpida y la deja en error recuperable. No se inician escaneos históricos automáticamente.
- El frontend representa la etapa mediante escudo, panel de resultados por repositorio, estados textuales y detalles plegables. La selección muestra el resumen. Un proyecto anterior sin evidencia no obtiene un check verde inventado. En móvil se utiliza una cuadrícula de cuatro columnas y dos filas, sin desbordamiento. El flujo usa identificadores de pasos y conserva los demás estados.
- No se han introducido nuevas dependencias, excepciones de seguridad, bypass ni desactivación de reglas. GuardDog mantiene imagen fijada, aislamiento y bloqueo preventivo; se añade una lista acotada de nombres de reglas al diagnóstico, sin fragmentos de código.

## Evidencia

- backend/tests/test_te_protege.py: preflight con transportes de escáner controlados, timeout pendiente, inicio/fin por control, shortlist tres, estados mixtos, cero candidatos sin análisis, orden de eventos, prohibición de selección anticipada, recuperación al reiniciar el backend, propietario, reintento duplicado y sin llamada IA. Superado.
- frontend/tests/te_protege_smoke.py: Chromium real, API/SSE de fixture; 1440x900 y 390x844, ocho pasos, progreso real de eventos controlados, elección oculta durante análisis, bloqueados no elegibles, reintento, historial sin registro, sin desbordamiento. Superado. También se abrió en modo lectura la página local de un proyecto anterior: muestra ocho etapas y «Te protege / Protección ante repositorios maliciosos».
- Regresiones test_entrevista_natural.py (incluidas 13 rondas y recuperación), test_orquestacion_multirepo.py, test_orquestacion_v2.py, test_historial_proyectos.py, orquestacion_multirepo_smoke.py y entrega_local_smoke.py superadas. Compilación frontend y backend correctas. Backend local HTTP 200 y ruta protection/retry presente en OpenAPI.
- test_cadena_suministro.py: GuardDog real aislado sobre código inocuo, consulta OSV real de versión sin aviso MAL y aviso MAL-2026-11709 bloqueado (solo metadatos, sin descargar malware). Superado.
- scripts/diagnosticar_guarddog_fixture.py: repite el fixture integral de construcción con el nuevo control activo y recoge evidencia mínima del lock y reglas, sin logs de código. Resultado real: 36 hallazgos, cero errores del analizador, etiqueta suspicious, 13 combinaciones paquete/regla atribuidas. El fixture no llega a build; permanece bloqueado.

## Precisión de GuardDog: evidencia del bloqueo

La atribución se basa en rutas de hallazgos que coinciden con entradas del lock instalado. La huella indicada es SHA-256 del texto del campo integrity, no una nueva certificación del tarball.

| Paquete | Versión | Huella del campo integrity | Reglas observadas |
| --- | --- | --- | --- |
| esbuild | 0.25.12 | bc89ef99ae4030e5a29355d4f3ad08a0827fa33c9f3373af9841ec7099e46e6f | capability-filesystem-delete/read/write-executable; capability-network-download/outbound; capability-process-hooks/spawn; threat-process-hooks |
| rollup | 4.71.0 | fef2beea7082d2020465715857be7544d2ec76648ae041da22a870edb63538b6 | capability-process-schedule |
| vite | 6.4.6 | af21081fac24d9ca782eaf40b68cd7c5a4f153d1f348edc0acf6dcbabbad1235 | threat-filesystem-read; threat-runtime-enumeration/environment-read/obfuscation-base64exec |

Estas coincidencias no demuestran malware ni demuestran falsos positivos. No se han revisado individualmente todos los fragmentos contra fuentes originales ni realizado revisión independiente por otro agente. No se ha autorizado excepción alguna. El bloqueo se conserva; no afirmar que el flujo integral con GuardDog ha superado QA. P04 requiere revisión específica de los hallazgos y, si se propone un cambio de política, autorización separada. P06 requiere repetir la construcción tras resolver P04 y realizar un piloto externo consentido. No se han usado credenciales ni cuota de IA real, ni modificado proyectos guardados.
