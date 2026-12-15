import { useEffect, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowRight, ArrowUpRight, Code2, Compass, FlaskConical, ShieldCheck, Wallet } from "lucide-react";
import { OpenMeldMark } from "@/components/OpenMeldMark";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { SiteHeader, SiteFooter, StartLink, GITHUB, WIKI, RELEASE } from "@/components/SiteChrome";
import { ResearchArticle } from "./ResearchArticle";
import { VibeAssemblyArticle } from "./VibeAssemblyArticle";
import "./PublicPages.css";

function Page({ title, children }: {title: string; children: ReactNode}) {
  useEffect(() => { const old = document.title; document.title = title + " | OpenMeld"; return () => { document.title = old; }; }, [title]);
  return <div className="oml om-public"><SiteHeader/><main>{children}</main><SiteFooter/></div>;
}
function Hero({ label, title, children }: {label:string; title:string; children:ReactNode}) {
  return <section className="oml-shell om-public-hero"><p className="oml-kicker">{label}</p><h1>{title}</h1><p className="om-public-lead">{children}</p></section>;
}
function Closing({ title, text }: { title:string; text:string }) {
  return <section className="oml-shell om-public-closing"><div><h2>{title}</h2><p>{text}</p></div><StartLink/></section>;
}

const TEAM = [
  { name: "felipevillamil200", handle: "felipevillamil200", initials: "FV" },
  { name: "eeytm", handle: "eeytm", initials: "EE" },
  { name: "emanuuel", handle: "emanuup", initials: "EM" },
  { name: "Emerson Sontay", handle: "emersonrodriguez1455-lang", initials: "ES" },
];

function Team() {
  return (
    <section className="oml-shell om-public-section om-team" aria-labelledby="om-team-title">
      <p className="oml-kicker">Nuestro equipo</p>
      <h2 id="om-team-title">Las personas detrás de OpenMeld.</h2>
      <p className="om-team-intro">Un equipo que comparte una misma visión: construir sobre lo que ya existe y acercar la tecnología a más personas.</p>
      <div className="om-team-grid">
        {TEAM.map(({ name, handle, initials }) => (
          <Card key={handle} className="om-team-card">
            <div className="om-team-avatar" aria-hidden="true">
              <span>{initials}</span>
              <img src={"https://github.com/" + handle + ".png?size=192"} alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" onError={event => { event.currentTarget.hidden = true; }}/>
            </div>
            <h3>{name}</h3>
            <p className="om-team-handle">@{handle}</p>
            <a className="om-public-link" href={"https://github.com/" + handle} target="_blank" rel="noopener noreferrer" aria-label={"Ver perfil de " + handle + " en GitHub"}><Code2 size={16}/> GitHub <ArrowUpRight size={14}/></a>
          </Card>
        ))}
      </div>
    </section>
  );
}

