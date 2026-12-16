# ADR-0045 — Capacidad Docker adaptativa por instalación

Fecha: 2026-12-15. Estado: implementación local con pruebas de política y admisión; alcance limitado a las capacidades realmente disponibles. Continúa ADR-0041/0043/0044.

## Decisión

La computadora de QA no es la especificación de OpenMeld. Se distingue capacidad del producto, capacidad del daemon Docker del usuario, ocupación temporal y requisitos de un proyecto concreto.

- Consultar al daemon Linux mediante docker info (CPU y memoria de su VM/motor, no asumir los totales de Windows ni los recursos del equipo de desarrollo). /api/health y el planificador reciben la capacidad configurada, presupuesto utilizable, topes explícitos del operador y GPU no comprobada. No confundir capacidad configurada con RAM libre o acceso GPU.
- Retirar techos predeterminados de 4 CPU, 8192 MiB y 1800 segundos. OPENMELD_MAX_CPUS, RAM_MIB, PIDS, SEGUNDOS y TMPFS_MIB son topes opcionales del operador. Cada servicio sigue teniendo CPU, RAM, PIDs, tmpfs y timeout positivos y finitos; no se desactivan controles. Reservar CPU y memoria para el entorno, con margen de RAM proporcional en equipos pequeños (25%, máximo 1024 MiB, mínimo 128 MiB), y 0.25 CPU de margen si solo hay una CPU.
- Durante planificación no aprobada, adaptar únicamente valores omitidos: construcción secuencial según presupuesto, ejecución considerando todos los servicios, proxy y ayudantes. Se conserva la representación de planes anteriores si sus valores normales caben. En equipos pequeños se materializan los límites ajustados en el contrato para aprobación; recursos_aux opcional controla ayudantes de dependencias y se refleja también en Compose portable. No reducir solicitudes explícitas ni cambiar criterios/plan sellado. El planificador recibe la insuficiencia concreta para reformular antes de aprobar. Capacidad de CPU y RAM es un presupuesto, no garantía de que una aplicación concreta quepa.
- Admitir operaciones respetando reservas y límites activos de OpenMeld. Si falta capacidad por ocupación temporal, esperar de forma acotada (OPENMELD_ESPERA_RECURSOS_SEG, 30 s por defecto), reconsultar y continuar cuando exista espacio. No detener otros proyectos automáticamente. Si la petición no cabe en la capacidad total, devolver diagnóstico inmediato; si una ejecución general no puede admitirse, conservar el plan y pausar en lugar de atribuirlo a un fallo del lenguaje. No se modifica una entrega verificada por cambiar de máquina.
- Mantener selección humana de repositorios, licencias, auditoría, usuario no root de aplicaciones, sin red externa de construcción/runtime, sin acceso a socket Docker, cuotas y criterios del Tester.

## Evidencia de política

test_capacidad_adaptativa.py --docker: cinco perfiles simulados 1/1 GiB, 2/2 GiB, 4/8 GiB, 16/32 GiB y 32/64 GiB. Solicitud explícita 12 CPU/24 GiB/90 min aceptada en el perfil de 32 CPU/64 GiB, rechazada en perfil pequeño; topes explícitos del operador conservados; original inmutable. Contención temporal reintenta y continúa al liberar reserva, petición imposible se rechaza inmediatamente. Motor Docker real inspeccionado y Compose portable de perfil pequeño generado con límites y aislamiento comprobados. No se ejecutó la solicitud grande en esta PC.
test_libertad_tecnologica.py --docker, test_capacidad_operativa.py --docker y test_recuperacion_operativa.py: exit 0 (regresiones de aislamiento, admisión, cuotas temporales y recuperación).

## Alcance pendiente

Los perfiles pequeños/grandes simulados verifican la política, no certifican otras computadoras físicas. El motor general adapta recursos; perfiles históricos todavía conservan sus contratos específicos. La adquisición/compilación reproducible de toolchains personalizadas, GUI y GPU requieren sus capacidades verificadas y pruebas reales; el fallo NVIDIA/WSL de una instalación no es una prohibición universal. Docker documenta el controlador BuildKit docker-container con opciones memory y cpu-quota; integrar un builder dedicado acotado y auditado sigue pendiente. No se cambian drivers, configuración WSL, Docker Desktop ni hardware del anfitrión.

Referencias técnicas oficiales: https://docs.docker.com/engine/containers/resource_constraints/ ; https://docs.docker.com/build/builders/drivers/docker-container/ ; https://docs.docker.com/desktop/features/gpu/ .

## Prueba real acotada y correccion de redes

Job 49 exit 1: el perfil simulado de Docker 2 CPU/2 GiB se materializo con limites reales en el Docker local. Resolucion, auditoria, ejecucion CLI y cache pasaron; fallo reconstruccion ZIP. Diagnostico por stderr: all predefined address pools have been fully subnetted. Se retiraron exclusivamente 20 redes QA vacias con nombres y etiquetas de proyectos propios comprobados; no se tocaron redes ajenas. El mismo ZIP qa-dynamic-deps-0a1e438a318ee44f/delivery.zip, SHA-256 85df681714bd8e2c306633f0d32a2e8f6d474f63658869e86a873e11ee6f794c, se reconstruyo desde volumen nuevo, salida 0.4.6, exit 0, sin redes propias restantes. Nueva receta portable libera redes con --profile preparar down sin --volumes antes de ejecutar; los dos QA portables activan el perfil al limpiar. Regresiones planificador y constructor V2, aislamiento real y build frontend exit 0. Este resultado no certifica una segunda PC fisica. Informe qa/reports/libertad-tecnologica-fase5-20261215.json.
