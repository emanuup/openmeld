# Auditoría de entrega OpenMeld — 13 de diciembre de 2026

**Dictamen inicial:** no aprobada. Tres hallazgos reproducibles. Ver el cierre de correcciones al final; no confundir con certificación universal.

## Evidencia y alcance

Se revisaron frontend/src/pages/Proyecto.tsx, backend/app/orquestador.py, backend/app/main.py, backend/app/validacion/navegador.py, backend/app/runtime_gateway.cjs y contratos de ensamblaje. Prueba reproducible: backend/tests/test_auditoria_entrega_ui.py. Chromium real en 1440x900 y 390x844, interfaz Vite actual, respuestas FastAPI reales mediante transporte TestClient y una aplicación local de prueba en Docker. Se preparó un proyecto ficticio entregado, separado de los proyectos del usuario. Se interceptó únicamente la llamada al explorador del SO y el stream terminal de eventos; no se ejecutó una entrevista completa, proveedor IA real ni búsqueda externa. No se modificó el código funcional. En la auditoría inicial el script era diagnóstico; posteriormente se convirtió en regresión estricta.

## Hallazgos

1. **Crítico: CTA Probar mi aplicación falla.** En ambos tamaños, el clic real abre un documento con {"error":"origen"}. El gateway rechaza sec-fetch-site distinto de same-origin/none, incluida navegación de primer nivel desde OpenMeld. La dirección funciona por navegación directa. Corregir permitiendo únicamente navegación documental GET/HEAD segura al frontend, conservando las restricciones de origen para API, escrituras, frames, subrecursos y Host. Regresión: pulsar el enlace real y comprobar panel, interacción y persistencia en ambas resoluciones.
2. **Crítico: ZIP sin aislamiento por sesión.** GET /api/projects/{pid}/entrega.zip devolvió HTTP 200 con sesión ajena en el fixture. La carpeta devolvió 404 correctamente. Asegurar autorización también para descarga y revisar endpoints de resultados/preview; usar descarga autenticada desde interfaz o mecanismo acotado de autorización, no publicar secretos ni exigir que se cambie la ruta a mano. Regresión: dueño descarga ZIP correcto, otra sesión y ausencia de autorización rechazadas, revisión parcial bloqueada.
3. **Alto: falso positivo de aceptación.** probar_historias calificó como verificada la historia "Guardar todas las reservas de los clientes con sus destinos" usando una prueba de persistencia de la colección precio. El filtro léxico y la existencia de colección verificada no prueban semántica ni cobertura del requisito. Requerir contrato y evidencia específica del criterio; si no es demostrable, pendiente y sin entrega definitiva. Regresión negativa con requisito no relacionado, prueba compuesta y requisitos de identidad/datos no cubiertos.

## Resultado de los controles

- Título real ¡Tu proyecto está listo!: visible para fixture verificado.
- Probar mi aplicación: falla en clic desde interfaz (ambos viewports); navegación directa abre panel, cambia dato de prueba y conserva dato al reiniciar.
- Abrir carpeta: solicitud real de UI a FastAPI y argumento de os.startfile comprobados; Explorer no abierto físicamente por el test.
- Ver ubicación y copiar ruta: respuesta backend real y portapapeles Chromium comprobados.
- Descargar (.zip): descarga real del ZIP de fixture y contenido verificado, pero falla aislamiento de sesión.
- Iniciar/detener: acciones reales sobre runtime Docker propio, cambio de estado y nuevo enlace verificados.
- Escritorio y móvil: controles visibles y sin desbordamiento horizontal.
- Presentación: el diseño actual usa el encabezado general, grupos de controles y enlaces; no es una reproducción exacta de la tarjeta conceptual. El enlace estático usa Ver mi proyecto y no tiene supervisor de datos. Solo el perfil de datos declarado muestra controles iniciar/detener. Carpeta y ZIP definitivos aparecen cuando los criterios se consideran verificados. No confundir alcance del perfil con cualquier repositorio.
- Limitaciones anteriores siguen vigentes: contratos/slots explícitos, API local simple sin autenticación, SSO e integraciones generales pendientes, piloto real con repos externos/IA/escáneres pendiente.

## Puerta de cierre

Corregir los tres hallazgos, convertir sus diagnósticos en regresiones obligatorias, probar clic desde la pantalla real sin navegación alternativa, comprobar descargas autorizadas y rechazo de falsa aceptación, mantener móvil/escritorio y ejecutar piloto consentido con fuentes compatibles antes de afirmar resultado final general. Los hallazgos no fueron corregidos durante esta auditoría.

## Correcciones aplicadas y cierre de regresión

- Apertura local: el gateway admite exclusivamente navegación documental de primer nivel GET/HEAD a / desde otro sitio. Host, Origin, API, escritura, iframe y subrecursos conservan sus controles. El enlace primario de entrega abre el panel real.
- ZIP: GET de entrega exige la misma sesión propietaria/local que la carpeta; respuesta sin caché. El botón usa fetch autenticado y descarga el archivo, sin introducir la sesión en la URL.
- Persistencia: la prueba genérica solo demuestra el criterio técnico literal «Guardar el registro <coleccion> tras reiniciar» de la colección realmente verificada. Un requisito compuesto o de negocio distinto queda pendiente; no se reescriben requisitos para lograr aprobación. Esto no certifica semánticamente todas las pruebas UI.
- Presentación: una acción principal «Probar mi aplicación», opciones de código agrupadas, controles locales separados, orden móvil prioriza la entrega. En una revisión parcial se mantiene el estado y se bloquean carpeta/ZIP definitivos.

Regresión estricta: backend/tests/test_auditoria_entrega_ui.py. Incluye sesión ajena/no autorizada, ZIP propietario correcto, criterio ajeno y compuesto pendientes, criterio técnico exacto positivo, API/iframe/script/escritura de origen ajeno rechazados, clic directo desde OpenMeld (sin navegación alternativa), interacción con el panel Docker, ruta/portapapeles, descarga autenticada, stop/start y entrega parcial bloqueada. Fixture aislado, FastAPI real vía TestClient, Chromium y runtime Docker reales; Explorer interceptado. No se ha efectuado el piloto completo con repos externos, IA y escáneres reales. Los tres hallazgos tienen regresiones reproducibles; la seguridad de otras rutas históricas y la validación semántica general requieren auditoría adicional.
