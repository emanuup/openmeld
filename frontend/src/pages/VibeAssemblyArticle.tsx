import type { ReactNode } from "react";
import { ArrowDown, ArrowRight, ArrowUpRight, ChevronDown, FileDown, GitMerge, Lightbulb, ListChecks, PackageCheck, Search, ShieldCheck, Workflow } from "lucide-react";
import { Link } from "react-router-dom";

const references = [
  { author: "McIlroy, M. D.", year: "1968", title: "Mass Produced Software Components", venue: "NATO Software Engineering Conference, §8.2. Antecedente histórico (transcripción del informe).", url: "https://libfud.club/nato1968.html" },
  { author: "Chen, X.; Usman, M.; Badampudi, D.", year: "2024", title: "Understanding and evaluating software reuse costs and benefits from industrial cases—A systematic literature review", venue: "Information and Software Technology, 171, 107451. DOI: 10.1016/j.infsof.2024.107451.", url: "https://doi.org/10.1016/j.infsof.2024.107451" },
  { author: "Barr, E. T.; Harman, M.; Jia, Y.; Marginean, A.; Petke, J.", year: "2015", title: "Automated Software Transplantation", venue: "ISSTA, pp. 257–269. DOI: 10.1145/2771783.2771796.", url: "https://doi.org/10.1145/2771783.2771796" },
  { author: "Zhang, F. et al.", year: "2023", title: "RepoCoder: Repository-Level Code Completion Through Iterative Retrieval and Generation", venue: "EMNLP, pp. 2471–2484. DOI: 10.18653/v1/2023.emnlp-main.151.", url: "https://aclanthology.org/2023.emnlp-main.151/" },
  { author: "Karpathy, A.", year: "2025", title: "Publicación original sobre vibe coding", venue: "X, febrero de 2025. Fuente conceptual, no estudio experimental.", url: "https://x.com/karpathy/status/1886192184808149383" },
  { author: "Willison, S.", year: "2025", title: "Not all AI-assisted programming is vibe coding (but vibe coding rocks)", venue: "Ensayo técnico, 19 de marzo.", url: "https://simonwillison.net/2025/Mar/19/vibe-coding/" },
  { author: "Peng, S.; Kalliamvakou, E.; Cihon, P.; Demirer, M.", year: "2023", title: "The Impact of AI on Developer Productivity: Evidence from GitHub Copilot", venue: "Preprint, arXiv:2302.06590. Experimento de programación asistida.", url: "https://arxiv.org/abs/2302.06590" },
  { author: "Becker, J.; Rush, N.; Barnes, E.; Rein, D.", year: "2025", title: "Measuring the Impact of Early-2025 AI on Experienced Open-Source Developer Productivity", venue: "Preprint, arXiv:2507.09089. Ensayo aleatorizado.", url: "https://arxiv.org/abs/2507.09089" },
  { author: "METR", year: "2026", title: "We are Changing our Developer Productivity Experiment Design", venue: "Actualización metodológica, 24 de febrero.", url: "https://metr.org/blog/2026-02-24-uplift-update/" },
  { author: "Siddeeq, S. et al.", year: "2026", title: "Vibe coding in software development: A multivocal literature review", venue: "Versión revisada de la revisión multivocal, arXiv:2607.21652. Publicación electrónica: DOI 10.1016/j.jss.2026.113186; volumen fechado en 2027.", url: "https://doi.org/10.1016/j.jss.2026.113186" },
  { author: "Willison, S.", year: "2026", title: "Writing about Agentic Engineering Patterns", venue: "Guía de prácticas, 23 de febrero.", url: "https://simonwillison.net/2026/Feb/23/agentic-engineering-patterns/" },
  { author: "Mock, M.; Russo, B.", year: "2026", title: "Vibe Coding: An experiment with test-driven development", venue: "Empirical Software Engineering, publicado en línea el 9 de octubre; volumen 32 (2027), artículo 40. DOI: 10.1007/s10664-026-10950-z.", url: "https://doi.org/10.1007/s10664-026-10950-z" },
  { author: "Jimenez, C. E. et al.", year: "2024", title: "SWE-bench: Can Language Models Resolve Real-world Github Issues?", venue: "ICLR 2024. Benchmark de ingeniería de software.", url: "https://proceedings.iclr.cc/paper_files/paper/2024/hash/edac78c3e300629acfe6cbe9ca88fb84-Abstract-Conference.html" },
  { author: "Souppaya, M.; Scarfone, K.; Dodson, D.", year: "2022", title: "Secure Software Development Framework (SSDF) Version 1.1", venue: "NIST SP 800-218. Marco de prácticas de desarrollo seguro; no certificación de OpenMeld.", url: "https://csrc.nist.gov/Pubs/sp/800/218/Final" },
  { author: "ChukarAI", year: "Consulta: 15 dic. 2026", title: "Vibe Assembly", venue: "Repositorio público de un entorno multiagente. Uso independiente de la misma denominación; no implica equivalencia metodológica.", url: "https://github.com/ChukarAI/Vibe_Assembly" },
];

