# QA - mini-SWE-agent, constructor ligero

Origen: SWE-agent/mini-swe-agent v2.4.6, commit a83fcae82d2a08f0ee0c688f9d137b3566c097f8, MIT. Huellas originales/adaptadas en UPSTREAM.json; licencia original preservada. Sin instalar distribucion, OpenHands, LiteLLM ni nuevas dependencias; no inferencias reales adicionales.

## Ejecucion
- test_constructor_universal.py: PASS (nucleo importado, dispatch, observacion, reanudacion, pausa, alcance, huellas).
- test_ensamblaje_v4.py: PASS.
- test_orquestacion_v3_runtime.py: PASS, incluido navegador real.
- test_ensamblaje_v4_docker.py --mini, job 79: exit 1. El fallo de import inducido se devolvio al constructor y se corrigio en el segundo turno; build final OK. El harness no servia FastAPI para el humo de la vista previa estatica. Se corrigio solo el harness, servidor loopback real, sin relajar gates.
- Mismo comando job 80: exit 0 (107.971 s). Modelo y escaneres controlados; Docker/npm/Chromium reales, base y dos donantes ordinarios de fixture. Fallo real de build, diagnostico recibido en el siguiente turno y correccion controlada, revision, E2E protegido, ZIP generado por el producto, procedencia exacta y reconstruccion independiente del ZIP con nueva interaccion funcional. No equivale a integracion autonoma de repositorios publicos por un LLM real.

Piloto publico 7d93a61f24bc508e: dos repositorios admitidos y seleccionados, 44574/120000 tokens estimados, sin plan ni ZIP. No se modifico su DB; bloqueo previo de esquema CLI pendiente. No se elimina cache Docker compartida. No commits/push/deploy/publicacion.
