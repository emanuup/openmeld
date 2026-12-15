# ADR 0020 — Construcción guiada por metodologías

Estado: implementado y probado con fixtures controlados (13-12-2026).

## Decisión

La orquestación V2 usa instrucciones adaptadas de Orchestration Workflow; la ejecución y revisión usan principios de Sub-Agent Orchestrator y OpenCode Ralph. `backend/app/agentes/metodologias.py` contiene la versión de instrucciones de confianza (`skills-v1`). No se ejecutan scripts de instalación externos ni se importan permisos de esos repositorios. Los roles siguen siendo llamadas al modelo autorizado, no subagentes CLI nativos.

- El plan aprobado fija historias, fuentes y alcance. El planificador puede proponer archivos fuente nuevos dentro del alcance permitido. El usuario aprueba ese alcance antes de construir.
- El ejecutor puede listar, leer, editar y crear archivos autorizados mediante referencias al contenido vigente; prepara cambios en memoria, obtiene revisión separada y materializa con controles de rutas y checkpoints. Puede repetir según evidencia, presupuesto, pausa y límite opcional. No se autoriza shell libre, borrado arbitrario, secretos ni cambios de manifiestos/dependencias fuera de los contratos actuales.
- Los fallos técnicos elegibles de compilación/pruebas/humo pueden diagnosticarse y corregirse por historia; no se convierten fallos de seguridad, licencia o instalación en reparaciones ordinarias. Se repiten los controles.
- Además del montaje de componentes con contrato, un repositorio ordinario puede ser fuente complementaria de lectura si supera los controles de seguridad y licencia aplicables. Se conserva el commit y hash, atribución y avisos de licencia; no se instala ni ejecuta el proyecto fuente. Los fragmentos consultados pueden asociarse a cambios revisados. Sin evidencia de esa asociación, la entrega permanece pendiente. Una referencia asociada no demuestra por sí sola equivalencia funcional o integración completa.
- Los planes anteriores conservan su ruta de ejecución. La edición mantiene las restricciones de seguridad existentes y evita el veto específico al color de fondo en la nueva ruta.

## Validación

Pruebas controladas: `test_construccion_autonoma.py` (creación real de archivo, reutilización de fuente ordinaria, atribución, revisión, corrección tras fallo simulado, rechazos de seguridad), planificación autónoma, V2, multirepositorio, loops, informe, diagnóstico de protección y rutas IA aisladas; compilación del frontend y smoke Chromium escritorio/móvil.

Pendientes: piloto con IA real y repositorios externos, compilación integral con todos los escáneres reales (GuardDog todavía requiere revisión), integración universal de dependencias/servicios, contratos de API, backend, autenticación/SSO y otros stacks. No se modificó la política de bloqueo de seguridad ni se consumió cuota de IA real para estas pruebas.
