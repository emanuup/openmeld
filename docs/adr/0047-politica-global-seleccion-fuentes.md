# ADR-0047: Politica global de seleccion de fuentes

- Estado: Aceptada e implementada
- Fecha: 16 de diciembre de 2026
- Alcance: todas las categorias, proyectos, motores y proveedores de OpenMeld

## Contexto

La etapa Eliges mezclaba la conveniencia de reutilizacion, el resultado de los escaneres y la autorizacion posterior para instalar, ejecutar o incorporar codigo. Esto eliminaba oportunidades de analisis por licencias no identificadas, vulnerabilidades, heuristicas, incompatibilidad o diagnosticos incompletos.

## Decision

La seleccion solo se bloquea por:

1. Malware confirmado en el repositorio o sus dependencias.
2. Virus confirmado por un antivirus.
3. Redireccion forzada o enlace/ruta que sale indebidamente de la fuente declarada.

Enlaces externos ordinarios, formularios, CDN y recursos externos no son redirecciones indebidas. Se permite seleccionar fuentes con licencia desconocida o restrictiva, vulnerabilidades, hallazgos heur?sticos, credenciales, incompatibilidad, baja puntuacion, diagnostico pendiente o escaner no disponible. Se conservan los avisos y evidencias.

La politica se centraliza en `validacion.preflight.bloqueo_seleccion` y se aplica en backend, evaluacion, recomendacion, persistencia de seleccion y controles de la interfaz. La recomendacion puede priorizar fuentes con hallazgos secundarios; las citas de la IA siguen exigiendo evidencia de codigo valida y sin secretos.

## Separacion de permisos

Seleccionar una fuente solo autoriza estudiarla. No autoriza descargar/ejecutar scripts, instalar dependencias, copiar codigo ni distribuirlo. Los controles de seguridad de ejecucion, el contrato de ensamblaje y la aprobacion de integracion siguen aplicando. Las licencias desconocidas o copyleft requieren resolver sus obligaciones antes de reutilizar/distribuir. Las credenciales se ocultan, no se copian y deben revocarse. Los symlinks internos se omiten y nunca se siguen; los externos bloquean la fuente.

Un fallo, ausencia o resultado ambiguo de antivirus no se considera virus confirmado. Una alerta OpenSSF solo bloquea cuando contiene identificador MAL verificable o marcador explicito de malware confirmado.

## Migracion de proyectos existentes

Al cargar proyectos no aprobados se recalculan los veredictos y disponibilidad con la nueva politica, sin llamadas a IA ni escaneres, y se conserva la investigacion, requisitos, evidencias, puntuaciones e historial. Se elimina de la seleccion guardada unicamente una fuente que ahora tenga uno de los tres bloqueos. Los resultados historicos de seguridad no se borran; se mantienen como evidencia. La migracion es idempotente y versionada.

## Validacion

Se cubren malware, virus, redireccion forzada, enlaces externos legitimos, symlinks internos, credenciales, licencias, vulnerabilidades, GuardDog, escaner no disponible, incompatibilidad, diagnostico pendiente y puntuacion baja. Se verifican por separado seleccion, recomendacion, planificacion y autorizacion de ejecucion/ensamblaje.

## Consecuencias

El Verificador informa, la IA razona, el usuario elige y Orquestacion decide como estudiar, sanear, sustituir o reutilizar. El permiso de seleccionar nunca rebaja las obligaciones legales ni los controles de ejecucion.
