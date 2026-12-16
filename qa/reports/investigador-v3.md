# Investigador v3: resultados experimentales

Fecha: 14 de diciembre de 2026. Alcance: investigador de etapa 2; no se publica, despliega ni ejecuta la etapa 3. La ejecucion registra el traspaso a la frontera de etapa 3, interceptada para aislar la medicion. No se considera validada ninguna funcionalidad de la aplicacion final.

## Cambios implementados

- Herramientas estructuradas de mapa y localizacion de evidencia por repositorio/commit/rango para todo proveedor.
- Tree-sitter opcional y fallback AST/lexico, sin importar ni ejecutar codigo investigado; worker separado con tiempo/entrada acotados. No se garantiza aislamiento de sistema operativo frente a un fallo nativo.
- HTTPX AsyncClient reutilizado por invocacion y LRU de datos saneados por commit/ruta de 8 MiB, sin persistir archivos completos entre invocaciones. Sin credenciales GitHub nuevas. Sin cambios en el presupuesto del producto.
- Contrato de autorizacion del mismo turno para CLI: adaptador, sesion, modelo, revision y huella de ejecutable. Confirmacion previa a la ejecucion, expiracion al salir del contexto y no reutilizacion entre turnos. Codex evita duplicar la consulta de catalogo dentro del turno. Las politicas originales siguen siendo obligatorias.
- Telemetria de tiempo total, validacion, adaptador y proceso CLI, y metricas de peticiones HTTP/cache/mapas en informe final.
- ACP se investigo pero no se activa como transporte persistente de inferencia: no se ha comprobado equivalencia de seguridad, identidad/revocacion, contabilidad por turno, cancelacion y salida estructurada. El descubrimiento de catalogo ACP que ya existia se conserva. No se fuerza una dependencia o migracion de proveedor.

## Evidencia de rendimiento de herramientas

Fuente: v3-tools-real.json. Mismo repositorio publico y commit fijado; tres rangos disjuntos de src/App.jsx, igualdad de los fragmentos comprobada. Antes: tres solicitudes, 1,547 s. Despues: una solicitud, 0,235 s. Reduccion de solicitudes 66,7%, de tiempo 84,8% en esta prueba puntual. Mapa real: 20 rutas y 32 simbolos; relectura del fragmento localizado coincidente. No generalizar latencia de una muestra de red a todos los repositorios ni a toda la etapa.

## Comparacion desde cero, IA real + GitHub real

Mismo gestor de tareas con ocho criterios confirmados, Codex gpt-6-sol, 60.000 tokens estimados como presupuesto y 360 s como plazo experimental por corrida. No son topes del producto. Sin reanudaciones. La eleccion autonoma de fuentes y operaciones no esta fijada; las dos ejecuciones tienen carga distinta.

| Metrica | Referencia | V3 |
| --- | ---: | ---: |
| Estado | Plazo experimental alcanzado | Etapa 2 completada con evidencia |
| Investigacion de pared (s) | 360,06 (censurada) | 313,41 |
| Intentos IA | 15 | 14 |
| Respuestas utilizables | 14 | 14 |
| Tokens estimados registrados | 13.128 | 13.952 |
| Tiempo IA acumulado (s) | 344,077 | 307,734 |
| Tiempo herramientas (s) | 15,111 | 4,595 |
| Tiempo validacion (s) | 70,173 | 70,031 |
| Tiempo proceso CLI (s) | 238,374 | 222,798 |
| Tiempo adaptador (s, incluye proceso) | 273,810 | 237,671 |
| Repositorios unicos | 54 | 63 |
| Clasificados pertinentes | 2 | 2 |
| Archivos inspeccionados | 11 | 12 |
| Referencias de lectura | 20 | 21 |
| Operaciones de herramientas GitHub | 35 | 25 |
| Peticiones HTTP instrumentadas | no medido | 22 |
| Aciertos cache local de datos | no medido | 5 |
| Mapas | no disponible | 3 |
| Presupuesto agotado | no | no |

