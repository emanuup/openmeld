# Workspace privado de OpenMeld

El workspace contiene exclusivamente código de terceros y artefactos de ejecución; el código de OpenMeld y la base de datos mantienen sus ubicaciones actuales.

En el modo PC habitual se crea automáticamente en `%USERPROFILE%\.openmeld\workspace\` (Windows), o `~/.openmeld/workspace/` en otros sistemas. Si el archivo de datos se configura en otra carpeta externa, el workspace queda junto a ese archivo. En despliegues no locales usa el directorio de datos del servidor. El caso de una base de datos de desarrollo dentro del repositorio conserva el archivo antiguo pero crea el nuevo workspace en el perfil del usuario.

```text
workspace/
  repositories/<project-id>/<commit>.zip
  projects/<project-id>/repo/
  projects/<project-id>/preview/
  projects/<project-id>/capture.png
  projects/<project-id>/deploy/
  quarantine/repo-*/source/
  exports/<project-id>.zip
```

- `repositories`: archivo original del commit elegido, guardado únicamente tras superar el análisis previo. No se ejecuta desde aquí.
- `projects`: copia de trabajo, adaptación y artefactos por proyecto. Las futuras integraciones de múltiples repositorios deben conservar el aislamiento por componente.
- `quarantine`: extracción temporal para los controles previos. Se elimina al finalizar la inspección, también ante un error normal. No es una frontera de seguridad del sistema operativo.
- `exports`: entregas ZIP.

Los lectores de entregas, vistas previas, capturas y despliegues antiguos conservan acceso a los archivos previos sin migrarlos. El borrado confirmado desde el historial elimina el documento local, sus eventos, slug y las rutas nuevas y antiguas del proyecto; si Supabase está configurado, elimina y verifica también su fila (eventos mediante cascada). No sigue enlaces de directorios padre ni borra credenciales, copias descargadas, respaldos o despliegues externos. No es un borrado forense. Si un paso falla, conserva el registro para reintentar. Todas las nuevas escrituras se dirigen al workspace. Git y los contextos Docker excluyen carpetas llamadas `workspace`; el empaquetado de escritorio utiliza su lista explícita de archivos de aplicación.

El workspace no cambia los controles de licencia, revisión de seguridad, Docker ni autorización del usuario (ADR-0009). No guarda credenciales de IA. No implementa todavía la selección múltiple, el agente integrador ni la autenticación compartida SSO/API. No se descargan repositorios al crear las carpetas.