function Ref({ n }: { n: number }) {
  return <a className="om-va-cite" href={"#va-ref-" + n} aria-label={"Referencia " + n}>[{n}]</a>;
}

const approach = [
  { icon: Lightbulb, title: "Intención y criterios", text: "Comprender la necesidad, sus restricciones y las pruebas que demostrarán que se ha satisfecho." },
  { icon: Search, title: "Descubrir y evaluar", text: "Buscar implementaciones existentes y comprobar pertinencia, procedencia, licencias, riesgos y compatibilidad." },
  { icon: GitMerge, title: "Decidir qué ensamblar", text: "El usuario elige las fuentes admisibles. Los agentes deciden qué adoptar, adaptar, componer, descartar o crear." },
  { icon: Workflow, title: "Construir el delta", text: "Integrar las piezas, generar el código que falta y aprovisionar las dependencias con sus gestores nativos en Docker." },
  { icon: ShieldCheck, title: "Verificar y corregir", text: "Compilar, ejecutar y contrastar el resultado con criterios protegidos; corregir defectos o registrar un bloqueo." },
  { icon: PackageCheck, title: "Entregar con evidencia", text: "Código editable, fuentes y licencias, pruebas y una receta de reconstrucción verificable. No entregar si faltan controles obligatorios." },
];

function TechnicalDetail({ title, children }: { title: string; children: ReactNode }) {
  return <details className="om-research-details om-va-detail"><summary>{title}<ChevronDown size={18} aria-hidden="true"/></summary><div className="om-research-detail-content">{children}</div></details>;
}

function AssemblyExample() {
  return <figure className="om-va-example">
    <figcaption><span className="om-va-eyebrow">Un ejemplo concreto</span><strong>¿Y si quieres una app de tareas que exporte a Excel?</strong></figcaption>
    <div className="om-va-parts">
      <div><ListChecks size={30} aria-hidden="true"/><strong>Gestor de tareas</strong><span>Software existente</span></div>
      <span className="om-va-plus" aria-label="más">+</span>
      <div><FileDown size={30} aria-hidden="true"/><strong>Exportador CSV</strong><span>Función existente</span></div>
    </div>
    <div className="om-va-connector"><ArrowDown size={21} aria-hidden="true"/><span>La IA adapta, integra y comprueba</span></div>
    <div className="om-va-app">
      <div className="om-va-app-title"><span className="om-va-window-dots" aria-hidden="true"><i/><i/><i/></span><strong>Mi gestor de tareas</strong><span className="om-va-mock-export"><FileDown size={15} aria-hidden="true"/> CSV</span></div>
      <div className="om-va-mock-row"><span aria-hidden="true">✓</span> Preparar el proyecto</div>
      <div className="om-va-mock-row"><span aria-hidden="true">□</span> Revisar pendientes</div>
      <div className="om-va-mock-row"><span aria-hidden="true">✓</span> Exportar las tareas</div>
      <div className="om-va-app-foot"><PackageCheck size={18} aria-hidden="true"/> Una aplicación integrada</div>
    </div>
    <p className="om-research-caption">Esquema ilustrativo inspirado en el piloto real de OpenMeld: gestor de tareas + exportación CSV, formato que puede abrirse en Excel. No es una captura de la aplicación ni una demostración interactiva.</p>
    <a className="om-research-source" href="#va-evidence">Ver los resultados del piloto <ArrowRight size={15} aria-hidden="true"/></a>
  </figure>;
}

function StudyBars({ label, assisted, timeChange, reference }: { label: string; assisted: number; timeChange: string; reference: number }) {
  return <div className="om-va-study">
    <h3>{label}</h3>
    <div className="om-va-stat"><strong>{timeChange}</strong><span>variación del tiempo con IA</span></div>
    <div className="om-va-bars" role="img" aria-label={label + ": sin IA 100; con IA " + assisted + " en un índice de tiempo relativo"}>
      <div><span>Sin IA</span><b>100</b><div className="om-va-track"><i style={{width: (100 / 120 * 100) + "%"}}/></div></div>
      <div><span>Con IA</span><b>{assisted.toLocaleString("es-CO")}</b><div className="om-va-track"><i style={{width: (assisted / 120 * 100) + "%"}}/></div></div>
    </div>
    <p className="om-research-caption">Índice relativo al grupo sin IA (100). <Ref n={reference}/></p>
  </div>;
}