La v3 completo antes de que expirara el plazo de la referencia, con 46,65 s de diferencia respecto al punto de corte; no es un porcentaje de aceleracion de dos etapas completas equivalentes. Los tiempos de las herramientas descendieron 69,6% en estas dos ejecuciones de cargas distintas. El consumo utilizable registrado aumento 824 tokens frente a la corrida incompleta, no se demuestra reduccion de consumo. El objetivo aspiracional de 3-5 min, 8-12 llamadas y -50% tokens no se certifica. No se han medido computo puro del modelo ni facturacion exacta, y llamadas interrumpidas pueden consumir cuota no registrada en los totales utilizables.

El tiempo de preparacion adicional del adaptador (adaptador menos proceso) fue 35,436 s frente a 14,873 s. Son mediciones observadas, no prueba de que toda la diferencia provenga de la eliminacion de catalogo duplicado. La validacion del modelo/identidad conserva un coste significativo: no se suprima para cumplir objetivos de velocidad.

La etapa 2 entrego 63 candidatos al limite interceptado. Dos fuentes pertinentes: Nirmalkoswatta/Todo-app y zaidmukaddam/vif, commits fijados y 13 referencias citadas. Relectura independiente de src/App.tsx, lineas 1-91 del primer repositorio, coincidio. Seis de ocho criterios con indicios estaticos clasificados. Quedan sin confirmacion creacion con descripcion opcional y titulo obligatorio e interfaz en espanol. No se verifico funcionamiento, compilacion, licencia integral ni seguridad del repositorio en esta etapa. La corrida reanudada anterior de 846,689 s IA+herramientas y 35.174 tokens no constituye una referencia equivalente desde cero.

## QA

15 de 15 scripts finalmente satisfactorios: v3, canal, lotes, investigador autonomo, credenciales, modelos, Antigravity, ACP catalogo, cache/exactitud catalogo, errores CLI, entrevista, store atomico, informe y SPARI/trasplante. La primera prueba de navegador de informe agoto 7 s de espera en carga Vite; se ajusto la navegacion a DOM disponible con 20 s de plazo, sin quitar las comprobaciones de API, botones, detalle, descarga, autorizacion y no desbordamiento. Retests en escritorio 1440x900 y movil 390x844 pasaron. Ver v3-regressions.json. Pruebas con respuestas controladas del manager: cuatro adaptadores registrados, mismo esquema, no fallback y bloqueo por cambio de revision. No equivalen a cuatro motores reales.

La auditoria de ruedas Tree-sitter comprobo origen PyPI, hashes, licencias MIT y OSV sin avisos devueltos para las versiones elegidas; no es auditoria exhaustiva de binarios. Se mantiene la opcion de trabajar sin esos paquetes.

## Multimotor y dictamen

Resultado nativo y disponibilidad en v3-multimotor.json. Antigravity instalado, cuenta nativa verificada y modelo configurado gemini-4-hydrogen-high confirmado; la prueba de una sola decision estructurada se interrumpio con IAConexionInterrumpida a los 48,078 s, sin respuesta utilizable registrada. No se ha aislado la causa exacta ni se garantiza que no haya consumido cuota. No se reintenta a ciegas, no se abre login, no se habilitan creditos adicionales ni se cambia el modelo. El arnes ahora conserva diagnostico saneado y fases de tiempo en futuras pruebas. Cursor y Gemini CLI no disponibles; Claude CLI instalado pero no registrado en OpenMeld. La prueba real de compatibilidad Antigravity queda pendiente. El contrato comun y las herramientas son agnosticos; solo la corrida completa con Codex queda comprobada de forma real. No se certifica inferencia persistente de ningun motor, ni Claude CLI (no registrado), ni otros motores no disponibles/autorizados en esta maquina. Se preservan sus vias existentes, sin login nuevo ni sustitucion automatica.

Estado: nucleo v3 implementado y cierre de etapa 2 demostrado en un piloto. Repetibilidad, certificacion real de otros motores y calificacion de transporte persistente pendientes. ALPHA, no certificacion integral ni publicacion. Evidencia principal: stage2-v3-baseline.json, stage2-v3-optimized.json, v3-tools-real.json, v3-parser-dependencies.json, v3-regressions.json; ADR-0031.
