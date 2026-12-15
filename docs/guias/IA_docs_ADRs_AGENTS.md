# IA te responda bien: docs, ADRs y AGENTS.md

Apuntes de estudio sobre documentación, diseño de interfaces, orquestación de agentes y ciclos de validación con IA.

- **Título original:** IA te responda bien: docs, ADRs y AGENTS.md | Paso 1.
- **Fecha del apunte original:** lunes 7 de diciembre de 2026, 8:42 a. m.
- **Video de documentación:** [Fundamentos de documentación para IA](https://www.youtube.com/watch?v=SEdIkRLCPiU).
- **Video de orquestación:** [Cómo dejar agentes de IA trabajando por horas: orquestación y loops](https://www.youtube.com/watch?v=P0mMFwBwn6A).

## 1. Fundamentos de documentación para IA

### 1.1. Crear la carpeta del proyecto

Crea una carpeta para el proyecto en Descargas, Documentos o el Escritorio. Allí reunirás los archivos y la documentación relacionados con lo que quieres construir.

### 1.2. Grill Me: aclarar los requisitos

Grill Me es una skill (conjunto de instrucciones para orientar el trabajo de la IA) mencionada en los apuntes junto a Matt Pocock.

Su propósito es que la IA te haga preguntas sobre el proyecto antes de implementar. Así puedes aclarar lo que quieres construir y reducir las suposiciones sobre detalles que todavía no has definido.

**Enlace guardado en el apunte:** [Repositorio de Matt Pocock: prototype](https://github.com/mattpocock/skills/tree/6fd947921b935b7e1e69293a200400f0fdd5c15f/skills/engineering/prototype).

Nota: el enlace original aparece bajo el título Grill Me, pero su ruta termina en `prototype`. Se conserva tal como estaba; no se ha verificado su correspondencia con la skill.

### 1.3. Carpeta docs: organizar el conocimiento del proyecto

La carpeta `docs/` reúne archivos Markdown (`.md`) con la documentación técnica y la descripción de las reglas de negocio del proyecto.

Sirve como referencia para comprender qué se quiere construir y cómo debe funcionar.

**Enlace del apunte:** [Repositorio de Matt Pocock: grill-with-docs](https://github.com/mattpocock/skills/tree/6fd947921b935b7e1e69293a200400f0fdd5c15f/skills/engineering/grill-with-docs).

### 1.4. ADRs: registrar decisiones de arquitectura

Un ADR (Architecture Decision Record) es un registro de una decisión de arquitectura. Documenta qué se decidió y la razón de esa decisión.

La documentación del proyecto y los ADRs permiten conservar las decisiones para que los agentes tengan una referencia común al trabajar.

### 1.5. AGENTS.md: orientar al agente

El archivo `AGENTS.md` funciona como índice o mapa principal del proyecto. Orienta a la IA para encontrar la información que necesita sin concentrar toda la documentación en un solo lugar.

El apunte recomienda que sea breve, con menos de 200 líneas. Esta cifra es una recomendación de los apuntes, no un límite técnico universal.

## 2. Inspiración para el diseño de interfaces

Antes de diseñar, busca referencias para definir el estilo visual y los patrones de interacción que quieres utilizar.

### 2.1. Mobbin

- **Enlace:** [mobbin.com](https://mobbin.com/).
- **Descripción:** biblioteca de interfaces y flujos reales de aplicaciones móviles y web. Permite analizar patrones de navegación, formularios, componentes y experiencias de usuario de productos existentes.
- **Fuerte:** inspiración basada en interfaces reales y patrones de diseño UX/UI.

### 2.2. Pinterest

- **Enlace:** [pinterest.com](https://www.pinterest.com/).
- **Descripción:** plataforma de descubrimiento visual para explorar y organizar referencias mediante tableros. Los apuntes mencionan estilos como minimalismo, neobrutalismo, glassmorphism y sketch.
- **Fuerte:** inspiración visual, tendencias estéticas, paletas de colores y estilos gráficos.

### 2.3. Behance

- **Enlace:** [behance.net](https://www.behance.net/).
- **Descripción:** comunidad creativa de Adobe donde profesionales publican proyectos completos de diseño UI/UX, branding, identidad corporativa y productos digitales.
- **Fuerte:** proyectos completos, identidad visual y estudios de caso.

### 2.4. Dribbble

- **Enlace:** [dribbble.com](https://dribbble.com/).
- **Descripción:** plataforma de muestras de diseño digital, interfaces, dashboards, componentes, aplicaciones móviles, animaciones y páginas web.
- **Fuerte:** interfaces modernas, dashboards y componentes visuales.

## 3. Cuatro pasos antes de desarrollar

1. **Buscar inspiración:** identifica referencias visuales en las plataformas anteriores.
2. **Reunir las referencias:** guarda en un archivo los ejemplos y el diseño que esperas conseguir.
3. **Estandarizar los componentes:** mantén una apariencia coherente entre los elementos de la interfaz.
4. **Planificar la construcción:** define lo que quieres construir antes de programar.

**Objetivo:** evitar improvisaciones y conseguir un diseño profesional y consistente.

## 4. Flujo de trabajo para diseñar UI con IA

UI significa interfaz de usuario. Este flujo organiza el trabajo desde las referencias hasta la implementación.

1. **Busca referencias visuales:** define el estilo que quieres conseguir a partir de las plataformas mencionadas.
2. **Define el diseño:** comparte capturas y enlaces con la IA. Utiliza Grill Me (skill de preguntas para aclarar requisitos) para reducir las suposiciones.
3. **Estandariza los componentes:** utiliza `shadcn/ui`, descrito en los apuntes como una biblioteca de componentes de interfaz personalizables y accesibles, como botones, formularios y tarjetas.
4. **Mejora la calidad visual:** los apuntes mencionan Better UI (mejora de interfaces), No AI Slop (evitar diseños genéricos) e Impeccable (refinamiento visual) como skills de apoyo.
5. **Documenta el diseño:** genera `diseño.md` (especificaciones), un ADR (decisiones de arquitectura) y una guía visual con colores, tipografías, componentes y estilos.
6. **Crea un prototipo:** utiliza un artefacto (vista previa del diseño) para revisar detalles, realizar ajustes y comprobar el diseño responsive (adaptación a distintos tamaños de pantalla).
7. **Implementa y verifica:** lleva el diseño aprobado al proyecto, levanta el servidor local y comprueba su funcionamiento.

**Objetivo:** definir, diseñar y validar antes de programar para reducir improvisaciones y retrabajos.

## 5. Orquestación de agentes de IA

La orquestación consiste en distribuir el trabajo entre varios agentes de IA, asignando a cada uno una responsabilidad específica para trabajar de forma coordinada.

### 5.1. Roles

- **Orquestador:** coordina el proceso, toma decisiones y delega tareas.
- **Planificador:** investiga, analiza los requisitos y define cómo implementar la solución.
- **Ejecutores:** desarrollan las tareas asignadas. Pueden trabajar en paralelo cuando las tareas son independientes.
- **Validador:** comprueba el funcionamiento, la calidad, la seguridad y el cumplimiento de los requisitos.

### 5.2. Flujo en texto plano

```text
1. Orquestador: coordina y delega.
2. Planificador: investiga y define el plan.
3. Ejecutores: implementan las tareas independientes en paralelo.
   - Ejecutor 1: tarea A.
   - Ejecutor 2: tarea B.
   - Ejecutor 3: tarea C.
4. Validador: revisa los resultados y su integración.
5. Resultado final: se entrega cuando cumple los requisitos.
```

### 5.3. Orden de ejecución

1. Coordinar y delegar.
2. Investigar y planificar.
3. Implementar las tareas independientes en paralelo.
4. Validar los resultados.
5. Entregar la solución.

**Ventaja:** distribuir responsabilidades y avanzar en varias tareas a la vez, manteniendo el control de la calidad mediante planificación y validación.

### 5.4. Repositorios de referencia para orquestación y loops

Los siguientes repositorios públicos de GitHub son recursos técnicos complementarios a la metodología del video. Sus README se consultaron el 13 de diciembre de 2026. No se ha confirmado que sean los repositorios originales utilizados por Pasho ni se ha probado su instalación o ejecución.

| Repositorio | Orquestación | Loops | Compatibilidad documentada |
| --- | --- | --- | --- |
| [Orchestration Workflow](https://github.com/NuttapongPun/orchestration-workflow) | Sí | Parcial: coordinación y revisión, no un loop Ralph como objetivo principal | Claude Code, Codex, OpenCode y Antigravity CLI |
| [Sub-Agent Orchestrator](https://github.com/Glaicer/subagent-orchestrator-skill) | Sí | Sí: implementación, revisión y corrección | Codex y OpenCode |
| [OpenCode Ralph](https://github.com/ZaddyAman/opencode-ralph) | Sí | Sí: iteración por historias y criterios de aceptación | OpenCode |

#### Orchestration Workflow

- **Repositorio:** https://github.com/NuttapongPun/orchestration-workflow
- **README:** https://github.com/NuttapongPun/orchestration-workflow/blob/main/README.md
- **Propósito:** delegar investigación, implementación y revisión a subagentes, asignando modelos según la complejidad de las tareas.
- **Uso recomendado:** consultar cuando se necesite coordinar agentes y distribuir responsabilidades entre modelos.

#### Sub-Agent Orchestrator

- **Repositorio:** https://github.com/Glaicer/subagent-orchestrator-skill
- **README:** https://github.com/Glaicer/subagent-orchestrator-skill/blob/main/README.md
- **Propósito:** separar planificación, desarrollo y revisión, manteniendo el estado en archivos dentro de `.agent/`.
- **Loop:** implementa, revisa y corrige cada tarea; solicita intervención humana tras tres rondas de corrección fallidas.
- **Limitación:** admite una sola tarea de implementación activa a la vez; no debe confundirse con ejecución paralela de implementadores.
- **Uso recomendado:** consultar para ciclos controlados de implementación y revisión en Codex u OpenCode.

#### OpenCode Ralph

- **Repositorio:** https://github.com/ZaddyAman/opencode-ralph
- **README:** https://github.com/ZaddyAman/opencode-ralph/blob/main/README.md
- **Definiciones de agentes:** https://github.com/ZaddyAman/opencode-ralph/tree/main/.opencode/agents
- **Propósito:** iterar sobre historias de usuario definidas en un PRD (documento de requisitos del producto), delegando planificación, implementación y pruebas.
- **Roles:** `ralph.md` (orquestador), `ralph-plan.md` (planificador), `ralph-worker.md` (ejecutor) y `ralph-test.md` (validador).
- **Loop:** comprueba los criterios de aceptación, actualiza el estado de cada historia y continúa hasta completar el PRD. Admite ejecutores en paralelo.
- **Uso recomendado:** consultar para implementar loops autónomos en OpenCode.

### 5.5. Instrucciones para la IA al consultar estos repositorios

1. Leer primero `AGENTS.md`, la carpeta `docs/`, los ADRs y los criterios de aceptación del proyecto.
2. Identificar el entorno de ejecución (Claude Code, Codex, OpenCode u otro) y consultar el README del repositorio compatible antes de proponer una configuración.
3. Examinar las definiciones de agentes, skills y permisos pertinentes. No mezclar automáticamente las configuraciones de distintos repositorios.
4. Adaptar el flujo al proyecto: planificar, delegar tareas independientes cuando el entorno lo permita, validar con pruebas y repetir las correcciones necesarias.
5. Definir límites de iteraciones, tiempo y consumo antes de ejecutar. Registrar los avances y los bloqueos; no declarar la tarea terminada sin evidencia de que cumple los criterios de aceptación.
6. Revisar scripts de instalación, permisos y cambios de configuración antes de ejecutarlos; solicitar autorización para instalar herramientas o cambiar configuraciones globales. No copiar credenciales ni secretos en prompts o documentación.

Estos enlaces son referencias de consulta, no una orden de instalación ni una garantía de compatibilidad. La documentación y las decisiones aprobadas del proyecto tienen prioridad sobre los ejemplos externos.

## 6. Loops: ciclos de iteración

Un loop permite repetir un proceso hasta cumplir los requisitos establecidos.

Si el validador encuentra errores o tareas pendientes, el trabajo regresa al orquestador para organizar las correcciones.

### 6.1. Flujo en texto plano

```text
Orquestar -> Planificar -> Implementar -> Validar

Si cumple los requisitos:
- Finalizar y entregar el resultado.

Si hay errores o tareas pendientes:
- Volver al orquestador.
- Planificar las correcciones.
- Implementar las correcciones.
- Validar de nuevo.
```

La combinación de orquestación y loops permite coordinar la implementación y volver a revisar lo que quedó pendiente.

Un loop por sí solo no garantiza que el software quede libre de errores.

## 7. Distribución estratégica de modelos de IA

Los apuntes explican que no es necesario utilizar el modelo más potente para todas las tareas. La capacidad de razonamiento y el costo se distribuyen según la responsabilidad de cada agente.

| Agente | Modelo mencionado en los apuntes | Razón |
| --- | --- | --- |
| Orquestador | Modelo de alta capacidad | Coordinación y toma de decisiones. |
| Planificador | Opus o Sol | Razonamiento y planificación técnica. |
| Ejecutor | DeepSeek o Terra | Implementación con menor consumo económico. |
| Validador | Opus o Sol | Detección de errores, vulnerabilidades y problemas de calidad. |

**Estrategia:** dedicar mayor capacidad de razonamiento a la planificación y validación, mientras se controlan los costos de implementación.

Los nombres de modelos se conservan como ejemplos citados en los apuntes. No representan una verificación de su disponibilidad, rendimiento o precio actual.

## 8. Metodología completa

1. **Define la funcionalidad:** establece qué quieres construir.
2. **Aclara los requisitos:** utiliza Grill Me para hacer preguntas y resolver dudas.
3. **Documenta las decisiones:** genera archivos Markdown y ADRs.
4. **Define artefactos visuales:** prepara prototipos cuando la funcionalidad afecte a la interfaz.
5. **Configura la orquestación:** asigna responsabilidades y modelos a los agentes.
6. **Implementa en paralelo:** distribuye las tareas que puedan realizarse de forma independiente.
7. **Valida mediante loops:** revisa, corrige e itera según los resultados.
8. **Verifica el producto:** levanta el servidor y comprueba el funcionamiento.

## 9. Ejemplo práctico: plataforma de alquiler de vehículos

El autor parte de una plataforma de alquiler de vehículos y solicita implementar registro de usuarios, autenticación y reservas con SQLite (base de datos local).

### Proceso descrito

1. Aclarar los requisitos.
2. Documentar las decisiones.
3. Ejecutar la orquestación de agentes.
4. Implementar y validar las funcionalidades.
5. Revisar el resultado.

### Resultado descrito en los apuntes

La demostración muestra el inicio de sesión, el catálogo de vehículos, los datos del usuario y una reserva registrada en la sección de rentas.

**Referencia:** [Video sobre orquestación y loops](https://www.youtube.com/watch?v=P0mMFwBwn6A).

## 10. Criterio principal y recomendaciones adicionales

El valor de esta metodología está en reducir la ambigüedad antes de implementar, distribuir responsabilidades, conservar las decisiones en documentación y establecer ciclos de verificación.

Los apuntes añaden estas recomendaciones a la explicación del video:

- **Criterios de aceptación medibles:** condiciones concretas para determinar si una funcionalidad cumple lo esperado.
- **Límites de iteraciones:** evitar que el ciclo continúe indefinidamente.
- **Presupuesto de tokens:** controlar el consumo del trabajo realizado por los agentes.
- **Revisión humana:** comprobar el resultado antes de desplegarlo.
- **Control de versiones:** conservar el historial de cambios; aparece mencionado entre las buenas prácticas del material complementario.

## 11. Material complementario mencionado

La nota cita un documento titulado **Orquestación de agentes IA y Loops**, presentado como un archivo TXT con diagramas, metodología y un prompt reutilizable.

El resumen incluido en la nota menciona estos temas:

- Responsabilidades del orquestador, planificador, ejecutores y validador.
- Ciclos de implementación, verificación y corrección.
- Selección de modelos y consumo de tokens.
- Grill Me, documentación, ADRs y artefactos.
- Un prompt reutilizable para organizar agentes.
- Límites de ejecución, criterios de aceptación y control de versiones.

El contenido completo del prompt reutilizable no aparece en esta exportación MHT, por lo que no se reconstruye como si formara parte del archivo original.

También aparece la referencia `Texto pegado(4).txt`, asociada a la transcripción utilizada para los apuntes.

## 12. Notas de la conversión

- **Origen:** `IA te responda bien docs, ADRs y AGENTS.mht`, exportado desde OneNote.
- Se incorporó el texto de las tres capturas como contenido Markdown. El documento se puede leer sin imágenes ni archivos auxiliares.
- Se reconstruyeron las frases repartidas entre capturas y columnas.
- Se agruparon las repeticiones y se retiraron elementos de interfaz como «Descargar archivo TXT», «Presione ENTRAR» y «Creado con OneNote».
- Los diagramas se expresaron con pasos y condiciones en texto plano para evitar problemas de alineación.
- La sección inicial de ADR repetía la descripción de la carpeta de documentación. Se diferenció usando el concepto de «registro de decisiones de arquitectura» que aparece más adelante en los propios apuntes.
- Se conservaron los enlaces proporcionados y se eliminaron parámetros de seguimiento en los enlaces de inspiración visual.
- Esta es una conversión organizada de los apuntes, no una verificación externa de los videos, herramientas o modelos mencionados.
