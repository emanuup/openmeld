# Desarrollo local en Windows

Desde la raiz: doble clic en DESARROLLO.cmd, o ejecutar `.\DESARROLLO.cmd` en una terminal. El lanzador comprueba dependencias, inicia FastAPI y Vite en puertos fijos, verifica la lista de proveedores a traves del proxy y abre /inicio. Para reiniciar procesos identificados del repositorio: `.\DESARROLLO.cmd -Reiniciar`. No se detienen servicios ajenos deliberadamente. Los logs se escriben en ~/.openmeld/dev.

Se habilita OPENFORGE_LOCAL=1 solamente en el proceso local, sin relajar las restricciones de la API de claves. API keys personales: OpenAI, Claude y Gemini; guardado opcional DPAPI en ~/.openmeld/credenciales, asociado a la sesion del navegador. Usar siempre localhost:5173 para conservar la misma sesion. No editar .env para introducir claves desde la UI. Los datos de desarrollo existentes en backend/data/db.json se conservan si existen; no se migran automaticamente.

El puerto 8765 queda reservado para la aplicacion integrada. El lanzador no modifica Git, no despliega ni hace llamadas a proveedores de IA.
