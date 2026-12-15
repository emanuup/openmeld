# Versiones y modelos de las CLI instaladas

OpenMeld utiliza el ejecutable oficial instalado en el PC, localizado mediante PATH. No instala, descarga ni conserva copias adicionales de las CLI. El usuario actualiza cada herramienta con su mecanismo oficial.

- La versión instalada se obtiene mediante `--version`; si falla, queda sin confirmar.
- El monitor `versiones_cli.py` consulta publicaciones oficiales por HTTPS como información de actualización, sin intervenir en la ejecución. Caché remota de 30 minutos.
- La interfaz vuelve a comprobar las versiones al abrirse, recuperar el foco y cada 30 minutos mientras está visible. Si cambia la versión local, actualiza el catálogo del motor seleccionado.
- Los modelos proceden de la CLI instalada: App Server en Codex, ACP en Antigravity y OpenCode, u otros mecanismos compatibles. Se consultan al abrir el selector y cada cinco minutos mientras permanece abierto y visible.
- Un listado no garantiza acceso, cuota ni autorización de ejecución. No se inventan modelos, no se sustituyen por catálogos públicos y no se cambia el modelo seleccionado silenciosamente.

## Estado comprobado en Windows

| CLI instalada | Versión observada | Catálogo |
|---|---|---|
| Codex | 0.63.0 | 4 modelos seleccionables |
| Antigravity | 1.5.30 | 4 modelos seleccionables |
| OpenCode | 1.19.6 | 363 opciones locales ACP; ejecución pendiente |
| Claude Code | 2.1.76 | Listado compatible pendiente |

Las otras nueve CLI no estaban instaladas en el equipo de prueba. Los adaptadores y sus mecanismos de autorización deben verificarse por separado.

## Pruebas

`test_versiones_cli.py`, `test_modelos_locales_cli.py`, `test_acp_catalogo.py`, `ia_modelos_locales_cli_smoke.py`, `ia_modelos_cli_real.py` e `ia_versiones_cli_smoke.py`. Las API Key conservan su integración HTTPS independiente.
