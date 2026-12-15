# Ejecución P0: catálogo universal de modelos

> Documento historico de etapas previas. Para la arquitectura CLI vigente, consultar [Versiones y modelos de las CLI instaladas](ACTUALIZACION_CLI_ESTABLE.md).

Fecha local: 2026-12-12. Plan asociado: PLAN_CATALOGO_MODELOS_UNIVERSAL.md. Estado: avance funcional parcial, sin certificación de inferencia ni de las 22 conexiones.

## Cambios implementados

1. El catálogo autorizado es la fuente de selección. El modelo API guardado ya no se reinserta si falta en una consulta correcta. Se valida tanto el modelo explícito como el predeterminado. Si una CLI no puede informar el modelo configurado exacto, se requiere elección explícita; no se sustituye por el recomendado del catálogo.
2. Los snapshots distinguen origen (endpoint HTTPS de API o procedencia no informada por CLI), hora de consulta, completitud, disponibilidad, modelo configurado, presencia del configurado y errores. La consulta de CLI no prueba una actualización remota. Se limita la paginación y se rechazan bucles o formatos inesperados. Los datos antiguos no son seleccionables ante fallos; no se declaran retirados globalmente.
3. API: caché en memoria por sesión, proveedor y revisión aleatoria de credencial, TTL 5 min, máximo 128 entradas, singleflight, semáforo de 2 consultas, timeout y backoff para 429. Revocar o reemplazar una credencial invalida su caché; una respuesta en vuelo se rechaza si la conexión cambió. Los guardados DPAPI nuevos conservan la revisión opaca. Las entradas cifradas antiguas no se reescriben automáticamente: si no tenían revisión, se crea una en memoria y un reinicio puede exigir una nueva autorización/proyecto.
4. El compositor actualiza las API ya autorizadas tras 15 s de actividad, cada 5 min y al volver a la ventana. Usa la caché del backend, sin consultar claves sin conectar. El selector sigue consultando al abrir/cambiar de motor y al actualizar. Se pausa en pestaña oculta y no se inicia un servicio permanente. La CLI se consulta dentro de su selector: no se amplía el sondeo de cuentas nativas sin completar la fijación de identidad/workspace.
5. Codex 0.63.0: model/list paginado, error RPC diferenciado, configuración exacta de modelo separada del default recomendado. La regla de compatibilidad se basa en el perfil de herramientas del código upstream de esa versión en vez de la lista regex previa de nombres. GPT-5.1 Codex Max y Mini comparten el perfil de patch sujeto a la política ya usada; la fuente de safety.rs rechaza modificaciones en read-only con approval never. Se conservan versión/configuración revisadas y rechazo de familias experimentales de lectura directa o desconocidas. Esto es revisión de fuente, no certificación de aislamiento efectivo ni inferencia. No se actualizó la CLI, no se cambió modelo de cuenta, no se copió ninguna credencial.
6. Los agentes con conexión personal explícita revalidan el modelo antes de llamar (API usa snapshot vigente; CLI consulta adaptador oficial). Si la conexión o llamada falla, IAConexionInterrumpida detiene la fase con un error claro en lugar de invocar el respaldo por reglas. Se conserva Sin IA y el respaldo de rutas heredadas sin elección personal explícita. Los proyectos API nuevos quedan vinculados a una revisión de credencial; una reemplazada no se usa automáticamente. No se afirma fijación completa de cuenta CLI en un proyecto después de desconectar/reconectar.

## Evidencia reproducible

- test_catalogo_exactitud.py: primero falló al reproducir la reinserción del modelo ausente; después pasó.
- test_catalogo_cache.py: singleflight/TTL, modelo nuevo sin editar lista, 429/backoff, rechazo de datos antiguos, cambio de credencial, revocación en vuelo, cursor repetido, sin fallback de conexión explícita. Fixtures, no claves reales.
- test_modelos_disponibles.py: modelo configurado ausente y selección inválida rechazados, pin de ID al proyecto/agente, rutas y seguridad; test_claves_locales.py, test_modelos_api_previa.py, test_modelos_api_transport.py: aprobados, HTTP simulado para nueve API.
- test_identidad_codex.py, diagnostico_modelos_cli.py: correctos; diagnóstico real: Codex 4 modelos, 4 seleccionables; Antigravity 4 modelos, 4 seleccionables. No inferencia.
- frontend/tests/ia_modelos_cli_real.py: navegador 8000 y catálogos reales, selección y revocación; ia_modelos_previa_smoke.py, ia_modelos_smoke.py, ia_modelos_actualizacion_smoke.py, ia_catalogo_fondo_smoke.py: correctos, fixtures para API, móvil/escritorio, actualización cerrada/abierta y pausa oculta.
- npm run build y git diff --check correctos (avisos LF/CRLF del repositorio).

## Estado frente al plan

| Etapa | Estado |
|---|---|
| P0.1 exactitud | Corrección principal implementada; pruebas de esquema/paginación y retirada, defaults, revalidación y errores. Revisión completa de los 9 endpoints contra cuentas reales y casos extremos sigue pendiente. |
| P0.2 Codex | Catálogo real 4/4 seleccionable, perfil de versión revisado, paginación y origen explícito; versión nueva, aislamiento efectivo y ejecución real pendientes. |
| P0.3 gestor | Caché API y actualización con selector cerrado implementadas. Falta cachear CLI con identidad verificable, revalidar todos los contextos y medir p95. |
| P1 adaptadores | No se habilitan otros 11 sin superar las puertas del plan maestro. Models.dev como metadatos públicos es opcional y aún no se integra; nunca será una fuente de permisos. |
| P2 certificación | No completada: sin inferencia real autorizada ni prueba de proyecto completo por cada proveedor; sin prueba de nueve cuentas API reales. |

Fuentes de revisión exacta Codex 0.63.0:
- https://github.com/openai/codex/blob/rust-v0.63.0/codex-rs/core/src/model_family.rs
- https://github.com/openai/codex/blob/rust-v0.63.0/codex-rs/core/src/tools/spec.rs
- https://github.com/openai/codex/blob/rust-v0.63.0/codex-rs/core/src/safety.rs
- https://github.com/openai/codex/blob/rust-v0.63.0/codex-rs/core/src/apply_patch.rs

No instalación, actualización de CLI, consumo de inferencia, commit, push ni despliegue. No declarar integración universal completa.
