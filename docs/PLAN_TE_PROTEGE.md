# Plan — Te protege: protección ante repositorios maliciosos

**Estado:** aprobado; etapa implementada y verificada en pruebas controladas. [ADR-0014](adr/0014-etapa-te-protege.md). P04 y cierre integral P06 pendientes por bloqueo GuardDog.
**Fecha:** 13 de diciembre de 2026.
**Objetivo:** hacer visible y verificable la protección automática antes de que el usuario elija qué reutilizar. No añadir configuración ni decisiones técnicas al recorrido normal. Mantener KISS, YAGNI y la experiencia Impeccable.

## 1. Recorrido aprobado como visión

1. Te entiende — Grill Me.
2. Busca lo que ya existe — En GitHub.
3. Califica — Permisos y calidad.
4. **Te protege — Protección ante repositorios maliciosos.**
5. Eliges — Tú decides.
6. Orquestación — Plan y agentes.
7. Construye e integra — Componentes.
8. Lo prueba como cliente — Validación funcional.

«Te protege» utiliza un icono de escudo. No es otro agente de IA ni otro motor: es la etapa visible de controles deterministas ya integrados. La seguridad se ejecuta automáticamente y no existe un botón para desactivarla. La etapa posterior de validación funcional mantiene su función y un icono diferenciado.

## 2. Situación actual verificada

- En backend/app/agentes/evaluador.py, evaluar() puntúa, selecciona hasta tres candidatos elegibles, ejecuta preflight y recomienda únicamente candidatos con seguridad sin_hallazgos y stack compatible. El resto permanece en Todos.
- backend/app/orquestador.py emite actualmente eventos del Evaluador para toda esta operación; no hay eventos propios de protección. frontend/src/pages/Proyecto.tsx tiene siete pasos y referencias numéricas a sus posiciones: insertar un paso sin revisar esas referencias rompería los estados de elegir, orquestar, pausar y entregar.
- backend/app/validacion/preflight.py agrega manifiesto, antivirus, Semgrep, Trivy, GuardDog y OpenSSF. backend/app/validacion/motor.py repite la revisión sobre la copia adaptada antes de instalar, y revisa dependencias instaladas antes de scripts. No sustituir estas puertas por estados de la interfaz.
- [ADR-0009](adr/0009-seleccion-y-seguridad-de-repositorios.md) y [ADR-0013](adr/0013-deteccion-paquetes-maliciosos.md) establecen las restricciones actuales. GuardDog 3.2.0 instalado por digest, análisis local aislado; OpenSSF consulta OSV. Pruebas individuales pasaron, pero la regresión integral quedó bloqueada. Diagnóstico en fixture Vite/escape-html: 36 indicios heurísticos, clasificación suspicious, cero errores. No es prueba de infección ni garantía de falsos positivos. Resolver su precisión con evidencia antes de declarar listo el flujo.

## 3. Fases y aceptación

### P01 — Separar evaluación y protección sin duplicar trabajo
- Refactor mínimo del evaluador: calificar metadatos y pertinencia, determinar shortlist con las reglas existentes, ejecutar protección sobre los commits exactos, finalizar recomendación después de los resultados. Mantener la API/contratos existentes cuando sea posible; no crear otro orquestador ni llamadas IA para aprobar seguridad.
- Conservar máximo tres candidatos iniciales, puntuación, licencias, compatibilidad, selección múltiple y vistas Sugerencias/Todos. No ampliar la búsqueda ni cambiar criterios de recomendación.
- Emitir eventos de la fase Califica y de Protección desde operaciones efectivamente ejecutadas. Persistir estado y evidencia resumida por repositorio, commit y control. Preparar el estado de protección antes de cualquier estado de elección; publicar el resultado final y habilitar elección de forma coherente, no mediante temporizador.
- No enviar código ni resultados sensibles a los modelos, ni mostrar logs crudos al usuario.

Aceptación: eventos en orden real; no aparece Eliges mientras haya escaneos iniciales en curso. Una búsqueda sin candidatos elegibles no simula análisis. Repositorios excluidos por licencia o incompatibilidad no consumen escáneres sin necesidad.

