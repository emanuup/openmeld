# Plan de construcción, integración nativa y entrega

**Estado:** aprobado; implementación inicial operativa y comprobada con fuentes propias. Ver [ADR-0012](adr/0012-integracion-nativa-y-entrega-local.md). No se han completado todas las aceptaciones C01–C08.
**Fecha:** 13 de diciembre de 2026.
**Ámbito:** etapas «Construye e integra» y «Lo prueba como cliente», entrega y continuidad del proyecto. Complementa [Orquestación V2](PLAN_ORQUESTACION_V2.md), [ADR-0010](adr/0010-orquestacion-multirepo-inicial.md) y [ADR-0011](adr/0011-orquestacion-v2-historias-revision.md).

## 1. Visión y criterio de producto

El usuario describe una idea, selecciona repositorios, confirma el plan y recibe una aplicación integrada que se siente nativa: una navegación, un diseño coherente, una identidad y permisos comunes cuando se requieran, y funcionalidades que cooperan de verdad. No entregar un conjunto de demos independientes, iframes pegados ni accesos separados a cada repositorio.

«Un proyecto» significa una unidad de trabajo portable con una entrada común, código fuente, configuración reproducible, servicios coordinados y datos propios. Puede contener varios módulos y tecnologías; no exige fusionar todos los paquetes en un solo proceso ni una sola base de datos.

OpenMeld se responsabiliza de descargar, instalar las dependencias, configurar, construir, iniciar, probar y corregir dentro de las capacidades autorizadas. No traslada al usuario la obligación de ejecutar npm/pip/Docker en una terminal. Solo pide decisiones necesarias: consentimiento para recursos, licencias, cuentas/credenciales externas, permisos o costes; si una capacidad no existe o no puede instalarse con seguridad, explica el bloqueo y ofrece alternativas sin simular éxito.

Entrega: enlace local real de la aplicación ejecutándose, ruta real de su carpeta editable, botón de apertura de carpeta en entorno local compatible, ZIP portable, documentación y opción de continuar en OpenMeld sin empezar de cero. Publicación externa es opcional y requiere autorización independiente. No prometer acceso remoto mediante localhost.

## 2. Punto de partida y límites (antes de implementar)

- backend/app/ensamblaje.py: contrato inicial Vite + componentes web autónomos sin dependencias runtime/imports; inserta módulos en index.html, conserva avisos/procedencia. No resuelve API/SSO ni garantiza cohesión visual.
- backend/app/validacion/motor.py y sandbox.py: instalación npm ci con scripts deshabilitados, controles previos y posteriores, auditoría, compilación y ejecución aislada. El soporte actual es Node/npm, no un supervisor de servicios persistentes.
- backend/app/orquestacion_v2.py, orquestacion.py y orquestador.py: historias con archivos existentes permitidos, roles, revisión separada, intentos y checkpoints; pruebas UI limitadas y corrección acotada. No se permite al modelo crear libremente archivos, cambiar manifests/locks ni ejecutar comandos. La ampliación de esas capacidades requiere contratos específicos, no eliminar restricciones.
- backend/app/workspace.py: fuentes originales, copia de trabajo, previa y exportaciones privadas, separación del código de OpenMeld. frontend/src/pages/Proyecto.tsx: enlace de vista previa y ZIP cuando corresponde. No hay apertura de carpeta, arranque coordinado ni continuidad general.
- La V2 fue probada con fixtures: Vite/Chromium reales sobre dos fuentes propias y transportes externos simulados en el ciclo completo. No hay piloto GitHub + IA real + Docker confirmado. No marcar esas capacidades como existentes.

Referencias obligatorias: [.agents/references/README.md](../.agents/references/README.md), [skill orquestacion-loops](../.agents/skills/orquestacion-loops/SKILL.md), [guía IA](guias/IA_docs_ADRs_AGENTS.md), reglas modulares de seguridad, motor y frontend. Orchestration Workflow aporta delegación y alcance; Sub-Agent Orchestrator, revisión independiente; OpenCode Ralph, historias y bucles. Utilizar los cuatro roles existentes, sin instalar esos repositorios ni crear un segundo orquestador.

