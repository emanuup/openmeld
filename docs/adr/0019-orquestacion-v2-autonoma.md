# ADR-0019: Orquestacion V2 autonoma

Fecha: 2026-12-13. Estado: implementada y verificada con fixtures; piloto real pendiente.

## Decision

Mantener V2, sus cuatro roles, fuentes fijadas por commit/hash, aprobacion del usuario y puertas deterministas de seguridad. El planificador decide profundidad de lectura, subtareas y cobertura literal de requisitos mediante catalogo paginado y referencias verificadas de archivos de repositorios seleccionados. No se aplica tope global de 200 archivos ni cuatro archivos por requisito; el contexto se divide en fragmentos de hasta 12000 caracteres y subtareas de hasta 40000 caracteres de entrada. Se conservan alcance editable, formatos y rutas permitidos; no se permiten comandos, cambios de permisos, nuevas dependencias ni archivos fuera de alcance. La lectura rechaza patrones conocidos de credenciales, sin prometer deteccion completa.

El coordinador propone dependencias entre criterios y el motor rechaza referencias desconocidas y ciclos. Se mantienen una historia y evidencia de pruebas por requisito, escrituras secuenciales y revision separada. Las subtareas preparan cambios en memoria y el checkpoint se confirma al terminar la historia. La pausa evita confirmar cambios incompletos. Los rangos se leen sobre el texto actual; si ya no son utilizables, se requiere correccion/replanificacion. No equivale a creacion arbitraria de archivos, soporte universal ni ejecucion paralela de subagentes nativos.

Los ciclos de correccion de nuevos planes son opcionales (sin tope fijo por defecto); se conservan presupuesto, pausa, validacion de cambios, rechazo de propuestas repetidas y bloqueos explicitos. La planificacion guarda checkpoint local asociado a requisitos, fuentes, ajuste, configuracion y ciclos; se excluye del estado publico y de la copia a Supabase.

## Evidencia

- test_planificacion_autonoma.py: 212+ archivos, archivo >20 KB, seis archivos en dos subtareas, referencias inventadas/externas y credencial sintetica rechazadas, reanudacion, grafo sin ciclos, cinco revisiones fallidas y aprobacion en sexto intento, edicion real de fixture y checkpoint.
- Regresiones test_orquestacion_multirepo.py, test_orquestacion_v2.py, test_orquestacion_loops.py y test_rutas_ia_aisladas.py superadas.
- Chromium 1440x900 y 390x844, orquestacion_multirepo_smoke.py superado; npm run build correcto.

No se consumio cuota real de IA ni se desplego. Pendientes: piloto de IA y repositorios externos, precision de GuardDog y construccion integral con todos los controles activos.