### P02 — Estado real de cada control y recuperación
- Usar identificadores estables y resultados: en espera, analizando, sin hallazgos, requiere revisión, bloqueado/no elegible, no analizado. Distinguir hallazgos de malware reportado, heurísticas y fallo de herramienta. Los contadores proceden de las operaciones realizadas; no porcentajes ni checks inventados.
- Mostrar controles de esta etapa: Manifiesto y origen de dependencias, Antivirus (Defender o ClamAV según resultado real), Semgrep, Trivy, GuardDog y OpenSSF. npm audit y aislamiento de ejecución se muestran en construcción cuando efectivamente se ejecutan, no como pruebas ya aprobadas en Te protege.
- Reutilizar eventos/SSE y estado persistido del proyecto. Acotar datos por candidato/control; no exponer comandos, credenciales, rutas privadas ni salida cruda. Si se pierde conexión, recargar y reconstruir la vista desde evidencia guardada; no convertir un análisis interrumpido en aprobado.
- Reutilizar recuperación de errores del flujo, conservando requisitos y conversación. Si falta una herramienta o conectividad, explicar el control pendiente y permitir reintento explícito de recuperación si se necesita, no saltar controles ni iniciar un bucle indefinido. Limpiar únicamente contenedores propios.

Aceptación: pruebas de éxito, hallazgo, timeout, Docker ausente, OSV no disponible, recarga, reinicio y resultado sin candidatos. No mostrar verde sin evidencia. Los controles concluidos con resultados mixtos se describen como revisión finalizada con bloqueos, no como todos seguros.

### P03 — Puertas de selección e instalación
- Sugerencias solo incluye candidatos que cumplan todos los filtros actuales y cuyas comprobaciones obligatorias hayan concluido sin hallazgos pendientes. Todos sigue mostrando resultados reales, incluidos no analizados y excluidos, con explicación legible.
- Mantener libertad de selección múltiple. Un candidato de Todos no analizado puede marcarse únicamente para solicitar inspección dentro de la planificación existente, nunca tratarse como aprobado para instalar; mostrar esa diferencia. Candidato bloqueado no seleccionable. Ningún botón de omitir seguridad.
- Validar la autorización en backend, no solo en UI: impedir elección durante la fase de análisis; mantener verificación de sesión/propietario. Para fuentes pendientes seleccionadas desde Todos, completar revisión antes de aprobar plan o ejecutar. Si cambia el commit, el archivo, lock, reglas o evidencia deja de corresponder, repetir revisión. Conservar fijación de fuentes y bloqueo ante resultados inconclusos.
- Mantener revisión de copia adaptada y dependencias instaladas, npm ci --ignore-scripts, npm audit, aislamiento y controles existentes. No cambiar la descarga/entrega, licencias, proveedores o Grill Me.

Aceptación: API rechaza intento anticipado o candidato bloqueado; candidato pendiente jamás autoriza instalación; sin sugerencias se permite consultar Todos sin venderlo como solución segura; fuente alterada o escaneo incompleto bloquea plan/construcción.

### P04 — Precisión de GuardDog sin debilitar seguridad (puerta obligatoria)
- Reproducir el bloqueo integral y obtener evidencia mínima por paquete exacto, versión, integridad, regla y tipo de hallazgo, sin persistir fragmentos sensibles. Distinguir capacidades normales de build, reglas de amenaza, errores e indicios confirmados. Revisar si el escaneo agregado atribuye hallazgos al paquete correcto; evaluar análisis por paquete o agrupación segura solo si mejora evidencia y rendimiento.
- Contrastarlo con código fuente verificable, metadatos/advisories, documentación de reglas y revisión independiente cuando exista capacidad real de otro revisor; no inventar revisión de un agente. No descargar ni ejecutar malware real para probar. Usar fixtures inocuos de patrones y respuestas controladas, consultas públicas de avisos y paquetes legítimos fijados.
- Mantener todas las reglas, sandbox y controles. No ignorar automáticamente una regla, paquete popular o proveedor conocido; no rebajar severidades solo para pasar la regresión. Los avisos MAL y amenazas confirmadas bloquean siempre. Un hallazgo sin explicación comprobada o análisis incompleto permanece bloqueado o pendiente.
- Si se justifica tratamiento de un falso positivo, presentar decisión sustentada y cambio de política explícito para aprobación del usuario antes de aplicar: alcance mínimo por artefacto exacto (identidad/versión/integridad), regla, razón comprobable, caducidad y revocación. No usar exclusiones globales ni bypass del usuario en la UI. Si no hay evidencia suficiente, conservar bloqueo y registrar limitación; no anunciar resolución integral.
- Medir duración y cobertura del fixture legítimo, y probar errores de análisis. Cache no forma parte de esta primera versión salvo evidencia de necesidad; cualquier cache futuro debe depender de fuente exacta, lock, reglas y vigencia de avisos.