export function Nosotros() {
  return <Page title="Nosotros">
    <Hero label="Nuestra visión" title="Crear tecnología no debería significar reinventarla.">OpenMeld nace para cambiar la forma de construir software: combinar el conocimiento del código abierto con agentes de IA que investigan, integran, verifican y corrigen por ti.</Hero>
    <section className="oml-shell om-public-two">
      <div className="om-public-essay"><p className="oml-kicker">La oportunidad</p><h2>El código existe. El acceso sigue siendo el problema.</h2><p>Las comunidades de código abierto llevan años resolviendo problemas reales. Pero encontrar, instalar y adaptar sus proyectos puede ser difícil cuando no sabes programar.</p><p>Con la IA es más fácil escribir código, pero el usuario puede terminar coordinando correcciones y repitiendo funcionalidades que ya existen. Nuestra propuesta, Vibe Assembly, cambia el proceso: descubrir primero, reutilizar cuando sea posible, generar lo que falta y comprobar el resultado. El valor está en no reinventar funcionalidades, no en prometer un ahorro de tokens.</p><Link to="/blog/vibe-assembly" className="om-public-link">Conoce nuestra propuesta de Vibe Assembly <ArrowRight size={16}/></Link></div>
      <div className="om-public-statement"><OpenMeldMark size={36}/><h2>El mundo ya escribió el código.<br/>OpenMeld lo convierte en tu aplicación.</h2><p>Tu idea. El poder del código abierto. El trabajo de los agentes.</p></div>
    </section>
    <section className="oml-shell om-public-section"><p className="oml-kicker">Lo que nos mueve</p><h2>Cinco principios, una misma visión.</h2><div className="om-public-grid three">
      {[{icon:Code2,title:"Reutilización",text:"Descubrir e integrar lo que ya existe antes de generar código innecesario."},{icon:Wallet,title:"Consumo transparente",text:"Registrar el consumo de IA y ofrecer un presupuesto opcional, sin prometer menos tokens, tiempo o costes."},{icon:Compass,title:"Autonomía",text:"El usuario define y elige; los agentes realizan el trabajo técnico y las correcciones."},{icon:ShieldCheck,title:"Seguridad",text:"Revisar fuentes, licencias y dependencias, construir en aislamiento y detener riesgos no resueltos."},{icon:OpenMeldMark,title:"Transparencia",text:"Entregar código y evidencias de lo comprobado, sin ocultar las limitaciones."}].map(({icon:Icon,title,text})=><Card className="om-public-card" key={title}><Icon size={24}/><h3>{title}</h3><p>{text}</p></Card>)}
    </div></section>
    <section className="oml-shell om-public-section om-public-story"><div><p className="oml-kicker">Nuestro punto de partida</p><h2>Del Deskathon al futuro.</h2></div><div><p>OpenMeld nace en el Deskathon 2026 como un proyecto de equipo. El primer MVP nació con tiendas en línea para pequeños negocios. Hoy el motor incorpora investigación autónoma, selección de múltiples fuentes, construcción aislada y pruebas funcionales E2E para aplicaciones compatibles. Nuestra visión va más allá de una categoría de negocio.</p><p>La alpha ya completó un piloto con IA real: ensambló dos repositorios públicos, superó seis pruebas funcionales y entregó un ZIP cuya reconstrucción independiente verificó los dos criterios del caso. El constructor V2 y el aprovisionamiento nativo en Docker cuentan con pruebas específicas, pero aún falta ampliar la validación con nuevos proyectos y tecnologías.</p><Link className="om-public-link" to="/blog/reutilizacion-inteligente-evidencia">Consulta los resultados y sus límites <ArrowRight size={16}/></Link><a className="om-public-link" href={GITHUB} target="_blank" rel="noreferrer">Conoce el proyecto en GitHub <ArrowUpRight size={16}/></a></div></section>
    <Team/>
    <Closing title="Tu próxima idea puede empezar aquí." text="Describe lo que necesitas y deja que los agentes investiguen las soluciones existentes."/>
  </Page>;
}

const formatArticleDate = (date: string) => new Intl.DateTimeFormat("es-CO", { day:"numeric", month:"short", year:"numeric", timeZone:"UTC" }).format(new Date(date)).replace(".", "");

const RESEARCH_SLUG = "reutilizacion-inteligente-evidencia";
const VIBE_ASSEMBLY_SLUG = "vibe-assembly";
const ARTICLES = [
  { slug:VIBE_ASSEMBLY_SLUG, category:"Investigación · Perspectiva", title:"Vibe Assembly: una propuesta de Vibe Coding 2.0.", description:"Del código generado al software ensamblado y verificable. Diagnóstico científico, antecedentes, hipótesis y una agenda experimental para la reutilización dirigida por agentes de IA.", date:"2026-12-15", source:GITHUB, sourceLabel:"Explorar OpenMeld en GitHub", number:"04", icon:FlaskConical, paragraphs:[] },
  { slug:RESEARCH_SLUG, category:"Investigación", title:"De la búsqueda al ensamblaje: un estudio experimental de OpenMeld.", description:"De SPARI y Repo Transplant a mini-SWE-agent y Playwright Tester V4: investigación, ensamblaje de repositorios y entrega real verificada desde su ZIP.", date:"2026-12-15", source:GITHUB, sourceLabel:"Ver repositorio de OpenMeld", number:"03", icon:FlaskConical, paragraphs:[] },
  { slug:"antes-de-programar", category:"Filosofía", title:"Antes de programar, descubre.", description:"Una evolución del vibe coding: reutilizar soluciones existentes y delegar el trabajo técnico a los agentes.", date:"2026-12-11", source:WIKI, sourceLabel:"Leer en la Wiki", number:"01", icon:Compass, paragraphs:[
    ["¿Por qué empezar desde cero?","Hoy podemos crear aplicaciones con inteligencia artificial, pero muchas de las funcionalidades que necesitamos ya tienen implementaciones de código abierto. OpenMeld empieza por investigar cuáles se pueden aprovechar y cuáles requieren desarrollo nuevo."],
    ["Descubre, ensambla, comprueba y entrega","Los agentes investigan proyectos de código abierto, evalúan alternativas y licencias, verifican riesgos y adaptan las fuentes elegidas. Después ejecutan pruebas funcionales y corrigen los defectos de forma autónoma dentro del alcance autorizado. La entrega se habilita solo cuando se dispone de la evidencia requerida."],
    ["Más allá del vibe coding","Llamamos Vibe Assembly a nuestra propuesta: el usuario define qué necesita, elige qué reutilizar y autoriza el plan. Los agentes adaptan las piezas, crean lo que falta y comprueban el resultado. No prometemos ahorrar tokens; investigar, integrar y probar también requiere IA. Lo importante es no construir de cero lo que ya se puede reutilizar."]
  ]},
  { slug:"lanzamiento-openmeld", category:"Lanzamiento", title:"El futuro no necesita reinventarse, necesita ensamblarse.", description:"La visión de OpenMeld y el lanzamiento de nuestra primera versión alpha.", date:"2026-12-11", source:RELEASE, sourceLabel:"Ver lanzamiento en GitHub", number:"02", icon:OpenMeldMark, paragraphs:[
    ["El código existe. El acceso sigue siendo el problema.","Durante años, comunidades de desarrolladores han creado herramientas y aplicaciones para resolver problemas reales. OpenMeld busca acercar ese conocimiento a quienes tienen ideas pero no necesariamente saben programar."],
    ["Tu idea, tu herramienta, tu negocio","Nuestra visión es que las personas puedan usar software reutilizable para fines personales o comerciales, respetando las licencias de sus componentes. El alcance de la alpha se limita a aplicaciones compatibles con las capacidades de integración y validación disponibles."],
    ["Funcional, no solamente generado","El objetivo es entregar una aplicación que el usuario pueda abrir, con su código fuente y un informe de ejecución. Las pruebas obligatorias no se omiten para aprobar la entrega. El resultado comprobado no equivale a una certificación de seguridad ni de producción."]
  ]}
];

