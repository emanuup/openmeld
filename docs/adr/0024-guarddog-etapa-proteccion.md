# ADR-0024 — Alcance de GuardDog en la etapa de protección

Estado: cambio de alcance solicitado por el usuario e implementado; validación integral de producción pendiente. Complementa ADR-0013/0014.

## Contexto y decisión

GuardDog encontraba 36 indicios heurísticos al analizar dependencias instaladas de un fixture de Vite. El resultado bloqueaba el build aun cuando el repositorio había pasado la revisión previa. Esos indicios no son confirmación de malware. GuardDog se limita a la auditoría de fuentes de etapa 4 (Verificador), sin ejecutarse en la copia adaptada ni sobre node_modules. Los diagnósticos completados (ok o aviso) se reutilizan únicamente cuando coinciden el commit y SHA-256 del archivo de origen. Si no hay evidencia reutilizable, se vuelve explícitamente a etapa 4 antes de preparar el plan, con progreso por control y recuperación ante interrupción. Actualización de política a petición del usuario: los indicios heurísticos de GuardDog se registran como aviso, no como bloqueo. Si GuardDog no termina, se informa el diagnóstico pendiente. Con los demás controles obligatorios completos y sin bloqueos, el estado agregado es con_avisos y la fuente puede seleccionarse, planificarse y construirse; se prefieren fuentes sin avisos para la recomendación principal. Los estados antiguos no se alteran retroactivamente; los proyectos en selección con evidencia histórica de bloqueo por GuardDog y fuentes conservadas ofrecen reintentar la revisión.

Se mantienen la inspección de archivos y manifiestos, licencias, antivirus (fuentes, dependencias instaladas y build), Semgrep, Trivy, OpenSSF/OSV, npm audit con bloqueo de vulnerabilidades altas/críticas, npm ci --ignore-scripts, Docker obligatorio y gates de entrega. Esta decisión reduce la cobertura heurística sobre dependencias instaladas; no garantiza ausencia de malware ni equivale a aprobar todos los repositorios. No se habilita ejecución en el host ni se cambian credenciales o permisos.

## Evidencia

- test_guarddog_etapa4.py: una auditoría de fuente, reutilización por commit/hash, revisión de fuente nueva, ausencia de GuardDog en construcción, bloqueo por OSV y npm audit y antivirus de dependencias conservado; superado con transportes controlados.
- test_te_protege.py, test_orquestacion_multirepo.py, test_construccion_autonoma.py y test_sugerencias_seguras.py: superados.
- test_construccion_entrega_docker.py: antes falló por 36 hallazgos GuardDog en dependencias; después exit 0, dos fuentes integradas, npm/build Docker real, API y persistencia, Chromium, ZIP y controles de runtime. Fuente, IA y transportes de escáner de fixture; no constituye un piloto externo real.

- Actualización posterior: siete pruebas backend superadas (guarddog_etapa4, te_protege, diagnostico_proteccion, cadena_suministro, orquestacion_multirepo, construccion_autonoma, calificacion_autonoma). GuardDog/OSV reales sobre fixture y consulta de metadatos; casos de avisos controlados. Smoke de selección Chromium escritorio y móvil, aviso visible y selección habilitada, bloqueo independiente OSV conservado, build frontend correcto.

Pendiente: evaluar la precisión de los hallazgos en fuentes originales y piloto de proyecto real con todas las comprobaciones sin simulaciones. No implica soporte general de PostgreSQL ni arquitectura multiservicio.
