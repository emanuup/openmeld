# Ciclo 01 — estabilización de OpenMeld

Fecha: 14 de diciembre de 2026. Línea base: commit `33c94e8`, rama `main`. Cambios locales, sin commit/push ni despliegue. El objetivo de este ciclo es reproducir y corregir defectos, no certificar por anticipado una versión estable.

## Casos de defecto y revalidación

| ID | Etapa | Resultado esperado | Resultado observado antes | Causa raíz | Corrección | Revalidación |
|---|---|---|---|---|---|---|
| QA-001 | Inicio/escritorio | El origen HTTP local exacto puede operar en el puerto dinámico; otros orígenes siguen bloqueados. | 403 incluso desde el mismo puerto local dinámico. | Lista de orígenes limitada a 5173/8000. | `backend/app/conexiones.py`: aceptar únicamente el mismo origen HTTP de loopback, además de los orígenes de desarrollo previos. | `test_origen_escritorio.py`: Chromium real y API; otro puerto, dominio externo, host y peer no locales rechazados. |
| QA-002 | Entrega/publicación | Solo la sesión propietaria puede solicitar un despliegue o consultar al proveedor. | POST con sesión ajena devolvió 200 usando un proveedor de fixture. | Las rutas POST/GET deploy verificaban el ID del proyecto, no el propietario. | `backend/app/main.py`: control de propietario antes de cualquier llamada al hosting. | `test_autorizacion_despliegue.py`: sesión ajena, ausente y origen externo rechazados; propietario válido funciona con proveedor controlado; ninguna publicación real. |
| QA-003 | Navegación y recuperación | Un proyecto inexistente o desconexión presenta error claro y recuperación. | API real 404; UI permanecía «Estamos en ello», sin aviso ni reintento. | Promesas de lectura y polling descartaban errores silenciosamente; estados de proyecto no aislados por ID. | `frontend/src/pages/Proyecto.tsx`, `frontend/src/api.ts`: estado de carga separado, reintento por teclado, timeout de consulta, conservar último estado válido e ignorar datos de otro ID. | `frontend/tests/proyecto_carga_smoke.py`: HTTP 404 real y fallo de red controlado, escritorio 1440x900 y móvil 390x844, recuperación sin desbordamiento ni error JS. |
| QA-004 | Construcción/aislamiento | Una interrupción elimina el contenedor de esa llamada. | Docker real dejó vivo el contenedor después del timeout y de cancelar la tarea. | Matar el cliente Docker no elimina el contenedor del daemon; cancelación no tenía limpieza. | `backend/app/validacion/sandbox.py`: nombre aleatorio propio, detener cliente, eliminar exactamente el contenedor y verificar ausencia; propagar cancelación. | `test_sandbox_interrupcion.py`: timeout y cancelación reales sin contenedor residual; fixture de integración Docker y ZIP también superado. |
| QA-005 | Verificador | La aprobación exige un resultado de cada control obligatorio. | Un resultado parcial de controles correctos se agregaba como `sin_hallazgos`. | El agregador comprobaba los estados presentes, no su cobertura ni duplicados. | `backend/app/validacion/preflight.py`: manifiesto, antivirus, Semgrep, Trivy y OpenSSF/OSV exactamente una vez; ausencia/duplicado pendiente, bloqueo independiente conservado. | `test_gate_controles_completos.py`, `test_guarddog_etapa4.py`, `test_te_protege.py`, `test_sugerencias_seguras.py` y `test_fuentes_docker.py` superados. GuardDog sigue informativo según ADR-0024. |

Los cinco defectos fueron reproducidos antes de implementar la corrección. Las regresiones negativas no se relajaron para aprobarlas. Los cambios de documentación alinean la API y las reglas de seguridad con el flujo vigente.

## Regresiones y condiciones

