# ADR 0023 — Pruebas E2E protegidas y entrega verificada

Estado: implementado y validado mediante pruebas controladas (13-12-2026).

## Decisión

Adaptar la metodología oficial de [Playwright Test Agents](https://playwright.dev/docs/test-agents) al motor Python existente. No instalar agentes CLI ni conceder ejecución arbitraria. Las modalidades automática y personalizada conservan los modelos autorizados por rol.

- Planner explora la interfaz real y define escenarios por criterio confirmado de Grill Me.
- Generator produce casos estructurados con acciones y aserciones observables, sin scripts arbitrarios.
- Revisión de cobertura mediante llamada separada al orquestador. Los roles pueden compartir el motor autorizado.
- El motor valida la estructura y exige transiciones observables para comportamiento funcional. Una comprobación visual estática solo puede demostrar un criterio literal de presentación. Los casos rechazados se replantean; la repetición sin avance detiene el proceso.
- La suite aprobada se guarda antes de ejecutar, con su hash. Playwright la ejecuta en contextos limpios mediante locators accesibles y acciones restringidas. Los defectos activan el ciclo existente de corrección del código y se repiten las pruebas protegidas y las regresiones. No se omiten pruebas para entregar.
- Los planes nuevos usan tester-v3; planes activos tester-v1/v2 migran conservando el criterio, alcance y versión aprobada. Se exige evidencia de todos los criterios y regresiones; si falta, se bloquea la entrega definitiva. Las entregas históricas no se recertifican automáticamente.
- La vista previa de validación y sus capturas no constituyen una entrega. Una capacidad efímera interna autoriza HTTP y Chromium, se revoca al terminar y la política persiste al replanificar. Respuestas sin caché.
- Las trazas de fallos quedan en el workspace local para diagnóstico, sin interfaz pública ni exportación en la entrega.

## Evidencia

Chromium real: la página estática sin eliminación no aprueba el criterio de eliminación; se rechaza una suite superficial en revisión simulada; faltan controles, no-op y eliminación del registro equivocado fallan; la solución correcta pasa la misma suite congelada. Se rechazan evidencias truncadas o manipuladas y el eco de un valor recién escrito. Prueba de FastAPI y Chromium: acceso interno, rechazo público durante construcción, revocación y bloqueo tras error o replanificación. Pasaron las pruebas de construcción, entrega estricta, planificación, integración, informe y frontend. Las decisiones de IA fueron simuladas.

## Límites

La revisión semántica por IA no garantiza cobertura exhaustiva ni ausencia de defectos. Las capacidades técnicas o externas requieren pruebas específicas; no se afirma soporte general de SSO, pagos, servicios externos o persistencia de servidor por evidencias visuales. La capacidad interna de acceso está diseñada para una instancia del motor y no sustituye autenticación general ni coordinación distribuida. Los planes históricos sin versión de Tester conservan su ruta previa. No se modifican controles de seguridad. Quedan pendientes el piloto con IA y repositorios reales y la revisión de precisión de GuardDog.
