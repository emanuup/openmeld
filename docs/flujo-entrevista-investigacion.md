# Entrevista e investigación de OpenMeld

Referencia: [guía de IA, docs, ADRs y AGENTS](guias/IA_docs_ADRs_AGENTS.md), §§1.2, 1.4, 5, 8 y 10; [ADR-0007](adr/0007-entrevista-orientada-a-requisitos.md).

## Responsabilidades en ejecución

| Agente | Entrada | Salida |
| --- | --- | --- |
| Entrevistador | Descripción y respuestas previas | Una pregunta bloqueante o contexto suficiente; requisitos estructurados |
| Investigador | Requisitos acordados | Consultas funcionales de GitHub, candidatos reales filtrados por pertinencia |
| Evaluador | Candidatos y requisitos | Licencia, build, mantenimiento, tamaño, riesgos, recomendación |
| Usuario | Candidatos evaluados | Aprobación de una base |
| Adaptador / Tester | Base aprobada y requisitos | Cambios acotados, build y evidencias de validación |

## Reglas del entrevistador

- No presupone negocio, país, precio, moneda, stack, ni tipo de proyecto.
- Pregunta lo que falta sobre objetivo, usuarios, flujo, restricciones y aceptación; si basta la descripción, permite confirmar búsqueda.
- Una pregunta por turno, sin máximo de rondas. Evita repetir lo respondido. El historial acompaña todas las llamadas. El usuario revisa, corrige y confirma los requisitos antes de buscar.
- No pide credenciales ni datos innecesarios. No inventa hechos. Requisitos comerciales históricos vacíos si no aplican.
- No promete implementar capacidades fuera del alcance actual; explica limitaciones antes de buscar.

## Investigación

La IA propone términos genéricos según el objetivo y las funciones, sin información privada. GitHub devuelve resultados reales; se consulta por relevancia y se aplica un filtro de coincidencia fundamentado en metadatos. Los IDs elegidos deben existir en esa respuesta. No se insertan restaurantes, tiendas ni bases verificadas fijas si no corresponden. El Evaluador sigue comprobando condiciones deterministas; la pertinencia inicial no es una prueba funcional.

## Alcance y comprobación

Se adapta una base web existente dentro de las restricciones del constructor y del sandbox. No equivale a un generador arbitrario de backends, aplicaciones nativas o integraciones. La entrevista no autoriza cambios de stack, instalación de herramientas ni uso de otra cuenta. Las entrevistas detenidas por el antiguo límite pueden retomarse desde las respuestas guardadas; no se obliga a comenzar de cero.
