import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { SiteHeader, SiteFooter, StartLink } from "@/components/SiteChrome";
import "./Documentacion.css";

const INDICE = [
  ["introduccion", "Qué es OpenMeld"],
  ["alcance", "¿Me sirve para mi proyecto?"],
  ["empezar", "Cómo empezar"],
  ["proceso", "Las ocho etapas"],
  ["configurar-ia", "Cómo conectar tu IA"],
  ["inteligencia-artificial", "IA y consumo de tokens"],
  ["presupuesto-ia", "Cómo aplicar un presupuesto"],
  ["seguridad", "Seguridad y licencias"],
  ["entrega", "Qué recibes al finalizar"],
  ["bloqueos", "Si algo no funciona"],
  ["ods", "Nuestro aporte a los ODS"],
] as const;

const ETAPAS = [
  ["Te entiende", "OpenMeld conversa contigo para definir las funciones que necesitas. Puedes aclarar y confirmar los requisitos antes de buscar."],
  ["Busca lo que ya existe", "Los agentes investigan repositorios de GitHub y examinan código relevante. Encontrar una coincidencia no demuestra que la función ya esté resuelta."],
  ["Califica", "Evalúan qué puede reutilizarse, la arquitectura, la compatibilidad, el trabajo de adaptación y las licencias."],
  ["Verificador", "Revisa las fuentes con controles de seguridad antes de construir. Los riesgos sin resolver impiden instalar o ejecutar el código."],
  ["Eliges", "La base y los complementos recomendados aparecen primero. Pulsa la nota para ver qué aporta cada uno."],
  ["Orquestación", "Los agentes preparan el plan de integración y las comprobaciones. Tú autorizas el alcance del trabajo."],
  ["Construye e integra", "Los agentes reutilizan, adaptan y conectan el código compatible dentro del alcance aprobado, sin modificar los repositorios originales."],
  ["Lo prueba como cliente", "Los agentes prueban las funciones en un navegador real, intentan corregir los defectos y repiten las pruebas. No necesitas dirigir las correcciones técnicas."],
] as const;