Aceptación: clasificación fiel de resultados, prueba negativa que sigue bloqueada, regresión de construcción legítima superada sin reducir controles injustificadamente o bloqueo explícitamente documentado. No declarar plan completo si el fixture sigue bloqueado.

### P05 — Interfaz «Te protege» y compatibilidad histórica
- Añadir escudo entre Califica y Eliges; conservar lenguaje humano. Reemplazar índices frágiles de pasos por identificadores estables en pasoActivo, narracion, estadoPaso y resto de navegación/porcentajes. Revisar referencias CSS y pruebas que suponían siete pasos.
- Durante la etapa, mostrar título «Protección ante repositorios maliciosos», texto «Analizamos el código antes de recomendarte repositorios», escáneres con estado real y resumen de candidatos analizados. Detalles por repositorio accesibles, plegados por defecto. No añadir pantallas obligatorias, interacción ni decisiones de configuración.
- Tras concluir, pasar automáticamente a Eliges; conservar resumen discreto accesible en Sugerencias/Todos. Mensajes: «Sin hallazgos en los controles ejecutados», «Requiere revisión», «No analizado», «Bloqueado por seguridad». No usar «100 % seguro», «sin virus garantizado» ni declarar infección por heurística. Usar icono y texto además del color.
- Para proyectos históricos sin eventos de protección, mostrar evidencia disponible sin inventar aprobación; distinguir «Sin registro de esta revisión» y exigir nueva revisión antes de futura ejecución cuando corresponda. No reescribir proyectos, entrevistas ni iniciar escaneos de proyectos antiguos al cargar la página.
- Mantener responsive y accesibilidad. 1440×900 y 390×844, teclado, lector de pantalla/aria-live moderado, sin desbordamientos. En móvil hacer el recorrido legible sin comprimir ocho pasos hasta volverlos ilegibles. Seguir estilo actual y evitar adornos innecesarios.

Aceptación: ocho etapas en orden; estados correctos desde entrevista hasta entrega, incluido error/pausa/recarga e historial. Selección no visible mientras la protección trabaja. Capturas y Chromium reales, estados mixtos y controles reales; distinguir APIs simuladas de backend real en el informe de QA.

### P06 — QA integral, documentación y cierre
- Pruebas unitarias de shortlist, agregación y eventos, integración de endpoints y UI con datos controlados; repetir pruebas multirepo, V2, entrevista, historial, entrega y cadena de suministro. Compilación frontend y backend. Ejecutar escaneo real de fixture benigno y consulta OSV de aviso público sin descargar malware. Repetir construcción Docker/Chromium con nuevos controles activos.
- Verificar resultado real de etapa desde la interfaz, incluido bloqueo, selección y enlace de entrega cuando corresponda. Piloto GitHub + IA real solo con autorización específica de uso/cuota; no asumir que la aprobación del plan autoriza gasto, publicación ni uso de proyectos existentes.
- Actualizar ADR (nueva decisión si procede), AGENTS.md, ESTADO.md y pruebas; anotar resultados, fallos, decisiones y límites. No commit/push automático, instalación global ni cambios de cuentas. Si falta una herramienta o permiso, documentarlo.

## 4. Criterio final de producto

El usuario termina Grill Me, OpenMeld busca y califica, ve cómo se protege automáticamente y después elige. El usuario no administra escáneres ni puede saltarse las puertas de seguridad. El resultado visible debe corresponder a datos reales; la seguridad complementaria reduce riesgo, no garantiza ausencia de malware. Mantener el límite actual de candidatos y los cuatro roles de orquestación. No duplicar motores, crear un agente de seguridad artificial ni incorporar nuevas dependencias por esta etapa.

**Aprobación:** el usuario autorizó la implementación. La etapa está operativa; no se ha autorizado modificar la política de seguridad para ignorar hallazgos. El bloqueo de precisión de GuardDog continúa.

## 5. Estado de ejecución

| Fase | Resultado |
| --- | --- |
| P01 | Eventos reales de Califica y Protección, mismo evaluador y shortlist. |
| P02 | Estados, evidencia persistida, reintento propietario y recuperación de interrupción probados. |
| P03 | Selección anticipada y bloqueados rechazados; pendientes para revisión, gates previos intactos. |
| P04 | Diagnóstico real de 36 indicios y 13 asociaciones paquete/regla; sin excepción ni revisión individual completa. Pendiente. |
| P05 | Ocho pasos, panel real, Chromium escritorio/móvil con fixture y página local anterior verificada. |
| P06 | Regresiones y pruebas de escáneres superadas; construcción integral bloqueada por GuardDog; piloto externo pendiente. |

Ver ADR-0014 para evidencia y límites.
