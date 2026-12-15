# QA Ensamblaje V4 - primer incremento

Fecha: 14 de diciembre de 2026 (Colombia). Rama main, cambios locales sin commit. Sin publicacion/despliegue/push. Ninguna llamada de IA real ni ampliacion de presupuesto.

## Objetivo y alcance

Validar que un receptor y dos fuentes ordinarias donantes se pueden integrar por historias revisadas, con clausura estatica pequena, sin manifiesto especial de componente, preservando seguridad, atribucion y gates. La prueba es controlada: fuentes locales sinteticas, decisiones/revisiones del modelo y escaneres simulados. Docker, npm, navegador, motor de producto, persistencia de checkpoints, E2E y entrega son reales. No es un piloto GitHub/IA real.

## Implementacion

- `backend/app/agentes/ensamblaje_v4.py`: paquete acotado de donantes, comprobacion de identidad y huellas, creacion autorizada, edicion atomica, copia literal resuelta por servidor, atribucion de adaptaciones, revision separada y borrador ligado al contrato.
- `backend/app/agentes/construccion_autonoma.py`: ruta V4 dentro del flujo V3+trasplante despues de verificar fuentes. Se preservan rutas V3 y fragmentos.
- ADR-0034: referencias tecnicas, decision, limites y pasos siguientes.

## Comparacion controlada

`backend/tests/test_ensamblaje_v4.py` usa dos donantes con tres archivos de codigo; uno importa una dependencia local. El receptor no posee el calculo ni el formato. Se comparan salidas identicas, no dos inferencias reales:

| Indicador | Bucle por fragmentos | V4 atomico |
|---|---:|---:|
| Respuestas simuladas del ejecutor/revisor | 12 | 2 |
| Bytes UTF-8 de sistema+prompt+schema | 53470 | 8577 |

Reduccion de llamadas en este fixture: 83.33%; bytes 83.96%. No son tokens medidos, costes, ni tiempo de un piloto externo. No se suprime la revision separada.

Pruebas de rechazo: referencia inventada, falta atribucion de un donante, destino no aprobado, copia ambigua, creacion con rango, falta archivo nuevo, mapa alterado, ZIP alterado, donante bloqueado. Mapas incompletos o incompatibilidad derivan al bucle existente, no se certifican. Prueba de reanudacion con solo revisor, invalidacion de borrador tras rechazo, copia literal y distincion de adaptacion. Se conserva la fuente original.

## Integracion Docker real

Comando: `backend/.venv/Scripts/python.exe -u backend/tests/test_ensamblaje_v4_docker.py`

- Job 65, exit 1, 50.678 s: el simulador QA intento interpretar como JSON el prompt narrativo de `tester.Informe`. Error "Expecting value: line 1 column 1 (char 0)". Corregido el simulador; no se modificaron los criterios ni se omitio el Tester.
- Job 66, exit 0, 88.936 s: dos donantes ordinarios y una base; copia literal de tres archivos, integracion de exports y llamada por boton, revision conjunta, checkpoint, Tester V3 con suite protegida, evidencia de origen, ZIP generado por OpenMeld. Se comprobaron hash del ZIP, procedencia de ambos donantes, huellas de texto, fuente original intacta y estado final listo/verificado. En directorio nuevo se extrajo el ZIP, reconstruyo el codigo fuente con Docker/npm y se verifico en Chromium la transicion de "Sin calcular" a "Total: 12.50". No es solo arrancar el dist anterior.
- Regresiones existentes `test_construccion_contexto_v3.py`, `test_construccion_autonoma.py`, `test_orquestacion_v2.py`: exit 0.

El runtime de fixture incluye un contrato de datos local y los controles del motor. No se certifica una integracion empresarial o de autenticacion. El fixture no demuestra eficacia de los escaneres ni decisiones semanticas de un LLM real.

## Estado del piloto externo anterior

Comprobacion de solo lectura: `qa-level1-eddbd0808270beb4`, plan `dSZheJKDjV0cpDWU`, una fuente seleccionada/admisible, 95 respuestas, 105202/120000 tokens estimados, agotado true, sesion nativa no vinculada. No se cambia su seleccion, criterios, estado ni presupuesto. Los dos informes independientes anteriores 8/8 del checkpoint se conservan. No existe ZIP externo.

## Experimento externo decisivo

Nueva prueba aislada, sin reutilizar el presupuesto agotado como si fuese saldo nuevo. Requisito de aplicacion pequena con una capacidad donante ausente en la base (p. ej., gestor de tareas con exportacion CSV correcta de comas, comillas y saltos de linea). El investigador y evaluador reales deben localizar evidencia, el propietario QA seleccionar al menos dos fuentes admisibles y aprobar contrato/version, y el motor debe producir un ZIP. Comprobar que la base original carece de la capacidad, que la procedencia de cada donante es real y que las pruebas ejercitan la integracion. Repetir reconstruccion independiente del ZIP con todos los controles.

No hay autorizacion de nuevo presupuesto para ese piloto; no se ejecuta inferencia ni se cambia el proveedor. El plan maestro V4 y la prueba controlada quedan documentados, no publicados como resultado externo. Los niveles superiores permanecen pendientes.

Bateria reproducible `qa/run_regressions.py --suite v4`: 5/5 scripts superados (job 67, exit 0), segunda ejecucion integral Docker/Chromium/ZIP en 74.42 s, ver `qa/reports/regressions-v4.json`.