export function VibeAssemblyArticle() {
  return <div className="om-article-body om-research om-vibe-assembly">
    <p className="om-research-note">Artículo de perspectiva y propuesta metodológica · OpenMeld · 15 de diciembre de 2026 · Revisión narrativa de fuentes y resultados experimentales internos. Sin revisión por pares.</p>
    <section className="om-research-summary" aria-labelledby="va-summary">
      <h2 id="va-summary">La idea en pocas palabras</h2>
      <p className="om-va-lead">El Vibe Coding te permite decirle a una IA qué quieres crear. Vibe Assembly propone que, antes de escribir más código, la IA busque lo que ya existe, lo adapte y compruebe que funciona.</p>
      <div className="om-va-quick">
        <div><Search size={23} aria-hidden="true"/><strong>Descubre</strong><span>Soluciones existentes</span></div>
        <div><GitMerge size={23} aria-hidden="true"/><strong>Ensambla</strong><span>Genera solo lo necesario</span></div>
        <div><ShieldCheck size={23} aria-hidden="true"/><strong>Comprueba</strong><span>Entrega con evidencia</span></div>
      </div>
      <div className="om-va-takeaway"><Lightbulb size={22} aria-hidden="true"/><p><strong>El objetivo no es ahorrar tokens, sino evitar reinventar software.</strong> La IA puede aprovechar funcionalidades existentes en lugar de construirlas desde cero. Investigar, integrar y verificar también consume tokens; el consumo total puede ser igual o mayor.</p></div>
      <p className="om-research-caption">Propuesta metodológica de OpenMeld, no una superioridad científica demostrada.</p>
      <TechnicalDetail title="Leer el resumen científico y palabras clave">
      <p>La programación conversacional reduce la barrera para expresar una idea en software. Sin embargo, producir código no garantiza que una aplicación sea útil, mantenible, segura ni reconstruible. Proponemos llamar <strong>Vibe Assembly</strong> a un enfoque de construcción asistida por agentes en el que la intención del usuario dirige la búsqueda, evaluación, reutilización, adaptación y verificación de componentes existentes. Su prioridad no es maximizar la generación de código, sino satisfacer requisitos mediante una entrega trazable y funcional.</p>
      <p>Situamos la propuesta en la tradición de la reutilización sistemática, el trasplante de software y la ingeniería agéntica. Presentamos un diagnóstico de la evidencia disponible, una arquitectura operativa, hipótesis contrastables y un protocolo para compararla con la generación asistida. OpenMeld es una implementación experimental de esta idea, no una demostración de superioridad universal.</p>
      <p className="om-research-caption"><strong>Palabras clave:</strong> Vibe Coding, Vibe Assembly, ingeniería de software, agentes de IA, reutilización de código, procedencia, validación, reproducibilidad.</p>
      </TechnicalDetail>
      <nav className="om-research-jump" aria-label="En esta publicación">
        <a href="#va-diagnosis">Diagnóstico</a><a href="#va-background">Antecedentes</a><a href="#va-definition">Propuesta 2.0</a><a href="#va-method">Arquitectura</a><a href="#va-hypotheses">Hipótesis</a><a href="#va-evidence">Evidencia OpenMeld</a><a href="#va-experiment">Protocolo experimental</a><a href="#va-references">Referencias</a>
      </nav>
    </section>
    <AssemblyExample/>
    <section id="va-diagnosis" aria-labelledby="va-diagnosis-title">
      <h2 id="va-diagnosis-title">1. Diagnóstico: generar código no es entregar software</h2>
      <p className="om-va-lead">Escribir código más rápido no siempre significa terminar antes. El Vibe Coding popularizado por Karpathy en 2025 <Ref n={5}/> facilita explorar ideas, pero las pruebas, la integración y el mantenimiento siguen importando <Ref n={6}/>.</p>
      <figure className="om-research-figure om-va-chart-figure">
        <figcaption>Dos estudios reales. Dos resultados diferentes.</figcaption>
        <div className="om-va-study-grid">
          <StudyBars label="GitHub Copilot · tarea JavaScript, 2023" assisted={44.2} timeChange="−55,8 %" reference={7}/>
          <StudyBars label="METR · repositorios maduros, 2025" assisted={119} timeChange="+19 %" reference={8}/>
        </div>
        <p className="om-research-caption">Cada estudio tiene su propio grupo de referencia. No son comparaciones directas ni resultados de Vibe Assembly. METR revisó su metodología en 2026 <Ref n={9}/>.</p>
      </figure>
      <div className="om-va-takeaway"><Lightbulb size={22} aria-hidden="true"/><p><strong>La pregunta importante:</strong> ¿cuánto cuesta llegar a una aplicación que funcione, no solo generar su código?</p></div>
      <TechnicalDetail title="Leer el diagnóstico y los estudios completos">
      <p>En febrero de 2025, Andrej Karpathy popularizó Vibe Coding: describir lo que se desea en lenguaje natural, ejecutar el resultado y orientar las correcciones sin concentrarse en los detalles del código <Ref n={5}/>. La experiencia es valiosa para explorar ideas rápidamente. Willison distingue esa práctica de la programación responsable asistida por IA, en la que comprender, revisar y probar siguen siendo importantes <Ref n={6}/>.</p>
      <p>El reto aparece al pasar del prototipo a un sistema que debe sobrevivir a cambios, fallos, dependencias y mantenimiento. El tiempo de generación es solo una fracción del coste total. La integración, el diagnóstico, la revisión, las pruebas y las decisiones sobre componentes siguen existiendo, aunque el usuario no escriba código.</p>
      <figure className="om-research-figure">
        <figcaption>Figura 1. Dos resultados empíricos de programación asistida por IA en condiciones diferentes.</figcaption>
        <div className="om-research-status-grid">
          <div><h3>Servidor HTTP en JavaScript</h3><div className="om-va-stat"><strong>55,8 %</strong><span>menos tiempo de ejecución de la tarea, según el estudio de Peng et al.</span></div><p>Experimento con GitHub Copilot, 2023. Una tarea delimitada; no mide aplicaciones ensambladas ni su mantenimiento. <Ref n={7}/></p></div>
          <div><h3>Repositorios maduros</h3><div className="om-va-stat"><strong>19 %</strong><span>más tiempo con IA en el ensayo de METR de principios de 2025.</span></div><p>16 desarrolladores experimentados, 246 tareas. El efecto corresponde a esa muestra y herramientas, no a toda la IA. <Ref n={8}/></p></div>
        </div>
        <p className="om-research-caption">No son estudios directamente comparables ni una medición de Vibe Assembly. METR informó en febrero de 2026 que su seguimiento requería un rediseño por sesgos de participación y no proporcionaba una estimación fiable del efecto actualizado <Ref n={9}/>.</p>
      </figure>
      <p>Una revisión multivocal reciente de 266 fuentes caracteriza el Vibe Coding como un proceso iterativo y encuentra evidencia todavía débil sobre las ganancias de productividad a corto plazo y los costes de mantenimiento a largo plazo <Ref n={10}/>. Mock y Russo, en un estudio exploratorio con TDD, observaron ventajas y compromisos diferentes entre flujos colaborativos y agénticos <Ref n={12}/>. El problema científico no es decidir si la IA escribe más código, sino determinar bajo qué condiciones mejora una entrega completa.</p>
      </TechnicalDetail>
    </section>
    <section id="va-background" aria-labelledby="va-background-title">
      <h2 id="va-background-title">2. Antecedentes: la idea de ensamblar no nació con la IA</h2>
      <p>Una evolución con raíces en décadas de ingeniería de software.</p>
      <ol className="om-va-timeline">
        {[
          ["1968", "Componentes reutilizables", "La idea de construir con piezas existentes.", 1],
          ["2015", "Trasplante de software", "Adaptar funciones de un programa a otro.", 3],
          ["2023–24", "Recuperación y reutilización", "Encontrar código útil antes de generar.", 4],
          ["2025–26", "Vibe Coding e IA agéntica", "Expresar ideas y delegar tareas técnicas.", 5],
        ].map(([year, title, description, ref]) => <li key={String(year)}><time>{year}</time><div><strong>{title} <Ref n={Number(ref)}/></strong><span>{description}</span></div></li>)}
        <li className="om-va-timeline-current"><span className="om-va-timeline-date">Propuesta</span><div><strong>Vibe Assembly</strong><span>Unir reutilización, autonomía y verificación.</span></div></li>
      </ol>
      <TechnicalDetail title="Leer los antecedentes, fuentes y alcance de originalidad">
      <div className="om-research-components">
        <div><h3>1968 · Componentes reutilizables</h3><p>McIlroy planteó la producción y selección de componentes de software con propiedades conocidas. El ensamblaje y la modularidad son antecedentes históricos de nuestra propuesta <Ref n={1}/>.</p></div>
        <div><h3>2015 · Trasplante automatizado</h3><p>Barr y colaboradores investigaron la extracción y adaptación de funcionalidades de sistemas donantes a sistemas receptores mediante análisis y pruebas. Su trabajo mostró que trasladar una función requiere resolver dependencias y compatibilidad, no solo copiar texto <Ref n={3}/>.</p></div>
        <div><h3>2023–2024 · Recuperación de código y reutilización industrial</h3><p>RepoCoder utiliza recuperación iterativa de contexto del repositorio para mejorar la generación de código <Ref n={4}/>. Una revisión de 30 estudios industriales encontró respaldo para beneficios de productividad y calidad de la reutilización, pero también costes y limitaciones metodológicas <Ref n={2}/>. Ninguno de estos resultados prueba por sí solo el ensamblaje autónomo entre repositorios por LLM.</p></div>
        <div><h3>2025–2026 · Vibe Coding e ingeniería agéntica</h3><p>La interacción conversacional amplía el acceso; los agentes que pueden ejecutar y probar código introducen otra forma de automatización. La ingeniería agéntica descrita por Willison aprovecha estos ciclos para amplificar la experiencia humana <Ref n={5}/> <Ref n={11}/>. Vibe Assembly añade como eje explícito la búsqueda y decisión de reutilización antes de generar.</p></div>
      </div>
      <p>El término Vibe Assembly también aparece en proyectos independientes, como el entorno multiagente de ChukarAI <Ref n={15}/>. No reivindicamos su invención ni exclusividad. Nuestra aportación es una definición operativa centrada en reutilización verificable y una propuesta de evaluación. Los antecedentes anteriores son una selección narrativa, no una revisión sistemática de originalidad.</p>
      </TechnicalDetail>
    </section>
    <section id="va-definition" aria-labelledby="va-definition-title">
      <h2 id="va-definition-title">3. Vibe Assembly: una propuesta de Vibe Coding 2.0</h2>
      <p className="om-va-lead">La diferencia está en la prioridad: generar e iterar, o buscar primero componentes útiles y construir a partir de ellos.</p>
      <p className="om-research-caption">«2.0» es una propuesta de evolución metodológica, no una versión oficial ni una categoría establecida.</p>
      <TechnicalDetail title="Ver la definición operativa completa">
      <div className="om-research-figure">
        <h3>Definición operativa</h3>
        <p><strong>Vibe Assembly es un proceso de construcción de software dirigido por intención humana, en el que agentes de IA descubren, evalúan y ensamblan componentes existentes, generan lo que falta y verifican el resultado mediante criterios explícitos, con procedencia y reconstrucción documentadas.</strong></p>
        <p className="om-research-caption">«2.0» expresa una evolución metodológica propuesta, no una versión oficial del término Vibe Coding, una secuencia histórica obligatoria ni una categoría de software establecida.</p>
      </div>
      </TechnicalDetail>
      <div className="om-diagnosis-grid">
        <div><h3>Vibe Coding, en su sentido original</h3><ol><li>Describir lo que se quiere</li><li>Generar o modificar código</li><li>Ejecutar y observar</li><li>Pedir correcciones</li></ol><p>La experiencia prioriza la velocidad de iteración conversacional. Puede reutilizar bibliotecas y aplicar pruebas; no las excluye.</p></div>
        <div><h3>Vibe Assembly, propuesta OpenMeld</h3><ol><li>Precisar criterios y restricciones</li><li>Descubrir y seleccionar piezas</li><li>Ensamblar y crear el delta</li><li>Verificar, corregir y documentar</li></ol><p>La decisión de reutilizar o construir se hace explícita y la entrega debe estar respaldada por evidencia.</p></div>
      </div>
      <div className="om-va-takeaway"><GitMerge size={22} aria-hidden="true"/><p><strong>Reutilizar no es copiar todo.</strong> Se adopta lo útil, se adapta lo necesario y se crea lo que falta.</p></div>
      <TechnicalDetail title="Comparar también con la ingeniería agéntica">
      <div className="om-research-table-wrap" role="region" aria-label="Comparación conceptual de enfoques" tabIndex={0}>
        <table className="om-research-table"><caption>Tabla 1. Diferencias de énfasis; los enfoques se pueden combinar.</caption><thead><tr><th scope="col">Dimensión</th><th scope="col">Vibe Coding original</th><th scope="col">Ingeniería agéntica</th><th scope="col">Vibe Assembly propuesto</th></tr></thead><tbody>
          {[
            ["Punto de partida", "Intención y exploración", "Objetivos y contexto técnico", "Intención y criterios verificables"],
            ["Mecanismo central", "Generación e iteración", "Agentes que editan, ejecutan y prueban", "Selección, adaptación, composición y generación"],
            ["Reutilización", "Posible, no obligatoria", "Según la estrategia", "Decisión explícita por funcionalidad"],
            ["Control humano", "Principalmente conversacional", "Supervisión técnica variable", "Requisitos, elección de fuentes y autorización de alcance"],
            ["Entrega", "Resultado observado", "Software evaluado según el proceso", "Artefacto funcional, trazable y reconstruible"],
          ].map(row => <tr key={row[0]}>{row.map((value, i) => i===0 ? <th scope="row" key={i}>{value}</th> : <td key={i}>{value}</td>)}</tr>)}
        </tbody></table>
      </div>
      <p>La unidad de decisión es una funcionalidad, no una línea de código. Reutilizar puede significar incorporar una biblioteca, adoptar un módulo, trasplantar una función o combinar servicios. Cuando no existe una pieza adecuada, escribir código nuevo es la decisión correcta. El objetivo no es alcanzar el 100 % de reutilización.</p>
      </TechnicalDetail>
    </section>
    <section id="va-method" aria-labelledby="va-method-title">
      <h2 id="va-method-title">4. Arquitectura: de una intención a una entrega verificable</h2>
      <figure className="om-research-map" aria-label="Flujo metodológico de Vibe Assembly">
        <div className="om-map-input"><Lightbulb size={24} aria-hidden="true"/><strong>Tu idea</strong><span>Necesidad, restricciones y criterios</span></div>
        <ArrowDown className="om-map-arrow" aria-hidden="true"/>
        <div className="om-map-engine">
          <div className="om-map-engine-title"><GitMerge size={24} aria-hidden="true"/><div><strong>Vibe Assembly</strong><span>Reutilización dirigida por agentes y control humano</span></div></div>
          <ol className="om-va-process-grid">
            {approach.map(({icon: Icon, title, text}, i) => <li className="om-va-stage" key={title}><div className="om-va-stage-top"><Icon size={24} aria-hidden="true"/><span>{String(i+1).padStart(2,"0")}</span></div><strong>{title}</strong><p>{text}</p></li>)}
          </ol>
          <div className="om-map-gate"><ListChecks size={19} aria-hidden="true"/><span>Si la verificación falla, el diagnóstico regresa a la fase correspondiente; no se relajan los criterios para entregar.</span></div>
        </div>
        <ArrowDown className="om-map-arrow" aria-hidden="true"/>
        <div className="om-map-output"><PackageCheck size={26} aria-hidden="true"/><strong>Aplicación propia</strong><span>Artefacto + evidencia + reconstrucción</span><small>O un informe explícito de bloqueo</small></div>
        <figcaption>Figura 2. Ciclo propuesto. La IA razona y actúa; las herramientas comprueban. El diagrama no representa una garantía de entrega.</figcaption>
      </figure>
      <TechnicalDetail title="Ver la integración técnica y los controles de seguridad">
      <p>El ensamblaje requiere un contrato verificable: revisión exacta de las fuentes, dependencias declaradas, interfaces, supuestos, licencias, cambios autorizados y pruebas. Una licencia abierta no elimina sus obligaciones; una dependencia fijada tampoco garantiza ausencia de vulnerabilidades. Las prácticas de desarrollo seguro de NIST son un referente, no un sello de aprobación automática <Ref n={14}/>.</p>
      <p>En OpenMeld, la investigación se apoya en SPARI y análisis inspirado en Repo Transplant. El constructor mini-SWE-agent V2 adapta y repara dentro del plan; Docker utiliza gestores nativos, conserva dependencias auditadas en volúmenes persistentes y permite reconstrucciones aisladas. Playwright Tester V4 comprueba los recorridos funcionales de aplicaciones web compatibles. La orquestación no presupone una lista cerrada de lenguajes; la compatibilidad de cada entorno sigue siendo experimental.</p>
      </TechnicalDetail>
    </section>
    <section id="va-hypotheses" aria-labelledby="va-hypotheses-title">
      <h2 id="va-hypotheses-title">5. Hipótesis: ¿cuándo conviene ensamblar?</h2>
      <p className="om-va-lead">Reutilizar no siempre es más barato. Estas son las tres hipótesis que queremos poner a prueba.</p>
      <div className="om-va-hypothesis-grid">
        <div><span>H1</span><strong>Menor esfuerzo</strong><p>Si existen piezas adecuadas, ensamblarlas podría ahorrar trabajo total.</p></div>
        <div><span>H2</span><strong>Calidad comparable</strong><p>El resultado debe superar los mismos criterios funcionales y de seguridad.</p></div>
        <div><span>H3</span><strong>Depende del caso</strong><p>Si integrar es más costoso, generar desde cero puede ser mejor.</p></div>
      </div>
      <TechnicalDetail title="Consultar las hipótesis formales y el modelo de costes">
      <p>El beneficio no se deduce del porcentaje de código reutilizado. Buscar, evaluar, adaptar y mantener componentes tiene un coste. La siguiente relación es un modelo conceptual, no una estimación obtenida de datos.</p>
      <figure className="om-research-figure">
        <figcaption>Figura 3. Condición económica de reutilización para una funcionalidad equivalente.</figcaption>
        <div className="om-va-equation"><strong>C<sub>ensamblar</sub> = C<sub>buscar</sub> + C<sub>evaluar</sub> + C<sub>integrar</sub> + C<sub>delta</sub> + C<sub>verificar</sub> + C<sub>mantener</sub></strong></div>
        <div className="om-va-equation"><strong>C<sub>crear</sub> = C<sub>diseñar</sub> + C<sub>generar</sub> + C<sub>verificar</sub> + C<sub>mantener</sub></strong></div>
        <p>Se favorece ensamblar si su coste total esperado es menor que el de crear, con requisitos de funcionalidad, seguridad y calidad equivalentes. Los términos de verificación y mantenimiento se estiman por separado para cada estrategia, en el mismo horizonte temporal y unidades monetarias o de esfuerzo.</p>
      </figure>
      <div className="om-research-components">
        <div><h3>H1 · Eficiencia condicional</h3><p>Cuando existen componentes adecuados y admisibles, la estrategia de reutilización explícita reducirá el esfuerzo total por entrega aceptada respecto a un agente sin una fase obligatoria de evaluación de reutilización.</p></div>
        <div><h3>H2 · Calidad no inferior</h3><p>Con iguales criterios y controles, la tasa de éxito funcional de la estrategia de ensamblaje no será inferior más allá de un margen definido antes del experimento. La trazabilidad deberá medirse aparte.</p></div>
        <div><h3>H3 · Heterogeneidad del efecto</h3><p>Si los componentes son escasos, incompatibles o costosos de mantener, ensamblar puede resultar peor que construir. El valor dependerá de la clase de tarea, la disponibilidad de fuentes y el coste de integración.</p></div>
      </div>
      <p>Estas hipótesis pueden rechazarse. Si la integración consume más tiempo o genera más fallos sin mejorar el resultado, no basta con mostrar que se copiaron menos líneas de código.</p>
      </TechnicalDetail>
    </section>
    <section id="va-evidence" aria-labelledby="va-evidence-title">
      <h2 id="va-evidence-title">6. OpenMeld: evidencia preliminar de viabilidad</h2>
      <p>Ya tenemos resultados de pruebas concretas. Demuestran que es posible ensamblar funcionalidades existentes y entregar una aplicación comprobada. No demuestran un ahorro de tokens frente a generar desde cero.</p>
      <div className="om-va-results-grid">
        <div><Search size={25} aria-hidden="true"/><strong>5:13</strong><span>minutos:segundos</span><p>Investigación real completada.</p></div>
        <div><ListChecks size={25} aria-hidden="true"/><strong>6/6</strong><span>escenarios E2E</span><p>Ensamblaje real de dos repositorios.</p></div>
        <div><ShieldCheck size={25} aria-hidden="true"/><strong>13/13</strong><span>controles con pip</span><p>Dependencias y reconstrucción desde ZIP.</p></div>
      </div>
      <div className="om-va-takeaway"><PackageCheck size={22} aria-hidden="true"/><p><strong>2/2 criterios</strong> superados en la reconstrucción independiente del piloto React/Vite. Los indicadores corresponden a pruebas distintas.</p></div>
      <TechnicalDetail title="Ver evidencia, resultados y limitaciones por experimento">
      <div className="om-research-components">
        <div><h3>Investigación y reutilización de contexto</h3><p>Investigador v3 completó un piloto real de investigación de etapa 2 en 5 min 13 s, frente a una referencia que agotó el plazo de 360 s sin cierre. La comparación no permite calcular una aceleración de dos entregas equivalentes.</p></div>
        <div><h3>Ensamblaje funcional de dos repositorios públicos</h3><p>Un piloto React/Vite incorporó una funcionalidad de exportación CSV a un gestor de tareas. Superó seis escenarios E2E protegidos y dos criterios en la reconstrucción independiente del ZIP. Es evidencia de una entrega concreta y no de una ventaja estadística frente a generar desde cero.</p></div>
        <div><h3>Aprovisionamiento general de dependencias</h3><p>Una prueba con pip y colorama 0.4.6 superó 13/13 controles, reutilizó las descargas y reconstruyó desde el ZIP con un volumen nuevo. Go demostró el mecanismo, pero sus imágenes examinadas quedaron bloqueadas por seguridad. npm cuenta con una regresión controlada; otros gestores requieren pruebas. No se ejecutó un nuevo piloto público integral con V2 y esta función.</p></div>
      </div>
      </TechnicalDetail>
      <Link className="om-research-source" to="/blog/reutilizacion-inteligente-evidencia">Leer el estudio técnico y sus informes de evidencia <ArrowUpRight size={13} aria-hidden="true"/></Link>
      <p className="om-research-caption">Fuentes internas: ADR-0038 a ADR-0040 y qa/reports/v4-real-pilot-7d93a61f24bc508e.md, v4-independent-7d93a61f24bc508e.json y qa-pip-portable-df19b247a151cf16.json. Son resultados del propio equipo, sin evaluación externa ni revisión por pares. El estudio anterior conserva los detalles y limitaciones.</p>
    </section>
    <section id="va-experiment" aria-labelledby="va-experiment-title">
      <h2 id="va-experiment-title">7. Cómo comprobar científicamente la propuesta</h2>
      <p>Para pasar de una idea a una conclusión científica, proponemos medir tres enfoques en condiciones equivalentes. El estudio comparativo aún no se ha realizado.</p>
      <div className="om-va-experiment-grid">
        {[
          ["01", "Misma tarea", "Requisitos y recursos equivalentes."],
          ["02", "Tres enfoques", "Conversacional, agente general y ensamblaje."],
          ["03", "Mismas pruebas", "Evaluación independiente y reconstrucción."],
          ["04", "Comparar resultados", "Éxito, coste, tiempo, procedencia y mantenimiento."],
        ].map(([n,title,desc]) => <div key={n}><span>{n}</span><strong>{title}</strong><p>{desc}</p></div>)}
      </div>
      <TechnicalDetail title="Abrir el protocolo experimental, métricas y amenazas a la validez">
      <p>Proponemos un estudio controlado con tareas de creación de aplicaciones y ampliación de funcionalidades reales. SWE-bench muestra el valor de evaluar agentes sobre problemas de repositorios reales, aunque resolver una incidencia no equivale a ensamblar una aplicación nueva <Ref n={13}/>. El siguiente protocolo es una agenda experimental, todavía no ejecutada.</p>
      <ol className="om-research-flow">
        <li><strong>Comparación y asignación</strong><span>Comparar un flujo conversacional, un agente general con herramientas de búsqueda y pruebas, y el mismo agente con una estrategia explícita de Vibe Assembly. No impedir el uso habitual de dependencias en los controles. Asignar tareas y semillas de forma aleatoria y equilibrada; fijar versiones, recursos y criterios comunes.</span></li>
        <li><strong>Conjunto de tareas</strong><span>Seleccionar antes del estudio casos pequeños y medianos con distinta disponibilidad de componentes: reutilización directa, adaptación, integración multiservicio y tareas sin piezas adecuadas. Evitar seleccionar solo casos favorables al ensamblaje.</span></li>
        <li><strong>Verificación independiente</strong><span>Definir pruebas de aceptación y umbrales de seguridad antes de ejecutar. Repetir el build desde el artefacto en un entorno limpio. Usar revisión independiente y, cuando sea posible, ciega respecto a la estrategia aplicada.</span></li>
        <li><strong>Análisis y replicación</strong><span>Predefinir tamaño de muestra, margen de no inferioridad, límites de recursos y análisis. Publicar condiciones, revisiones de fuentes, registros anonimizados, fallos, intervalos de confianza y resultados por tipo de tarea. Separar un estudio de ablación (aislar el efecto de una capacidad) de la comparación completa de experiencia de usuario.</span></li>
      </ol>
      <div className="om-research-table-wrap" role="region" aria-label="Métricas experimentales propuestas" tabIndex={0}>
        <table className="om-research-table"><caption>Tabla 2. Métricas de evaluación propuestas.</caption><thead><tr><th scope="col">Dimensión</th><th scope="col">Indicador</th><th scope="col">Cómo medirlo</th></tr></thead><tbody>
          {[
            ["Funcionalidad", "Tasa de entrega aceptada (primaria)", "Entregas que cumplen todos los criterios obligatorios / intentos totales."],
            ["Coste", "Coste por entrega aceptada", "Coste de todos los intentos, incluidos fallos, / entregas aceptadas; si no hay éxitos, informar que no es estimable."],
            ["Tiempo", "Tiempo hasta entrega y trabajo humano", "Registrar investigación, generación, integración, corrección y verificación; informar tiempos agotados."],
            ["Procedencia", "Cobertura de atribución", "Piezas reutilizadas con fuente, revisión y licencia documentadas / piezas reutilizadas identificadas."],
            ["Reproducibilidad", "Reconstrucciones funcionales", "Proporción de entregas que superan las pruebas al reconstruirse de forma independiente."],
            ["Mantenimiento", "Esfuerzo de cambio y defectos", "Aplicar solicitudes de cambio equivalentes despu��s de la entrega y medir tiempo y fallos."],
          ].map(row => <tr key={row[0]}>{row.map((value,i) => i===0 ? <th scope="row" key={i}>{value}</th> : <td key={i}>{value}</td>)}</tr>)}
        </tbody></table>
      </div>
      <p>Las principales amenazas a la validez son la selección de casos favorables, la familiaridad con el repositorio, los cambios de modelo, la evaluación incompleta, las licencias, la caché caliente frente a fría y el coste humano omitido. El ahorro de tokens aislado no demuestra ahorro económico ni calidad. La tasa de éxito debe interpretarse junto al coste total y a los fallos, no solo sobre los casos exitosos.</p>
      </TechnicalDetail>
    </section>
    <section id="va-conclusion" aria-labelledby="va-conclusion-title">
      <h2 id="va-conclusion-title">8. Conclusión: de producir código a componer soluciones</h2>
      <p>La conversación con la IA puede ser tan sencilla como antes. La evolución propuesta está en lo que ocurre detrás: buscar, ensamblar, comprobar y entregar una aplicación.</p>
      <TechnicalDetail title="Leer la conclusión científica completa">
      <p>Vibe Coding hizo visible una interfaz más accesible para la programación: expresar intenciones. La hipótesis de Vibe Assembly es que esa misma accesibilidad puede combinarse con décadas de ingeniería de reutilización, agentes capaces de investigar y controles de entrega verificables. El usuario conserva el objetivo y las decisiones de autorización; los agentes se ocupan del trabajo técnico dentro de esos límites.</p>
      <p>Si la hipótesis se confirma, la ventaja no será escribir menos código por principio, sino construir software equivalente con menor trabajo redundante, mejor procedencia y evidencia suficiente de funcionamiento. Si no se confirma para una clase de proyecto, la generación directa seguirá siendo una alternativa válida. OpenMeld propone estudiar esa frontera, no declarar resuelta la ingeniería de software.</p>
      </TechnicalDetail>
      <p className="om-va-closing-thought"><strong>No se trata de consumir menos tokens. Se trata de no volver a construir lo que ya podemos reutilizar, adaptar y comprobar.</strong></p>
    </section>
    <section id="va-references" aria-labelledby="va-references-title">
      <h2 id="va-references-title">Referencias y fuentes</h2>
      <p className="om-research-caption">Selección narrativa de antecedentes históricos, artículos científicos, preprints, guías técnicas y publicaciones de profesionales consultadas el 15 de diciembre de 2026. Las guías y proyectos públicos no se tratan como evidencia experimental de eficacia.</p>
      <ol className="om-research-references">
        {references.map(({author, year, title, venue, url},i) => <li id={"va-ref-"+(i+1)} key={url}>{author} ({year}). <a className="om-research-source" href={url} target="_blank" rel="noopener noreferrer">{title} <ArrowUpRight size={13} aria-hidden="true"/></a>. {venue}</li>)}
      </ol>
    </section>
  </div>;
}
