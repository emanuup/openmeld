# ADR-0013 — Detección complementaria de paquetes maliciosos

Fecha: 2026-12-13. Estado: implementado para el perfil npm actual.

## Decisión

Mantener Defender/ClamAV, Semgrep, Trivy, npm audit y el aislamiento existente. Añadir dos controles independientes y obligatorios al preflight del repositorio fijado por commit, incluida la copia adaptada antes de npm ci.

- GuardDog 3.2.0, imagen oficial de Datadog instalada en Docker y fijada por digest: ghcr.io/datadog/guarddog@sha256:3dbc783f65f508b95222101cb2cd84d1d5f3e3675e42d6f1329bb9b8a99c8998. Escaneo estático local npm con JSON, sin scripts del objetivo, sin red, montaje de solo lectura, límites de CPU/memoria/procesos/tiempo, capacidades eliminadas y sandbox propio de GuardDog habilitado. No se monta el directorio personal, ni las claves, ni el socket Docker. El contenedor se limpia al terminar. Se escanea también el árbol de dependencias instaladas antes de lint/build/test. No equivale a análisis dinámico ni a todos los detectores de metadatos remotos. No se ejecuta --no-sandbox. La ausencia de imagen o salida inválida no es un éxito. No se instala una versión mutable automáticamente en cada análisis.
- OpenSSF Malicious Packages vía el servicio OSV https://api.osv.dev/v1/querybatch. No necesita instalar otro ejecutable ni API key, ni clonar todo el dataset. Consulta solamente nombres y versiones de paquetes npm del lockfile v2/v3, incluidas dependencias directas, transitivas, de desarrollo, opcionales y aliases con identidad de registro validada. Deduplica y usa lotes de 100, paginación acotada y timeout. Comprueba los avisos MAL; otras vulnerabilidades siguen siendo competencia de Trivy/npm audit. No envía código, rutas locales, tokens o conversación. Depende de conectividad y de cobertura/frescura de OSV. Un fallo, respuesta incompleta o identidad no comprobable queda pendiente. No se declara como un detector de malware desconocido.

No se ejecutan dependencias antes de preflight, y npm ci mantiene --ignore-scripts. El análisis posterior a instalación se realiza antes de ejecutar scripts del proyecto. Los hallazgos heurísticos requieren revisión; no son necesariamente malware confirmado. No se reducen los controles existentes. Se mantiene el máximo actual de tres candidatos analizados en Sugerencias, no se amplía la búsqueda. Si un control falla o queda pendiente, no se recomienda ni se autoriza ejecución. No cacheamos resultados aún: futuras optimizaciones deberán incluir digest, lock, imagen/reglas y caducidad de advisories.

## Fuentes

- https://github.com/DataDog/guarddog
- https://github.com/ossf/malicious-packages
- https://google.github.io/osv.dev/post-v1-querybatch/

## Pruebas y límites

backend/tests/test_cadena_suministro.py: imagen real GuardDog en Docker sin red con código propio benigno; consulta OSV real para escape-html 1.0.3 y para un aviso público MAL-2026-11709 de una versión reportada (solo metadatos, no descarga/instalación del paquete afectado). La detección heurística positiva y fallos del analizador se prueban con salidas controladas, no ejecutando malware. Agregación del preflight verificada con los tres escáneres anteriores simulados; resultado parcial o bloqueado no pasa. Las regresiones de orquestación multirepo y V2 pasan. No equivale a certificación de ausencia de malware ni a un piloto completo de repositorios externos con IA real.

En otra instalación habrá que disponer de la misma imagen oficial (docker pull por digest) y acceso a OSV; si no existen, el control queda pendiente. La integración de la provisión automática de esta imagen en el instalador distribuible aún no está verificada. No se han modificado las cuentas ni los proyectos de usuario.

## Resultado adicional de regresión real

La prueba integral existente test_construccion_entrega_docker.py quedó bloqueada por el nuevo control GuardDog antes de ejecutar build. El diagnóstico separado, con dependencias npm de prueba Vite 6.4.6 y escape-html 1.0.3 instaladas sin scripts, devolvió 36 hallazgos heurísticos, etiqueta suspicious, cero errores del analizador. No constituye malware confirmado. GuardDog 3.2.0 tiene reportes públicos de problemas de precisión en paquetes legítimos (https://github.com/DataDog/guarddog/issues/905). Se conserva el bloqueo preventivo: no se han excluido reglas, rutas ni paquetes para forzar un resultado positivo. La salida de OpenMeld ahora distingue estado y número de hallazgos. Pendiente calibrar criterios mediante revisión independiente de hallazgos y medir cobertura/rendimiento antes de certificar el flujo completo.
