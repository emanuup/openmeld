# Plan de corrección de Orquestación V2

**Estado:** aprobado; implementación inicial de V2 realizada y comprobada con fixtures. Consultar [ADR-0011](adr/0011-orquestacion-v2-historias-revision.md) para alcance, evidencia y pendientes. No equivale a completar todas las aceptaciones T01–T07.
**Ámbito:** etapa Orquestación de OpenMeld, entre Eliges y Construye e integra, y su motor de ejecución/validación. Complementa [PLAN_ORQUESTACION_MULTIREPO](PLAN_ORQUESTACION_MULTIREPO.md) y [ADR-0010](adr/0010-orquestacion-multirepo-inicial.md); no elimina el historial de decisiones ni vuelve a implementar las funciones existentes.

## 1. Diagnóstico y referencias

El backend ya guarda selección múltiple, commits y hashes, revisión previa, roles con modelos autorizados, plan versionado, correcciones acotadas, pausa y checkpoint. El integrador inicial Vite + componente web autónomo tiene prueba real con fuentes inocuas; no equivale a integración arbitraria API/SSO.

Brechas observadas en código antes de la implementación V2:
- `backend/app/orquestacion.py:tareas` crea un grafo fijo de revisión de fuentes, adaptación, integración y validación. `preparar` llama al planificador y después al coordinador, que explica el resultado. No hay descomposición por historias/criterios con alcance de escritura propio ni decisiones del coordinador sobre tareas reales.
- `backend/app/orquestador.py:construir` ejecuta pasos secuenciales; las correcciones atacan fallos de la construcción completa. No hay scheduler por tarea ni revisión independiente de cada cambio; las firmas de fallos repetidos solo viven en memoria durante una ejecución.
- `backend/app/ia/__init__.py` asigna modelos por rol y serializa las llamadas con un candado de presupuesto. No hay reservas de consumo por tarea concurrente. Seleccionar un modelo no demuestra que su runtime permita crear subagentes nativos o ejecutar código.
- `backend/app/orquestador.py` asigna los criterios personalizados a pendiente_revision al finalizar. Una compilación y un componente visible no prueban que el producto cumpla las funcionalidades.
- `frontend/src/components/OrquestacionProyecto.tsx` ofrece automática/personalizada, ajuste, ciclos y confirmación. No muestra un plan por historias, dependencias ejecutables, revisiones ni disponibilidad de delegación por motor.

Fuentes locales fijadas a commits, con licencia y procedencia en [.agents/references/README.md](../.agents/references/README.md). Consultar las definiciones relevantes, no ejecutar sus scripts:

| Referencia | Patrón a adoptar | No copiar automáticamente |
| --- | --- | --- |
| [Orchestration Workflow](../.agents/references/orchestration-workflow/skills/orchestrate/SKILL.md), §§0–10, commit a1450acfb6ea0ed575ca80083a85507e599b6479 | Comprobar runtime y trabajadores, descomponer por propiedad, investigación, ejecución sencilla/compleja, revisión, oleadas de dependencias, aprobación de plan, briefs autocontenidos y juicio sobre evidencia. | Nombres/modelos fijados por autor, herramientas de despacho inexistentes, configuración global o comandos del repositorio. |
| [Sub-Agent Orchestrator (Codex)](../.agents/references/subagent-orchestrator-skill/codex/skills/codex-orchestrator-subagents/SKILL.md), commit 96eaeb16f19b789fd004b588858fb846cc674147 | Arquitecto/implementador/revisor, tarea acotada, TDD cuando sea viable, diff y pruebas reales, decisión approve/request_changes/block, estado durable y máximo tres rondas por defecto. | Suposición de agentes nativos ya instalados; una sola implementación activa es una política conservadora, no un requisito de paralelismo universal. |
| [OpenCode Ralph](../.agents/references/opencode-ralph/.opencode/agents/ralph.md) y [validador](../.agents/references/opencode-ralph/.opencode/agents/ralph-test.md), commit 948a2b1617916c01e82f2b2ff51d538f83f306b3 | PRD con historias, una historia por iteración, búsqueda antes de implementar, verificador separado y único por ejecución, progreso persistente, completar solo con criterios comprobados. | git add -A, commits/push automáticos, comandos/permisos amplios, modelos ajenos al catálogo autorizado y bucles sin límite operativo. |

