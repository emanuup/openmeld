# Nivel 1: continuación de QA, etapas 4–8

## Alcance

Prueba real aislada de la aplicación de tareas, con los ocho criterios confirmados del checkpoint de etapa 3. Se conserva intacto el proyecto original. La ejecución de prueba utiliza Codex nativo autorizado, sin sustitución de sus respuestas ni de los controles de seguridad. Las pruebas controladas se identifican por separado. No se publica ni despliega.

## Resultados reales comprobados

- Etapa 4: Nirmalkoswatta/Todo-app quedó bloqueado por Trivy (37 vulnerabilidades altas/críticas), con análisis Semgrep pendiente. zaidmukaddam/vif quedó pendiente por lockfile incompatible con la política de instalación reproducible. HisnameisSky/ts-todo-app quedó bloqueado por Trivy. Ninguna fuente rechazada se instaló.
- Recuperación: se añadió la búsqueda de alternativas previa a la aprobación, con autorización del propietario, preservación de requisitos, uso acumulado e historial de revisiones. Se ejecutó realmente la ruta de recuperación.
- Alternativa: ahmed62001/react-todo-app, licencia MIT, commit 4a42a6171c522ca949a5ac70dd6d01875bebb8c8. Calificación real 63/100. Manifiesto y lockfile, Defender, Semgrep, Trivy, GuardDog y OpenSSF/OSV: OK en la inspección ejecutada. OSV contrastó 46 versiones npm, sin avisos MAL. Archivo fuente SHA-256: 2a287c39b447ad6067f26ffc642221ce3f4316699fddc189ef2f561e6a26f7a3. Estos resultados no certifican ausencia universal de vulnerabilidades o malware.
- Etapa 5: selección real por API del propietario; sesión ajena rechazada (404), fuente inexistente rechazada (422). Se conservó la selección en el checkpoint.
- Etapa 6: los primeros intentos reales no culminaron el plan. Se comprobó interrupción de respuesta CLI sin presupuesto agotado ni cambio de motor. Se conservó el estado parcial de planificación; no se aprobó un plan incompleto.
- Presupuesto sintético: se amplió exclusivamente en la copia QA de 60.000 a 120.000 tokens estimados, conservando el consumo previo. No se modificó el presupuesto del proyecto original ni se autorizó una cuenta alternativa.

## Correcciones y regresiones

1. Nueva búsqueda de alternativas con historial privado; interfaz y API.
2. Reutilización exacta de fragmentos saneados del mismo commit y ruta, sin completar huecos ni reconstruir información oculta; recuperación tras límite de GitHub. Manifiesto cacheado solo cuando íntegro y con preflight independiente sobre el archivo descargado.
3. Planificación por lotes de hasta cuatro coberturas, con validación atómica de los requisitos, referencias y deltas existentes. Respuestas inválidas no se aceptan.
4. Diagnóstico de esquema de CLI sin exponer salida privada; un único intento correctivo ante esa clase específica, misma identidad, modelo, presupuesto y evidencia. Los errores de cuota/autorización no se reintentan automáticamente.

Regresiones satisfactorias: test_investigation_alternatives.py, test_investigador_v3.py, test_calificacion_evidencia.py, test_guarddog_etapa4.py, test_gate_controles_completos.py, test_sugerencias_seguras.py, test_planificacion_autonoma.py, test_planificador_avance.py, test_diagnostico_error_cli.py. Compilación frontend correcta.

## Integración controlada, no certificación del piloto real

test_construccion_entrega_docker.py --trasplante: exit 0. Integración de dos fuentes con modelos y escaneos controlados, ejecución Docker real, navegador Chromium real, pruebas de interacción y persistencia, procedencia y huellas, reconstrucción independiente del ZIP, persistencia después de reiniciar el runtime, comprobación de autorización de endpoints locales. No equivale a una aplicación de Nivel 1 generada íntegramente con IA real.

## Evidencias

- stage3-revalidated-compact.json
- stage4-real.json
- stage4-alternative-real.json
- level1-alternatives-screen.json
- level1-alternative-real.json
- level1-alternative-plan-real.json
- level1-resume-cache-plan-real.json
- level1-final-real-attempt.json
- level1-schema-retry-real.json

 No afirmar una entrega real hasta verificar el plan, la ejecución, los ocho criterios y el ZIP de ese mismo proyecto. Los niveles 2–5 todavía no están certificados.

## Cierre de esta iteracion real

El ultimo intento (level1-schema-retry-real.json) alcanzo 8/8 coberturas registradas con 9 referencias, pero termino por el limite experimental de 480 segundos antes de obtener y aprobar el contrato definitivo. No se ejecuto la construccion de esta aplicacion ni se genero un ZIP real verificado. Se guardo el checkpoint y se desconecto la autorizacion de prueba. Uso acumulado: 68 respuestas utilizables, 62938 tokens estimados de 120000. Estado real: etapas 1-5 verificadas; etapa 6 parcial; etapas 7-8 pendientes en el piloto real (integracion controlada correcta). Cero de cinco aplicaciones reales certificadas integralmente. No se declara terminado ni listo para produccion.
