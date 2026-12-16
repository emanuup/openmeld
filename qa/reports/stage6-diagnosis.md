# Diagnostico focalizado: cierre de Orquestacion y preparacion de etapas 7-8

Fecha: 14 diciembre 2026. Solo diagnostico: no nueva inferencia, aprobacion,
construccion ni cambio de motor. Checkpoint privado del Nivel 1
eddbd0808270beb4 conservado byte a byte. Reproduccion:
`backend/.venv/Scripts/python.exe qa/diagnose_stage6.py`.

## Hechos comprobados

1. El ultimo experimento termino por el plazo de QA de 480 s. No por
   agotamiento del presupuesto. La propuesta final de los ocho criterios,
   nueve referencias y una infraestructura Docker esta guardada, pero no
   existe plan definitivo aprobado. Uso acumulado: 62938/120000 estimados.
2. La telemetria acumulada de los intentos de planificacion registra 24
   llamadas intentadas, 4 errores/interrupciones, 617.186 s en total,
   139.498 s de validacion de identidad/modelo, 446.343 s de proceso CLI,
   31.345 s adicionales del adaptador. El tiempo del proceso incluye
   arranque y respuesta, no es computo puro del modelo. La llamada posterior
   de orquestacion registra 10.922 s y un error/interrupcion. No permite
   distinguir cancelacion por plazo de un fallo propio del proveedor.
3. La clave actual de estado_planificacion incluye toda config de conexion,
   incluida sesion/revision revocable. Reproduccion de la expresion real con
   dos sesiones sinteticas: mismos requisitos, fuentes/sha, modelo y ajuste
   producen claves diferentes. No se modificaron permisos. El replay de
   planificador.proponer con el archivo aprobado y la identidad del avance
   recupera la propuesta identica sin llamar a IA. Las ocho historias pasan
   construir_historias con dependencias por defecto SOLO como prueba
   estructural; no es coordinacion ni autorizacion real.
4. coordinar transmite 42012 bytes (propuesta sola 41322); reserva preventiva
   estimada 47403, saldo estimado 57062. La reserva no explica por si sola
   esta interrupcion. Una proyeccion offline conserva los ocho criterios,
   sus enfoques, archivos, deltas, IDs de referencias, comprobaciones,
   subtareas, infraestructura, carencias y tareas: 12390 bytes, -70.51%.
   No se midio ahorro de latencia, tokens reales o calidad de respuesta.
5. Bloqueo futuro de construccion reproducido: el plan exige npm ci --offline
   en node:22-bookworm-slim sin suministro de cache npm. Archivo de fuente
   conservado y hash coincide con auditoria previa. En contenedor desechable
   con la imagen local, red deshabilitada, usuario 1000:1000, raiz de solo
   lectura, solo package.json y package-lock.json del commit (47 entradas),
   npm ci --offline --ignore-scripts --no-audit --no-fund devolvio exit 1,
   ENOTCACHED, en 4.62 s. No se instalaron paquetes nuevos, no se ejecutaron
   scripts ni aplicacion, se elimino el contenedor. Vite ya tiene una ruta
   npm especifica con instalacion sin scripts y controles posteriores;
   evaluar si es suficiente y compatible, no cambiar perfil a escondidas.
6. Cobertura de pruebas: solo uno de los ocho criterios tiene comprobacion
   explicita en la propuesta, los otros siete conservan sus enfoques.
   No es bloqueo estructural: tester-v3 genera escenarios/casos y revisa
   cobertura posteriormente. Sin embargo el repertorio real de acciones
   permite recargar, no reiniciar el proceso ni cambiar viewport; el
   contexto se crea a 1280x800. El detector de pruebas tecnicas tampoco
   reconoce el criterio exacto sobre conservar tareas tras recargar y
   reiniciar. Falta prueba automatica especifica de ciclo de vida para este
   caso, y de uso movil. No se ha probado que el producto final acepte
   incorrectamente esos requisitos; se confirma una carencia de capacidad
   y una posibilidad de cobertura insuficiente. No hay app real construida.

## Solucion propuesta (no implementada)

P0: separar identidad estable del contrato de la autorizacion vigente.
Conservar fases fuente verificada / propuesta / coordinacion / contrato
materializado / aprobacion. Reutilizar el ZIP local por hash exacto,
mantener/revalidar controles segun politica, comprobar propietario y
autorizacion actual antes de inferir. Cambios de requisitos, fuentes,
versiones, roles/modelos relevantes o politicas invalidan solo etapas
afectadas. Una nueva sesion no debe descartar automaticamente trabajo
no secreto del mismo proyecto; otro usuario no puede acceder al estado.
Nunca reutilizar credenciales antiguas ni autorizar automaticamente.

P0: completar preparacion de dependencias ANTES de aceptar un plan que
necesita build offline. Evaluar primero la ruta Node/Vite existente,
sin sustituir el perfil aprobado sin revision. Para Docker general,
adquisicion controlada de artefactos exactos del lock con integridad,
procedencia, seguridad/licencias y cache privada; instalacion sin scripts;
build/runtime aislados y offline, no habilitar red generica ni instalar
dependencias inventadas. Pruebas en frio/caliente, cache ausente/corrupta,
lock cambiado y controles obligatorios.

P1: coordinar solo con vista compacta de criterios, cambios, conflictos
de archivos y dependencias, manteniendo contrato completo en servidor.
Conservar decision del Orquestador; validar que el DAG use criterios
literales, no contenga ciclos y no omita historias. Si un fallo de formato
es recuperable, reintentar esa fase sin repetir la propuesta. Medir por
fase y proveedor, presupuesto sin incrementar automaticamente.

P1: matriz de obligaciones verificables antes de aprobar (sin inventar
locators antes de construir), tester independiente contra UI real.
Anadir herramientas controladas de viewport movil y reinicio de runtime
del mismo proyecto QA con estado persistente conservado, sin comandos
arbitrarios ni cambiar el origen/navegador de forma que invalide la prueba.
Probar implementaciones positivas y negativas: estado solo en memoria,
solo reload, CSS movil roto, idioma parcial, CRUD incorrecto. No aprobar
por texto visible ni quitar los controles existentes.

P2: benchmark limpio y reanudaciones forzadas en cada frontera, validar
proveedores con el contrato comun (real donde autorizados/disponibles),
despues construir y comprobar los ocho requisitos del piloto real,
reconstruir ZIP independientemente. No declarar etapas 7-8 ni producto
certificados hasta obtener evidencia de esas pruebas.

## Alcance y evidencia

`stage6-diagnosis.json` contiene las mediciones del replay y del sondeo
Docker. `level1-schema-retry-real.json` contiene el plazo del experimento.
Archivos inspeccionados: orquestacion.py (preparar y clave_plan),
agentes/planificador.py (proponer/coordinar), orquestacion_v2.py
(construir_historias), runtime_docker.py, validacion/motor.py,
agentes/tester_e2e.py, validacion/interacciones.py y navegador.py.
No se ha cambiado el codigo de produccion en esta revision.
No se ha certificado todo el producto ni se conoce la causa exacta
de cada interrupcion historica de CLI.