## 3. Arquitectura objetivo y autorización

Requisitos confirmados -> inventario técnico y legal -> plan versionado -> consentimiento -> preparación aislada -> resolución de dependencias -> integración de código/servicios -> ejecución local -> validación integral -> entrega portable.

El planificador propone contratos verificables: base, módulos, rutas y navegación, recursos, versiones de runtime, manifests/locks, dependencias, APIs (método, esquema, errores), datos (propiedad, migración), identidad/roles, pruebas de aceptación, operaciones permitidas y coste/presupuesto. El orquestador valida y delega; ejecutores realizan cambios acotados; validador revisa diff, resultados y pruebas independientes. Mantener Automática y Personalizada, proveedor/modelo autorizado por rol, sin sustituciones silenciosas. La herramienta ejecuta acciones estructuradas con validaciones, no shell libre generado por un modelo.

Contrato mínimo inicial: aplicación web Node/Vite + un servicio HTTP local Node con almacenamiento SQLite o equivalente local seleccionado explícitamente, más un módulo integrado de otro repositorio. Empezar con dos fuentes inocuas, luego tres si la evidencia lo permite. Elegir stack por requisitos y compatibilidad, no imponerlo a todos los proyectos. Un servicio adicional en otra tecnología exige adaptador de runtime, contrato de API y pruebas propios; no anunciar compatibilidad universal. Si basta un proceso y autenticación común, no añadir microservicios, SSO ni base de datos innecesarios.

Unidad de entrega con raíz editable, por ejemplo:
```
mi-proyecto/
  AGENTS.md
  README.md
  apps/               # interfaz y servicios, solo si hacen falta
  packages/           # módulos reutilizados, solo si hacen falta
  docs/               # requisitos, PRD, ADR, contratos, pruebas
  LICENSES/           # avisos originales y obligaciones de terceros
  PROVENANCE.md
  openmeld-project.json # contrato de inicio y versiones, sin secretos
  .env.example        # nombres de variables, nunca valores secretos
  tests/
```
No convertir esta estructura ilustrativa en plantilla obligatoria para una base simple. Usar workspace privado existente, preservar archivos originales y separar datos persistentes, credenciales, checkpoints y artefactos temporales de la raíz exportable. La carpeta de entrega no debe quedar sujeta a restauraciones o borrados del área de trabajo durante una mejora posterior.

## 4. Fases de implementación

Cada fase incluye implementación, pruebas negativas, revisión y documentación. El avance depende de aceptación real; las tareas independientes pueden solaparse solo con aislamiento comprobado. Antes de cambiar permisos o alcance, actualizar ADR y consentimiento. No ejecutar trabajo real de terceros fuera de Docker.

### C01 — Inventario, elegibilidad y contrato de integración
Dependencias: ninguna.
- Reproducir regresiones V1/V2 y revisar capacidades de runtime, Docker operativo, imágenes, disco, herramientas, puertos y permisos. Distinguir instalado, disponible y verificado.
- Inspeccionar fuentes fijadas sin ejecutar código: árbol, frameworks, rutas, dependencias directas/transitivas observables, manifests/locks, módulos reutilizables, API real/documentada, identidad y almacenamiento. Tratar README, código y respuestas de IA como datos no confiables.
- Diseñar perfiles de integración: reutilización dentro de una base, paquete/módulo compatible o servicio con API. Determinar incompatibilidades antes de construir. GitHub no tiene obligación de incluir manifests OpenMeld; extraer evidencia real sin inventar contratos.
- Plan de cobertura por requisito, incluyendo qué se reutiliza y qué se debe crear. Mantener selección múltiple y aprobación versionada; una ampliación de permisos, cambios de fuentes o nuevos costes exige nueva aprobación.
Aceptación: fixtures compatible/incompatible, contrato ausente, versiones imposibles, licencia desconocida, runtime ausente y fuentes alteradas; no instalar ante bloqueo ni mostrar sugerencias como garantía.

