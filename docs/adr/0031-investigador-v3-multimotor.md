# ADR-0031: Investigador v3, herramientas y transporte agnosticos al proveedor

Fecha: 14 diciembre 2026. Estado: implementacion del nucleo y validacion experimental; no certificacion de produccion.

## Decision

El investigador mantiene la eleccion del usuario y el contrato estructurado de acciones. No hay cambio automatico de motor/modelo, nueva credencial obligatoria, limite acumulado de investigacion ni relajacion de SPARI o de la politica de seguridad. Se conserva el registro local de avance, commits fijados, evidencia exacta y cierre por decision del investigador.

- Reutilizar HTTPX, ya presente, con un AsyncClient por invocacion del investigador, pool de tres conexiones, sin credenciales, sin proxy de entorno ni redirecciones. Cache LRU local de 8 MiB por invocacion para datos de repositorio ya saneados, indexada por repositorio, commit y ruta. No persiste archivos completos entre sesiones. Las peticiones nuevas se interrumpen ante rate limit o fallo de conexion; el cierre/cancelacion libera el cliente. No confundir operaciones de herramienta con solicitudes HTTP.
- Incorporar mapas paginados de rutas y simbolos. La operacion mapa no genera evidencia funcional ni referencias utilizables en una clasificacion. La operacion localizar entrega rangos de codigo exactos del commit fijado, igual que leer. Se conservan los controles de rutas, repositorios conocidos, redaccion de secretos, citas completas presentadas y referencias validas. El mapa es una ayuda de navegacion, no un juicio de pertinencia.
- Tree-sitter opcional: versiones fijadas en requirements-investigador.txt (Python, JS/JSX, TS/TSX); worker separado con Python -I, entrada saneada por stdin, entorno minimo, directorio temporal, limite de entrada 256 KiB y espera acotada. No importa ni ejecuta codigo del repositorio investigado. Fallback AST/lexico si no se dispone de gramaticas. La separacion del proceso no equivale a una sandbox del sistema operativo; no se presenta como aislamiento fuerte frente a un fallo nativo del parser.
- No incorporar las aplicaciones completas Repomix o Aider ni aceptar configuracion ejecutable de repositorios remotos. Se adopta el concepto de mapa y contexto focalizado, no se copia su codigo.
- Capa comun de transporte canal.py: comprobacion viva del catalogo en cada llamada, vinculada a adaptador, sesion, modelo, revision y huella del ejecutable. El adaptador puede reutilizar la validacion del mismo turno, nunca de otro turno ni tras su cierre. Revalidacion de identidad antes de lanzar inferencia; no se conservan credenciales en el token. Codex elimina una consulta duplicada de catalogo en el mismo turno. Los adaptadores base y Antigravity verifican el vinculo antes de ejecutar. Telemetria comun: total, validacion_modelo_identidad, adaptador y proceso_inferencia cuando se ha instrumentado el CLI. El tiempo de proceso incluye lanzamiento y respuesta, no equivale a computo puro del modelo.
- ACP se conserva donde ya es compatible para descubrimiento de catalogo de Antigravity. Las sesiones persistentes de inferencia NO se activan: la negociacion de ACP o el soporte stream-json en una ayuda CLI no acreditan por si solos equivalencia de permisos, aislamiento, identidad vigente, salida estructurada, contabilidad por turno y cancelacion. Cada adaptador debera demostrar dichas propiedades antes de anunciar esa capacidad. Codex App Server puede consultar metadatos; la inferencia sigue por la via restringida existente. Antigravity ACP instalado no ofrece en su subcomando ACP las mismas opciones de configuracion de plan y esquema que su modo print. Stream-json es una via candidata, no una certificacion. El catalogo/registro de proveedores no se amplia automaticamente (Claude CLI no esta registrado como proveedor activo).

## Dependencias y procedencia

La auditoria de las cuatro ruedas oficiales PyPI para Windows verifico los SHA-256 publicados, las licencias MIT en los archivos y consulto OSV para las versiones exactas, sin avisos devueltos. No se ejecutaron scripts de instalacion de repositorios investigados. Instalacion de ruedas fijadas en el entorno virtual local, sin dependencias ni acceso a indice durante la instalacion. No equivale a una auditoria exhaustiva de binarios ni a certificacion de paquetes en otras plataformas. Ver qa/audit_parser_wheels.py y qa/reports/v3-parser-dependencies.json.

Referencias tecnicas:
- https://github.com/agentclientprotocol/python-sdk y https://agentclientprotocol.com/ : protocolo, permisos y sesiones; evaluado, sin nueva dependencia ACP.
- https://github.com/tree-sitter/py-tree-sitter y repositorios oficiales de gramaticas tree-sitter-python, tree-sitter-javascript y tree-sitter-typescript: analisis estatico incorporado.
- https://repomix.com/guide/code-compress : contexto basado en estructura.
- https://aider.chat/docs/repomap.html : navegacion de repositorios.
- https://www.python-httpx.org/async/ : ciclo de vida y reutilizacion de clientes.
- https://antigravity.google/docs/cli/headless : candidato de transporte streaming; comprobacion de opciones en binario instalado.

## Validacion

Ver qa/reports/investigador-v3.md, v3-tools-real.json, v3-regressions.json, stage2-v3-baseline.json, stage2-v3-optimized.json y v3-multimotor.json. Los topes del benchmark son limites de experimentacion, no del producto. Las respuestas de fixture se distinguen de las inferencias reales y un cierre interceptado de etapa 3 no verifica etapas posteriores. No se declara objetivo de rendimiento hasta disponer de un cierre y comparacion equivalentes.