- `reports/regressions.json`: 22/22 scripts controlados antes de las correcciones adicionales.
- `reports/regressions-fixes.json`: 10/10 (corrida final; primera corrida 7/7) tras las correcciones de origen, publicación, recuperación y sandbox; incluye casos Chromium y Docker reales.
- `reports/regressions-docker.json`: 1/1 integración de dos fuentes de fixture con SPARI/trasplante, Docker y navegador reales, API, persistencia, huellas y ZIP ejecutado independientemente; modelo y transportes de escáner controlados.
- Build frontend `npm run build`: correcto; advertencia de chunk JavaScript superior a 500 kB (pendiente de optimización basada en mediciones).
- Trivy real y consulta OSV de fixture: `test_fuentes_docker.py` correcto; no implica auditoría de cualquier repositorio.

## Piloto Nivel 1 — gestor de tareas

Se ejecuta exclusivamente con un entorno temporal nuevo y una cuenta Codex nativa ya autorizada. Criterios fijados por el caso: crear, editar, cambiar estado, eliminar, filtrar, persistir tras recarga/reinicio, reutilización atribuible; además, interfaz en español y móvil. Los primeros intentos del arnés (selector ambiguo y heurística de persistencia demasiado estrecha) se conservan como `level1-harness-attempt1.json` y `level1-harness-attempt2.json`; no se atribuyen al producto sin evidencia literal. El tercer intento conserva los requisitos completos y estados en `level1-real.json`. Solo se certifican etapas demostradas.

**Dictamen provisional:** ALPHA; todavía no apto para producción. El piloto externo debe completar construcción, pruebas y entrega independiente. No se ha avanzado a niveles 2–5. El artículo final del blog no debe afirmar un cierre que aún no existe.

### Resultado del piloto real (intento 3)

- Codex nativo autorizado, modelo `gpt-6-sol`. Entrevista real terminada con ocho criterios de aceptacion y confirmacion en UI.
- Investigacion real de GitHub: a los 406 s se observaron diez repositorios, dos consultas, seis archivos y dos candidatos clasificados. Chromium en escritorio y movil sin desbordamiento ni errores JS durante esa etapa.
- Resultado terminal a los 551,2 s: `error` en investigacion; 25 llamadas completadas, 17.756 tokens estimados registrados, presupuesto de 60.000 no agotado. La CLI interrumpio la siguiente llamada; no se cambio el motor. La causa exacta no esta demostrada; no se puede atribuir a cuota, autenticacion ni red.
- No hubo seleccion, construccion, aceptacion funcional ni ZIP del caso real. Los niveles siguientes siguen pendientes. El arnes inicialmente no ejercito el reintento antes de limpiar su entorno; se modifico para un reintento acotado en la misma sesion y presupuesto, por UI, ante fallo indeterminado, red o timeout. Este nuevo camino aun no tiene una segunda ejecucion real.

### QA-006: perdida de diagnostico seguro de CLI

El adaptador de Codex ya clasificaba errores de proceso en categorias, pero el gestor de IA descartaba la categoria y devolvia un mensaje generico. Se conserva exclusivamente una categoria tipada de lista cerrada, sin salida del proceso ni credenciales; timeout se distingue y los errores desconocidos siguen censurados. `test_diagnostico_error_cli.py` confirma con excepciones sinteticas las categorias, censura, ausencia de cambio de motor y contador de respuestas utilizables sin incremento ante errores (no implica ausencia de facturacion del proveedor). Esto mejora la observabilidad; no constituye una solucion demostrada del fallo real del piloto.

**Estado actual: ALPHA, no certificado para produccion.** El experimento real se detuvo por una interrupcion del proveedor. No se publicaron aplicaciones, no se cambio el motor ni se aumento su presupuesto. No se inicio una nueva corrida completa para evitar consumo adicional sin aprovechar el checkpoint del piloto ya limpiado. Los informes anteriores son evidencia de fixtures y no reemplazan una entrega real validada.

Revalidacion final: 10/10 casos de la suite de correcciones, incluido diagnostico CLI, controles obligatorios y fuentes Docker. Gitleaks sobre `qa/`: sin hallazgos. `git diff --check`: correcto. No se han hecho commits, push ni despliegues.