export default function Documentacion() {
  const [seccionActiva, setSeccionActiva] = useState<string>(INDICE[0][0]);

  useEffect(() => {
    let frame = 0;
    const actualizar = () => {
      const cabecera = document.querySelector(".om-site-header");
      const limite = (cabecera?.getBoundingClientRect().bottom ?? 64) + 56;
      let actual: string = INDICE[0][0];
      for (const [id] of INDICE) {
        const seccion = document.getElementById(id);
        if (seccion && seccion.getBoundingClientRect().top <= limite) actual = id;
      }
      setSeccionActiva(actual);
    };
    const programar = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(actualizar);
    };
    programar();
    window.addEventListener("scroll", programar, { passive: true });
    window.addEventListener("resize", programar);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", programar);
      window.removeEventListener("resize", programar);
    };
  }, []);

  useEffect(() => {
    const anterior = document.title;
    document.title = "Documentación | OpenMeld";
    return () => { document.title = anterior; };
  }, []);

  return <div className="oml om-docs">
    <SiteHeader />
    <main className="oml-shell om-docs-layout">
      <aside className="om-docs-sidebar">
        <nav aria-label="Índice de documentación">
          <p className="oml-kicker">Guía de OpenMeld</p>
          {INDICE.map(([id, title]) => <Link key={id} to={{pathname:"/documentacion",hash:"#"+id}} aria-current={seccionActiva===id?"location":undefined}>{title}</Link>)}
        </nav>
      </aside>
      <article className="om-docs-content">
        <header className="om-docs-intro">
          <p className="oml-kicker">Documentación · Versión alpha</p>
          <h1>Aprende a utilizar OpenMeld.</h1>
          <p>Descubre si OpenMeld es adecuado para tu idea y cómo llegar a una aplicación comprobada. Puedes consultar toda esta guía sin conectar una IA, crear un proyecto ni consumir tokens.</p>
        </header>
        <section id="introduccion">
          <h2>Qué es OpenMeld</h2>
          <p>OpenMeld combina software de código abierto con agentes de inteligencia artificial. Con nuestra propuesta de Vibe Assembly, los agentes investigan qué partes de tu idea pueden reutilizarse, adaptan las que encajan, desarrollan lo que falta y comprueban el resultado.</p>
          <p>Tu papel es explicar lo que necesitas, confirmar los requisitos, elegir qué repositorios reutilizar y autorizar el plan. El trabajo de programación, pruebas y correcciones corresponde a los agentes, dentro del alcance autorizado. Puedes leer más sobre <Link to="/blog/vibe-assembly">Vibe Assembly</Link> y su fundamento metodológico.</p>
        </section>
        <section id="alcance">
          <h2>¿Me sirve para mi proyecto?</h2>
          <p>La versión actual está orientada a aplicaciones web compatibles con el motor de integración y validación. No necesitas elegir un sector de negocio predeterminado. El constructor V2 puede elegir herramientas y gestores nativos de dependencias dentro de Docker, sin una lista cerrada de tecnologías. Eso no implica compatibilidad demostrada con todos los lenguajes y arquitecturas: pip cuenta con una prueba completa de aprovisionamiento y reconstrucción; Go tiene bloqueos de seguridad en las imágenes evaluadas, y otros gestores requieren validación específica.</p>
          <h3>Ideas que puedes explorar</h3>
          <ul>
            <li>Un tablero para organizar tareas y prioridades.</li>
            <li>Un catálogo, portafolio o página para tu negocio.</li>
            <li>Una herramienta de inventario con operaciones y datos de ejemplo.</li>
          </ul>
          <p>Son ideas orientativas, no aplicaciones previamente certificadas. La viabilidad depende de los repositorios disponibles, sus licencias y las funciones que se puedan comprobar.</p>
          <h3>Cuándo necesitas una evaluación adicional</h3>
          <p>Si necesitas cuentas de usuario, pagos reales, inicio de sesión empresarial (SSO), bases de datos externas, integraciones privadas, aplicaciones móviles nativas o servicios distribuidos, no des por hecho que la alpha puede entregarlos. Algunas de estas capacidades requieren pruebas e integraciones que el motor aún no admite de forma general.</p>
          <p>Existe un perfil local limitado para ciertos registros de datos compatibles. No incluye autenticación ni está destinado a almacenar información sensible.</p>
          <div className="om-docs-note">
            <h3>Antes de iniciar</h3>
            <p>Piensa en las funciones imprescindibles, si los datos deben conservarse al cerrar la aplicación y si necesitas conectar servicios externos. Si necesitas una solución de producción certificada o manejar información confidencial, esta alpha no debe ser tu única garantía.</p>
          </div>
        </section>
        <section id="empezar">
          <h2>Cómo empezar</h2>
          <ol className="om-docs-steps">
            <li><strong>Describe tu idea.</strong> En <Link to="/inicio">Crear mi proyecto</Link>, explica qué problema quieres resolver y quién utilizará la aplicación.</li>
            <li><strong>Conecta tu IA.</strong> Elige un motor y un modelo disponibles. Consulta <Link to="/documentacion#configurar-ia">cómo conectar tu IA</Link> para seguir los pasos según el método que prefieras.</li>
            <li><strong>Configura tu presupuesto (opcional).</strong> Si quieres limitar el consumo estimado de IA, abre «Presupuesto de IA (opcional)», escribe una cantidad y pulsa «Aplicar presupuesto». Consulta la <Link to="/documentacion#presupuesto-ia">guía de presupuesto</Link> antes de pulsar «Buscar soluciones».</li>
            <li><strong>Confirma lo que necesitas.</strong> Responde las preguntas de OpenMeld, revisa los requisitos y pulsa «Confirmar y buscar».</li>
            <li><strong>Elige las fuentes.</strong> Consulta el informe del Verificador. Si quieres una segunda opinión, pulsa «Validar informe con IA». Puedes hacerlo una vez por informe y consume tokens. Las recomendaciones aparecen primero. Pulsa la nota de cada repositorio para ver qué aporta y marca los que quieras usar. Solo puedes elegir repositorios calificados con evidencia de código y controles completos. Si quedan calificaciones pendientes entre los que pasaron los controles, complétalas con el botón de «Tu selección». Esta consulta consume tokens y puede cambiar las recomendaciones. En «Tu selección» puedes cambiar la base o quitar complementos antes de pulsar «Continuar a Orquestación».</li>
            <li><strong>Autoriza la construcción.</strong> Continúa a Orquestación, prepara el plan y confirma su alcance. Los agentes realizan el resto del trabajo técnico.</li>
          </ol>
          <h3>Un ejemplo de idea bien explicada</h3>
          <blockquote>Necesito un tablero de tareas para mi equipo. Quiero crear tareas, cambiar sus prioridades y moverlas entre columnas. Debe mostrar las tareas pendientes y completadas. Quiero probarlo con datos ficticios.</blockquote>
          <p>No tienes que escribir instrucciones de programación. Describe acciones y resultados que puedas reconocer cuando la aplicación esté lista.</p>
        </section>
        <section id="proceso">
          <h2>Las ocho etapas</h2>
          <p>OpenMeld te muestra el avance del proyecto mientras sus agentes trabajan. Solo tienes que intervenir cuando corresponde confirmar una decisión o resolver un bloqueo que necesita tu autorización.</p>
          <ol className="om-docs-flow">
            {ETAPAS.map(([title, description]) => <li key={title}><h3>{title}</h3><p>{description}</p></li>)}
          </ol>
        </section>
        <section id="configurar-ia">
          <h2>Cómo conectar tu IA</h2>
          <p>Los agentes necesitan un motor de inteligencia artificial y un modelo autorizado para trabajar. En <Link to="/inicio">Crear mi proyecto</Link>, pulsa «Configurar IA». Encontrarás tres métodos de conexión: API Key, CLI y LLM local. Solo necesitas configurar uno para comenzar.</p>
          <dl>
            <dt>API Key · Con una clave de tu proveedor</dt>
            <dd>Para utilizar un servicio de IA en Internet, con una cuenta y permisos de API. El proveedor puede cobrar por el consumo.</dd>
            <dt>CLI · Con una herramienta instalada en tu equipo</dt>
            <dd>Para aprovechar una herramienta de IA compatible que ya utilizas o que puedes instalar y autorizar oficialmente. Se aplican las condiciones y cuotas de tu cuenta.</dd>
            <dt>LLM local · Con un modelo en tu computadora</dt>
            <dd>Para ejecutar la inferencia en tu propio equipo mediante un motor local compatible. Necesitas memoria y capacidad de procesamiento suficientes.</dd>
          </dl>
          <h3 id="conexion-api">1. Conectar mediante API Key</h3>
          <p>Una API key es una clave privada que permite a OpenMeld solicitar respuestas a un proveedor de IA. No es la contraseña de tu cuenta.</p>
          <ol className="om-docs-steps">
            <li>En «Configurar IA», selecciona <strong>API Key</strong> y busca el proveedor que deseas utilizar, por ejemplo, OpenAI, Claude, Gemini u OpenRouter.</li>
            <li>Pulsa «Configurar» y luego «Obtener mi API key». Se abrirá la página oficial del proveedor, donde puedes crear una clave y habilitar el acceso o la facturación cuando corresponda.</li>
            <li>Copia la clave y pégala exclusivamente en el campo «Clave API» de OpenMeld.</li>
            <li>Pulsa «Buscar modelos» y selecciona uno del catálogo. Si el catálogo no está disponible, puedes introducir el identificador exacto publicado por el proveedor.</li>
            <li>Si aparece «Recordar en este equipo», decide si deseas conservar la clave cifrada en Windows. Si no eliges recordarla, la conexión API permanece en memoria durante la sesión.</li>
            <li>Pulsa «Conectar y comprobar». Esta comprobación puede consumir cuota del proveedor. Cuando se confirme, el modelo queda seleccionado para el proyecto. Pulsa «Listo».</li>
          </ol>
          <p>Una suscripción a un chat de IA no implica necesariamente acceso a su API. Comprueba los permisos, el saldo y las tarifas de tu cuenta. «Buscar modelos» no ejecuta inferencia ni guarda la clave.</p>
          <h3 id="conexion-cli">2. Conectar mediante CLI</h3>
          <p>Una CLI es una herramienta que funciona mediante la terminal de tu equipo. OpenMeld detecta las herramientas compatibles instaladas y utiliza su mecanismo oficial de autorización.</p>
          <ol className="om-docs-steps">
            <li>Selecciona <strong>CLI</strong> en «Configurar IA». Consulta cuáles están detectadas en tu equipo y cuáles tienen una integración habilitada.</li>
            <li>Si la herramienta no está instalada, pulsa «Cómo instalar» y sigue su guía oficial. Cuando corresponda, puedes copiar el comando de instalación mostrado por OpenMeld y ejecutarlo en la terminal.</li>
            <li>Regresa a OpenMeld y actualiza las conexiones o pulsa «Comprobar instalación». Si acabas de instalar la CLI y sigue sin aparecer, revisa su instalación y reinicia OpenMeld si es necesario.</li>
            <li>Pulsa «Configurar» y «Conectar y comprobar» cuando estén disponibles. Completa la autorización en el navegador o la terminal oficial. Si ya tienes una cuenta conectada, puedes elegirla directamente.</li>
            <li>Vuelve a OpenMeld y pulsa «Comprobar conexión» si todavía está pendiente. No compartas contraseñas ni códigos fuera del flujo oficial.</li>
            <li>Elige la conexión, abre el selector «Motor de IA» y selecciona un modelo disponible. Pulsa «Listo».</li>
          </ol>
          <p>Una CLI instalada no equivale a una cuenta autorizada ni a un modelo listo. Algunas herramientas o versiones todavía tienen compatibilidad pendiente; OpenMeld muestra ese estado en lugar de ofrecer una ejecución no comprobada.</p>
          <h3 id="conexion-local">3. Conectar un LLM local</h3>
          <p>OpenMeld detecta modelos de texto disponibles en Ollama y LM Studio. La instalación del motor y la descarga de modelos se hacen en sus aplicaciones oficiales, no desde OpenMeld.</p>
          <ol className="om-docs-steps">
            <li>Instala <a href="https://ollama.com/download" target="_blank" rel="noreferrer">Ollama</a> o <a href="https://lmstudio.ai/download" target="_blank" rel="noreferrer">LM Studio</a> en el equipo donde se ejecuta el motor de OpenMeld.</li>
            <li>Descarga un modelo de texto compatible con tu equipo mediante esa herramienta. No todos los modelos podrán seguir las instrucciones estructuradas que necesitan los agentes.</li>
            <li>Inicia el servidor local. En Ollama, si no está activo, utiliza <code>ollama serve</code>. En LM Studio, abre Developer e inicia su servidor local en el puerto 1234, o utiliza <code>lms server start --bind 127.0.0.1 --port 1234</code> si tienes su CLI disponible.</li>
            <li>En OpenMeld, selecciona <strong>LLM local</strong> y pulsa Actualizar. El motor debe aparecer como «Servidor activo».</li>
            <li>Elige un modelo disponible en la lista y pulsa «Listo».</li>
          </ol>
          <p>La inferencia local evita el uso de una API remota para ese modelo, pero consume recursos de tu computadora. La investigación en GitHub sigue necesitando Internet. No expongas el servidor local a Internet para intentar conectar OpenMeld.</p>
          <h3>Cómo saber si ya puedes iniciar</h3>
          <p>En la pantalla inicial debe aparecer el modelo elegido. Escribe tu idea, configura y aplica un presupuesto si lo deseas, y pulsa «Buscar soluciones». Si el botón no está habilitado, comprueba que hayas elegido tanto el motor como el modelo y que no haya cambios pendientes en el presupuesto.</p>
          <p>Si una conexión falla, revisa el aviso de OpenMeld: puede deberse a permisos, cuotas, una CLI sin autorizar o un servidor local apagado. Un modelo disponible en un catálogo no garantiza que pueda ejecutar todos los agentes.</p>
        </section>
        <section id="inteligencia-artificial">
          <h2>IA y consumo de tokens</h2>
          <p>OpenMeld utiliza el motor y modelo que autorices. Las opciones dependen de los proveedores compatibles y su disponibilidad. No debes compartir contraseñas ni claves privadas en la descripción de tu proyecto.</p>
          <dl>
            <dt>Modo automático</dt><dd>Los agentes utilizan el modelo principal autorizado. Es la opción más sencilla para comenzar.</dd>
            <dt>Modo personalizado</dt><dd>Puedes seleccionar modelos distintos para coordinar, planificar, construir y validar, según las conexiones disponibles.</dd>
            <dt>Presupuesto opcional</dt><dd>Puedes establecer un límite estimado de tokens del proyecto y consultar el consumo registrado. Si no estableces un límite interno, siguen aplicando las cuotas y restricciones de tu proveedor. Consulta <Link to="/documentacion#presupuesto-ia">cómo aplicar un presupuesto</Link>.</dd>
          </dl>
          <p>El propósito de reutilizar código es evitar reconstruir funcionalidades existentes, no garantizar un ahorro de tokens. Investigar, integrar, corregir y probar también consume IA; el consumo total puede ser igual o mayor que generar desde cero. No se ha demostrado un ahorro general ni hay una tarifa de OpenMeld definida en esta alpha. La lectura de esta documentación no utiliza IA.</p>
        </section>
        <section id="presupuesto-ia">
          <h2>Cómo aplicar un presupuesto de IA</h2>
          <p>El presupuesto es opcional y corresponde al consumo acumulado de tokens de entrada y salida del proyecto, no a un importe en dinero. Un token es una unidad de texto que procesa o genera el modelo de IA. Por defecto, OpenMeld no impone un límite acumulado propio.</p>
          <h3>Antes de crear el proyecto</h3>
          <ol className="om-docs-steps">
            <li>En <Link to="/inicio">Crear mi proyecto</Link>, abre «Presupuesto de IA (opcional)», debajo del campo donde describes tu idea.</li>
            <li>En «Límite estimado de tokens del proyecto», escribe un número entero positivo, sin puntos ni comas. Por ejemplo, <code>1990000</code> para configurar 1.990.000 tokens.</li>
            <li>Verás el estado «Cambios sin aplicar». Pulsa <strong>«Aplicar presupuesto»</strong> para confirmar el valor.</li>
            <li>El desplegable se cierra y muestra el presupuesto aplicado, con separadores de miles. La confirmación indica que se utilizará al crear el proyecto.</li>
            <li>Cuando hayas descrito tu idea, elegido un motor y un modelo de IA y aplicado los cambios pendientes, pulsa «Buscar soluciones». En ese momento se guarda el presupuesto en el proyecto.</li>
          </ol>
          <div className="om-docs-note">
            <h3>¿Aplicar o guardar?</h3>
            <p>«Aplicar presupuesto» confirma la configuración del formulario, pero todavía no crea un proyecto ni guarda el presupuesto en el servidor. Si recargas la página antes de crear el proyecto, tendrás que configurarlo de nuevo. Si no quieres establecer un límite, deja el campo vacío; si ya habías aplicado un valor, bórralo y pulsa «Aplicar presupuesto» para volver a «Sin límite interno».</p>
          </div>
          <h3>Durante un proyecto</h3>
          <p>Abre «Consumo de IA y presupuesto opcional» en la pantalla del proyecto, cuando esté disponible. Allí puedes consultar los tokens registrados, el número de llamadas y el presupuesto elegido. Para ampliarlo, reducirlo o eliminarlo, cambia el valor y pulsa «Guardar presupuesto». El consumo anterior se conserva. Los cambios no se permiten mientras el proyecto está trabajando; espera a que termine la operación actual.</p>
          <h3>¿Qué sucede cuando queda poco presupuesto?</h3>
          <p>Antes de realizar una llamada de IA gestionada por OpenMeld, el motor comprueba el consumo registrado y reserva una cantidad estimada para la siguiente solicitud. Si la reserva supera el presupuesto restante, bloquea la nueva llamada. Esto puede ocurrir antes de llegar a la cifra exacta elegida. Cuando el presupuesto impida continuar, puedes ampliarlo o quitarlo y retomar el proceso según las opciones disponibles en el proyecto.</p>
          <div className="om-docs-note">
            <h3>Qué garantiza y qué no garantiza</h3>
            <p>El control preventivo y la modificación del presupuesto han superado pruebas controladas. La contabilidad depende de lo que informe cada proveedor; algunas integraciones CLI utilizan estimaciones y las llamadas fallidas pueden no quedar contabilizadas. No es un límite exacto de facturación ni garantiza detener una llamada que ya está en curso. Las cuotas, costos y ventanas de contexto del proveedor siguen aplicándose incluso si no configuras un límite interno. El control de presupuesto también intervino en el piloto real de ensamblaje: se bloqueó una solicitud cuando la reserva estimada excedía el presupuesto restante y el trabajo se retomó tras una ampliación autorizada. Esto no constituye una validación de todas las conexiones o proveedores.</p>
          </div>
        </section>
        <section id="seguridad">
          <h2>Seguridad y licencias</h2>
          <p>Que un repositorio sea público en GitHub no significa que esté libre de riesgos ni que puedas utilizarlo sin restricciones. OpenMeld analiza fuentes y dependencias, revisa licencias y aplica controles antes de ejecutar el código. GuardDog diagnostica los repositorios durante la etapa 4 (Verificador); su diagnóstico se reutiliza para la misma fuente revisada. Sus indicios son advertencias informativas, no bloqueos: en la etapa de selección puedes consultar su recomendación y elegir otra fuente. Los demás controles obligatorios pueden bloquear la instalación. La construcción mantiene otros controles de seguridad y no vuelve a ejecutar GuardDog sobre las dependencias instaladas.</p>
          <dl>
            <dt>Sin hallazgos</dt><dd>Los controles realizados no detectaron problemas. No es una garantía de ausencia de malware.</dd>
            <dt>Requiere revisión</dt><dd>Falta evidencia o existe una advertencia pendiente. Seleccionarlo para revisión no autoriza su instalación.</dd>
            <dt>Bloqueado</dt><dd>Existe un impedimento de seguridad o compatibilidad que no permite continuar con esa fuente.</dd>
          </dl>
          <p>La entrega conserva las obligaciones de las licencias aplicables. Si quieres comercializar el resultado, verifica esas condiciones y los requisitos legales de tu actividad. No introduzcas datos sensibles en proyectos de prueba.</p>
        </section>
        <section id="entrega">
          <h2>Qué recibes al finalizar</h2>
          <p>En los planes actuales, los agentes deben demostrar los requisitos mediante pruebas observables antes de habilitar la entrega definitiva. Una prueba omitida o una función sin verificar no se considera aprobada.</p>
          <ul>
            <li><strong>Tu aplicación:</strong> acceso al resultado en el entorno disponible cuando esté comprobado.</li>
            <li><strong>Tu código fuente:</strong> descarga del proyecto cuando esté habilitada y acceso a la carpeta editable en el entorno local compatible.</li>
            <li><strong>Informe de ejecución:</strong> requisitos, repositorios seleccionados, licencias, controles, tareas, evidencias de pruebas y consumo registrado de IA.</li>
          </ul>
          <p>Puedes consultar el informe sin solicitar otra respuesta de IA. No necesitas revisar cada modificación de código para completar la entrega. Una aplicación comprobada dentro de su alcance no equivale a una certificación de producción o seguridad.</p>
        </section>
        <section id="bloqueos">
          <h2>Si algo no funciona</h2>
          <dl>
            <dt>No puedo iniciar el proyecto.</dt><dd>Comprueba que hayas elegido un motor y un modelo de IA disponibles, que tu idea tenga al menos diez caracteres y que no aparezca «Cambios sin aplicar». Si modificaste el presupuesto, pulsa «Aplicar presupuesto». Consulta la <Link to="/documentacion#presupuesto-ia">guía de presupuesto</Link>.</dd>
            <dt>No encuentro una fuente adecuada.</dt><dd>Consulta todos los resultados y sus motivos. No fuerces una instalación bloqueada; puede ser necesario ajustar los requisitos o la selección.</dd>
            <dt>Se detuvo la construcción.</dt><dd>Consulta el motivo registrado y el informe disponible. Los agentes intentan corregir errores dentro de los permisos y recursos autorizados; si no pueden continuar, OpenMeld conserva el avance y muestra el bloqueo.</dd>
            <dt>¿Por qué no puedo abrir la aplicación?</dt><dd>Los planes actuales protegen la entrega hasta comprobar los requisitos. Si falta evidencia, no se presenta como lista. Si existe un entorno local detenido, revisa los controles de inicio que aparezcan en tu entrega.</dd>
          </dl>
          <p>La versión alpha ya completó un piloto de ensamblaje con IA real: seis escenarios funcionales aprobados y dos criterios superados en una reconstrucción independiente desde el ZIP. Las pruebas del constructor V2 y del aprovisionamiento Docker tienen alcances específicos; aún se requiere ampliar la evidencia con otros proyectos y proveedores. Consulta el <Link to="/blog/reutilizacion-inteligente-evidencia">estudio experimental</Link> y las <Link to="/faq">preguntas frecuentes</Link> y, si deseas detalles del código, el proyecto en GitHub desde el pie de página.</p>
        </section>
        <section id="ods" aria-labelledby="ods-title">
          <p className="oml-kicker">Nuestro compromiso como equipo</p>
          <h2 id="ods-title">Nuestro aporte a los ODS</h2>
          <p>Los Objetivos de Desarrollo Sostenible (ODS) son parte de la Agenda 2030 de las Naciones Unidas. Como equipo de OpenMeld, queremos contribuir a que más personas puedan aprovechar la tecnología existente para resolver problemas reales, con menos barreras técnicas y un uso más consciente de los recursos digitales.</p>
          <dl className="om-docs-ods">
            <dt>ODS 8 · Trabajo decente y crecimiento económico</dt>
            <dd>Buscamos facilitar que emprendedores, trabajadores independientes y pequeños negocios creen herramientas digitales adaptadas a sus necesidades, como catálogos, inventarios y sistemas de organización. Nuestro aporte es reducir el trabajo técnico que deben asumir para explorar estas soluciones.</dd>
            <dt>ODS 9 · Industria, innovación e infraestructuras</dt>
            <dd>Desarrollamos una plataforma de agentes que investiga, evalúa, reutiliza y conecta código abierto. Incorporamos revisión de licencias, controles de seguridad, construcción aislada y pruebas funcionales para promover una innovación digital responsable. Este es el objetivo más directamente vinculado a nuestro trabajo tecnológico.</dd>
            <dt>ODS 10 · Reducción de las desigualdades</dt>
            <dd>Diseñamos el flujo para que las personas sin conocimientos de programación puedan describir sus necesidades en lenguaje cotidiano. La documentación en español, la posibilidad de elegir un modelo de IA compatible y la entrega del código buscan reducir barreras de acceso y dependencia tecnológica. El acceso a un equipo, Internet y recursos de IA sigue siendo necesario.</dd>
            <dt>ODS 12 · Producción y consumo responsables</dt>
            <dd>Priorizamos reutilizar software compatible antes de generar código nuevo. Registramos el consumo de tokens y permitimos un presupuesto opcional para favorecer decisiones informadas sobre recursos digitales. La relación con este ODS es indirecta: aún no hemos demostrado ahorro neto de energía ni reducción de emisiones.</dd>
          </dl>
          <h3>Cómo queremos medir nuestro aporte</h3>
          <p>El informe de ejecución registra fuentes, pruebas y consumo de IA. Durante los pilotos queremos evaluar cuántas personas sin experiencia técnica logran completar una aplicación, cuánto trabajo de programación necesitan asumir, qué código se reutiliza y cómo cambia el consumo de tokens frente a un proyecto equivalente construido desde cero.</p>
          <p>Estas son contribuciones que buscamos desarrollar y medir, no resultados sociales o ambientales certificados. OpenMeld está en alpha y esta alineación no implica afiliación, aprobación ni certificación de las Naciones Unidas.</p>
          <p><a href="https://www.un.org/sustainabledevelopment/es/sustainable-development-goals/" target="_blank" rel="noreferrer">Conoce los 17 Objetivos de Desarrollo Sostenible en Naciones Unidas</a>.</p>
        </section>
        <div className="om-docs-end">
          <h2>¿Ya tienes claro lo que necesitas?</h2>
          <p>Empieza con tu idea y deja que OpenMeld investigue qué puede reutilizar.</p>
          <StartLink texto="Crear mi proyecto" />
        </div>
      </article>
    </main>
    <SiteFooter />
  </div>;
}