La documentación de OpenMeld, la guía §§5.4–5.5 y el consentimiento del usuario prevalecen. Las tres referencias son complementarias, no una skill oficial común ni tres motores que deban instalarse. Adoptar los patrones en un solo motor propio KISS; no mantener tres orquestadores redundantes.

## 2. Arquitectura objetivo

Te entiende -> Busca -> Califica -> Eliges -> **Orquestación** -> Construye e integra -> Valida y entrega.

Orquestador: coordina, asigna tareas, controla presupuesto, aprobación y bloqueos; no modifica código de terceros directamente por decisión del modelo.
Planificador: lee requisitos confirmados y evidencias reales, identifica funciones existentes y faltantes, crea historias, tareas, dependencias, criterios, contratos y pruebas.
Ejecutores: trabajan solo en su tarea, con modelo autorizado, contexto acotado y rutas permitidas. Investigación es una tarea de solo lectura; ejecución sencilla o compleja es una clasificación de tarea, no nuevos agentes obligatorios.
Validador: ejecuta o interpreta controles confiables y revisa el cambio real contra su criterio; no corrige código. Si pide cambios, devuelve evidencia al orquestador, que reasigna al ejecutor.
Herramientas deterministas: controlan permisos, licencias, rutas, seguridad, Docker, pruebas, estados y entrega; ninguna respuesta del modelo puede levantar bloqueos.

Distinguir dos modos de ejecución internos: (a) llamadas estructuradas por rol de OpenMeld con herramientas controladas y (b) subagentes nativos únicamente donde el adaptador demuestre despacho, aislamiento y modelo exacto. No equipararlos en UI ni afirmar disponibilidad nativa por instalar una CLI. No cambiar motor ante un fallo. Automática hereda la autorización existente; Personalizada permite elegir por rol y, más adelante, por clase de ejecutor si aporta valor. No elegir cuentas nuevas por el usuario.

## 3. Secuencia de tareas y oleadas

Cada tarea debe tener prueba de regresión, revisión de archivos y criterios. Las dependencias descritas son obligatorias; las oleadas independientes solo se ejecutan simultáneamente si se verifica aislamiento y capacidad. Si el entorno no ofrece trabajadores independientes, hacer desarrollo secuencial y dejar esa limitación explícita. No simular delegación.

### T01 — Inventario de capacidades y diagnóstico (investigación, solo lectura)
Dependencias: ninguna.
- Reproducir en fixtures el paso Orquestación actual y registrar resultados de regresión.
- Inventariar adaptadores reales (API, CLI, local), catálogo, capacidad de herramientas, autenticación, uso de tokens, concurrencia y cancelación. Revisar bindings locales de Orchestration Workflow (Codex, Claude, Antigravity, OpenCode) según corresponda; no instalar configuraciones.
- Identificar qué requisitos de los proyectos existentes requieren integración no soportada. La captura del proyecto de viajes corresponde a entrevista detenida recuperable, no a un fallo demostrado de Orquestación.
Aceptación: matriz de capacidades con evidencia y limitaciones, sin consumo de IA real ni cambios de cuentas, y pruebas existentes identificadas.

### T02 — PRD ejecutable y contrato de tareas (planificador + ejecución compleja)
Depende: T01.
- Extender el plan persistido existente, sin crear otra base de datos: historias con ID, criterio verificable, origen en requisitos, prioridad/dependencias, cobertura y estado; tareas con rol, modelo, tipo, objetivo, archivos de lectura/escritura autorizados, artefacto esperado, pruebas, alcance y no-objetivos.
- Planificador propone el grafo a partir de requisitos/contratos observados; el backend valida esquema, referencias, ciclos, rutas, permisos, acciones soportadas y cobertura de criterios. Una función sin evidencia debe quedar pendiente o bloquear, no asumirse cubierta.
- Separar propuesta, revisión y aprobación de versión exacta. Cambiar requisitos, fuentes, asignación o alcance invalida aprobación; conservar versiones y no destruir el último plan válido ante un fallo.
- Migrar planes anteriores de manera compatible, no reescribir ni borrar entrevistas.
Aceptación: casos de ciclos, referencias falsas, rutas inseguras, requisito sin cobertura, plan obsoleto, otra sesión y recarga; ningún caso instala antes del consentimiento.

