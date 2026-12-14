# ADR-0025 — Primer entorno multiservicio y libertad de implementación

Estado: experimental; infraestructura y CRUD comprobados con fixture, entrega integral pendiente.

## Decisión
Los agentes deciden arquitectura, archivos y dependencias dentro del proyecto confirmado. No se añaden roles ni pasos. La edición V2 admite código y documentación en rutas relativas no reservadas, incluyendo backend y migraciones, sin exigir src/ ni Vite para fuentes de consulta. Se conservan referencias, permisos de alcance, revisión, checkpoints y pruebas protegidas.

El primer perfil ejecutable node-postgres-v1 permite al planificador declarar entrada Node, dependencias npm exactas y una comprobación CRUD con datos ficticios. El motor genera Compose, fija las imágenes oficiales locales por ID y digest, resuelve lock npm sin scripts de instalación, conserva auditorías y licencias. El servidor y PostgreSQL usan red interna; el proxy confiable publica únicamente localhost. Credenciales aleatorias y volúmenes separados para prueba y uso. No se monta el socket Docker ni el árbol del usuario; no hay shell arbitrario, contenedores privilegiados ni acceso externo para el backend. El navegador QA puede escribir exclusivamente en la ruta CRUD aprobada del entorno de prueba. No se aprueban requisitos técnicos adicionales solo por ver una página.

La entrega prevista contiene código, lock, Dockerfile.openmeld, compose.openmeld.yaml, plantilla de entorno sin credenciales reales y documentación. No se afirma que la reconstrucción portable haya pasado todavía.

## Evidencia
- test_runtime_multiservicio.py exit 0: Docker Compose real, CRUD HTTP con PostgreSQL, persistencia tras recreación, Chromium, datos de prueba separados y volumen de usuario preservado.
- Regresiones orquestacion_multirepo, construccion_autonoma, entrevista_natural, guarddog_etapa4, entrega_portable y tester_e2e superadas; build frontend correcto.
- test_entrega_multiservicio_docker.py: intentos bloqueados por falta de aviso de licencia en paquetes instalados pg-types y postgres@3.4.7; este último no incluye archivo de licencia en el tarball publicado. No se desactiva el inventario ni se inventan avisos. Se añadió Unlicense al inventario, coherente con el filtro permisivo existente, pero se sigue exigiendo evidencia de aviso.
- No se ejecutaron llamadas de IA real ni se usaron credenciales externas.

## Pendiente
Resolver procedencia verificable de avisos de dependencias ausentes y probar entrega V2 completa y reconstrucción exportada. La cobertura inicial sigue siendo Node/npm + PostgreSQL; no hay aún soporte verificable para Python/FastAPI, MySQL, MongoDB, stacks arbitrarios, identidad, ORM, Swagger o proveedores de IA externos dentro del producto. El planificador debe distinguir requisitos de capacidades disponibles. No presentar el perfil experimental como soporte universal.
