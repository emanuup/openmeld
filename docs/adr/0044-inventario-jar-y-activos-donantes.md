# ADR-0044 — Inventario JAR y activos donantes verificables

Fecha: 2026-12-15. Estado: implementacion parcial comprobada localmente. No equivale al cierre de las siete etapas.

## Decision

Conservar mini-SWE-agent V2, Tester V4, seleccion humana, aislamiento Docker, auditorias obligatorias y contratos sellados. No incorporar otro motor ni gestor de paquetes.

- Inventario Trivy de declaraciones (fs) y artefactos instalados (rootfs): utilizar opciones compatibles con cada modalidad. El diagnostico anterior de rootfs fallaba por --include-dev-deps, opcion no admitida en dicha modalidad. Combinar las dos evidencias de cache y sus hallazgos, sin omitir antivirus ni OSV. Nueva adquisicion bajo la version de politica de escaneo; las entregas previas se conservan. Ejecutar verificador offline despues de la auditoria.
- JAR Maven ordinario: identificar PURL independiente, comprobar pom.properties exacto y leer avisos internos de licencia sin extraerlos como rutas. La politica dinamica admite lock_artefactos opcional, una declaracion JSON aprobada, con ruta relativa de cada JAR, PURL y SHA-256. Resolver en copia desechable; adoptar solo declaraciones del alcance. El archivo instalado debe coincidir con lock, inventario independiente y licencia aprobada. No admitir identidades ambiguas, hashes alterados o archivos sin propietario. No es una firma de publicador ni soporte de toda una cache .m2.
- Activos donantes: descubrir metadatos de PNG, WAV PCM y GLB autocontenido. Copia exacta, no texto generado por el modelo. Vincular repositorio seleccionado, commit, SHA del ZIP, ruta, destino, hash del activo, licencia y avisos al contrato sellado. Antes de materializar, revalidar archivo fuente, contrato, colisiones de ruta, antivirus y auditoria de fuente; confirmar licencia raiz mediante Trivy. Rechazar sobrescrituras, rutas reservadas, alias de directorio, enlaces y licencias locales ambiguas. Conservar los avisos en el mecanismo existente de atribucion. Verificar los bytes al restaurar checkpoint, finalizar historia y entregar. Limitar formatos a lectores verificables; GLB no implica render 3D ni decodificador general. La licencia raiz confirmada no es una garantia juridica de todos los derechos del donante.
- Mostrar activos, procedencia y lock de artefactos en revision humana del plan. Solo constructor V2 con Docker general. La seleccion de repositorios sigue siendo humana.

## Evidencia

- Job 41 exit 0: descarga real commons-lang3 3.20.0 a traves del relay HTTPS, SHA-256 de primera resolucion comprobado en segunda descarga (sin checksum/firma del publicador), PURL fuente/cache identico, licencia Apache-2.0 y antivirus, Trivy, OSV. Informe qa/reports/qa-jar-license-03d50695373dbfe9.json.
- Job 47 exit 0: politica dinamica sin PURL individual fijado antes de aprobar, fixture de transporte Python genera pom.xml y lock en copia de resolucion, adopcion de declaraciones y segunda adquisicion real. Rechaza hash alterado, archivo sobrante y ausencia de evidencia independiente. Informe qa/reports/qa-jar-license-76ad9500f217453b.json. No se ha ejecutado Maven CLI, compilador Java ni resolucion transitiva real.
- Job 43 exit 0: donantes sinteticos seleccionados en fixture, licencia y escaneres reales, tres activos copiados byte a byte, controles negativos, Docker offline decodifica pixeles del PNG, lee PCM WAV y analiza JSON de GLB. 12/12 controles, ZIP independiente ejecutado. Informe qa/reports/qa-donor-assets-47088362d5adbd0f.json. No piloto publico autonomo ni GUI nativa.
- Job 42 exit 0: pip fijo y dinamico, 13/13 controles cada uno, reutilizacion y ZIP independiente: qa-dynamic-deps-90d59df2d30b69c5.json y qa-pip-portable-c058374e45ff7e1d.json.
- Job 44 exit 0: trasplante, planificador, orquestacion V2, constructor workspace V2 e aislamiento Docker real. Build TypeScript/Vite correcto con aviso de chunk superior a 500 kB.

## Bloqueos que permanecen

- Toolchains: BuildKit local v0.27.1, driver docker, sin limites CPU/RAM por build expuestos por el comando actual. No se habilita una construccion arbitraria sin cuotas verificadas. Dos candidatas JDK oficiales descargadas y escaneadas, NO ejecutadas: eclipse-temurin:25-jdk-alpine (9 hallazgos altos), eclipse-temurin:25-jdk-noble (3 registros altos por CVE-2026-136270). No se exceptuan vulnerabilidades.
- GPU: host GTX 1650, 4096 MiB. Prueba diagnostica restringida en imagen Python auditada, dispositivo 0 explicito, utility, no root/red/capacidades, solo lectura, limites CPU/RAM/PIDs: exit 125, nvidia-container-cli informa WSL environment detected but no adapters were found. No aplicacion GPU ejecutada. GUI nativa y runners Windows/macOS sin certificar.
- Continuan pendientes compilacion Java/C++/.NET con dependencias nativas y transitivas, toolchains acotadas, automatizacion GUI nativa, seis casos completos transversales y los pendientes operativos previos. No se sustituye seguridad por un resultado verde.

## Alcance de cierre

Etapa 1 completa (18 artefactos de referencia intactos por SHA-256); etapas 2, 4 y 6 parciales; 3 y 5 bloqueadas; 7 pendiente. HEAD 33c94e8d17d25f5036b0915a1faa957d27c44a96. Sin consumo de IA pagada, commit, push ni despliegue. La prueba transversal completa y el cierre tecnologico permanecen abiertos.

Job 48 exit 0: regresion final de planificador, lector JAR, pip dinamico real y frontend. ZIP independiente: qa/reports/qa-dynamic-deps-f66ba8a2c6f97712.json. Todos los SHA-256 de referencia y nuevos ZIP comprobados al cierre.
