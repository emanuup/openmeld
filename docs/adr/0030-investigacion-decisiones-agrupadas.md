# ADR-0030 — Investigación por decisiones agrupadas y evidencia recuperable

Fecha: 2026-12-14. Estado: implementado; revalidación focalizada superada. Piloto externo completo pendiente.

## Contexto

En el primer piloto del gestor de tareas la investigación real quedó interrumpida por CLI tras 25 llamadas utilizables del flujo completo y 551,2 s. El Investigador podía decidir libremente la estrategia, pero su contrato ejecutaba una sola operación por turno. Cada turno de Codex implica una invocación de CLI. Agrupar operaciones independientes reduce esa latencia sin imponer una cantidad acumulada de consultas, candidatos o archivos.

## Decisión

- El modelo elige el lote y sus operaciones (o una sola), las fuentes, estrategia SPARI, profundidad y cuándo finalizar. La ventana técnica admite hasta seis operaciones y ejecuta hasta tres remotas independientes simultáneas. No se inicia automáticamente otra etapa ni se cambia el motor.
- El servidor fija commits una sola vez por repo, valida repositorios y referencias conocidos antes de la decisión, no inventa datos y aplica las herramientas de lectura pública y filtrado existentes. Las operaciones que necesitan resultados aún no observados requieren un turno posterior.
- La caché local de 2 MiB se limita por espacio, no por cantidad de investigación. Reutiliza consultas exactas exitosas y lecturas de commits fijados, incluidos rangos completamente contenidos; recuperar permite obtener una referencia exacta. La IA puede pedir refrescar una búsqueda. Fallos y búsquedas incompletas permanecen reintentables. Desalojar caché no elimina candidatos ni metadatos de evidencia.
- El registro privado conserva resultados completos; vistas de lote de aproximadamente 8 kB evitan reenviar listas enormes. Los candidatos y referencias siguen disponibles mediante catálogo paginado. La lectura individual permite recuperar el fragmento completo. No se admite citar como completa una referencia que solo se mostró parcialmente.
- Los resultados ya completados se guardan por grupo. Si GitHub interrumpe una operación, no se lanzan solicitudes nuevas; las operaciones ya iniciadas pueden terminar y se preservan sus resultados. Se conserva la reanudación.
- El esquema de proveedor TurnoIA evita duplicar los campos de Operacion; conserva compatibilidad de decisiones individuales. Se registran turnos iniciados, lotes, aciertos de caché, invocaciones de herramientas y tiempo de IA/operaciones. Se exponen métricas en el informe. Se conservan licencia, controles de seguridad, autorización y presupuesto del producto.

## Evidencia

- `test_investigador_lotes.py`: fixture de latencia controlada, mismas diez operaciones, repositorios, referencias y cobertura; 10 frente a 4 turnos (60 % menos), mismas nueve invocaciones de herramientas, concurrencia máxima 3. Prueba también 90 candidatos conservados y acceso paginado, cache/reanudación, fallos parciales y citas de referencias completas. No extrapolar ese porcentaje a duración real.
- Nueve scripts de regresión focalizados superados, incluidas entrevista, investigador, credenciales, calificación, GuardDog, planificación, SPARI/trasplante y el informe en Chromium.
- Piloto real de la etapa 2 aislada, mismo modelo Codex gpt-6-sol y requisitos sintéticos previamente confirmados: primera prueba con 12.000 de presupuesto experimental bloqueada por reserva antes de inferencia. Segunda, con 25.000, ejecutó cuatro búsquedas en un turno, 29 repositorios en 27,77 s de investigación; bloqueó el siguiente turno por reserva. Tras compactar resultados, con el mismo presupuesto de 25.000, dos respuestas útiles ejecutaron ocho consultas reales y devolvieron 91 repositorios únicos en 52,24 s de etapa (3.058 tokens estimados registrados). El tercer intento fue rechazado por la reserva conservadora del presupuesto experimental; no fue un fallo de cuota externa demostrado. No hubo archivos inspeccionados ni candidatos clasificados en esa última prueba.
- Las guardas finales de referencias parciales y paginación por fuente se verificaron con fixtures. No se completó la investigación real ni un proyecto de ocho etapas. La pertinencia y calidad de los 91 repositorios no se certifican.
- Informes: `qa/reports/investigador-lotes.json`, `investigador-lotes-regressions.json`, `investigador-lotes-real.json` y los intentos previos archivados. No se realizó publicación, push, despliegue ni ajuste de presupuestos de proyectos del usuario.

## Límites y siguiente validación

La latencia de inferencia y del adaptador se mantiene por turno. La reserva conservadora puede impedir un turno aunque el consumo registrado sea bajo; el experimento no autoriza ampliar automáticamente el presupuesto. El modelo puede elegir consultas poco pertinentes o demasiadas alternativas: no se sustituye su estrategia con una cuota fija. Hace falta medir la etapa real completa, calidad de selección, consumo total y entrega independiente antes de recomendar producción.

## Addendum: piloto con cierre real, 14 dic 2026

La proyeccion adaptativa prioriza fragmentos completos frente al reparto uniforme, con la misma ventana y recuperacion individual. El registro muestra fuentes con referencias completas y cobertura clasificada; se compactan instrucciones e historial reciente SPARI sin eliminar el estado. La IA conserva decision de cierre y no hay cuota acumulada. El store reintenta brevemente conflictos WinError 5/32/33 al reemplazar el JSON; fallos permanentes no se ocultan.

El caso real de gestor de tareas termino tras reanudaciones con 158 candidatos, 5 pertinentes, 25 archivos y 74 referencias, handoff de etapa 3 registrado e inspeccion independiente de un fragmento. No es una corrida limpia de la version final: los tiempos de IA+herramientas acumularon 846,689 s. 35 respuestas y 35174 tokens estimados dentro de 60000. Detalles: ../../qa/reports/stage2-verification.md. Las etapas posteriores y rendimiento repetible siguen pendientes.
