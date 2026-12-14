# ADR-0026 — Motor Docker general

Estado: implementación inicial con prueba integral controlada superada, piloto real pendiente. Mantiene compatibilidad con los perfiles históricos.

## Decisión

La arquitectura ejecutable no se enumera por lenguaje o base de datos. El planificador declara servicios con imagen oficial pública Docker Hub, comandos, UID/GID no root, variables no sensibles, referencias a secretos locales generados, volúmenes, dependencias, healthchecks y un punto de entrada HTTP. El motor fija imágenes por ID y digest, aprovisiona una red privada y un proxy exclusivamente localhost, administra volúmenes de prueba y usuario separados y construye en una copia con comandos offline en contenedores desechables. No acepta Compose arbitrario, privilegios, socket Docker, rutas del anfitrión ni acceso directo a credenciales. Las imágenes públicas oficiales ausentes se pueden descargar y se fijan antes de ejecutar.

El evaluador deja de excluir por ausencia de npm build; la protección general usa inventario Trivy/PURL y OSV, antivirus y Semgrep. GuardDog sigue siendo aviso de etapa 4. La ejecución general verifica fuentes, imágenes, artefacto, healthcheck, navegador, CRUD cuando se declara y aceptación protegida. No cambia los criterios confirmados. El informe distingue imágenes elegidas y pruebas ejecutadas. La entrega incluye fuente editable, copia comprobada y compose.yaml bajo openmeld-runtime con digests, plantilla de entorno sin secretos y README. Los datos locales no se exportan.

## Evidencia

- test_runtime_docker_general.py (job 10, exit 0): Python 3.12 + Redis 7, build y HTTP en Docker real, Chromium, volumen aislado de pruebas y persistencia tras recrear el entorno de uso. El mismo motor ejecutó Node con otro puerto. Rechazó declaraciones privilegiadas, root, socket, registro externo y servicio reservado.
- test_entrega_docker_general.py (job 12, exit 0): pipeline V2 con plan aprobado de fixture, servicios Python/Redis reales, CRUD HTTP y persistencia tras reinicio, aceptación protegida, ZIP Compose y API local de runtime. Respuestas IA y escáneres controladas; no demuestra un piloto con IA real.
- test_fuentes_docker.py (job 13, exit 0): Trivy real sobre fuente sin dependencias declaradas, inventario PyPI y consulta OSV real de metadatos requests 2.32.5, 0 MAL, sin instalar ni ejecutar el paquete.
- Regresiones de planificación autónoma, GuardDog etapa 4, sugerencias seguras y calificación autónoma superadas. Compilación Python y frontend superada; git diff --check sin errores.

## Límites pendientes

La ejecución y topología son generales, pero la adquisición/instalación de dependencias nuevas sigue limitada: el build general es offline y no permite instalaciones arbitrarias ni scripts externos sin revisión. El inventario de fuentes depende de lo que los escáneres reconozcan; no garantiza cobertura universal de todos los ecosistemas. La auditoría de imágenes está conectada pero la prueba integral usó un transporte de escáner controlado. Java, PHP, MySQL, MongoDB, otros servicios y sus dependencias no fueron probados integralmente; PostgreSQL fue probado previamente en el perfil histórico (ADR-0025). No se validaron ORM, Swagger, autenticación, proveedores externos de IA ni reconstrucción del ZIP en otra PC. No se promete producción ni compatibilidad universal. No se usaron claves reales ni se hizo commit/push.