### T03 — Despacho real y presupuesto (ejecución compleja)
Depende: T02.
- Reutilizar gestor IA y catálogos actuales, fijar proveedor/modelo/autorización por cada tarea, verificar disponibilidad al despachar. Breve rationale según complejidad, sin modelos hardcodeados de las referencias.
- Brief por tarea: objetivo, criterios, entradas exactas, artefacto, límites, contexto mínimo, instrucciones de seguridad y evidencia solicitada. No cargar 120 archivos externos en todos los prompts.
- Contratos internos de tareas y despacho con resultados verificables. Primero llamadas estructuradas con alcance limitado. Si se usa subagente nativo, demostrar que la CLI permite el despacho y que respeta sandbox, identidad y modelo exacto. Bloquear funciones no disponibles; no anunciar subagentes falsos.
- Presupuesto compartido con reserva antes de cada llamada, liquidación real tras respuesta, exclusión de carreras, cuotas/concurrencia por motor, límites de tiempo y manejo de cancelación/reintentos. Si el proveedor no informa consumo fiable, mostrar no confirmado y aplicar límites conservadores. Una estimación no es coste garantizado.
Aceptación: pruebas exactas por rol/tarea, fallos sin fallback, dos llamadas concurrentes no exceden reservas, aislamiento de sesiones, evidencia del adaptador real para capacidades anunciadas.

### T04 — Scheduler y checkpoints por tarea (ejecución compleja)
Depende: T02 y T03.
- Usar grafo de dependencias de T02. Empezar secuencial, después ejecutar oleadas de tareas listas e independientes con número acotado de workers. Lecturas aisladas pueden solaparse; escrituras/lecturas conflictivas, herramientas stateful, builds sobre carpeta compartida y cambios de identidad se serializan.
- Usar copias de trabajo o cambios validados por tarea, nunca escritura concurrente indiscriminada en el mismo árbol. No fusionar resultados si cambió su entrada o existe conflicto.
- Persistir por tarea estado, intento, firmas de errores, revisión, consumo, huella de artefacto y checkpoint anterior a ejecución de código de terceros. Checkpoint atómico y recuperación tras interrupción; distinguir pausado, bloqueado, en revisión y aprobado.
- Pausa/detención segura; no comenzar tareas nuevas tras solicitud, recuperar completadas sin repetir IA innecesariamente, no borrar en ejecución.
Aceptación: dos tareas independientes se solapan realmente con timestamps, las dependientes esperan, un conflicto serializa, fallo de una rama conserva resultados válidos, reinicio recupera checkpoint y no duplica tareas/consumo. Si no se demuestra paralelismo en un runtime, sigue secuencial y se informa.

### T05 — Revisión independiente y Ralph Loop acotado (ejecución compleja + revisión)
Depende: T04.
- Iterar por historia con criterios trazables. Revisar código/diff, alcance, seguridad, pruebas y artefactos después de cada tarea relevante. Validador separado, sin permisos de modificación. Decisión estructurada aprobar/solicitar_cambios/bloquear con evidencia, no solo un resumen.
- Reasignar únicamente el fallo al ejecutor correspondiente, mejorar brief con evidencia, volver a revisar. Tres ciclos de corrección por tarea por defecto, configuración existente 0–20 con autorización del plan; preservar firmas y contador tras reinicio. Detener por error repetido, ausencia de avance, presupuesto, tiempo o incompatibilidad. Ampliar límites solo mediante nueva aprobación.
- Las pruebas de herramientas son autoridad sobre el veredicto del modelo. Fallo de seguridad no se corrige saltando escáneres. No se aprueba una historia con criterios obligatorios sin verificar; no declarar listo el proyecto si solo se compiló. Conservar previsualización como revisión parcial si es segura, no confundir con entrega completa.
Aceptación: fallo funcional reproducible, corrección acotada y prueba de éxito; revisor detecta fallo aunque ejecutor diga listo; agotamiento/reinicio no reinicia contador; ausencia de prueba obligatoria bloquea aprobación; Grill Me sigue sin máximo de preguntas.

### T06 — Experiencia Orquestación (frontend, ejecución sencilla o compleja según alcance)
Depende: contrato T02 y estados de T03–T05. Diseño/pruebas de interfaz pueden prepararse antes, integración después de estabilizar contratos.
- Mantener la ubicación actual y estética Impeccable. Automática predeterminada y Personalizada desplegable; mostrar modelo real y capacidad verificada. Nada de mostrar tres repositorios de referencia como motores elegibles.
- Resumen del plan en lenguaje humano: qué reutilizamos, qué se construye, qué queda pendiente. Desplegable de tareas, dependencias, rol/modelo, criterios, límites, incompatibilidades y revisión.
- Botón Confirmar plan y construir solo para versión vigente compatible. Mostrar pausa, reintento y recuperación, estado real de cada historia y evidencia, consumo por rol/tarea cuando exista. No mostrar barras simuladas ni verde por simple llamada IA.
- Conservar accesibilidad, móvil, historial, cambio de selección y entrevista previa.
Aceptación: navegador escritorio 1440x900 y móvil 390x844, teclado, recarga, errores, cambio de modelo, presupuesto agotado, plan obsoleto, pausa y reanudación, estado parcial vs aprobado; no overflow ni acciones falsas.

