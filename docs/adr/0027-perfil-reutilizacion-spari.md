# ADR-0027 — Perfil experimental de reutilización SPARI

Fecha: 2026-12-14. Estado: implementado experimentalmente; pruebas controladas y regresiones locales. Pendiente de evaluación comparativa con IA real.

## Contexto

OpenMeld ya tenía un investigador, evaluador, planificador, constructor y Tester autónomos. Se adapta la metodología de SPARI, no se incorpora un buscador, instalador, agente CLI ni una segunda arquitectura. Se mantienen las ocho etapas y los permisos vigentes.

## Fuente y alcance

- Origen: https://github.com/tonnestate/SPARI
- Revisión consultada y fijada: [35c56e26e2f518678c4b98947c716449949cd5b7](https://github.com/tonnestate/SPARI/tree/35c56e26e2f518678c4b98947c716449949cd5b7).
- SKILL.md versión documentada 0.1.7 experimental. Licencia Apache-2.0.
- Se redactan instrucciones propias inspiradas en esa metodología en `backend/app/agentes/spari.py`; no se instala ni activa la skill externa, no se descargan instrucciones durante los proyectos y no se afirma implementar todo SPARI ni seguir dinámicamente main.
- No se añaden dependencias ni llamadas obligatorias a IA; se mantienen herramientas, presupuesto y conexiones existentes. Puede variar el número de acciones según las decisiones del modelo.

## Decisión

El selector en Inicio activa SPARI por defecto para nuevos proyectos creados desde la UI; se puede desactivar antes de crear. API: `NuevoProyecto.spari` (booleano, por defecto false para clientes anteriores). El proyecto persiste el perfil y, cuando está activo, la revisión de origen. Los proyectos históricos sin campo conservan el flujo anterior. Los esquemas estructurados contienen campos opcionales adicionales también para compatibilidad; el modo desactivado no exige las nuevas decisiones ni añade las instrucciones SPARI. El perfil queda asociado al proyecto, no a la configuración global.

1. Te entiende: sin cambios de reglas ni de entrevista.
2. Busca: para buscar, capacidad literal confirmada, pregunta de decisión y condición de cierre; se conserva estrategia en checkpoint. Clasificación por capacidades validadas y evidencias reales. Informe por capacidad con candidatos e indicios, no pruebas de funcionamiento. Se mantienen paginación, reanudación, límites reales GitHub y ocultación de credenciales. No se aplica límite de búsquedas. Últimas estrategias en contexto; historial completo guardado. La finalización sigue a criterio del modelo y se distinguen capacidades sin evidencia.
3. Califica: ADOPT, ADAPT, COMPOSE, REFERENCE, REJECT, BUILD y BLOCKED por capacidad/candidato. Se validan requisitos, repositorios, commits y referencias observadas; COMPOSE requiere varias fuentes y evidencia por fuente; BUILD necesita alternativas inspeccionadas y delta justificado. Una decisión no demuestra compatibilidad ni autoriza ejecución. Se conserva la puntuación orientativa y el Verificador.
4. Verificador: sin cambios de política. Las decisiones muestran estados reales de fuentes, incluso si alguna está pendiente o bloqueada.
5. Eliges: decisiones, justificaciones y enlaces a evidencias fijadas, sin sustituir selección del usuario ni aprobación.
6. Orquestación: se reevalúan decisiones con fuentes seleccionadas y sus diagnósticos; cada cobertura con fuentes exige evidencias P observadas de cada fuente; las historias con cambios requieren delta propio. El servidor materializa los detalles de evidencia y los conserva en la historia. El usuario sigue aprobando el plan; el perfil no permite agregar fuentes, dependencias o permisos sin los controles actuales.
7. Construye: instrucciones de intervención mínima y revisión por rol con delta aprobado; conserva lectura de fuentes, atribución, controles de archivos, revisión y checkpoints.
8. Lo prueba: para una corrección técnica atribuida por SPARI, el diagnóstico requiere identificador de control fallido y fragmento literal del detalle observado; sin evidencia se bloquea esa reparación. Las suites E2E protegidas, recorridos de regresión y condiciones de entrega vigentes se conservan. No se modifican pruebas para obtener aprobación.

## Verificación y límites

- `backend/tests/test_spari.py`: ciclo de investigación, calificación, planificación y ejecución con respuestas IA/GitHub y escáneres controladas. Rechaza capacidades y referencias inventadas, BUILD sin delta, fuente bloqueada, delta ausente y diagnóstico sin evidencia literal. Comprueba atribución a una fuente y ejecuta el módulo JavaScript adaptado con Node real; API FastAPI real con conexión/entrevista simuladas verifica persistencia de ambos perfiles.
- `frontend/tests/spari_smoke.py`: Chromium real a 1440x900 y 390x844 con API de fixture, selector, decisiones, enlaces y delta.
- Regresiones: investigador, evaluador, planificador, construcción autónoma, credenciales, sugerencias seguras, Tester E2E, informe, presupuesto e integración Docker. La prueba Docker usa dos fuentes de fixture y ejecución npm/build, API, persistencia, navegador y entrega reales; escáneres y modelo de fixture. No representa un piloto de SPARI con repositorios externos e IA real.
- La integración no proporciona un buscador de código nuevo, un trasplantador AST, nuevas capacidades del sandbox ni construcción desde cero sin base. No prueba que cualquier combinación de tecnologías sea posible. El modelo puede equivocarse en la pertinencia semántica; un archivo observado no equivale a una función comprobada.
- No se consumió cuota IA real ni se modificó la política de seguridad. No había endpoints locales Ollama/LM Studio accesibles durante la verificación. La superioridad de SPARI no está demostrada.

- **Prueba integral con el perfil activo:** `backend/tests/test_construccion_entrega_docker.py --spari` superada. El planificador inspecciona dos fuentes de fixture y fija referencias; el constructor adapta el evento de la base al componente seleccionado mediante delta revisado. Docker npm/build, API y persistencia, clic real en navegador, entrega ZIP y carpeta local, reinicio y control de propietario comprobados. Respuestas IA y escaneres controlados; no es una comparacion con IA real.

## Piloto A/B (pendiente)

Crear dos proyectos nuevos con los mismos requisitos confirmados, proveedor/modelo, presupuesto voluntario y condiciones de búsqueda/ejecución comparables, uno con SPARI y otro sin él. Idealmente registrar revisiones de fuentes y repetir casos. Comparar cobertura literal de requisitos, criterios E2E superados (incluidas carencias y bloqueos), calidad de evidencias y reutilización atribuida, cambios propios, llamadas/tokens y duración medida. No premiar solo cantidad de repositorios. No modificar cuotas, licencias o controles para forzar una entrega. Registrar resultado y decidir mantener, ajustar o desactivar el perfil.
