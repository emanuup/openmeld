# ADR-0010: Orquestación multi-repositorio con contratos explícitos

**Estado:** Implementación inicial, con alcance acotado; no certificada para repositorios arbitrarios.

## Contexto

La selección de una base iniciaba la construcción inmediatamente. OpenMeld necesita separar selección, planificación y consentimiento, distribuir responsabilidades y conservar el progreso. El plan rector es [PLAN_ORQUESTACION_MULTIREPO](../PLAN_ORQUESTACION_MULTIREPO.md).

## Decisión

- Selección persistente de uno o varios candidatos evaluados. La primera entrada es la base principal y se puede cambiar. La selección no instala nada.
- Plan versionado, con evidencias por repositorio/commit, SHA-256 del archivo original revisado, tareas y dependencias sin ciclos, riesgos, requisitos y controles deterministas. Solo la versión aprobada puede iniciar la construcción. El endpoint antiguo /approve prepara un plan y ya no ejecuta la instalación directamente.
- Automática hereda el motor autorizado del proyecto. Personalizada permite asignar motor/modelo por rol con las validaciones del catálogo existente. Se guardan referencias de conexión, no claves. Se contabiliza uso por rol; las llamadas de un mismo contexto se serializan para evitar carreras del contador. No equivale a reserva exacta de tokens de entrada ni ejecución paralela de agentes.
- Primer contrato de integración: base Vite con index.html y uno o varios componentes web autónomos. El componente debe declarar `openmeld-component.json` con `entry` (archivo JavaScript bajo src/) y `tag` (custom element registrado por dicho archivo), sin imports o dependencias de ejecución. Se inspecciona el original, se conserva su licencia/avisos/procedencia y se monta en la página de la base. Se permiten combinaciones iniciales MIT, BSD-2-Clause, BSD-3-Clause, ISC y 0BSD; otras combinaciones requieren revisión adicional. Esto no demuestra que todas las licencias de dependencias sean compatibles.
- No inventar compatibilidad API/SSO. Esos contratos requieren integradores y pruebas adicionales. Un componente incompatible bloquea el plan, no se descarga e instala como una solución supuestamente integrada.
- La ejecución requiere controles vigentes de seguridad y Docker. Se conserva un checkpoint previo a la ejecución de scripts de terceros. Se restaura antes de exportar o corregir, sin confiar en archivos alterados por el build.
- Ciclos de corrección: 3 por defecto, configurable de 0 a 20 por plan. Se corrigen archivos permitidos a partir de fallos observados, se detiene ante falta de cambios o fallo repetido. Pausa en puntos seguros, no interrupción instantánea de un subprocess; se revalida la fuente y se retoma el checkpoint disponible. Recuperación inicial para un proceso local, no un scheduler distribuido.
- Documentación generada en workspace/projects/<id>/documentacion/ y incluida en openmeld-docs/ de la entrega: AGENTS, requisitos, plan y ADR; preservar instrucciones/licencias originales. Pruebas de construcción y montaje no certifican automáticamente los requisitos de negocio. Estos aparecen pendientes de revisión funcional.

## Evidencia de QA

- API, selección, bloqueo, versiones, rutas por rol, pausa/reanudación: fixtures controlados en test_orquestacion_multirepo.py.
- Pausa y recuperación de checkpoint, corrección efectiva de archivo, export sin mutaciones de build: test_orquestacion_loops.py con transportes de IA, escáneres y build simulados.
- Integración de dos fuentes inocuas creadas para la prueba: build real Vite y Chromium, componente visible y botón funcional (test_ensamblaje_navegador.py). No es una prueba de ejecución Docker ni de repositorios externos.
- UI escritorio y móvil, selección, filtros, configuración automática/personalizada, aprobación y pausa: orquestacion_multirepo_smoke.py con API simulada.

## Pendiente

Integradores API/SSO y servicios backend, ejecución paralela de agentes independientes con aislamiento y contabilidad concurrente, autorización/recuperación robusta de procesos externos, piloto GitHub + IA + Docker de extremo a extremo, pruebas funcionales específicas de cada requisito y medición comparativa de tokens. No marcar la hoja de ruta como completada.
