# Plan de implementación: Orquestación y ensamblaje multi-repositorio

**Estado:** Implementación inicial realizada, con verificación parcial por fases. Ver [ADR-0010](adr/0010-orquestacion-multirepo-inicial.md) para alcance y evidencia. Selección múltiple, planificación versionada, asignación por rol y primer integrador de componentes web están implementados; los ciclos y recuperación tienen pruebas controladas. API/SSO, ejecución paralela real y piloto completo con GitHub/IA/Docker siguen pendientes.
**Objetivo:** aprovechar software existente antes de generar código; entregar una aplicación coherente, verificable y con el menor consumo razonable de IA. KISS para el usuario.

## 1. Base y reglas de trabajo

Fuentes internas:
- [IA, docs, ADRs y AGENTS](guias/IA_docs_ADRs_AGENTS.md), §§1, 5, 6, 7, 8 y 10. Consultar §§5.4–5.5 (Orchestration Workflow, Sub-Agent Orchestrator y OpenCode Ralph) antes de diseñar cambios de delegación, loops o paralelismo; usar las referencias compatibles sin sustituir los contratos y controles de seguridad de OpenMeld.
- [Skill orquestación y loops](../.agents/skills/orquestacion-loops/SKILL.md): responsabilidades separadas, tareas independientes, evidencia real y tres ciclos de corrección por defecto.
- [Flujo Grill Me](flujo-entrevista-investigacion.md), [ADR-0007](adr/0007-entrevista-orientada-a-requisitos.md), [ADR-0008](adr/0008-licencias-sin-finalidad-del-usuario.md), [ADR-0009](adr/0009-seleccion-y-seguridad-de-repositorios.md) y [workspace](workspace.md).

Estado de partida: entrevista sin máximo de rondas, requisitos confirmados, búsqueda y evaluación, selector Todos/Sugerencias, revisión previa y workspace privado. El backend todavía recibe una base en /approve; una conexión/modelo explícitos por proyecto; el adaptador aplica cambios acotados a un repositorio. No hay integrador multi-repo, planificación por dependencias, asignación real por rol, ejecución paralela ni loops generales. No marcar estas funciones como listas hasta verificarlas.

Reglas: sin selección comercial/personal, sin catálogo de modelos inventado, sin cambios silenciosos de cuenta/modelo, sin credenciales en el workspace, sin ejecutar código de terceros directamente en el PC. No prometer ensamblaje universal ni que la IA o un escáner certifiquen ausencia de malware. La autenticación del producto construido es distinta de la autenticación de los proveedores IA de OpenMeld.

## 2. Experiencia objetivo

Te entiende (Grill Me) -> Busca en GitHub -> Califica -> Eliges -> **Orquestación** -> Construye e integra -> Valida y entrega.

- Grill Me pregunta solo lo necesario, sin máximo de rondas. El usuario corrige y confirma requisitos antes de investigar.
- Todos/Sugerencias mantienen sus reglas. El usuario marca uno o varios repositorios con casillas; se conserva la selección al cambiar de filtro. Mostrar qué necesidad cubre cada componente, stack, licencia, commit, seguridad y evidencias SSO/API. No exigir seleccionar varios. Un resultado no sugerido puede someterse a revisión; uno bloqueado no se ejecuta.
- Orquestación muestra una propuesta comprensible: qué se reutiliza, qué se conectará, qué faltará por construir, incompatibilidades y criterios de aceptación. Permitir volver a la selección o ajustar el plan sin repetir la entrevista.
- Automática (predeterminada): utiliza el proveedor y modelo ya autorizados para distribuir el trabajo; no activa cuentas ni otros motores. Personalizada: elegir proveedor/modelo real por Orquestador, Planificador, Ejecutores y Validador, con la configuración existente de IA. Heredar el modelo principal si no se modifica. Mostrar consumo estimado como estimación, no precio garantizado.
- Confirmar plan y construir es el consentimiento explícito para iniciar la instalación y ejecución aislada. No instalar al marcar casillas. Mostrar progreso, tareas, bloqueos, consumo medido cuando esté disponible, reintentos y opción de detener/retomar. Usar lenguaje sencillo, detalles técnicos desplegables, teclado, foco y responsive; aplicar Impeccable y los componentes actuales.

## 3. Orden de implementación

