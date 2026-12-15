# Verificación Orquestación V3 — Nivel 1

## Alcance

Recuperación de la copia QA aislada del gestor de tareas (checkpoint eddbd0808270beb4), con los mismos ocho criterios confirmados, fuente MIT ahmed62001/react-todo-app, commit 4a42a6171c522ca949a5ac70dd6d01875bebb8c8. SHA-256 del archivo de fuente: 2a287c39b447ad6067f26ffc642221ce3f4316699fddc189ef2f561e6a26f7a3. No se aprueba otra fuente, se conserva el consumo y el tope anterior de 120000 tokens estimados de la copia QA. Proveedor real autorizado: Codex gpt-6-sol. Sin publicación ni despliegue.

## Etapa 6: resultado real

- Recuperación de la propuesta de 8 historias y 9 referencias previamente verificadas, sin repetir la planificación.
- Se corrigió el directorio temporal del antivirus, la conservación del aviso MIT del binding oficial Rolldown 1.3.4 y el tratamiento de Lightning CSS 1.33.0 como herramienta de desarrollo MPL, no componente de ejecución. Las reglas generales de licencia permanecen intactas; véase ADR-0033.
- El plan Docker general proponía npm ci --offline sin caché. La alternativa estática Vite equivalente conserva los requisitos, registra la infraestructura propuesta y verifica el lock antes de la aprobación. No se ha resuelto la provisión offline para Docker general.
- Imagen local identificada: sha256:bb1bfa8eeb0ecbb463fc52f1b689d147b73f53cc57ab6cf0d22eb27504e27070. SHA-256 de lock: 0cab24e1b1b1a71adebb9b6ec6c50491ad392654230931737c53d7ce3662e7de.
- Preparación real: npm ci sin scripts, antivirus correcto, npm audit 0, 19 paquetes instalados inventariados con avisos.
- `level1-orquestacion-v3-prepared-real.json`: 48.547 s, ocho historias, cero bloqueos, una respuesta adicional de IA (coordinación); 69 respuestas y 63970 tokens estimados acumulados. No es tiempo de un piloto desde cero.
- Primer intento real de construcción: `level1-orquestacion-v3-build-real.json`, 63.641 s, la primera historia se bloqueó por lectura repetida sin avance. 73 respuestas acumuladas, 64922 tokens estimados. No se aprobó cambio en esa historia ni se ejecutó aceptación.
- Se reprodujo la causa: el ejecutor recibía el último fragmento y perdía la lectura previa. Se añadió catálogo del ámbito aprobado, lecturas exactas con referencias vigentes, ventana acotada de contexto, historial de revisión y una oportunidad de corregir la repetición de lectura; el bloqueo sin progreso permanece.

## Pruebas de regresión completadas

- test_orquestacion_multirepo.py
- test_planificacion_autonoma.py
- test_planificador_avance.py
- test_orquestacion_loops.py
- test_orquestacion_v2.py
- test_trasplante.py
- test_tester_e2e.py
- test_orquestacion_v3_runtime.py
- test_construccion_contexto_v3.py

Estas pruebas incluyen modelos y transportes simulados donde corresponde. Chromium real: estado persistente pasa recarga y reinicio real de un proceso estático de prueba al mismo origen; variante solo en memoria falla; vista móvil de 390 x 844 correcta pasa y desbordamiento falla; acceso sin capacidad falla. Se verifica rechazo estructural de pruebas incompletas y títulos estáticos. No equivalen a aceptación del piloto.

## Segunda construcción real

Se inició `level1-orquestacion-v3-executor-real.json` usando la API de propietario: misma selección, plan recuperado en 13.453 s, cero inferencias nuevas de planificación, nueva versión aprobada con control de versión anterior. El intento termino con estado delivery_not_verified a los 269.218 s: 11 respuestas nuevas, 84 acumuladas, 76128 tokens estimados. H001 volvio a bloquearse por operacion repetida sin avance; no se guardaron cambios revisados. El registro no identifica la operacion concreta, por lo que no se atribuye una causa unica.

## Ejecucion atomica de historias pequenas

Se incorporo una ruta para propuestas de cambios coordinados en archivos existentes de la base, con contexto completo acotado, sin nuevas rutas ni fuentes complementarias. Cada reemplazo debe ser exacto y unico, y pasa las reglas de cambio seguro. Un revisor separado analiza conjuntamente todos los archivos antes de persistir el checkpoint. El bucle por fragmentos permanece para historias grandes o con trasplantes. Se agrego diagnostico de indice y cantidad de coincidencias para rechazos, sin flexibilizar permisos. Regresiones de contexto, alcance, revision y recuperacion satisfactorias.

