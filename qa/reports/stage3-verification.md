# Etapa 3 - Califica: verificacion real Nivel 1

Fecha: 2026-12-14. Caso: gestor de tareas, ocho criterios confirmados.
Modelo real: Codex CLI nativo gpt-6-sol. SPARI y trasplante activos.

## Resultado

Cierre autonomo confirmado mediante API y orquestador reales, desde la salida
inmutable de Investigador v3. De 63 candidatos, 2 fuentes calificadas, 1
priorizada para Proteccion, 61 conservadas sin calificar. Se constato el evento
Evaluador listo y la frontera de etapa 4 con todos los controles en espera.
No se ejecutaron escaneres en este piloto ni se concedio aprobacion.

| Fuente | Puntuacion orientativa de IA | Decision |
|---|---:|---|
| Nirmalkoswatta/Todo-app | 65/100 | Base priorizada para verificar |
| zaidmukaddam/vif | 48/100 | Alternativa/complemento de referencia; no priorizada ni autorizada |

La IA registro las seis dimensiones, referencias y decisiones SPARI. Hay
indicios estaticos de formulario con titulo no vacio, cambio de estado,
eliminacion, filtros, almacenamiento local y edicion en el complemento.
Carencias: descripcion opcional, interfaz en espanol, usabilidad movil,
compilacion, persistencia tras reinicio e integracion entre fuentes. El
manifiesto y texto MIT no constituyen licencia integral ni prueba de ejecucion.

## Defectos y revalidacion

1. En una reproduccion de 63 candidatos, se consultaban 63 manifiestos antes
   de la primera decision. Ahora se usan fichas preliminares sin red; el
   manifiesto se inspecciona solo al verificar una fuente en su commit fijado.
2. El piloto inicial reiteraba lecturas aunque ya disponia de evidencia.
   Se introdujo memoria de referencias presentadas, fragmentos exactos
   saneados, proyeccion compacta y recuperacion desde cache.
3. La primera reanudacion rechazo la reserva preventiva del contexto
   (34210 estimados frente a 31454 restantes). Se compacto la ventana
   (29129), y se reconfirmo el mismo presupuesto de 60000 mediante API
   del propietario de la copia QA, conservando consumo 28546. No se
   aumento el tope ni se desactivo la reserva preventiva.

| Corrida | Resultado | Tiempo de evaluacion |
|---|---|---:|
| stage3-real.json | Plazo experimental; 0 valoraciones | 360,05 s |
| stage3-revalidated.json | Reserva preventiva insuficiente; sin nueva inferencia | Interrumpida |
| stage3-revalidated-compact.json | Cierre real, 2 valoraciones | 71,44 s |

Acumulado etapa 3: 17 respuestas IA utilizables, 19018 tokens estimados,
92 acciones, 44 referencias registradas, 30 presentadas completas y
31 recuperaciones de cache. 19 turnos intentados, incluyendo dos sin
respuesta utilizable. Uso total del checkpoint etapas 2-3: 32970/60000
tokens estimados y 31 llamadas utilizables; presupuesto no agotado.
La ultima corrida es una reanudacion, no un benchmark limpio.

## Evidencia independiente y regresiones

13 rangos citados por las valoraciones y SPARI releidos en GitHub en sus
commits fijados, incluidos base y complemento; 8 coincidencias textuales
con cache conservada, 5 rangos releidos sin cache conservada para comparar.
Los hashes de lineas saneadas y los indicadores se registran en
stage3-independent-reads.json. No se infiere funcionamiento ni seguridad.

10/10 scripts de regresion satisfactorios sobre la correccion final:
test_calificacion_evidencia.py, test_calificacion_autonoma.py,
test_spari.py --trasplante, test_sugerencias_seguras.py, test_te_protege.py,
test_guarddog_etapa4.py, test_gate_controles_completos.py,
test_investigador_v3.py, test_entrevista_natural.py,
test_modelos_disponibles.py. Los modelos de estas regresiones son controlados.
El piloto real no usa respuestas de fixture.

Se mantuvo la autorizacion por propietario y se desconecto la sesion QA.
El checkpoint privado de etapa 2 permanecio byte a byte intacto. La copia
QA conserva estado_calificacion finalizado para la siguiente etapa, sin
aprobar ni ejecutar Proteccion. Sin cambios a otros proyectos, publicacion,
push ni despliegue. Etapas 4-8 reales y niveles 2-5 pendientes.
