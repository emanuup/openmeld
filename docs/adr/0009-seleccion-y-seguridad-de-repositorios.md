# ADR-0009: Todos / Sugerencias y revisión previa de repositorios

**Estado:** Implementado para revisión. Las pruebas de integración con proyectos arbitrarios siguen pendientes.

## Contexto

El usuario desea explorar todos los resultados o seleccionar bases sugeridas por el motor, sin clasificar su finalidad privada. Los escáneres anteriores se ejecutaban después de instalar y construir.

## Decisión

- Todos: resultados reales y acotados de las consultas derivadas de Grill Me (hasta tres consultas, seis resultados por consulta, deduplicados). Incluye candidatos no sugeridos y bloqueados con motivo. No equivale a todo GitHub. La elección manual nunca autoriza omitir seguridad, licencia o compatibilidad mínima.
- Sugerencias: lista predeterminada. Hasta tres candidatos pertinentes, con licencia elegible, constructor conocido, mantenimiento/tamaño aceptables, stack explícitamente solicitado comprobado por evidencia del manifiesto, y controles previos sin hallazgos. Si no hay ninguno, mostrarlo; no inventar aprobaciones.
- Resolver el commit de GitHub y descargar sin ejecutar. Validar archivo ZIP, tamaño y rutas; no extraer enlaces. Revisar manifiesto/lockfile npm, fuentes de paquetes, antivirus (Defender o ClamAV), Semgrep y Trivy antes de ejecutar. Un fallo, hallazgo o comprobación omitida no se considera aprobada. Los escáneres no certifican ausencia de malware. Los resultados se limitan a sus reglas, cobertura y bases de datos.
- Detectar indicios de SSO (OIDC/SAML y bibliotecas) y autenticación API (API key/Bearer) mediante manifiesto y archivos de texto; mostrar evidencia y distinguir de verificación funcional. Preferir ambos cuando la adecuación funcional sea similar. No confundir una API pública con autenticación ni asumir que las cuentas de OpenMeld pueden usarse en esos repositorios.
- Antes de construir cualquier selección, comprobar de nuevo el commit, escanear original y copia adaptada. Solo npm con lockfile reproducible y Docker: npm ci sin scripts de instalación, antivirus de dependencias y npm audit antes de lint/build/test. Sin red para scripts. No ejecutar directamente en el equipo. Comprobar salida sin enlaces y antivirus antes de vista previa; CSP e iframe aislados restringen comunicación y formularios. No autenticar ni utilizar credenciales reales en las vistas previas.
- Mantener licencias, atribuciones y decisión explícita del usuario. No activar automáticamente servicios de terceros.

## Consecuencias y límites

Más latencia y menos sugerencias son aceptables frente a una falsa seguridad. Escáneres faltantes, lockfiles incompatibles o Docker indisponible pueden bloquear la construcción. El motor continúa limitado a bases web npm que se puedan adaptar y servir. La vista previa aislada no demuestra que SSO o API funcionen, ni permite integraciones reales. No se afirma compatibilidad funcional universal, auditoría legal completa ni protección absoluta ante ataques desconocidos.

## Referencias

- https://trivy.dev/docs/latest/target/filesystem/
- https://trivy.dev/docs/latest/guide/coverage/language/nodejs/
- https://docs.clamav.net/manual/Usage/Scanning.html
- https://learn.microsoft.com/en-us/defender-endpoint/command-line-arguments-microsoft-defender-antivirus
