# ADR-0007: Entrevista orientada a requisitos y descubrimiento por pertinencia

**Estado:** Implementado para revisión del usuario.  
**Contexto:** La entrevista anterior asumía pequeños negocios, precios en quetzales y búsquedas predefinidas de tiendas/restaurantes incluso ante una idea no comercial.

## Decisión

- Aplicar al agente del producto la metodología Grill Me de `docs/guias/IA_docs_ADRs_AGENTS.md` y la skill local. Una pregunta relevante por turno, basada en la conversación, sin preguntas duplicadas ni plantillas obligatorias.
- Conservar la descripción y el historial de preguntas/respuestas; seguir mientras falte información relevante, sin límite de rondas. Presentar un borrador revisable y buscar solo después de la confirmación explícita del usuario.
- Mantener el contrato existente y el campo histórico `nombre_negocio` como nombre del proyecto; añadir objetivo, restricciones y criterios de aceptación. Clasificar después de comprender la intención, no antes.
- Generar consultas GitHub a partir de los requisitos, con filtros deterministas de tamaño y repositorios no archivados; seleccionar por pertinencia utilizando metadatos reales. Nunca inyectar bases comerciales fijas en búsquedas con modelo. El Evaluador conserva reglas de licencia, construcción y riesgos.
- Mantener el alcance real: adaptar proyectos web con un build compatible y archivos existentes; la rama general no aplica transformaciones de tiendas ni promete nuevas integraciones. Si los requisitos exceden esta capacidad, explicar el límite antes de buscar. La revisión por metadatos no demuestra que se cumplan todas las funciones.
- Los modelos/proveedores permanecen seleccionados por proyecto. No instalar CLI ni usar otro motor como respaldo.

## Alternativas

Un formulario por vertical es rápido pero fuerza supuestos y genera resultados irrelevantes. El antiguo límite de cinco preguntas provocaba interrupciones injustificadas. Se elimina. Se conserva el flujo SSE y una pregunta relevante por turno, dentro del presupuesto de tokens existente, con historial recuperable y confirmación explícita.

## Verificación

Pruebas de historial, límites, consultas generadas, coincidencias verificadas, rechazo de repositorios inventados y preservación de exclusiones. Validación funcional de cada repositorio real sigue siendo necesaria antes de declarar una entrega lista.
