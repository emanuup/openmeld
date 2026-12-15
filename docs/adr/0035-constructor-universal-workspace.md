# ADR-0035 - Constructor comun y workspace aislado

**Estado:** incremento experimental; integracion de SDK externos y certificacion de entrega real pendientes.
**Fecha:** 14 dic 2026 (Colombia).

## Decision
Separar el contrato del constructor de los proveedores. `Motor` define la propuesta de operaciones acotadas; `MotorConectado` usa la conexion autorizada y presupuesto existentes de OpenMeld. No introduce proveedor preferente ni credenciales en el workspace. Este adaptador aun usa llamadas estructuradas, no es una sesion de agente OpenHands ni ACP.

La ruta `workspace-vite-v1` solo se propone para base Vite estatica y donantes de lectura, sin runtime/montajes ni dependencias nuevas. El plan aprobado y sellado contiene el marcador y preparacion verificada. Se fija la imagen Docker, valida lock, instala sin scripts, comprueba antivirus, npm audit y licencias. Se mantiene la autorizacion de archivos y atribucion de fuentes. La propuesta se materializa en copia temporal, compila y abre Chromium; los errores de build se devuelven al constructor, la revision independiente precede al checkpoint, y Tester independiente y gates de entrega siguen vigentes. No se concede shell arbitrario ni adquisicion general de paquetes.

## Evaluacion externa
OpenHands SDK 1.69.0 requiere Python >=3.12; backend 3.11.9. El dry-run de wheels binarios en imagen oficial fijada fallo porque func-timeout>=4.3.5 no dispone de wheel admitida; el intento SDK sin tools termino por timeout. No se obtuvo lock completo. No se instalaron SDK, tools, LiteLLM ni ACP. El ACPAgent examinado delega herramientas a agentes externos y autoaprueba permisos; se requiere control verificable de ejecucion, aislamiento y presupuesto antes de habilitarlo. No ejecutar imagenes o dependencias no auditadas. Referencias: https://github.com/OpenHands/software-agent-sdk , https://github.com/BerriAI/litellm , https://github.com/agentclientprotocol/agent-client-protocol . Resultados: qa/reports/constructor-sdk-resolution.json y constructor-sdk-core-resolution.json.

## Evidencia y limites
Regresion controlada test_constructor_universal.py: copias exactas y atribucion, rechazo de rutas no aprobadas, manifiesto protegido, elegibilidad y marcador de plan. test_ensamblaje_v4.py superado. Py_compile y git diff --check superados (avisos CRLF preexistentes). No son pruebas de construccion real del nuevo motor.

Piloto publico 7d93a61f24bc508e: proteccion y seleccion oficiales completadas con dos repositorios MIT. Job 75 fallo en esquema de respuesta de CLI; se conservaron seis referencias. Se acoto el esquema al perfil estatico (7812 a 4781 bytes JSON) y se reintento con job 78; exit 2, mismo diagnostico de esquema, sin plan sellado ni ejecucion del constructor. 44574/120000 tokens estimados contabilizados, 75426 restantes, 44 respuestas aceptadas. El contador no acredita el consumo real de respuestas fallidas. Sin cambio de presupuesto, motor, DB anterior ni edicion manual de la app. No existe ZIP de este piloto.

El siguiente paso es resolver el contrato de respuesta del adaptador con evidencia reproducible y completar el plan y construccion real sin eludir proteccion; luego auditar e integrar SDK externo en entorno separado y certificar modos API/local/CLI con presupuestos autorizados.
