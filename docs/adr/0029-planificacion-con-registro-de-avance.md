# ADR-0029: Planificacion con registro de avance verificable

Fecha: 2026-12-14
Estado: implementado experimental; validacion de piloto registrada en ESTADO.md.

## Contexto

El primer piloto real del perfil SPARI + trasplante con dos repositorios MIT sin dependencias declaradas termino por timeout de 180 segundos. El modelo habia repetido busquedas y obtenido lectura/rastreo, pero no definio el contrato. El piloto registro 12 llamadas (incluida una de conectividad) y 3810 tokens segun el contador del adaptador. El timeout pertenece al benchmark, no al producto.

## Decision

En la etapa 6, mantener un registro de avance propiedad del servidor, independiente de la memoria narrativa del modelo. El perfil avance-v5 identifica el estado por requisitos, ajuste, commits y huellas de fuentes. La clave persistente de orquestacion incorpora la version solo en el perfil de trasplante. Un estado incompatible no se reutiliza.

- El planificador recibe IDs exactos de fuentes, muestra del catalogo, candidatos ya localizados, referencias de lectura verificadas, rastreos y criterios pendientes. Evidencias permite recuperar las listas paginadas; el registro no incorpora textos completos de los repositorios.
- Buscar_funcion utiliza un indice local de texto previamente filtrado y cache de consultas normalizadas por fuente. Devuelve ubicaciones de coincidencia, no referencias P. Distingue rutas nuevas de resultados que no aportan nuevas rutas; una reformulacion puede seguir siendo necesaria si cambia la pregunta.
- Inspeccionar agrupa lecturas elegidas por el modelo (hasta tres fragmentos, maximo 6000 caracteres agregados), emite referencias P del servidor y rastrea sus archivos sin ejecutarlos. La lectura simple conserva hasta 12000 caracteres, configurable por llamada. El resultado compuesto contiene resumen del mapa y permite ampliar con rastrear. Las lecturas ya cubiertas por una P se devuelven por referencia sin retransmitir codigo; una lectura puntual con motivo permite recuperar detalles. Se aplican las mismas validaciones de rutas, fuentes, credenciales y archivos.
- Las operaciones registran duracion, referencias/rastreos nuevos, rutas nuevas, cambios de cobertura y errores. Si una busqueda no aporta rutas nuevas, se indica al modelo que inspeccione, cambie de fuente o defina el criterio. No existe limite acumulado fijo de busquedas. Finalizar incorpora criterios literales sin cobertura como pendientes.
- El esquema DecisionTrasplante expone solo campos que el modelo puede proponer; archivos, fragmentos, evidencias_reuso y trasplante son derivados por el servidor, no se aceptan en la solicitud. Las pistas previas de investigador/evaluador se muestran solo para la fuente y commit seleccionados, sin convertirlas automaticamente en referencias P.
- El servidor particiona las referencias P validas de una subtarea por archivo y ventana de contexto. Conserva los rangos exactos, el orden y el enfoque, sin fabricar referencias ni ampliar alcance; el plan sigue sujeto a aprobacion. Los perfiles anteriores conservan su validacion original.
- Se conservan el contrato de trasplante calculado por el servidor, sello de aprobacion, aislamiento, licencias, atribucion y pruebas protegidas. No se modifica el Verificador ni la politica de entrega.

## Alternativas

Unicamente cambiar el prompt no garantiza conservar referencias entre llamadas. Un maximo fijo de busquedas impediria investigaciones legitimas. Se prefiere un registro estructurado con navegacion paginada, reutilizacion de datos y senales de progreso.

## Consecuencias y limites

El indice se mantiene en memoria durante un intento y se reconstruye al reanudar sobre fuentes inmutables; no se persiste codigo fuente adicional. La deteccion de redundancia es por rutas ya localizadas y cache lexica, no equivalencia semantica perfecta. El registro aporta trazabilidad, pero no garantiza que el modelo termine ni prueba compatibilidad funcional. Las ventanas de contexto son limites por llamada, no limites de profundidad o numero de consultas. Los resultados y sus restricciones se registran en ESTADO.md.

## Pruebas

test_planificador_avance.py comprueba cache, busquedas reformuladas, referencias autenticas, lectura/rastreo compuesto, fuentes no autorizadas, reanudacion JSON, identidad de estado y criterios pendientes. Se conservan las regresiones de planificacion autonoma, SPARI, trasplante, construccion, Tester y entrega. Los pilotos reales son temporales y no deben dejar proyectos o credenciales de prueba.
