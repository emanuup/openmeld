# ADR-0041 — Libertad tecnológica general: apertura de imágenes y recursos

Fecha: 2026-12-15. Estado: **implementación inicial parcial, autorizada por el propietario**. Este ADR no declara completadas las ocho etapas del plan ni certifica nuevos tipos de aplicaciones.

## Contexto

ADR-0040 conserva gestores nativos y caché Docker. El diagnóstico posterior detectó restricciones de origen de imágenes, dominios de adquisición, límites rígidos, dependencias exactas del plan, activos, licencias y QA. La apertura tecnológica no autoriza sustituir la selección humana de repositorios, ejecutar código de terceros en Windows, omitir escáneres, conceder privilegios ni consumir IA de pago.

## Decisión implementada

- Se mantiene mini-SWE-agent V2 y docker-general-v1; no se introduce un gestor de paquetes ni un motor por lenguaje.
- Se centraliza la política local en `backend/app/runtime_policy.py`. Los nombres oficiales de Docker Hub conservan su representación anterior. Se reconocen repositorios oficiales .NET de Microsoft (MCR: sdk, runtime, aspnet, runtime-deps); otros repositorios públicos exactos requieren autorización local mediante `OPENMELD_IMAGENES_PUBLICAS` (separados por comas, sin tags ni comodines). El agente elige dentro de la política. Se exige tag explícito o digest SHA-256, se comprueba el repositorio del digest y que corresponda al ID de imagen inspeccionado. El escaneo obligatorio de imágenes continúa; admisión de referencia no significa imagen segura.
- Se añaden hosts públicos de Gradle, Conan, PyTorch y repositorios Debian/Ubuntu a la política HTTPS. `OPENMELD_REGISTROS` conserva ampliación explícita de dominios. El relay restringido, las declaraciones montadas y la ausencia de red libre permanecen. Esto no habilita instalación root de herramientas ni acredita todos los gestores.
- Los servicios nuevos pueden declarar `recursos_build` y `recursos_runtime`: cpus, memoria_mib, pids, timeout_seg y tmpfs_mib. Se validan campos positivos, memoria temporal, techos del operador y capacidad de Docker al planificar (incluida suma de recursos simultáneos de runtime). Se aplican a build, adquisición, diagnóstico y runtime según su fase; los límites CPU/RAM/PIDs/tmpfs se trasladan a Compose portable. Los timeouts de Compose independiente no equivalen a los del orquestador. No se cambia el presupuesto de IA.
- Techos locales configurables: `OPENMELD_MAX_CPUS` (4), `OPENMELD_MAX_RAM_MIB` (8192), `OPENMELD_MAX_PIDS` (1024), `OPENMELD_MAX_SEGUNDOS` (1800), `OPENMELD_MAX_TMPFS_MIB` (2048). Son límites de seguridad del operador, no una lista de tecnologías. Los contratos sin recursos explícitos conservan sus valores y serialización anteriores. No se modificaron configuraciones sensibles.
- El planificador recibe la política efectiva (repositorios, dominios y techos, sin secretos). El diagnóstico V2 usa usuario y recursos del servicio; conserva copia desechable y, sin aprovisionamiento, montaje de fuente de solo lectura y copia tmpfs. No añade permisos ni acceso al host.

## Verificación

- Línea base: `qa/reports/libertad-tecnologica-baseline-20261215.json`; 18 informes y ZIP comparados por tamaño y SHA-256, todos intactos.
- `backend/tests/test_libertad_tecnologica.py --docker`: éxito de validadores, rechazo de repositorio no autorizado/digest incorrecto/recursos fuera de política, campos antiguos omitidos, fijación real de imagen Python y generación de Compose con recursos explícitos e aislamiento.
- `test_planificador_avance.py` y `test_constructor_workspace_v2.py`: exit 0; conservación de criterios, avance, recuperación y prueba real de aislamiento Docker.
- Job 22: regresión pip se detuvo por análisis de imagen incompleto. Tras escaneo Python correcto (sin vulnerabilidades altas/críticas detectadas), job 23 exit 0 con 13 controles reales, reutilización sin descarga y reconstrucción Compose desde ZIP con volumen privado nuevo. Informe `qa/reports/qa-pip-portable-b4d975561935c552.json`.
- Maven oficial descargado, pero Trivy detectó 4 registros críticos y 24 altos (incluyen hallazgos repetidos por paquete). No se ejecutó. GCC oficial descargado; escaneo no completado (no apto). Descarga MCR detenida sin finalizar; se valida su aceptación de contrato, no compilación ni ejecución. No se rebajaron escáneres.
- Informe de fase: `qa/reports/libertad-tecnologica-fase1-20261215.json`. Compilación Python y comprobación de diff sin errores. HEAD permanece 33c94e8d17d25f5036b0915a1faa957d27c44a96.

## Pendientes explícitos

Etapa 1 del plan completada; etapas 2, 3, 5 y 7 con avances parciales. Etapas 4, 6 y 8 pendientes. No se implementó aún construcción de toolchains con BuildKit, resolución de identidades nuevas sin re-sellado (requiere vínculo de licencia/paquete comprobable), avisos en archivos comprimidos, nuevos activos binarios donantes ni ampliación de licencias; tampoco validación GUI/GPU/plataformas nativas, capacidades de pruebas de artefactos más generales, almacenamiento dinámico ni los seis pilotos. Un intento de edición amplia del aprovisionamiento y un intento de editar .env.example fueron bloqueados por Bridge; se respetó esa protección. Se requiere completar estas capacidades y probar entornos aptos con dependencias externas reales antes de declarar libertad tecnológica general. No cambiar controles para superar una prueba.

No IA pagada, commit, push, despliegue ni publicación.
