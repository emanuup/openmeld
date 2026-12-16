# ADR-0046 — Auditoría inteligente y recuperación de evidencias

Fecha: 2026-12-15. Estado: primera implementación; validación controlada, alcance parcial del plan aprobado.

## Contexto

En TurnoFácil se observaron 42 fuentes, 9 calificaciones y 14 diagnósticos concluyentes (28 pendientes). El informe de ejecución no estaba disponible en Eliges; repetir la revisión recorría de nuevo todas las fuentes. No se ha atribuido el incremento observado de tokens a una causa única. Se preservan ADR-0016, ADR-0018 y ADR-0024: el informe no autoriza ejecución, la IA no inventa evaluaciones y no se relajan los controles obligatorios.

## Decisión

- Conservar checkpoints locales de auditoría por repositorio en el JSON store existente. Registrar cada ficha terminada o pendiente, identidad, commit, SHA-256 del archivo, requisitos, política y fecha. El reinicio reutiliza una revisión concluyente únicamente cuando coinciden estas referencias, el resultado agregado es verificable y el registro tiene una antigüedad máxima de 24 horas. Este plazo conservador es una decisión inicial de implementación; no certifica la actualidad de bases externas de vulnerabilidades. Al reusar se vuelve a contrastar el hash del archivo y no se renueva la fecha original.
- La auditoría explícita completa conserva su ruta y fuerza la ejecución de controles; la reanudación normal recupera las fuentes válidas. Ninguna reutilización reemplaza controles posteriores del plan, dependencias, aislamiento o entrega. GuardDog conserva su carácter informativo; un bloqueo obligatorio no se convierte en aprobado.
- Calcular cobertura y contraste desde los datos guardados: calificación, diagnóstico concluyente, pendientes y procedencia/vigencia. Los registros antiguos sin la nueva trazabilidad no se presentan como comprobados bajo esta política.
- Abrir el informe parcial en Eliges, orquestación y ejecución tras confirmar requisitos. Proyección de evidencia registrada, sin nuevas consultas IA ni escáneres. Mostrar los contadores y el contraste determinista; no afirmar funcionalidad antes de la etapa 8.
- En la llamada existente de recomendación, incluir el contraste del informe y aceptar una revisión estructurada opcional del modelo. Mostrarla únicamente cuando sus referencias pertenecen al catálogo y su huella coincide con la evidencia vigente. No es un nuevo agente ni una llamada independiente; sus sugerencias no autorizan acciones. Conservar compatibilidad con decisiones históricas sin el nuevo campo.
- Guardar checkpoints y resultados positivos/negativos de la evaluación de piezas, vinculados a fuente, requisitos, evidencia y motor. No volver a pedir una recomendación vigente después de una ampliación que no cambió la evidencia.
- En la UI, separar reanudar pendientes de repetir auditoría completa (confirmación explícita). No marcar calificación incompleta como completada.

## Evidencia controlada

- `backend/tests/test_auditoria_evidencias.py`: reproduce 42/9/14; antes fallaba el acceso al informe en Eliges. Tras el cambio, persiste/relee JSON aislado, recupera 14 diagnósticos, ejecuta 28 revisiones de repositorios pendientes, conserva 2 bloqueos y la fecha original, invalida por commit/hash/política/requisitos/edad. Las 33 fuentes sin calificar siguen pendientes. Cero llamadas de IA real.
- `backend/tests/test_verificador_diagnostico_independiente.py`: repetición explícita, seguridad, autorización y ausencia de llamadas IA.
- `backend/tests/test_recomendacion_ia.py`: revisión IA registrada con respuesta controlada, referencias inventadas no publicadas, resultado negativo reutilizado e invalidado por cambio de requisitos; regresiones de recomendación y selección.
- `backend/tests/test_informe_ejecucion.py`: API propietaria, Markdown equivalente y Chromium de escritorio/móvil.
- `frontend/npm run build`: compilación TypeScript/Vite satisfactoria, advertencia de tamaño de chunk.

## Pendiente

Recuperar controles individuales dentro de una fuente interrumpida (Trivy/OSV comparten inventario en el perfil general), consolidar historial completo de rondas y telemetría por operación, persistir páginas de recomendación CLI y verificar cierre de cobertura de calificación sin notas inventadas. La validación de interrupciones reales, escáneres reales, comportamiento de la interfaz de Eliges y piloto completo con IA real no se ha realizado. No se modificaron datos de TurnoFácil ni se ejecutó una nueva investigación con cuota real. No se afirma ahorro de tokens en proyectos reales ni entrega funcional certificada.

## Revisión única y persistente en Eliges (16 dic 2026)

- La acción de reanudar crea y persiste \`revision_evidencias\` con identificador, estado (\`en_curso\`, \`completada\` o \`interrumpida\`), tipo, huella de requisitos/categoría/perfiles/fuentes/commits/SHA y política, hora de inicio y snapshot inicial del consumo.
- La huella de cierre se actualiza al terminar con los commits y hashes efectivamente observados. Una revisión completada queda vigente durante 24 horas; cambios de requisitos, categoría/perfil, fuente/commit/hash o política, o el vencimiento, la marcan como desactualizada. Una cobertura incompleta por sí sola no invalida el informe ni vuelve a mostrar el botón.
- El boton de Eliges se ofrece solo cuando no existe informe previo o la revision quedo interrumpida. Si el informe esta completado, se conserva y se muestra incluso cuando su huella o vigencia indiquen que es historico/desactualizado; eso nunca reactiva el boton normal ni una ejecucion. Actualizarlo requiere "Repetir auditoria completa" y confirmacion expresa.
- La reanudación manual no dispara automáticamente ampliación ni recomendación adicional. Conserva los checkpoints por fuente y las calificaciones guardadas; una calificación que siga incompleta puede necesitar IA para completarse cuando el usuario ejecute la revisión.
- Al cerrar se persisten veredicto determinista, conclusión, cobertura, fuentes recuperadas/revisadas/sin checkpoint y delta de tokens/llamadas por tarea. La segunda visita y la lectura/descarga del informe son de solo lectura: no invocan IA ni escáneres.
- Los bloqueos y las calificaciones ausentes siguen explícitos; completar la revisión no equivale a cobertura completa ni autoriza instalar, construir o certificar la aplicación. Las etapas posteriores mantienen sus propios controles.
- \`backend/tests/test_revision_evidencias_persistente.py\` comprueba estado, persistencia lógica, delta de consumo, huella, caducidad e interrupción con fixture. \`backend/tests/test_verificador_diagnostico_independiente.py\` comprueba que un informe completado oculta el botón aunque el catálogo aún tenga pendientes y que el endpoint rechaza un segundo inicio normal. \`frontend/tests/te_protege_smoke.py\` comprueba botón inicial e informe guardado en escritorio y móvil.
- QA de esta implementación: \`test_auditoria_evidencias.py\`, \`test_verificador_diagnostico_independiente.py\`, \`test_revision_evidencias_persistente.py\`, \`test_recomendacion_ia.py\`, \`test_informe_ejecucion.py\`, \`test_te_protege.py\`, Playwright \`te_protege_smoke.py\` y \`npm run build\` superados con fixtures. Sin IA real ni proyecto TurnoFácil real.
