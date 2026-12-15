# ADR-0036 - Reutilizar el nucleo de mini-SWE-agent

**Decision:** retirar OpenHands como candidato activo. Sustituye la propuesta de SDK externo de ADR-0035, no elimina la evidencia historica ni modifica planes aprobados. No habia dependencia OpenHands instalada en el backend; las imagenes Docker locales se conservan para no afectar otros proyectos.

**Origen:** https://github.com/SWE-agent/mini-swe-agent , v2.4.6, commit `a83fcae82d2a08f0ee0c688f9d137b3566c097f8`, MIT (Kilian A. Lieret y Carlos E. Jimenez). `backend/app/agentes/vendor/minisweagent/UPSTREAM.json` registra SHA-256 originales y adaptados, y `LICENSE.md` conserva la licencia completa. Se reutilizan DefaultAgent, excepciones y merge de serializacion, sin instalar la distribucion, LiteLLM, Jinja2, interfaz CLI ni configuracion global. Adaptaciones limitadas: async, imports relativos, plantilla literal, sin escritura de trayectorias o logs de prompts; pydantic ya existente.

## Integracion

`constructor_universal.py` conecta Model al transporte existente de OpenMeld (API, local, CLI) y Environment al workspace autorizado. El `DefaultAgent.run` ejecuta un turno de consulta/accion/observacion por intento de historia V2; el bucle V2 existente conserva los limites de correccion, presupuesto, pausa, borradores y checkpoints. No se crea otro orquestador. El entorno materializa operaciones sobre archivos aprobados, copia donantes verificables, compila con Docker y abre Chromium antes de revision independiente. Los diagnosticos de build pasan al siguiente intento. No concede terminal arbitraria ni nuevas dependencias, ni credenciales dentro del sandbox. Los agentes CLI externos no se convierten por ello en agentes ACP completos.

El perfil nuevo `workspace-miniswe-v1` queda dentro de la propuesta sellada; un perfil explicito anterior no puede caer silenciosamente a otro constructor. La preparacion Vite/npm conserva lock y controles obligatorios. No cambia presupuestos ni permisos. La primera implementacion sigue limitada a Vite estatico y dependencias fijadas, no es ensamblaje universal certificado.

## Validacion

`backend/tests/test_constructor_universal.py`: huellas y licencia vendor, ejecucion real del nucleo importado con transporte controlado, dispatch de entorno, observacion, recuperacion sin llamada adicional, pausa y alcance. Regresion `test_ensamblaje_v4.py` superada. Variante `test_ensamblaje_v4_docker.py --mini` reutiliza el escenario controlado existente, con un fallo de import real deliberado, diagnostico de compilacion y correccion programada, navegador y entrega; ver informe QA para resultado.

El piloto publico `7d93a61f24bc508e` conserva las fuentes admitidas y 44574/120000 tokens estimados registrados. No se reintento el planificador CLI en este cambio porque el error de esquema previo sigue pendiente de diagnostico. No se afirma que el piloto llegue a la etapa 8. Ninguna instalacion de terceros en el host, inferencia adicional, commit, push, publicacion o despliegue.

QA: variante Docker --mini job 80 exit 0, fallo real de build y correccion controlada, dos donantes ordinarios de fixture, E2E protegido, ZIP y reconstruccion independiente en Chromium. Primer intento fallo por preview HTTP del harness, corregido sin cambiar criterios. Modelos y escaneres controlados; no certificacion publica. Ver qa/reports/constructor-miniswe-verification.md.


Validacion publica posterior: plan `mPt-x-VTmxFE2sfp`, dos historias revisadas, checkpoint `checkpoint-39591ecb73b3e0960c001fcb`; dos fuentes publicas reales y funcion CSV donada verificada. Reconstruccion independiente Docker/Chromium, 2/2 criterios, sin inferencia adicional ni cambios manuales del checkpoint. La etapa 8 exige ademas el cierre E2E protegido y la auditoria del ZIP. Ver `qa/reports/v4-real-pilot-7d93a61f24bc508e.md` y `qa/reports/v4-independent-7d93a61f24bc508e-checkpoint.json`.