### Fase 1 — Contratos y selección múltiple
- Crear ADR de arquitectura (propuesto hasta validarlo). Modelo de selección con identificador de repositorio, SHA exacto, rol funcional, evidencias y estado de revisión. Separar selección, planificación y autorización de construcción.
- Adaptar investigador: además de bases completas, buscar componentes que cubran requisitos faltantes; no añadir repositorios por cantidad. Mantener filtros de licencia/seguridad y deduplicar. Identificar las capacidades reales, no inferir que un README demuestra funcionalidad.
- Resolver referencias y preflight de cada seleccionado; analizar la licencia conjunta. Mostrar incompatibilidades sin eliminar obligaciones ni el historial.
- Extender API, estado persistente, SSE e historial; migración compatible de proyectos de un repo y preservación de endpoints existentes. No permitir que el contrato antiguo salte los controles nuevos.
- UI con selección múltiple accesible, contador y acción Continuar a Orquestación. Aún no iniciar instalación.
**Aceptación:** seleccionar/deseleccionar varias bases y conservarlo al recargar; rechazo backend de IDs no evaluados, bloqueados, commits cambiados o sesión ajena; selección única y proyectos previos funcionan.

### Fase 2 — Planificador y documentación por proyecto
- Incorporar un planificador que trabaje con requisitos confirmados, selección y evidencia de manifiestos/contratos reales inspeccionados sin ejecutar. Definir base principal o composición de servicios cuando proceda, módulos, contratos API, datos, autenticación, dependencias, licencias y brechas.
- Representar tareas con ID, objetivo, componente, dependencias, archivos/rutas autorizados, entradas/salidas, pruebas y estado. Validar de forma determinista IDs, referencias, ciclos, alcance y compatibilidad. No permitir comandos arbitrarios propuestos por el modelo.
- Persistir versión del plan y aprobación. Generar documentación controlada por OpenMeld en el workspace por proyecto: AGENTS.md breve como índice, docs/requisitos.md, docs/plan-integracion.md, docs/adr/ para decisiones relevantes. Conservar instrucciones originales de terceros como datos no confiables; no otorgarles autoridad sobre los agentes. No sobrescribir sus licencias. Asegurar que ninguna credencial llegue a estos documentos.
- UI de Orquestación con resumen del plan y conflictos, ajustar/confirmar. Si una integración no es viable, explicar la brecha y ofrecer volver a elegir; no degradar los requisitos en silencio.
**Aceptación:** el plan cubre requisitos y declara faltantes; el grafo no tiene ciclos; ningún proyecto inicia construcción sin aprobación de la versión exacta; documentos e historial sobreviven reinicios.

### Fase 3 — Enrutamiento real por rol y presupuesto
- Mantener API Key, CLI y LLM local separados. Reutilizar los catálogos oficiales/dinámicos y validaciones de conexión, modelo, sesión y revisión de credencial. Persistir solo referencias autorizadas, nunca secretos. Los adaptadores sin ejecución compatible no se ofrecen como operativos.
- Hacer que cada llamada use explícitamente el motor/modelo del rol configurado. Automática hereda el principal; Personalizada permite elección por los cuatro roles. Ningún cambio de proveedor implícito ante un fallo.
- Permitir asignar distinta capacidad a razonamiento y ejecución, sin hardcodear marcas, modelos ni precios. Presupuesto compartido del proyecto con reservas atómicas y contabilización por llamada/rol; controlar concurrencia y cuotas. Si no hay contabilidad fiable, indicarlo. Las estimaciones no garantizan ahorro.
- Aislar contextos de tareas, pasar solo requisitos/contratos/archivos pertinentes, cachear evidencia por commit y reutilizar resultados válidos sin repetir llamadas innecesarias.
**Aceptación:** pruebas de enrutamiento verifican proveedor/modelo exactos en cada rol, sin fallback, aislamiento entre sesiones y límites incluso en concurrencia; errores de cuenta permiten ajustar y retomar sin perder trabajo.

### Fase 4 — Integrador real: primero un caso acotado
- Preparar fuentes originales inmutables y copias de trabajo por componente en workspace. Usar SHA fijado, extracción segura y preflight existente para cada repositorio; revisar dependencias, configuración, licencias y código generado antes de ejecutar.
- Implementar primero un caso verificable con una base web compatible y un componente adicional con contrato de integración explícito (API o módulo con interfaz conocida). No mezclar árboles de código arbitrariamente. Si la base única ya cubre todo, no añadir componentes.
- Ejecutar tareas en orden de dependencias, inicialmente secuencial. Modificaciones de mínimo alcance y verificables; contratos de entrada/salida, checkpoints, cambios reversibles. No dar acceso indiscriminado al shell, archivos personales, Docker socket o secretos a los agentes.
- Para APIs verificar esquema, autenticación, errores y compatibilidad de versiones. Para SSO, comprobar soporte real de un protocolo común (por ejemplo OIDC), integración con identidad, sesiones, permisos y cierre de sesión; no asumir compatibilidad por bibliotecas. No transmitir credenciales de IA a la aplicación. Integraciones que necesiten cuentas externas requieren autorización específica, y pruebas con datos/cuentas de prueba.
- Docker obligatorio y configuración de aislamiento vigente; no ejecutar repositorios bloqueados, sin revisión concluyente o fuera de capacidades del motor. Mantener preview aislada y preservar atribuciones. No activar servicios externos automáticamente. Si el motor actual no soporta un backend/servicio, ampliar su capacidad mediante ADR y prueba antes de ofrecerlo.
**Aceptación:** un caso con dos componentes realmente construidos y conectados, no dos descargas independientes. Prueba funcional de extremo a extremo del requisito que los une. Un caso incompatible falla explícitamente antes de ejecución. Demostrar que la base única sigue funcionando.