Tercer intento real: `level1-orquestacion-v3-batch-real.json`. Recuperacion autorizada del plan en 22.813 s, sin nueva inferencia de planificacion. H001 supero revision con dos respuestas reales y se guardaron App.jsx y hooks/useTodos.js. H007 no requiere cambio autorizado y espera prueba funcional. H008 produjo repetidamente reemplazos no exactos o ambiguos; se solicito pausa por API del propietario para conservar el avance y limitar consumo. El diagnostico mas preciso se incorporo despues de iniciar esta corrida y solo esta revalidado por regresion, no por otro intento real.

## Cierre de esta ejecucion

- Tercer intento: 380.844 s, 8 respuestas nuevas, 92 acumuladas, 99412/120000 tokens estimados. Pausa solicitada por el propietario para evitar seguir consumiendo ante seis intentos de H008; presupuesto no agotado.
- H001 revisada y persistida en `checkpoint-41dd10f437765ca804e8ba94`; H008 en revision con reemplazos ambiguos rechazados; H007 pendiente de prueba y las otras cinco historias pendientes. No se cambiaron los ocho requisitos, la fuente ni el plan autorizado.
- Resultado `delivery_not_verified`; ninguna aceptacion funcional del piloto ni ZIP final. Etapa 6 superada, etapa 7 parcial, etapa 8 pendiente en piloto real. Pruebas de regresion y Chromium sobre fixtures no equivalen a entrega real.
- Se comprobo pausa, desconexion de la sesion QA y fuente original intacta. No se elevo el presupuesto, no se publico ni desplego.
- Siguiente recuperacion: usar el plan aprobado y el checkpoint existente, no reiniciar la seleccion; probar el nuevo diagnostico de reemplazos en H008. Solo despues de terminar todas las historias, construir, comprobar los ocho criterios y reconstruir el ZIP en un directorio independiente.


## Actualizacion: checkpoint funcional y bloqueo de cierre (14 dic 2026, hora Colombia)

Los intentos posteriores `level1-v3-lineas-real.json` y `level1-v3-borrador-real.json` dejaron H001/H008 revisadas, H005 trabajando, H006 pendiente y las restantes historias pendientes de revision funcional; plan `dSZheJKDjV0cpDWU`, checkpoint `checkpoint-ccb378e008374185498b9bd9`. Total acumulado: 95 respuestas y 105202/120000 tokens estimados.

El fallo WinError 1920 del auditor independiente se reprodujo con Docker Linux y enlaces npm en Windows. Se corrigio `validar_herramientas_vite` para podar arboles generados sin seguir sus enlaces y rechazar enlaces de fuentes. Regresion real de Docker/Windows exit 0, incluidos negativos de MPL y enlace en fuente. El primer retest compilo pero alcanzo el plazo y expuso dos localizadores QA incorrectos. Ajustados a la interfaz observada; la siguiente reconstruccion independiente paso 8/8 criterios con Docker, escaneres y Chromium reales y sin IA (`level1-v3-checkpoint-functional-retest.json`, exit 0). La persistencia se comprobo tras recarga y reinicio del servidor de prueba al mismo origen, conservando el contexto del navegador. La comprobacion de idioma cubre la interfaz principal y acciones ejercitadas, no toda combinacion de estados. No es aceptacion E2E protegida del propio motor ni ZIP final.

Nueva bateria: 22/22 regresiones core (`regressions.json`); tres scripts focalizados V3/Windows exit 0; integracion controlada `test_construccion_entrega_docker.py --trasplante` exit 0 en 157.28 s (`regressions-docker.json`), con dos fuentes fixture y Docker/Chromium reales. `verify_level1_budget_gate.py` comprobo el guard preventivo real sobre las historias H005/H006 sin invocar proveedor: reservas 16832/19729, saldo nominal 14798. Prueba API en copia aislada: propietario 409, sesion ajena 404, constructor no invocado, DB original identica. No se elevo presupuesto ni se consumio nueva IA. No hay ZIP final del piloto ni suites protegidas registradas; cierre autonomo y reconstruccion independiente del ZIP siguen pendientes.

Repeticion independiente adicional (`qa/reports/level1-v3-checkpoint-qa-repeat.json`): nueva compilacion y 8/8 criterios OK, exit 0, misma huella de fuente, sin IA. ESLint y npm test omitidos por ausencia de scripts. No sustituye la entrega definitiva.
