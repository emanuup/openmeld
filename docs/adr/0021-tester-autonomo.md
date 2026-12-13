# ADR 0021 — Tester autónomo guiado por criterios

Estado: implementado y comprobado con fixtures controlados (13-12-2026). Piloto integral con IA real pendiente.

## Decisión

La etapa 8 sigue los requisitos literales de Grill Me y la metodología de validación de Sub-Agent Orchestrator y OpenCode Ralph. El código ejecuta y registra las comprobaciones; el modelo decide cómo explorar y nunca certifica por su cuenta.

- Sustituir el recorrido genérico centrado en tiendas por apertura neutral en Chromium. Los recorridos de negocio corresponden a cada historia.
- Los planes nuevos incluyen `metodologia_pruebas: tester-v1`. La planificación puede proponer `recorrido` de varias acciones y aserciones. Se muestra antes de confirmar el plan. Debe contener una precondición y una transición comprobable; los pasos aprobados no se reescriben durante la prueba.
- `backend/app/agentes/tester_autonomo.py` utiliza el modelo del rol validador para observar el árbol accesible, pulsar, rellenar con datos ficticios, seleccionar, marcar/desmarcar, comprobar visibilidad/ausencia/valor y navegar atrás/recargar. El contexto se pagina; no hay cuota fija de acciones. Se respetan pausa, presupuesto y detección de repetición. No se le concede ejecución de JS ni selectores arbitrarios.
- `backend/app/validacion/interacciones.py` centraliza el contexto del navegador: service workers, descargas y WebSocket bloqueados, solicitudes limitadas al origen y ruta de la vista previa, sin seguir redirecciones, GET/HEAD y PUT de contratos de datos aislados ya verificados solo en pruebas aprobadas. Exploración adicional sin escrituras de red. No equivale a aislamiento de red a nivel de sistema operativo ni a certificación de seguridad.
- El recorrido aprobado se ejecuta con comprobaciones reales. Su fallo puede activar la corrección ya existente de la etapa 7, solo dentro del alcance aprobado. Los hallazgos de exploración no sustituyen la prueba aprobada; si requieren revisión, la entrega definitiva permanece pendiente. No se certifican SSO, pagos, autenticación, seguridad o persistencia de servidor por texto visible. El perfil existente de persistencia conserva su prueba específica.
- Se muestran pasos de aceptación y exploración con sus resultados registrados en la interfaz y en el informe. Los planes anteriores mantienen sus contratos de aceptación existentes.
 
## Evidencia

`test_tester_autonomo.py`: Chromium real sobre formulario benigno, creación y caso negativo, aserciones fallidas, SSO pendiente, redirección externa y POST no autorizado bloqueados; decisiones del modelo simuladas. Pruebas de ensamblaje/navegador, orquestación V2, construcción autónoma (ruta tester-v1 y persistencia de evidencia), planificación, multirepositorio, loops, informe y smoke frontend. Compilación frontend correcta. El smoke de informe agotó el tiempo de espera en una primera carga; al repetir pasó en ambos viewports.

## Pendientes

Piloto integral con modelo real autorizado y repositorios externos. GuardDog/precisión de alertas y construcción integral con todos los escáneres activos siguen pendientes. La exploración visual no certifica flujos de servicios externos ni todos los requisitos de negocio; para ampliar el alcance de pruebas aprobadas se necesita una revisión del plan. No se consumió cuota real ni se publicó el código.
