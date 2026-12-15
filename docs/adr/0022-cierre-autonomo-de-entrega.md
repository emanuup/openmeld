# ADR 0022 — Cierre autónomo de la entrega

Estado: implementado y comprobado mediante fixtures controlados (13-12-2026).

## Decisión

OpenMeld reutiliza y adapta soluciones existentes para entregar una aplicación comprobada, no un editor de programación guiado continuamente por el usuario. Tras aprobar el alcance del plan, los agentes resuelven errores técnicos dentro de ese alcance sin solicitar aprobaciones de cada cambio.

- El Tester conserva la secuencia exacta de un fallo exploratorio cuando contiene una transición comprobable, el prefijo se ejecuta correctamente y falla la aserción final. Se reproduce en un contexto nuevo y el rol validador revisa la pertinencia al criterio confirmado. No se altera la prueba aprobada ni se amplían permisos.
- Los casos confirmados se guardan con la historia antes de corregir. Los ejecutores reciben la evidencia; el ciclo existente vuelve a construir, realiza los controles y repite las pruebas aprobadas y las regresiones guardadas. No basta con que el agente deje de mencionar un defecto. Los casos ambiguos o sin reproducción siguen pendientes; no autorizan cambios a ciegas.
- Los planes nuevos usan `metodologia_pruebas: tester-v2`. Si quedan requisitos sin comprobar o evidencia de reutilización pendiente, no se marca listo ni se inicia el runtime de entrega ni se exporta la versión definitiva. Se conserva el checkpoint y se informa el bloqueo. La ruta anterior de entrega parcial se mantiene para planes históricos.
- El usuario ve el progreso y puede consultar las pruebas y correcciones en el informe; no necesita aprobar código. Pausa, presupuesto, detección de repetición, selección, licencia y seguridad siguen vigentes. Una ampliación de permisos o alcance requiere decisión expresa.

## Evidencia

Chromium real en formulario benigno: prueba aprobada de cero válida, cantidad negativa incorrectamente admitida, detección y reproducción del defecto, regresión persistente que falla hasta corregir el fixture y finalmente pasa. Modelo simulado. Prueba de orquestación controlada: fallo de compilación y hallazgo exploratorio se corrigen internamente, se guarda el caso y se reconstruye hasta entrega. Variante estricta de V2: requisito pendiente impide entrega y conserva evidencia. Regresiones de planificación, multirepo, loops, informe y smoke frontend de escritorio/móvil; compilación frontend correcta.

## Límites

Una prueba de interfaz no certifica funcionamiento universal, seguridad absoluta ni ausencia de defectos. La pertinencia de un hallazgo depende de la revisión por modelo, apoyada en reproducción real. Las pruebas exploratorias no autorizan escrituras externas ni reemplazan requisitos aprobados. Si el defecto no se puede resolver con los archivos autorizados, se detiene con evidencia. Piloto con IA real y repositorios externos y precisión de GuardDog pendientes; no se cambió la política de seguridad ni se consumió cuota de IA real.