export function Blog() {
  return <Page title="Blog"><Hero label="Ideas, novedades y producto" title="Construir mejor empieza por compartir.">Nuestra visión de la reutilización inteligente, los agentes autónomos y una nueva forma de llevar las ideas a aplicaciones comprobadas.</Hero>
    <section className="oml-shell om-public-section om-blog-list"><h2>Últimas publicaciones</h2><div className="om-public-grid two">{ARTICLES.map(({slug,category,title,description,date,number,icon:Icon})=><Card className="om-blog-card" key={slug}><div className="om-blog-visual"><span>OPENMELD / {number}</span><Icon size={64}/><span>Don't reinvent. Assemble.</span></div><div className="om-blog-body"><div className="om-blog-meta"><Badge variant="outline">{category}</Badge><time dateTime={date}>{formatArticleDate(date)}</time></div><h3><Link to={"/blog/"+slug}>{title}</Link></h3><p>{description}</p><Link className="om-public-link" to={"/blog/"+slug}>Leer artículo <ArrowRight size={16}/></Link></div></Card>)}</div></section>
    <Closing title="Tu idea merece una solución." text="Descubre el producto y explora lo que estamos construyendo."/>
  </Page>;
}

export function Articulo() {
  const { slug } = useParams();
  const article = ARTICLES.find(a=>a.slug===slug);
  if (!article) return <Page title="Artículo no encontrado"><Hero label="Blog" title="Esta publicación no existe.">Puedes volver al blog y consultar las publicaciones disponibles.</Hero><div className="oml-shell om-public-section"><Link className="om-public-link" to="/blog">Volver al blog <ArrowRight size={16}/></Link></div></Page>;
  return <Page title={article.title}><article className="oml-shell om-article"><Link className="om-public-link" to="/blog">← Volver al blog</Link><div className="om-blog-meta"><Badge variant="outline">{article.category}</Badge><time dateTime={article.date}>{formatArticleDate(article.date)}</time></div><h1>{article.title}</h1><p className="om-public-lead">{article.description}</p>{article.slug===RESEARCH_SLUG ? <ResearchArticle/> : article.slug===VIBE_ASSEMBLY_SLUG ? <VibeAssemblyArticle/> : <><div className="om-article-body">{article.paragraphs.map(([heading,text])=><section key={heading}><h2>{heading}</h2><p>{text}</p></section>)}</div><p className="om-public-small">Adaptación editorial de nuestra publicación original.</p></>}<a className="om-public-link" href={article.source} target="_blank" rel="noreferrer">{article.sourceLabel} <ArrowUpRight size={16}/></a></article><Closing title="Descubre primero." text="Deja que los agentes busquen lo que ya existe y construyan sobre ello."/></Page>;
}

export function Descargar() {
  return (
    <Page title="Descargar">
      <Hero label="Escritorio" title="OpenMeld en tu computadora.">
        Estamos preparando la versión de escritorio para que puedas crear aplicaciones desde tu propio equipo.
      </Hero>
      <section className="oml-shell om-public-section" aria-labelledby="download-title">
        <Card className="om-public-card om-download-card">
          <div className="om-download-platform">
            <svg width="42" height="42" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
              <path d="M2 2h9v9H2zM13 2h9v9h-9zM2 13h9v9H2zM13 13h9v9h-9z"/>
            </svg>
            <Badge variant="outline">Próximamente</Badge>
          </div>
          <h2 id="download-title">OpenMeld para Windows</h2>
          <p>Estamos preparando un instalador (.exe) para Windows de 64 bits. La descarga estará disponible una vez que completemos las pruebas de instalación y funcionamiento.</p>
          <p className="om-download-note">Todavía no hay una descarga pública validada. No hemos anunciado una fecha de lanzamiento.</p>
          <StartLink texto="Usar OpenMeld en la web"/>
        </Card>
      </section>
    </Page>
  );
}

const FAQ = [
  ["¿Qué es OpenMeld?","Una plataforma de agentes de IA que transforma tu idea en una aplicación mediante investigación, reutilización, integración y pruebas de software de código abierto. Busca entregarte una solución comprobada, no solo código para que termines de programar."],
  ["¿Qué puedo construir hoy?","La alpha está orientada a aplicaciones web compatibles con las capacidades actuales de construcción e integración. No impone un tipo de negocio, pero una idea puede requerir capacidades aún no soportadas, como ciertos sistemas de autenticación o servicios externos."],
  ["¿Necesito saber programar?","No necesitas programar para utilizar el flujo. Describes tu necesidad, confirmas los requisitos, eliges las fuentes y autorizas el plan. Los agentes realizan las adaptaciones, pruebas y correcciones. Si algo no puede resolverse dentro del alcance autorizado, OpenMeld te informa del bloqueo."],
  ["¿Cuánto cuesta?","Las tarifas de OpenMeld aún no están definidas. Puedes conectar un motor de IA compatible; su consumo depende del proveedor y del proyecto. El sistema registra los tokens y permite elegir un presupuesto opcional."],
  ["¿Puedo comercializar el resultado?","Depende de las licencias del proyecto y sus dependencias, además de las revisiones de seguridad y los requisitos legales de tu negocio."],
  ["¿OpenMeld reemplaza el vibe coding?","Proponemos Vibe Assembly como una evolución metodológica del Vibe Coding: buscar primero lo que ya existe, adaptar componentes, generar lo que falta y comprobar la entrega. Tú confirmas los requisitos, eliges las fuentes y autorizas el plan. No necesitas dirigir cada cambio técnico."],
  ["¿Cómo comprueba OpenMeld mi aplicación?","Los agentes diseñan escenarios según los requisitos confirmados, los revisan y los ejecutan mediante Playwright E2E. Cuando una prueba falla, intentan corregir la aplicación y repiten las comprobaciones sin omitir los requisitos."],
  ["¿Qué recibo al finalizar?","Si se superan las comprobaciones requeridas, acceso a tu aplicación en el entorno disponible, el código fuente y un informe con fuentes reutilizadas, licencias, resultados de las pruebas y consumo de IA. Si falta evidencia, se bloquea la entrega definitiva."],
  ["¿OpenMeld ahorra tokens?","No hay un ahorro de tokens demostrado ni garantizado. El objetivo de OpenMeld es evitar recrear funcionalidades que ya existen. Buscar, analizar, integrar y verificar puede consumir tantos tokens como generar desde cero, o incluso más. Puedes consultar el consumo registrado y configurar un presupuesto opcional."],
  ["¿Un resultado validado está listo para producción?","No necesariamente. La alpha completó un piloto real de ensamblaje y reconstrucción independiente del ZIP, además de pruebas controladas de otras capacidades. Esto no certifica todos los proyectos, lenguajes, modelos de IA ni entornos de producción. Cada aplicación necesita sus propias comprobaciones y, si se va a usar en producción, una evaluación adicional."]
];

export function Faq() {
  return <Page title="Preguntas frecuentes"><Hero label="Recursos" title="Todo empieza con una buena pregunta.">Conoce cómo trabajan los agentes, qué recibes al finalizar y cuáles son los límites de la versión alpha.</Hero><section className="oml-shell om-faq">{FAQ.map(([q,a])=><details key={q}><summary>{q}<span aria-hidden="true">+</span></summary><p>{a}</p></details>)}</section><Closing title="¿Tienes una idea?" text="Prueba el flujo disponible o revisa nuestra documentación en GitHub."/></Page>;
}
