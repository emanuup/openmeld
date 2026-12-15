# Detección de CLI y estado de conexión

En modo local, OpenMeld detecta ejecutables de su catálogo mediante PATH y, en Windows, la carpeta global npm del usuario. La versión se consulta con --version del ejecutable detectado. Se excluye el shim de Copilot de VS Code que no contiene la CLI real. Detectar una instalación no confirma autenticación ni compatibilidad del adaptador. No se enumeran ejecutables arbitrarios ni se exponen rutas de instalación al frontend.

La lista se divide en «CLI detectadas en tu equipo» y «No detectadas», con conexiones activas primero dentro de cada grupo. La búsqueda filtra ambos grupos; las no detectadas ofrecen «Cómo instalar». El candado abierto se muestra exclusivamente cuando el backend confirma una conexión utilizable. Un adaptador pendiente no se puede seleccionar aunque se detecte el ejecutable. Cursor y Gemini siguen sin login soportado en Windows. La autorización de Codex reutiliza la cuenta local cuando el usuario lo autoriza y su identidad es verificable. OpenMeld no descarga ni administra binarios duplicados.

Pruebas: catálogo real local en escritorio/móvil, y transición de candados con respuestas controladas, sin iniciar sesiones ni consumir tokens.
