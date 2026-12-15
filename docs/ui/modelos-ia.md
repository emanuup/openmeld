# Selector universal de modelos

El botón negro del compositor conserva el proveedor y abre Motor de IA. Al elegir una conexión autorizada, se consulta su catálogo de modelos bajo demanda. El modelo explícitamente elegido se muestra en el compositor y viaja al proyecto, se conserva al volver al inicio y se usa en cada llamada. No cambia el modelo global de la CLI ni la credencial API guardada.

## Contrato común

Antes de conectar una API Key, el botón Buscar modelos consulta POST /api/conexiones/api-key/{proveedor}/modelos con la clave temporal. No persiste la clave ni ejecuta inferencia. El usuario elige un modelo del catálogo o escribe el identificador manualmente cuando el listado no está disponible. Se mantiene la comprobación de conexión. Las nueve API comparten este flujo.

GET /api/conexiones/{proveedor}/modelos, solo local y con X-Sesion, responde modelos, actual, fuente y estado. Sin credenciales, no hay listado privado. Los nueve proveedores API (OpenAI, Claude, Gemini, OpenRouter, DeepSeek, Groq, Mistral, xAI y Together) consultan endpoints oficiales allowlisted mediante GET, con sus encabezados de autenticación correspondientes. Se filtran tipos incompatibles conocidos, se normalizan los IDs y se admite paginación de Claude/Gemini. No hay llamadas de inferencia al listar. El modelo configurado que superó la prueba inicial permanece disponible si falla el catálogo; el error se muestra. Los otros modelos listados no equivalen a una inferencia probada ni garantizan acceso, cuota o compatibilidad JSON.

Todos los adaptadores CLI comparten modelos(sid) y bloqueo_modelo(modelo). Un adaptador sin catálogo verificable devuelve None y conserva su predeterminado sin inventar modelos. Codex usa model/list de app-server y sus restricciones por versión; Antigravity utiliza su selector ACP. OpenCode consulta su selector ACP local o el comando models; su listado es informativo hasta habilitar la ejecución autorizada. Ambos pasan el ID explícito mediante --model. No se alteran los permisos originales ni se leen tokens. Las demás CLI se incorporan mediante este contrato cuando su integración sea autorizada y validada.

La creación de proyectos valida la selección contra el catálogo de la conexión y rechaza modelos manipulados o bloqueados. El proyecto guarda el ID y los agentes lo usan, sin modificar la conexión global. Prueba no permite modelo.

## Actualización y experiencia de usuario (Impeccable)

El catálogo pertenece exclusivamente al motor y la cuenta seleccionados. Las API consultan sus endpoints HTTPS oficiales; las CLI consultan el mecanismo oficial implementado por su adaptador. No hay lista estática común, ni se extraen tokens de CLI. Al abrir el selector del motor se consulta el catálogo, se vuelve a consultar al regresar a la ventana si pasó al menos un minuto desde el último intento y cada cinco minutos mientras esté abierto y visible. Actualizar permite una consulta inmediata; las solicitudes concurrentes se evitan y las respuestas tardías de otro motor se descartan. Al cerrar o cambiar de proveedor se cancela la solicitud del navegador y se limpia el temporizador. No existe sondeo en segundo plano permanente ni inferencia para listar modelos.

El estado de consulta y la hora de la última respuesta correcta se muestran en la ficha. Se conserva la selección explícita; si desaparece, se advierte y la validación del proyecto rechaza una selección que ya no esté confirmada. Un error de actualización impide elegir entradas anteriores no verificadas. No se cambia de modelo automáticamente. Una API Key no conectada requiere pulsar Buscar modelos para enviar la clave temporal; no se consulta periódicamente esa clave. El formulario ofrece un único campo de modelo: selector oficial cuando hay catálogo, o identificador manual como alternativa explícita. Se conserva la validación de conexión.

Las 9 API tienen implementación y pruebas simuladas. Catálogos CLI reales disponibles en las integraciones verificadas (Codex y Antigravity); las otras CLI siguen el contrato común, pero no se inventan catálogos ni se declara terminada su integración.

## Evidencia

- Codex 0.63.0 instalado en PATH: catálogo real de 4 modelos seleccionables.
- OpenCode 1.19.6: 363 opciones devueltas por ACP; ejecución pendiente.
- Antigravity: catálogo real 4 modelos, seleccionables. No se ejecutó inferencia.
- Los 9 API: tests de transporte HTTP simulado, cabeceras, parseo y enrutamiento, sin consumir créditos ni afirmar pruebas con cuentas reales.
- Playwright: escritorio y móvil, cambio de proveedor/modelo, envío exacto al proyecto, bloqueo de modelos no revisados. Prueba real en 8000 para Codex y Antigravity.
- Otras CLI: adaptadores pendientes, no se presentan como funcionales. Cursor y Gemini heredados no están habilitados en Windows; no se amplió su autorización. El catálogo común no sustituye el plan de integración universal.
