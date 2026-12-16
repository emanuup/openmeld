# ADR-0033 — Orquestación V3: fases recuperables y aceptación independiente

**Estado:** implementado para validación local; certificación de extremo a extremo y multimotor condicionada a pruebas reales.  
**Fecha:** 14 de diciembre de 2026.

## Referencias fijadas

Se adaptan contratos y procedimientos, no se importan las instrucciones ni permisos de los repositorios:

- `.agents/references/orchestration-workflow`, a1450acfb6ea0ed575ca80083a85507e599b6479: coordinación por criterios, dependencias, contratos de trabajo y revisión.
- `.agents/references/subagent-orchestrator-skill`, 96eaeb16f19b789fd004b588858fb846cc674147: separación de responsabilidades, revisión independiente y recuperación de estado.
- `.agents/references/opencode-ralph`, 948a2b1617916c01e82f2b2ff51d538f83f306b3: historias de trabajo, comprobación y progreso recuperable.

Son referencias MIT fijadas, no motores instalados. Los roles usan el adaptador estructurado de OpenMeld. No se presupone que un proveedor permita crear subagentes nativos. Las escrituras permanecen secuenciales para preservar el alcance, la integridad de la base y el punto de recuperación.

## Decisión

1. Identidad estable de la planificación por requisitos, ajuste, fuentes y hashes, roles/modelos, versiones de metodología y alcance; no por credenciales efímeras. Los borradores heredados solo se adoptan con referencias exactas y evidencia reproducible. No se migra ninguna aprobación.
2. Persistir propuesta, preparación y coordinación. El contexto del coordinador contiene criterios, dependencias y destinos autorizados, no el volcado completo de cada mapa de código. El motor exige un grafo acíclico completo, sin criterios inventados. El propietario aprueba una versión exacta.
3. Preparar dependencias antes de aprobar una construcción. Para una aplicación Vite estática cuyo plan original propone un servidor Vite simple y una adquisición npm offline inviable, se admite la ruta estática equivalente existente. La infraestructura original queda registrada; no se eliminan requisitos de backend, datos, secretos ni volúmenes. Si el perfil general no tiene una caché reproducible y verificada, sigue bloqueado.
4. En la preparación: fuente inmutable, lock exacto, imagen identificada, npm ci sin scripts, antivirus, npm audit e inventario de avisos. El build posterior conserva el preflight y repite la revisión de paquetes, licencias y artefactos. Las herramientas MPL no se aceptan como componentes de ejecución: solo se reconoce el caso de desarrollo observado (Lightning CSS 1.33.0 y su binario Linux x64 GNU), con identidad oficial, lock dev, aviso conservado y prohibición de uso explícito como dependencia de aplicación. El ZIP de fuentes no distribuye node_modules ni el compilador. El aviso de Rolldown 1.3.4 se conserva desde el paquete padre MIT de la misma versión exclusivamente cuando la relación opcional oficial coincide con el lock. No se amplía la lista general de licencias. Esto no constituye una auditoría legal integral.
5. Ejecución por historia: catálogo del ámbito permitido, fragmentos con referencia derivada de la versión actual, contexto acotado, conservación de la evidencia de revisión. Una lectura repetida puede recibir una indicación de recuperación; la repetición sin avance sigue bloqueando. Se conserva la revisión separada antes de escribir y el checkpoint atómico. Las historias pequenas con archivos existentes de la base admiten una propuesta atomica multiarchivo, con reemplazos exactos y revision conjunta. No se aplica a archivos nuevos, fuentes complementarias ni contextos grandes. Los rechazos conservan el alcance, no autorizan coincidencia aproximada.
6. Aceptación: los requisitos de persistencia local y adaptación móvil necesitan acciones observables, no solo texto o capturas. El navegador restringido cambia a 390 x 844 y mide desbordamiento. Un servidor estático de prueba, de solo lectura y acceso privado en loopback, puede detenerse y volver a arrancar en el mismo origen. El estado debe cambiar realmente y conservarse al recargar y al reiniciar. No sustituye pruebas específicas de backend, base de datos, identidad o integraciones.

## Límites y evidencia

Las regresiones con decisiones simuladas no certifican una sesión real de IA. Las pruebas reales de Chromium sobre una fixture verifican los mecanismos de aceptación, no por sí solas la aplicación seleccionada. Solo se considera cerrada la entrega cuando la construcción y todos los criterios originales se verifican y el ZIP se reconstruye y prueba en un espacio independiente.

Resultados y bloqueos: `qa/reports/orquestacion-v3-verification.md`, con registros JSON del piloto Nivel 1. No se publica, despliega ni modifica el presupuesto de la copia de prueba sin una decisión explícita.
