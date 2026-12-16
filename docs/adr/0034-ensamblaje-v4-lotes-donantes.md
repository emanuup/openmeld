# ADR-0034 - Ensamblaje V4, lotes atomicos de trasplante donante

**Estado:** primer incremento experimental implementado tras autorizacion del plan maestro V4; certificacion multifuente externa pendiente.  
**Fecha:** 14 de diciembre de 2026 (hora Colombia).

## Contexto

ADR-0033 permite un lote atomico solo para archivos existentes pequenos de la base. Las fuentes ordinarias complementarias dependen del bucle por fragmentos, que puede repetir lecturas y requiere revisar cada archivo por separado. El piloto externo Nivel 1 (una fuente) tiene dos aceptaciones independientes 8/8 del checkpoint, pero su cierre autonomo permanece bloqueado por reserva preventiva; no existe un ZIP real de ese piloto.

## Investigacion y referencias

- Barr et al., *Automated Software Transplantation*, ISSTA 2015, DOI [10.1145/2771783.2771796](https://doi.org/10.1145/2771783.2771796): separar localizacion de funcionalidad, extraccion, adaptacion al receptor y pruebas de ambos comportamientos. Los experimentos se limitan a sus sistemas y entradas, no acreditan composicion universal.
- [Foundry / prodScalpel](https://github.com/autotransplantation-spl/foundry.github.io): precedente de trasplante de varias funcionalidades con suites de prueba. Su artefacto C/TXL exige herramientas y anotaciones especificas; no se instala, no se reutiliza su codigo ni se certifica su licencia interna.
- [Tree-sitter](https://tree-sitter.github.io/tree-sitter/using-parsers/queries/1-syntax.html): consultas estructurales; errores de sintaxis detectables, no resolucion semantica universal. El investigador ya dispone de analizador y fallback.
- [TypeScript Compiler API](https://github.com/microsoft/TypeScript/wiki/Using-the-Compiler-API): Program, TypeChecker, Symbol y Type ofrecen una futura ruta de resolucion semantica para JS/TS; la API varia por version. No se incorpora una nueva dependencia en este incremento.
- [Pact](https://docs.pact.io/): contratos consumidor/proveedor ejecutables; complementar, no sustituir, pruebas funcionales y persistencia. No se instala en esta fase.
- [npm ci](https://docs.npmjs.com/cli/commands/npm-ci/): lock congelado y rechazo de manifiestos inconsistentes. Mantener instalacion aislada sin scripts y controles existentes.
- SPARI (ADR-0027), Repo Transplant (ADR-0028/0029), Orquestacion V3 (ADR-0033) y referencias locales fijadas de Orchestration Workflow, Sub-Agent Orchestrator y Ralph. No se importan scripts, permisos, prompts externos ni nuevos proveedores.

## Decision: primer incremento compatible

1. Activar la ruta `lote-donante-v1` desde el constructor existente cuando el plan tiene Orquestacion V3, una historia de trasplante con contrato y donantes ordinarios autorizados, y el paquete cabe en los limites tecnicos. No cambiar API, perfiles, aprobacion, requisitos, presupuesto ni roles. La ruta base V3 y el bucle general siguen disponibles.
2. Reutilizar exclusivamente catalogos extraidos de ZIP aprobados, SHA-256 exacto y preflight obligatorio. Comparar identidad repo/commit/hash/licencia con contrato. El mapa existente determina las rutas permitidas; comprobar huellas del texto de todos los archivos rastreados. Enviar archivos completos pequenos y pruebas rastreadas como contexto, nunca permisos de escritura. No aceptar referencias inventadas. Los IDs vinculan identidad del archivo de origen, rango y huella.
3. Solo admitir paquetes pequenos: 12000 bytes de destinos, 8000 bytes de donantes y 24000 bytes de resultado para revision. Son limites del transporte atomico, no restricciones globales de la aplicacion. Si rastreo truncado, referencias sin resolver, archivos omitidos o compartidos cuya clausura no se sigue, dependencia no coincidente, ruta no textual o exceso de tamano, usar el bucle de fragmentos existente. No truncar el mapa para aparentar cobertura. El modelo puede solicitar fragmentos sin cambios.
4. Permitir cambios por rangos originales no solapados o reemplazo exacto, y creacion solo en destinos previamente autorizados. El modo copia literal resuelve el texto donante en el servidor, no pide al modelo reescribirlo. Verificar que el texto nuevo existe en el destino final y no existia en su entrada; conservar SHA-256 del texto UTF-8 con saltos normalizados. No confundir esa huella con el SHA-256 de bytes del ZIP de origen. Adaptaciones citan referencias de codigo (no solo pruebas) y se revisan; no se afirma equivalencia semantica automatica.
5. Revisar en una llamada separada el resultado multiarchivo, las diferencias originales, los donantes y atribuciones. Persistir borrador privado ligado al contrato, entrada, fuentes y rechazos anteriores; revalidar antes de reanudar. Solo tras aprobacion se usa el checkpoint existente de V2 y se persiste procedencia. Nunca instalar ni ejecutar donantes en host, ni ampliar dependencias/manifiestos/licencias/permiso de escritura. No sustituir gates de aceptacion, Docker ni Tester V3.
6. Mantener avisos de licencia mediante el ensamblador existente. El modo de copia exacta aporta una prueba de procedencia textual, no prueba de que la funcionalidad se ejecute. La prueba E2E debe ejercer el comportamiento integrado.

## Alternativas y limites

- Instalar un motor C de trasplante o un nuevo framework de agentes: rechazado en esta iteracion por incompatibilidad de alcance, dependencias y necesidad de verificar permisos.
- Reenviar repositorios completos o permitir shell libre al modelo: rechazado por coste, seguridad y perdida de control de alcance.
- Copiar sin revisar o acreditar funciones por nombres de archivos: rechazado; el motor debe pasar revision y pruebas reales.
- No se resuelven automaticamente conflictos de paquetes, alias dinamicos, migraciones, autenticacion compartida ni arquitecturas incompatibles. El mapa actual es estatico parcial. Casos que exceden el paquete conservan el camino anterior o requieren replanificacion del propietario.
- La revision usa el rol autorizado, no afirma independencia de proveedor/modelo nativo ni prueba universal. El incremento no certifica el piloto real ni multi-engine.

## Pruebas

`backend/tests/test_ensamblaje_v4.py`: dos donantes ordinarios y una base, dependencia local transitiva, copia literal, limites, referencias falsas, archivos no autorizados, hashes alterados, revision y recuperacion. Comparacion controlada de salida identica entre bucle anterior y lote V4: 12 vs 2 respuestas simuladas; 53470 vs 8577 bytes de entrada (sistema+prompt+schema). No son tokens reales ni benchmark de tiempo/coste de entrega.

`backend/tests/test_ensamblaje_v4_docker.py`: prueba de integracion controlada con tres fuentes, construccion y navegador reales, Tester V3, procedencia y reconstruccion del ZIP. Consultar el informe QA de la ejecucion para estado real. No equiparar fixtures con un piloto externo.

## Siguiente experimento

Seleccionar mediante OpenMeld al menos dos repositorios publicos admisibles con una funcionalidad donante ausente de la base, fijar commits y requisitos, obtener plan exacto aprobado, conservar el presupuesto autorizado y ejecutar el motor real. Comparar resultados y consumo medido solo entre entregas equivalentes. Escalar a mas fuentes y contratos de servicio una vez que el caso pequeno se cierre con evidencia independiente. No publicar/desplegar.

## Hallazgos de QA con fuentes publicas (piloto 7d93a61f24bc508e)

La equivalencia de Vite estatico puede incluir donantes ordinarios de solo lectura (estrategia fuente, sin componente de montaje). La preparacion sigue usando exclusivamente el lock y manifiesto de la base, y conserva las restricciones de servicio unico, ausencia de backend, volumenes, secretos y variables adicionales, y comandos exactos. Prueba de regresion: test_orquestacion_v3_runtime.py. Esto no autoriza dependencias de los donantes ni sustituye proteccion.

Ante orientacion con repositorios publicos concretos, Investigador V3 indica usar primero el calificador GitHub repo:propietario/nombre y esperar su resultado antes de inspeccionar. Los IDs no observados siguen rechazados; una sugerencia no constituye evidencia ni aprobacion. Regresiones de investigacion agrupada y alternativas superadas. Los resultados reales de seleccion y entrega se registran aparte en QA; no se certifican a partir de estas regresiones.