### T07 — Integración funcional y QA integral (ejecución compleja + revisión final)
Depende: T01–T06.
- Mantener el contrato web actual y demostrar no regresión. Ampliar la integración mediante contrato API local explícito, con pruebas de solicitud/respuesta, errores y datos de prueba. SSO solo cuando se compruebe protocolo compartido, identidad y permisos mediante prueba específica. No prometer soporte universal ni omitir Docker, escáneres/licencias/commit y aislamiento.
- Crear fixture inocuo con dos repositorios y una historia que requiere cooperación de ambos, no solo un componente montado. Ejecutar build, interacción y validación de criterio real. Probar fallo/incompatibilidad.
- Piloto con repositorios externos reales compatibles, versiones fijadas, IA autorizada y Docker; no consumir cuotas ni conectar cuentas sin autorización de ese piloto. Registrar qué pruebas son reales, cuáles son simuladas y cuáles faltan. Medir tokens/tiempo de una tarea equivalente antes de afirmar ahorro.
- Actualizar ADR de V2, docs/ESTADO, plan original y AGENTS.md (solo conocimiento reusable), documentar criterios y resultados. No commit/push/publicación automáticos.
Aceptación: evidencia reproducible del flujo completo hasta entrega o bloqueo justificado, revisión final independiente de los cambios y reporte por criterio. API/SSO/paralelismo solo se marcan operativos si su prueba específica pasa.

## 4. Estado durable y criterio de entrega

Reutilizar JSON del proyecto, workspace y SSE; no crear un servicio de colas o una base de datos nueva sin necesidad demostrada. El plan/PRD versionado y los registros de tareas/revisiones son la fuente de verdad. Los agentes consultan únicamente el contexto necesario. Documentación exportada con requisitos, historias, decisiones, procedencia, pruebas y limitaciones; sin credenciales ni datos internos innecesarios.

Criterio de finalización: cada historia obligatoria aprobada mediante evidencia, controles de seguridad vigentes superados, versión exacta autorizada y veredicto reproducible. Distinguir construcción disponible para revisión, validación pendiente y entrega funcional. Los resultados que no se pudieron verificar siguen pendientes.

## 5. Límites y aprobación

Este plan modifica comportamiento, permisos de ejecución y persistencia; requiere aprobación explícita antes de cambiar el motor. Priorizar T01–T05 como corrección fundamental de Orquestación, T06 como experiencia de usuario, T07 como demostración funcional. Mantener integraciones pendientes visibles. No instalar los repositorios de referencia, cambiar cuentas/configuración global, ejecutar código ajeno en host, borrar proyectos, publicar ni modificar historial Git.

La entrevista guardada permanece independiente del nuevo trabajo; se conserva y se retoma por su flujo normal. La implementación posterior se describe en ADR-0011.

## 6. Estado de ejecución (13 de diciembre de 2026)

| Tarea | Estado real |
| --- | --- |
| T01 | Diagnóstico y regresiones iniciales; sin inventario nativo completo por proveedor. |
| T02 | Historias, alcance, pruebas, PRD y versiones persistidos; dependencias secuenciales conservadoras. |
| T03 | Despacho por rol y reserva estimada serial por tarea; falta verificación nativa y liquidación exacta/concurrente. |
| T04 | Checkpoints por historia, pausa/recuperación y lecturas independientes acotadas; escritura y llamadas IA secuenciales. |
| T05 | Revisión separada y ciclos acotados ante rechazo/fallo de comprobación con alcance; validación UI limitada, sin certificación semántica universal. |
| T06 | UI V2 implementada, compilada y probada con fixtures de escritorio/móvil. |
| T07 | Vite/Chromium real con dos fuentes propias; transportes simulados en prueba integral. API/SSO y piloto GitHub/IA/Docker pendientes. |

No se ha completado el plan entero. Los controles y límites del ADR-0011 prevalecen sobre interpretaciones de funciones no verificadas.