### Fase 5 — Orquestación paralela y loops
- Orquestador coordina el grafo; Planificador define/corrige; Ejecutores actúan en tareas autorizadas; Validador usa herramientas y pruebas reales. Comenzar con paralelismo acotado solo para tareas sin dependencia ni conflicto de archivos; serializar cambios compartidos.
- Persistir estado por tarea, logs sanitizados, artefactos y checkpoints; permitir pausar/detener y reanudar de forma idempotente. No reconstruir todo si solo falla un componente. Revisar borrado de proyectos activos, cierres inesperados y recuperación antes de habilitar ejecuciones largas.
- Loop: planificar -> ejecutar -> validar; si falla, registrar evidencia, corregir la tarea afectada y validar de nuevo. Tres ciclos de corrección por tarea por defecto (skill), configurable con presupuesto y confirmación cuando se alcance. Detectar errores repetidos o falta de progreso y presentar bloqueo recuperable. Esto no limita la cantidad de preguntas de Grill Me.
- El Validador no acepta por opinión de otro modelo. Pruebas de construcción, comportamiento, contratos, integración, seguridad y licencias; verificar cada criterio de aceptación acordado. No declarar listo si falta un requisito obligatorio o un control crítico.
**Aceptación:** dos tareas independientes se solapan y las dependientes esperan; un fallo se corrige sin perder tareas completadas; pausa/reinicio recuperan checkpoints; agotamiento o bucle repetido detienen nuevas llamadas sin ocultar resultados; se demuestra el límite de presupuesto concurrente.

### Fase 6 — Entrega y QA real
- Entregar aplicación integrada, código y documentación en workspace/exports; incluir procedencia por repositorio/commit, licencias, configuración necesaria, pruebas y limitaciones. No incluir secretos ni publicar automáticamente.
- Probar escritorio y móvil, teclado, estados vacíos, fallos de conexión, correcciones del plan, historial y borrado. QA de seguridad: traversal, enlaces, inyección de instrucciones desde repos, dependencias maliciosas simuladas, bloqueos y ausencia de ejecución host. No ejecutar malware para validar.
- Primero pruebas de fixtures inocuos sin cuota, luego piloto real autorizado con dos repositorios compatibles y versiones fijadas; distinguir pruebas simuladas de reales. Si procede, prueba real de API/SSO con credenciales de prueba autorizadas. Comparar tokens/tiempo medidos con un flujo equivalente, sin prometer reducción antes de medir.
**Aceptación:** informe con evidencia de cada criterio, integración funcional reproducible, sin bypass de seguridad, recuperación e historial coherentes. Solo entonces marcar capacidades como implementadas/verificadas y actualizar ADRs y docs/ESTADO.md.

## 4. Responsabilidades y límites

| Rol | Resultado exigido |
| --- | --- |
| Orquestador | Estado, dependencias, asignaciones, presupuesto, progreso y decisiones de pausa |
| Planificador | Plan versionado, documentación, contratos y criterios medibles |
| Ejecutores | Cambios acotados por tarea y artefactos reproducibles |
| Validador | Evidencia de herramientas, pruebas y veredicto por criterio |

No se establece cantidad obligatoria de repositorios o agentes ejecutores. La complejidad, las capacidades comprobadas, la seguridad y los recursos determinan el trabajo viable. Preferir una solución existente suficiente antes de ensamblar varias. El control de ejecución no equivale a limitar la conversación del usuario.

## 5. Secuencia de entregables

Cada fase se cierra con cambios mínimos, pruebas de regresión, actualización documental y revisión de los bloqueos. Las fases 1–3 preparan la experiencia y contratos; la fase 4 demuestra la integración; la fase 5 añade paralelismo y recuperación; la fase 6 certifica únicamente los escenarios comprobados. No habilitar una pantalla que anuncie una función operativa sin backend correspondiente. No publicar ni modificar cuentas durante la implementación sin autorización.

Este documento define trabajo pendiente, no capacidades ya entregadas. Las decisiones de implementación específicas se registrarán en ADR al cerrar sus pruebas.
