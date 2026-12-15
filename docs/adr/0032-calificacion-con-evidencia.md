# ADR-0032: Calificacion por evidencia fijada y memoria de evaluacion

Fecha: 2026-12-14

## Contexto

La etapa 3 debe comparar fuentes del Investigador antes del Verificador, no volver a
buscar repositorios ni declarar seguridad o compatibilidad funcional por metadatos.
En la reproduccion con 63 candidatos, el evaluador solicito 63 manifiestos incluso
antes de la primera decision de IA. El primer piloto real con lectura agrupada
tambien mostro reiteracion de rangos y recuperaciones sin producir valoraciones.

## Decision

- Construir fichas preliminares sin red. Inspeccionar el manifiesto en el commit
  fijado solo cuando una fuente pasa al Verificador. Conservar los candidatos no
  valorados y las carencias explicitas.
- Usar el contrato de operaciones del evaluador (catalogo, mapa, listar, localizar,
  leer, recuperar, calificar), con lotes acotados por ventana, no por cantidad total.
- Reusar fragmentos saneados del Investigador solo si repositorio, commit, ruta y
  rango coinciden exactamente. Un mapa, metadato o fragmento recortado no equivale
  a evidencia de codigo presentada completa.
- Conservar las referencias verificadas y valoraciones en el estado privado;
  reexponer un dossier compacto de fragmentos exactos ya presentados, sin obligar
  a la IA a repetir consultas. El dossier y las fichas resumidas son ventanas
  de contexto; el catalogo y las referencias completas siguen recuperables.
- En proyectos nuevos con contexto de investigacion, validar referencias directas
  y decisiones SPARI contra las referencias presentadas y los commits fijados.
  Conservar la compatibilidad con evaluaciones historicas sin ese contexto.
- El modelo conserva las decisiones de cobertura, puntuacion, prioridad y cierre.
  Puede valorar con carencias, revisar una valoracion y mantener fuentes pendientes.
  La etapa 4, licencias, permisos, aprobacion y entrega conservan sus controles.
- El presupuesto del usuario no se eleva automaticamente: compactar antes de
  reintentar. Las reservas preventivas siguen aplicandose.

## Verificacion

Regresiones de calificacion, SPARI, Verificador, Investigador y entrevista.
Piloto real aislado sobre la salida fijada de stage2-v3-optimized, con API y
orquestador reales. La frontera de etapa 4 se registra sin ejecutar escaneres:
no equivale a un resultado de seguridad ni a certificacion integral.
Ver qa/reports/stage3-verification.md.