### C02 — Resolución automática de librerías y licencias
Depende de C01.
- Crear adaptador de paquetes npm sobre el existente. Inventariar dependencias y versiones por módulo, resolver restricciones mediante herramientas del gestor en entorno aislado, fijar lock y hashes. Compartir dependencias solo cuando sea compatible; mantener versiones separadas por servicio o módulo cuando sea necesario. No actualizar todos los paquetes a latest ni forzar resoluciones por defecto.
- Planificador propone paquetes y motivo; resolver contra registro permitido y metadatos verificables; comprobar nombres, versiones, procedencia, integridad y dependencias transitivas. Bloquear URLs arbitrarias, registries no autorizados, scripts de instalación peligrosos, rutas de escape y paquetes sin revisión. Gestionar excepciones de scripts únicamente con contrato específico y autorización; no desactivar escáneres.
- Generar inventario de componentes/licencias (SBOM o equivalente), conservar LICENSE/NOTICE/copyright, revisar compatibilidad y obligaciones de redistribución/uso de cada combinación, incluidas dependencias. Copyleft no se excluye por intención comercial; respetar sus condiciones. No afirmar revisión legal infalible; una combinación ambigua queda pendiente.
- Construcción reproduce exactamente el lock aprobado; verificar resultado antes de ejecutar scripts. Descargar herramientas/runtime aprobados dentro del entorno aislado, sin instalación global silenciosa ni privilegios elevados. Si Docker/virtualización no están disponibles y requieren acción del SO, mostrar requisito explícito o alternativa aislada comprobada, nunca ejecutar terceros directamente en host.
Aceptación: resolver dos módulos con dependencias compatibles, conflicto bloqueado o aislado, lock reproducible, descarga real de paquetes permitidos, dependencia vulnerable/paquete no permitido/licencia incompatible bloqueados, sin terminal del usuario ni cambios globales.

### C03 — Integrador de código y experiencia nativa
Depende de C01 y C02.
- Extender el contrato de cambios V2 a operaciones tipadas de creación/edición de archivos dentro de rutas autorizadas, con tamaño y cantidad limitados, diff, hash de entrada y revisión antes de aplicar; cambios de manifests solo por C02. Prohibir modificación de herramientas de seguridad, credenciales, rutas de terceros no aprobadas y comandos libres.
- Adaptar módulos a una única interfaz: navegación y rutas coordinadas, layout común, identidad visual, formularios, estados vacíos/error/carga, accesibilidad y responsive. Reutilizar la UI de la base y adaptar lo necesario; no copiar diseños completos si basta integrar funcionalidades.
- Conectar funcionalidades mediante imports/adaptadores o contratos HTTP tipados. No usar iframes para fingir cohesión ni limitarse a montar componentes. Preservar procedencia, obligaciones de licencias y pruebas originales.
- Escribir cambios en staging, revisión por validador, checkpoint atómico. Invalida y vuelve a probar cualquier historia dependiente afectada por una corrección.
Aceptación: dos fuentes distintas cooperan en una misma navegación y flujo de datos; cambio en módulo A se refleja en B, sin cambiar de aplicación ni repetir login; pruebas de colisión de rutas, imports, dependencias y accesibilidad. Capturas reales escritorio/móvil, sin datos ficticios presentados como funcionales.

