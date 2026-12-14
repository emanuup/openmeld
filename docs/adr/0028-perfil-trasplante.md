# ADR-0028: Perfil de trasplante de funcionalidades

Fecha: 2026-12-14
Estado: implementado experimental; piloto con fuentes externas e IA real pendiente.

## Contexto y decision

OpenMeld conserva SPARI como perfil de reutilizacion inteligente. Se adopta una implementacion nativa Python inspirada en Repo Transplant (https://github.com/hs-hui/repo-transplant, v1.0.4, commit 4e8b946ce5de1ee8edbb09fd7bbe22f939e11804, MIT), sin instalar su MCP ni ejecutar scripts de los donantes. El perfil transplant-v1 es seleccionable en Inicio y requiere SPARI. Los proyectos anteriores conservan su comportamiento.

## Contrato y flujo

- Las fuentes seleccionadas se identifican por commit y SHA-256 del archivo. Se mantienen los controles originales de seguridad y licencia.
- El analizador busca funcionalidades y sigue dependencias locales de JS/TS y Python; registra paquetes, conflictos, rutas, indicios de modelos y migraciones, archivos de prueba y referencias no resueltas. No importa ni ejecuta los modulos.
- La planificacion dispone de buscar_funcion y rastrear. El servidor calcula por criterio el contrato, referencias reales, destino autorizado y delta; el hash del plan vincula la aprobacion al alcance exacto.
- El constructor lee solo el alcance donante permitido, exige atribucion a referencias verificables y comprueba el diff real. Las pruebas y la entrega se vinculan a la huella comprobada del codigo y artefacto.
- Se exportan ARCHITECTURE.md, PROVENANCE.json y EVIDENCIA.json, ademas de un runtime Docker portable cuando corresponde al perfil local de datos: imagen Node fijada por digest, usuario sin privilegios, volumen persistente, sin secretos ni datos del usuario.
- Para ejecutar ese runtime independientemente: desde openmeld-runtime, ejecutar docker compose up -d --build; consultar docker compose port app 8080 y abrir el puerto local indicado. docker compose down conserva los datos del volumen. No es un servicio publico autenticado.

## Limites

Analisis lexico JS/TS y AST Python; imports dinamicos, aliases, frameworks y dependencias indirectas pueden quedar sin resolver. Limites tecnicos: 1 MiB por archivo, 32 MiB agregados de texto y 600 archivos rastreados; resultados parciales se identifican. Las coincidencias de paquetes y rutas no certifican compatibilidad, autorizacion ni funcionamiento. No se automatizan instalaciones arbitrarias, migraciones o integraciones externas. Se mantienen los bloqueos de licencia y seguridad.

## Verificacion

Pruebas controladas de SPARI y trasplante, rastreo TS/Python, rechazo de contrato alterado, API, adaptacion de fuente donante con Node real, regresiones de planificacion/construccion/orquestacion/Tester, build frontend y Chromium de escritorio y movil superadas. Prueba integral Docker de dos fuentes, build, navegador, persistencia, huellas, auditoria y ZIP superada con fixtures de modelo y escaneres. El arranque desde el ZIP independiente tambien fue superado: build Docker, accion real de navegador y persistencia tras reinicio (codigo 0).

El piloto comparativo con repositorios externos, modelo real y escaneres reales queda pendiente; no se consumio cuota de IA. No se considera garantizada la integracion universal.
