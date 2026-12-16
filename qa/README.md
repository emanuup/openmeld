# OpenMeld Autonomous QA

Entorno de auditoría separado del motor. Los scripts no sustituyen los controles de OpenMeld ni certifican automáticamente una versión.

## Ejecución reproducible (Windows, desde la raíz)

- `backend\.venv\Scripts\python.exe qa\run_regressions.py`: 22 regresiones controladas por etapa.
- `backend\.venv\Scripts\python.exe qa\run_regressions.py --suite fixes`: regresiones de defectos reproducidos, Chromium y Docker real donde corresponde.
- `backend\.venv\Scripts\python.exe qa\run_regressions.py --suite docker`: integración de dos fuentes de fixture, Docker, navegador, persistencia y ZIP independiente. Modelo y transportes de escáner controlados.
- `backend\.venv\Scripts\python.exe qa\pilot_level1.py --budget 60000 --seconds 900`: piloto real con cuenta Codex nativa previamente autorizada, GitHub y controles del producto, base de datos/sesión/workspace temporales e interfaz Chromium real. Requiere `npm run build` previo en frontend. Usa únicamente datos sintéticos del caso.

El piloto real utiliza cuota de la cuenta autorizada. El presupuesto registrado es una estimación del motor; el tiempo es un límite del experimento, no del producto. No aumenta automáticamente el presupuesto. No abre un login nuevo ni publica aplicaciones. Un ZIP alcanzado requiere comprobación funcional independiente antes de certificar el nivel.

## Evidencia

Los resultados estructurados están en `reports/`. Se conservan intentos fallidos del arnés y no se confunden con defectos del producto. Los datos de prueba, sesiones y código de terceros se crean fuera del repositorio; no se reutilizan proyectos del propietario. Los informes no deben incluir claves, IDs de sesión, IDs de proyectos privados, rutas privadas ni código remoto sin revisión.

La aceptación de un nivel exige: requisitos originales, investigación real, fuentes aprobadas, plan compatible, construcción aislada, pruebas por criterio y entrega independiente comprobada. No se avanza al CRM, inventario, comercio electrónico o ERP sin validar el gestor de tareas o justificar documentalmente el cambio de orden.

El dictamen del ciclo se conserva en `reports/cycle-01.md`. Las pruebas con fixtures no equivalen a una ejecución completa con IA real. No hay publicación ni despliegue automático.

El piloto incluye un unico reintento acotado por UI en la etapa de investigacion ante error CLI indeterminado, red o timeout, sin cambiar el motor ni incrementar el presupuesto. No reintenta automaticamente errores clasificados de permisos, cuota, modelo, esquema o sandbox. El resultado de la primera corrida real previa a este cambio se conserva en `reports/level1-real.json`.

## Investigador por lotes

`backend/.venv/Scripts/python.exe backend/tests/test_investigador_lotes.py --report` compara operaciones equivalentes con latencia controlada, valida cache, interrupciones, contexto paginado y referencias. Resultados en `reports/investigador-lotes.json` y `reports/investigador-lotes-regressions.json`. `pilot_investigador_lotes.py` es un piloto real acotado de etapa 2 que utiliza una cuenta nativa ya autorizada; consume cuota, no debe ejecutarse sin autorizacion. Resultados y limitaciones en ADR-0030. No equivale a un proyecto real completado.

## Cierre real de etapa 2

verify_stage2_real.py usa API y orquestador reales, estado sintetico aislado y una cuenta nativa autorizada. Intercepta exclusivamente la entrada de etapa 3. --resume recupera el checkpoint privado ignorado por Git; requiere autorizacion y presupuesto de prueba. Ver reports/stage2-verification.md y reports/stage2-complete-real.json.

## Investigador v3

- `backend/.venv/Scripts/python.exe qa/run_v3_regressions.py`: 15 scripts de regresion; informe en reports/v3-regressions.json (incluye retest).
- `backend/.venv/Scripts/python.exe qa/verify_v3_tools_real.py`: herramientas y cache con GitHub publico, sin IA.
- `backend/.venv/Scripts/python.exe qa/verify_stage2_real.py --seconds 360 --budget 60000 --report-name stage2-v3-optimized`: corrida real de etapa 2 aislada; requiere cuenta nativa Codex previamente autorizada; usa cuota. No ejecuta etapa 3.
- `backend/.venv/Scripts/python.exe qa/verify_v3_multimotor.py`: inventario CLI y una decision real de Antigravity con cuenta existente y modelo configurado, sin abrir login ni activar creditos adicionales; requiere autorizacion y puede consumir cuota incluso si falla.

Resultados y limites en reports/investigador-v3.md. Las gramaticas nativas fijadas en backend/requirements-investigador.txt son opcionales; auditoria local Windows en reports/v3-parser-dependencies.json.

## Continuacion real de Nivel 1: etapas 4 a 8

- `backend/.venv/Scripts/python.exe qa/verify_stages4_8_real.py --through 4 --seconds 240 --report stage4-real`: copia privada del checkpoint de etapa 3; escaneos reales, sin instalar fuentes.
- `qa/screen_alternative_sources.py`: busqueda publica y preflight independiente; no ejecuta codigo de terceros.
- `qa/verify_stages4_8_real.py --resume <id-qa> --alternatives --through 6 --seconds 420 --report level1-alternative-plan-real`: recuperacion real mediante API; requiere autorizacion nativa vigente y consume cuota.
- `qa/verify_stages4_8_real.py --resume <id-qa> --through 8 --seconds 480 --report level1-schema-retry-real`: reintento real acotado; solo permite construccion tras plan exacto aprobado. Un ZIP entregado requiere comprobacion funcional independiente adicional.
- `backend/.venv/Scripts/python.exe backend/tests/test_construccion_entrega_docker.py --trasplante`: integracion controlada con Docker, Chromium y ZIP real; modelos y escaneres simulados, no equivale al piloto real.

No se modifican proyectos del usuario. Los checkpoints privados se conservan fuera de Git, se revoca el permiso de prueba al terminar y no se publica ni despliega. Ver `reports/stages4-8-verification.md` para el alcance y dictamen.