### C04 — APIs, datos e identidad común
Depende de C01–C03; preparar contratos/pruebas antes de completar la integración.
- Adoptar un contrato HTTP local explícito: métodos y rutas permitidos, esquemas de petición/respuesta, errores, límites, validación de entrada, autorización del servidor, timeouts y tratamiento de servicio caído. Enlazar por gateway/origen único; no abrir servicios internos al navegador o red pública.
- Definir modelo de datos y dueño de cada registro. Crear almacenamiento local persistente y migraciones idempotentes/versionadas; inicialización de ejemplo claramente marcada, backup/rollback antes de migrar datos reales. Nunca compartir tablas arbitrariamente entre sistemas incompatibles. Pruebas de persistencia tras reinicio y aislamiento de proyectos.
- Si los módulos comparten backend, una autenticación y RBAC centralizados. Si existen servicios independientes con identidades compatibles, integrar SSO mediante un proveedor y librerías verificadas (preferir OIDC estándar cuando proceda); validar emisor, audiencia, firma, expiración, state/nonce, sesión/logout y autorización en cada servicio. No compartir contraseñas, fabricar tokens, confiar en headers de cliente ni implementar criptografía propia.
- Diferenciar credenciales del proyecto generado de las cuentas IA de OpenMeld. Configurar secretos fuera del código, exportación, logs y prompts; solicitar consentimiento/credenciales solo para servicios externos necesarios. Para el piloto local usar identidad y datos de prueba aislados, no cuentas reales ni servicios pagos. SSO no es obligatorio si una sola autenticación resuelve el requisito.
Aceptación: interfaz crea/lee/modifica datos reales mediante API, módulo consumidor refleja cambio, reinicio conserva datos, usuario autorizado accede, otro rol recibe rechazo efectivo del backend, sesión expirada y logout invalidan acceso, caída de servicio produce error útil. Si se afirma SSO, probar inicio único entre servicios independientes, token inválido y acceso cruzado prohibido; no sustituir pruebas por textos visibles.

### C05 — Supervisor de construcción y arranque automático
Depende de C02–C04.
- Reutilizar sandbox y workspace. Añadir supervisor de runtimes con operaciones tipadas preparar/iniciar/comprobar/detener/reiniciar, límite de recursos/tiempo y logs acotados. Builds y servicios se ejecutan aislados, sin montar socket Docker, carpeta de credenciales ni repositorio OpenMeld. Red de construcción restringida; red runtime privada y exposición loopback únicamente por gateway; bloquear acceso a host/red externa por defecto. Fijar imágenes/versiones verificables.
- Gestionar servicios dependientes y healthchecks reales: datos/migraciones -> API -> frontend/gateway. Reservar puertos sin colisión, no exponer interfaces admin privadas, no entregar URL antes de que los servicios y pruebas estén disponibles. Resolver reintentos y rollback, detener solo procesos/contenedores propios etiquetados. Persistir identidad de runtime y recuperar/reconciliar después de reiniciar OpenMeld.
- Inicio y parada desde interfaz, no terminal. Distinguir ejecución local, detenida, recuperable, bloqueada. No iniciar automáticamente proyectos antiguos ni consumir recursos cuando no se pide. La aplicación debe poder reiniciarse sin regenerar el código ni perder datos.
Aceptación: arranque real con servicios cooperando, puerto ocupado, servicio caído, timeout, pausa, stop/start, reinicio del supervisor, persistencia de datos, dos proyectos aislados, sin procesos huérfanos ni exposición pública. No pasar de fase si solo hay build estático.

