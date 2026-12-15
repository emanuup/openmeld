# ADR-0042 — Autonomía de dependencias y QA de artefactos

Fecha: 2026-12-15. Estado: implementado parcialmente y probado en los alcances detallados. Continúa ADR-0040 y ADR-0041. No supone certificación universal ni cierre de las ocho etapas.

## Decisiones

- Se mantiene el núcleo de mini-SWE-agent V2 y Tester V4, la selección humana de repositorios y los contratos ya aprobados. No se introduce un constructor nuevo por lenguaje.
- La política de aprovisionamiento admite opt-in `licencias_dinamicas` sin PURLs predeterminados, limitado a las declaraciones, comandos de resolución, registros y licencias permisivas aprobados. Las identidades nuevas se obtienen de resolución nativa, se comprueban de forma independiente y se auditan antes de reutilizar. Los contratos con avisos fijos mantienen su representación previa.
- El lector `runtime_dependency_evidence.py` vincula los archivos de una rueda Python instalada a su METADATA y RECORD, verificando identidad, hashes, pertenencia y avisos. Archivos ajenos o modificados, identidades ambiguas y evidencia desconocida bloquean la aprobación. El formato actual es wheel instalada; se requiere ampliar evidencia a otros ecosistemas.
- El tester puede verificar archivos generados por el comando aprobado: rutas relativas exactas, contenido UTF-8 o SHA-256 esperado, sin archivos extra. El runtime crea la carpeta temporal aislada `/openmeld-output`; no acepta un montaje arbitrario propuesto por el agente. Antivirus y comprobación independiente después de la ejecución; el código de salida 0 no basta para aprobar. Se preserva el formato de los criterios anteriores.
- El trazador conserva su carácter de navegación, ahora incluye imports Java e includes C/C++; macros, classpath, includes ambiguos y símbolos implícitos siguen requiriendo herramientas nativas y evidencia posterior. No se bloquea un proyecto por no pertenecer a estos lenguajes.
- Se admite miembro exacto de licencia dentro de un JAR con PURL Maven verificado, lectura ZIP acotada sin extracción ni ejecución, identidad única de pom.properties y comprobación de inventario independiente. Se excluye únicamente el propio proyecto Maven verificado de las identidades de dependencias, no de los hallazgos del escáner.
- El tiempo de escaneo de una imagen puede ajustarse al timeout explícito aprobado del servicio, sin modificar los umbrales ni desactivar controles.
- El frontend de revisión muestra registros, licencias dinámicas, declaraciones, comandos y recursos aprobables, imágenes y criterios de archivos/salida. La aprobación sigue siendo humana.

## Evidencia ejecutada

Job 25 exit 0: Docker real, 12 controles, generación de CSV y cuatro bytes binarios, rechazo de expectativa incorrecta aun con exit 0, reconstrucción y ejecución independientes desde ZIP. Informe `qa/reports/qa-artifacts-616c0521daa530d8.json`.

Job 26 exit 0: V2 controlado, manifiesto inicialmente vacío y política sellada sin PURL fijo; descubrimiento y resolución nativa pip de colorama 0.4.6, 13 controles reales, licencia BSD-3-Clause asociada a los archivos instalados, caché reutilizada sin descarga, rechazo de evidencia alterada/no asociada, ZIP reconstruido con volumen nuevo. Informe `qa/reports/qa-dynamic-deps-321468f24dc009c3.json`. No es un piloto público nuevo con IA real.

Regresiones de constructor V2 (Docker real, no root, sin red/secretos/socket, montaje de fuente de solo lectura y escrituras desechables), planificador, trasplante, política, Tester E2E, esquemas de archivos, navegación C/C++ y Java y lectura JAR superadas. Frontend compilado.

Ensayos Maven: primer bloqueo por identidad raíz del proyecto reportada por Trivy, corregido mediante GAV exacto de POM. Descarga real del JAR conseguida. Los checksums SHA-256/SHA-512 del publicador consultados devolvieron 404; el fixture resuelve un lock SHA-256 de primera descarga TLS y exige igualdad en la segunda. Esto no constituye firma o checksum del publicador. El job 31 no aprobó el inventario de instalación; no se ejecutó código Java ni se publicó caché aprobada. No se ejecutan imágenes con vulnerabilidades altas/críticas ni se declara la auditoría completa si falta evidencia.

Job 32 exit 1: la repeticion con el nombre canonico del JAR mostro PURL correcto en la fuente y cero PURLs en el inventario de la cache. Se conserva el bloqueo; no se sustituyo el resultado independiente por la metadata del propio JAR.

## Estado y límites

Los 18 artefactos e informes anteriores de la línea base conservan tamaño y SHA-256. HEAD permanece en 33c94e8d17d25f5036b0915a1faa957d27c44a96. No hay IA pagada nueva, commit, push ni despliegue.

Etapa 1 completa; etapas 2–7 parciales; etapa 8 pendiente. Quedan preparación segura de toolchains e imágenes personalizadas, otros formatos de evidencia de dependencias y obligaciones de licencia, trasplante real con compilación y activos donantes binarios, GUI/GPU/runners según capacidad, cuotas de almacenamiento, pruebas nativas semánticas adicionales, compilación con dependencias externas en Java/C++/.NET y seis casos transversales. No se marca como realizada ninguna prueba no ejecutada. Informe de estado: `qa/reports/libertad-tecnologica-fase2-20261215.json`.
