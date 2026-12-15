# ADR-0018 — Calificación autónoma de candidatos

Fecha: 2026-12-13. Estado: implementación inicial verificada con decisiones IA controladas; validación con IA real pendiente.

## Contexto y decisión

El usuario aprobó sustituir la fórmula rígida y el límite de tres candidatos iniciales por razonamiento autónomo, preservando las responsabilidades de Te protege y Eliges. Esta decisión actualiza los límites de calificación y sugerencias de ADR-0009, ADR-0014 y ADR-0017, sin sustituir sus controles de seguridad.

- El Evaluador recibe todos los candidatos reales del Investigador y requisitos confirmados de Grill Me. Puede consultar el catálogo paginado, listar y leer archivos públicos de repositorios conocidos en el commit fijado, calificar y finalizar según su estrategia. No hay tope acumulado de decisiones ni de candidatos priorizados. El tamaño de página y fragmento son límites técnicos de transporte, no cuotas de investigación.
- La valoración orientativa de IA (0–100, sin pesos fijos ni umbral de aprobación) describe cobertura, arquitectura/calidad, reutilización, esfuerzo, compatibilidad y licencias; puede identificar complementos por IDs reales. La antigüedad, tamaño, archivo y estrellas son datos informativos. No se prioriza SSO/API por defecto si no lo exige el usuario.
- Los IDs y referencias de evidencia son verificables por repositorio y commit. Solo se registran lecturas con líneas visibles; se mantiene la ocultación de posibles credenciales. Una lectura estática no demuestra funcionamiento, compatibilidad de integración ni ausencia de malware. Una hipótesis de combinación no sustituye el contrato comprobado de las etapas siguientes.
- La IA elige los candidatos que desea priorizar; todos se conservan en Todos, incluidos no calificados y bloqueados. No se inventa una valoración cuando falta. Las sugerencias requieren prioridad y evidencia, licencia elegible, manifiesto de construcción y constructor soportado, stack compatible y revisión previa sin hallazgos. El alcance de construcción sigue siendo el existente, no se amplía por este ADR. Ninguna puntuación invalida un bloqueo. Se elimina el máximo fijo de tres revisiones; se mantienen los escáneres y ejecución aislada. Los flujos históricos y el análisis individual sin modelo conservan controles objetivos sin inventar notas IA.
- Los checkpoints locales de la calificación conservan valoraciones, memoria y evidencias para reanudar ante interrupción. No se exponen mediante GET ni se sincronizan con Supabase. Los reintentos de protección posteriores a la calificación no consumen nuevas llamadas de IA; respetar presupuesto voluntario. Las valoraciones son apreciaciones, no autorización de ejecución.
- La UI muestra la nota orientativa y los seis criterios, complementos y conclusiones, o Sin calificar. Los proyectos históricos no son reescritos.

## Verificación

Prueba controlada con siete repositorios, seis valorados y cinco revisiones prioritarias; candidato antiguo, archivado, grande y sin estrellas recomendado según valoración; candidato de mayor puntuación bloqueado por seguridad y otro por licencia; referencias ajenas y complementos inventados rechazados; candidato sin calificación visible; recuperación de cuota y reintento de protección sin nuevas llamadas IA. Regresiones de entrevista, investigador, credenciales, protección, licencias y orquestación. Chromium con API/SSE de fixture en escritorio 1440x900 y móvil 390x844: valoración, criterios y complementos, pendientes, selección bloqueada y sin desbordamiento. Compilación frontend superada.

Pendiente: piloto externo completo con modelo real, calidad semántica y rendimiento a escala, escáneres reales. GuardDog mantiene el bloqueo integral documentado en ADR-0014. No se usó cuota IA real, ni se desplegó ni se cambiaron proyectos guardados.