### C06 — «Lo prueba como cliente»: QA funcional y loops
Depende de C03–C05.
- Convertir historias aprobadas en pruebas de contratos, datos, permisos, UI e interacción completa. Mantener pruebas convencionales y Playwright; no confiar en el veredicto narrado por IA. Pruebas tipadas, verificadores confiables y casos negativos; no ejecutar scripts de pruebas arbitrarios fuera del aislamiento.
- Recorrer funciones reales del producto: acción UI -> API -> persistencia -> lectura desde otro módulo; errores, permisos, recarga y reinicio. Probar visualmente cohesión y accesibilidad. Si aplica SSO, prueba específica de identidad entre servicios. Validar rutas y dependencias, seguridad y obligaciones de licencia antes de aprobar.
- Usar roles y Ralph Loop de V2: asignar fallo a historia y alcance autorizados, revisar corrección, volver a ejecutar pruebas de afectados y conjunto final, persistir intentos/huellas/consumo. No aumentar presupuesto, instalar nuevos paquetes ni cambiar motor sin aprobación cuando altere plan. Detener por repetición, límite, inseguridad o incompatibilidad. No ajustar pruebas para ocultar fallos.
- Ejemplo de referencia (no requisito fijo): panel de viajes cambia precio/destino en BD, chatbot consulta API y refleja precio actualizado sin inventarlo; probar rol visitante frente a administrador y servicio caído. Usar proveedor chatbot autorizado únicamente en piloto consentido; fixture determinista no demuestra IA real.
Aceptación: fallo funcional inducido y corregido con evidencia, prueba negativa rechazada, regresión detectada, reinicio sin pérdida y veredicto por cada criterio. La entrega definitiva exige que todas las pruebas obligatorias y controles pasen; revisión parcial puede mostrar previa segura, claramente etiquetada.

### C07 — Entrega portable, carpeta y libertad de continuidad
Depende de C05 y C06.
- Publicar snapshot de código fuente revisado en carpeta editable propia del proyecto, no carpeta de cuarentena ni build mutado. Conservar documentación AGENTS, PRD, ADRs, contratos API/datos, inventario/licencias, procedencia y pruebas. Incluir manifest de arranque reproducible y configuración de ejemplo; excluir secretos, cachés, node_modules, credenciales, datos de clientes y registros sensibles. Si se ofrece exportación de datos, será separada y explícita.
- Entregar enlace local a gateway activo, botón Abrir mi aplicación, estado de salud y Reiniciar/Detener cuando proceda. No hacer pasar una preview estática por servicio completo. Mostrar URL real y copiarla. El enlace local no es público; publicación externa es otro paso y requiere aprobación.
- Mostrar ruta absoluta real para entorno local autorizado, botón Copiar ruta y Abrir carpeta usando integración nativa/endpoint local controlado: propietario/sesión, modo local, ruta resuelta desde PID, sin ruta arbitraria ni comandos del cliente, validar reparse/symlinks y raíz; no exponer rutas del servidor en modo web remoto. En remoto ofrecer ZIP, no file:// ficticio.
- ZIP reproducible de la entrega aprobada y checksum. Probar arranque desde una copia limpia con el manifest/gestor de OpenMeld. El usuario conserva derecho a trabajar por fuera según licencias; las futuras mejoras no deben sobrescribir sus cambios sin consentimiento.
- Continuar mejorando: nueva revisión sobre snapshot entregado y diff de cambios externos detectados, requisitos previos conservados, confirmación del nuevo alcance y rollback a última versión. No borrar carpeta del usuario al regenerar. Aclarar qué sucede si el usuario elimina un proyecto gestionado; preservar copias exportadas fuera del workspace.
Aceptación: enlace abre y ejecuta recorrido funcional real, carpeta abierta mediante acción real en Windows local y ruta copiada correcta, ZIP extraído sin secretos, otra copia arranca, cliente remoto no accede a ruta del host, otro proyecto no puede abrir carpeta ajena, nueva mejora conserva versión anterior y cambios externos autorizados.

