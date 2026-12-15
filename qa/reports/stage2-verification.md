# Verificación real de la etapa 2 — Investigador

Fecha: 14 de diciembre de 2026. Caso: gestor de tareas web con ocho criterios confirmados en el piloto previo. Motor: Codex nativo gpt-6-sol, GitHub público real, SPARI habilitado. API FastAPI real y orquestador de producción en estado local sintético aislado. El punto de entrada de etapa 3 se interceptó exclusivamente para registrar la entrega de candidatos, sin ejecutar calificación, escáneres ni construcción.

## Dictamen

**Etapa 2 completada con evidencia en este caso, tras correcciones y reanudaciones de QA.** El modelo emitió naturalmente finalizar; el orquestador registró un único evento Investigador listo y entregó exactamente 158 candidatos al punto de entrada de etapa 3. Cinco fuentes fueron clasificadas pertinentes; las demás no se convirtieron automáticamente en recomendaciones. La API ocultó el estado privado y rechazó el reintento de otra sesión. El permiso de la sesión QA se retiró al terminar.

| Indicador | Resultado |
|---|---:|
| Repositorios únicos | 158 |
| Consultas de búsqueda | 11, sin fallos |
| Fuentes pertinentes | 5 |
| Commits fijados | 10 |
| Archivos inspeccionados | 25 |
| Referencias registradas | 74 |
| Referencias citadas por fuentes pertinentes | 15 |
| Reutilizaciones de caché | 63 |
| Acciones registradas | 171 |
| Respuestas utilizables de IA | 35 |
| Turnos iniciados | 36 |
| Lotes | 32 |
| Tokens estimados registrados | 35.174 |
| Presupuesto experimental | 60.000, no agotado al cierre |
| Tiempo acumulado IA | 804,722 s |
| Tiempo acumulado herramientas | 41,967 s |

Los tiempos acumulados de IA y herramientas suman aproximadamente 14 min 7 s; no incluyen todas las pausas, reconexiones ni operaciones de persistencia del ciclo. No constituyen un benchmark de una corrida limpia de la versión final. La última reanudación necesitó 126,89 s de investigación.

## Fuentes y límites

- Rahulbabar222/Donezo-LocalStorage: cinco referencias.
- X1-Il/ToDo-app: dos.
- max-programming/max-todos: dos.
- ariyan-emi/ToDo: dos.
- CiroMirkin/Capo: cuatro.

Los metadatos de las cinco fuentes indican MIT; no es una aprobación de licencia. Las referencias son indicios estáticos. La relectura independiente de src/App.jsx, líneas 21–34 de Donezo-LocalStorage en commit d8f2a54279c76889ec68fcde7a969f89395ab771, coincidió con el fragmento de caché. El modelo documentó carencias, incluida creación con título obligatorio y descripción opcional, cambio de estado y persistencia tras reinicio. Cinco de ocho criterios exactos tienen al menos una fuente con indicios clasificados; ninguno queda certificado funcionalmente por esta etapa. No se ejecutó software de terceros.

## Defectos corregidos durante la prueba

1. Proyección uniforme recortaba simultáneamente todas las referencias útiles. Proyección adaptativa conserva fragmentos completos prioritariamente dentro de la misma ventana técnica; fixture equivalente pasó de cero a tres fragmentos completos. La evidencia parcial sigue sin autorizar citas.
2. Windows podía denegar temporalmente el reemplazo de db.tmp por db.json. Reproducido con un handle real; reintento acotado conserva el JSON anterior y permite persistir al liberarse el bloqueo. La denegación permanente sigue fallando explícitamente.
3. El modelo debía reconstruir qué referencias estaban completas y qué capacidades tenía clasificadas. El registro de avance agrega ambos datos; en los dos primeros turnos tras reanudar con el nuevo registro pasó de una a cuatro fuentes pertinentes sin nuevas consultas a GitHub.
4. La reserva de presupuesto bloqueaba turnos por contexto duplicado: 31.500 estimados reservados frente a 29.386 restantes. Se redujo el contexto duplicado (reserva 25.604 en ese mismo checkpoint), sin aumentar presupuesto ni alterar las reglas de seguridad y consumo. La etapa finalizó con 35.174 tokens estimados registrados.

El experimento se interrumpió de forma controlada dos veces para cargar correcciones, sufrió un error de persistencia en una reanudación y un bloqueo de reserva interna. Se conservó el mismo checkpoint, modelo y presupuesto experimental. No fue una ejecución continua ni una prueba de velocidad comparable con el piloto anterior. Se deben medir repetibilidad y duración de una corrida limpia antes de recomendar producción.

## Evidencias

Informe final: stage2-complete-real.json. Intentos y puntos de diagnóstico: stage2-complete-before-context-fix.json, stage2-resume-store-error.json, stage2-complete-before-progress-ledger.json y stage2-complete-before-compact-prompt.json. Estado sintético privado ignorado por Git, sin permiso activo de IA. Pruebas: test_investigador_lotes.py, test_store_atomic_windows.py y regresiones focalizadas de investigador, credenciales, entrevista, SPARI/trasplante, calificación, protección, planificación, historial y eliminación. No se realizó despliegue ni publicación. Las etapas 3–8 no están certificadas por este caso.