### C08 — Interfaz final, QA del producto y piloto
Depende de C01–C07; prototipos UI pueden adelantarse.
- Mantener siete etapas, modalidad Automática predeterminada y Personalizada. «Construye e integra»: mostrar acciones reales en lenguaje humano, por ejemplo Preparando componentes / Instalando dependencias / Conectando funciones / Iniciando aplicación. «Lo prueba como cliente»: requisitos comprobados, correcciones y bloqueos. Detalles técnicos plegados; nunca porcentajes inventados.
- Pantalla final sencilla: «Tu proyecto está listo» solo si verificado, CTA Probar mi aplicación, Abrir carpeta, Copiar ruta, Descargar código y Continuar mejorando; estado y reinicio si está detenido. Si no está completo: «Vista previa para revisión», qué falta y acción Revisar plan. No sugerir comandos como solución predeterminada.
- Pruebas reales Chromium escritorio 1440×900 y móvil 390×844, teclado, contraste, recarga, estados bloqueados/pausados, ruta no disponible y permisos. Pruebas unitarias/contratos, seguridad, aislamiento, dos fuentes propias cooperando con servicios y datos; luego piloto de repos externos exactos compatibles + IA real autorizada + Docker real. No gastar cuota, conectar cuentas ni publicar sin autorización del piloto.
- Actualizar ADR nuevo, AGENTS, ESTADO, plan V2 y documentación de usuario. Registrar comandos y resultados reproducibles, separar mocks de pruebas reales. No commit/push automáticos.
Aceptación final: flujo desde selección/aprobación hasta aplicación integrada y enlace funcional, instalación sin terminal, autenticación/datos cuando necesarios, prueba por requisito, entrega de carpeta/ZIP y continuidad. Sin regresiones de entrevista, historial, conexiones, selección, licencias, seguridad ni planes previos. Si el piloto no se puede realizar, declarar límite, no «100%».

## 5. Prioridades y puertas de calidad

Primero C01–C02 (contrato, dependencias/licencias); después C03–C04 (integración funcional), C05–C06 (runtime y comprobación), C07–C08 (entrega/UX y piloto). Cada fase cierra con pruebas y revisión. No desarrollar un marketplace, clúster, sistema de identidad propio, soporte para todas las tecnologías ni hosting público por defecto. Añadir adaptadores solo por necesidades reales.

Puertas obligatorias: fuentes exactas y revisadas, licencias y dependencias compatibles, versión autorizada, sandbox activo, alcance validado, pruebas funcionales obligatorias superadas, enlace con healthcheck, carpeta/exportación reales. La disponibilidad de proveedores de IA o del runtime no implica una prueba funcional superada.

## 6. Aprobación

Este documento es un plan de trabajo. El usuario aprobó su implementación el 13 de diciembre de 2026. La evidencia posterior se registra en ADR-0012 y la tabla siguiente. No se han cambiado cuentas ni consumido IA real. Conservar los proyectos guardados, sus conversaciones y su libertad de elección.

## 7. Ejecución inicial — 13 de diciembre de 2026

| Fase | Estado comprobado |
| --- | --- |
| C01 | Perfiles explícitos, montaje, dependencias y contratos de datos inspeccionados; falta inferencia general. |
| C02 | Composición npm v3 exacta, instalación real en Docker, inventario de paquetes/avisos, bloqueo por conflicto y audit. Falta resolver rangos generales y stacks adicionales. |
| C03 | Montaje en slot y cooperación comprobada entre dos fuentes propias, no transformación universal de UI. |
| C04 | API local de registros simples y persistencia real, sin autenticación/SSO, APIs externas ni datos relacionales. |
| C05 | Runtime confiable local en Docker, healthcheck, stop/start, datos y huella; no supervisor de backends arbitrarios. |
| C06 | HTTP, esquema, origen, reinicio y Chromium reales; loops V2 conservados. Escáneres y modelos simulados en el fixture integral; falta piloto externo. |
| C07 | Snapshot editable, enlace local, ruta/abrir/copy, ZIP con manifest, checksum y documentación. Continuidad dentro de OpenMeld y portabilidad a otro equipo pendientes. |
| C08 | QA de escritorio/móvil y regresiones; piloto real con repositorios externos, IA y escáneres pendiente. |

No declarar SSO, integración arbitraria ni el plan entero completados. Consultar ADR-0012 antes de ampliar permisos o afirmar compatibilidad.
