import { useEffect, type ReactNode } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowRight, ArrowUpRight, CheckCircle2, Code2, Compass, ShieldCheck, Wallet } from "lucide-react";
import { OpenMeldMark } from "@/components/OpenMeldMark";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { SiteHeader, SiteFooter, StartLink, GITHUB, WIKI, RELEASE } from "@/components/SiteChrome";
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
    <Hero label="Nuestra historia" title="Crear tecnología no debería significar reinventarla.">OpenMeld nace de una idea sencilla: el mundo ya construyó muchas de las piezas que necesitamos. Queremos que más personas puedan aprovecharlas.</Hero>
    <section className="oml-shell om-public-two">
      <div className="om-public-essay"><p className="oml-kicker">La oportunidad</p><h2>El código existe. El acceso sigue siendo el problema.</h2><p>Las comunidades de código abierto llevan años resolviendo problemas reales. Pero encontrar, instalar y adaptar sus proyectos puede ser difícil cuando no sabes programar.</p><p>Con la IA es más fácil empezar, pero generar todo de nuevo puede consumir tiempo, dinero y tokens. Queremos cambiar ese punto de partida: descubrir primero, reutilizar cuando sea posible y programar cuando sea necesario.</p><a href={WIKI} target="_blank" rel="noreferrer" className="om-public-link">Lee nuestra filosofía <ArrowUpRight size={16}/></a></div>
      <div className="om-public-statement"><OpenMeldMark size={36}/><h2>El mundo ya escribió el código.<br/>Ahora es tu turno de crear.</h2><p>De una idea a un producto propio. Sin empezar desde cero.</p></div>
    </section>
    <section className="oml-shell om-public-section"><p className="oml-kicker">Lo que nos mueve</p><h2>Tres principios, una misma visión.</h2><div className="om-public-grid three">
      {[{icon:Code2,title:"Reutilización",text:"Aprovechar el trabajo de las comunidades antes de generar más código."},{icon:Compass,title:"Control del usuario",text:"Entender las alternativas y decidir qué base utilizar y cómo seguir."},{icon:ShieldCheck,title:"Transparencia",text:"Mostrar el origen del software, sus licencias, las pruebas y los pendientes."}].map(({icon:Icon,title,text})=><Card className="om-public-card" key={title}><Icon size={24}/><h3>{title}</h3><p>{text}</p></Card>)}
    </div></section>
    <section className="oml-shell om-public-section om-public-story"><div><p className="oml-kicker">Nuestro punto de partida</p><h2>Del Deskathon al futuro.</h2></div><div><p>OpenMeld nace en el Deskathon 2026 como un proyecto de equipo. El primer MVP se enfoca en tiendas en línea para pequeños negocios; la visión es ampliar el acceso al software reutilizable en otros casos de uso.</p><p>Estamos construyendo y validando el producto. Puedes conocer el repositorio y seguir su evolución de forma pública.</p><a className="om-public-link" href={GITHUB} target="_blank" rel="noreferrer">Conoce el proyecto en GitHub <ArrowUpRight size={16}/></a></div></section>
    <Team/>
    <Closing title="Tu próxima idea puede empezar aquí." text="Explora lo que ya existe antes de construir desde cero."/>
  </Page>;
}

export function Precio() {
  return <Page title="Precios">
    <Hero label="Precios · Versión alpha" title="Invierte en construir lo que realmente necesitas.">Transparente, medible y con tope. Hoy el prototipo es gratis en demo; los planes de créditos vienen después.</Hero>
    <section className="oml-shell om-public-pricing">
      <Card className="om-price-feature"><Badge variant="outline" className="self-start">Ahora · Deskathon</Badge><h2>Prototipo gratis en demo.</h2><p>Flujo completo: descubrir, elegir, adaptar y validar una tienda. Límites según el entorno.</p><ul>{["Descubrimiento open source","Licencias y alternativas","Adaptación de la base","Informe y entrega cuando esté"].map(t=><li key={t}><CheckCircle2 size={18}/>{t}</li>)}</ul><StartLink texto="Probar la aplicación"/></Card>
      <Card className="om-public-card om-price-plan"><Wallet size={28}/><Badge variant="secondary" className="self-start">Próximamente</Badge><h2>Créditos por trabajo de agentes</h2><p>Consumo ligado al trabajo real, con presupuestos para no quemar tokens en bucles.</p><div className="om-price-status"><strong>Tarifas por definir</strong><p>Sin paquetes publicados ni pagos aún. Avisaremos en el repo y en esta página.</p></div><Link to="/faq" className="om-public-link">Preguntas frecuentes <ArrowRight size={16}/></Link></Card>
    </section>
    <section className="oml-shell om-public-section"><p className="oml-kicker">Qué queremos controlar</p><h2>Menos incertidumbre en cada proyecto.</h2><div className="om-public-grid three">{[{title:"Consumo visible",text:"Conocer el trabajo de los agentes y el consumo de tokens cuando esté disponible."},{title:"Límites definidos",text:"Acotar la ejecución y evitar ciclos de corrección interminables."},{title:"Tu punto de partida",text:"Poder conservar y continuar el trabajo entregado según sus licencias."}].map(item=><Card className="om-public-card" key={item.title}><h3>{item.title}</h3><p>{item.text}</p></Card>)}</div><p className="om-public-small">Los costes de alojamiento, servicios externos e integraciones pueden ser independientes del trabajo de OpenMeld. El modelo de créditos es una propuesta pendiente de implementación comercial.</p></section>
    <Closing title="Antes de gastar, descubre." text="Empieza por conocer la base que puedes reutilizar."/>
  </Page>;
}

const ARTICLES = [
  { slug:"antes-de-programar", category:"Filosofía", title:"Antes de programar, descubre.", description:"Por qué reutilizar software existente puede darte una mejor ruta antes del vibe coding.", date:"2026-12-11", source:WIKI, sourceLabel:"Leer en la Wiki", number:"01", icon:Compass, paragraphs:[
    ["¿Por qué empezar desde cero?","Hoy podemos crear aplicaciones con inteligencia artificial, pero también terminar consumiendo tokens en correcciones y funcionalidades que otros desarrolladores ya resolvieron. OpenMeld busca empezar por identificar qué soluciones existen."],
    ["Descubre, ensambla, valida y decide","Los agentes buscan proyectos de código abierto, evalúan alternativas y licencias, y adaptan la base elegida. El usuario puede revisar qué funciona, qué falta y qué necesita validación adicional."],
    ["Antes del vibe coding","No buscamos reemplazar la programación asistida por IA. Queremos darle un mejor punto de partida: componentes evaluados, una base comprobable y una dirección de desarrollo definida."]
  ]},
  { slug:"lanzamiento-openmeld", category:"Lanzamiento", title:"El futuro no necesita reinventarse, necesita ensamblarse.", description:"La visión de OpenMeld y el lanzamiento de nuestra primera versión alpha.", date:"2026-12-11", source:RELEASE, sourceLabel:"Ver lanzamiento en GitHub", number:"02", icon:OpenMeldMark, paragraphs:[
    ["El código existe. El acceso sigue siendo el problema.","Durante años, comunidades de desarrolladores han creado herramientas y aplicaciones para resolver problemas reales. OpenMeld busca acercar ese conocimiento a quienes tienen ideas pero no necesariamente saben programar."],
    ["Tu idea, tu herramienta, tu negocio","Nuestra visión es que las personas puedan usar software reutilizable para fines personales o comerciales, respetando las licencias de sus componentes. El MVP inicial se concentra en tiendas en línea."],
    ["Funcional, no solamente generado","Queremos que el usuario conozca el origen del software y sus pruebas. Un prototipo funcional no equivale a un producto certificado para producción: las revisiones de seguridad y los requisitos comerciales siguen siendo necesarios."]
  ]}
];

export function Blog() {
  return <Page title="Blog"><Hero label="Ideas, novedades y producto" title="Construir mejor empieza por compartir.">Nuestra visión del código abierto, el desarrollo asistido por IA y la evolución de OpenMeld.</Hero>
    <section className="oml-shell om-public-section om-blog-list"><h2>Últimas publicaciones</h2><div className="om-public-grid two">{ARTICLES.map(({slug,category,title,description,date,number,icon:Icon})=><Card className="om-blog-card" key={slug}><div className="om-blog-visual"><span>OPENMELD / {number}</span><Icon size={64}/><span>Don't reinvent. Assemble.</span></div><div className="om-blog-body"><div className="om-blog-meta"><Badge variant="outline">{category}</Badge><time dateTime={date}>11 dic 2026</time></div><h3><Link to={"/blog/"+slug}>{title}</Link></h3><p>{description}</p><Link className="om-public-link" to={"/blog/"+slug}>Leer artículo <ArrowRight size={16}/></Link></div></Card>)}</div></section>
    <Closing title="La idea ya puede tener una base." text="Descubre el producto y explora lo que estamos construyendo."/>
  </Page>;
}

export function Articulo() {
  const { slug } = useParams();
  const article = ARTICLES.find(a=>a.slug===slug);
  if (!article) return <Page title="Artículo no encontrado"><Hero label="Blog" title="Esta publicación no existe.">Puedes volver al blog y consultar las publicaciones disponibles.</Hero><div className="oml-shell om-public-section"><Link className="om-public-link" to="/blog">Volver al blog <ArrowRight size={16}/></Link></div></Page>;
  return <Page title={article.title}><article className="oml-shell om-article"><Link className="om-public-link" to="/blog">← Volver al blog</Link><div className="om-blog-meta"><Badge variant="outline">{article.category}</Badge><time dateTime={article.date}>11 dic 2026</time></div><h1>{article.title}</h1><p className="om-public-lead">{article.description}</p><div className="om-article-body">{article.paragraphs.map(([heading,text])=><section key={heading}><h2>{heading}</h2><p>{text}</p></section>)}</div><p className="om-public-small">Adaptación editorial de nuestra publicación original.</p><a className="om-public-link" href={article.source} target="_blank" rel="noreferrer">{article.sourceLabel} <ArrowUpRight size={16}/></a></article><Closing title="Descubre primero." text="Explora OpenMeld antes de empezar a programar."/></Page>;
}

const FAQ = [
  ["¿Qué es OpenMeld?","Una plataforma de agentes que descubre, evalúa y adapta proyectos de código abierto para que puedas comenzar desde una base existente."],
  ["¿Qué puedo construir hoy?","El MVP actual está enfocado en tiendas en línea para pequeños negocios. Otras categorías forman parte de la visión futura."],
  ["¿Necesito saber programar?","No para explorar el flujo inicial: describes tu idea y eliges una base. Algunas personalizaciones, integraciones y revisiones finales pueden necesitar conocimientos técnicos."],
  ["¿Cuánto cuesta?","Las tarifas y los paquetes de créditos todavía no están definidos. No hay pagos habilitados en esta versión."],
  ["¿Puedo comercializar el resultado?","Depende de las licencias del proyecto y sus dependencias, además de las revisiones de seguridad y los requisitos legales de tu negocio."],
  ["¿OpenMeld reemplaza el vibe coding?","No. Busca darte un mejor punto de partida para que continúes programando con IA solamente cuando lo necesites."],
  ["¿Un resultado validado está listo para producción?","No necesariamente. Las pruebas muestran lo que se comprobó y los pendientes; no son una certificación de seguridad ni una garantía de producción."]
];

export function Faq() {
  return <Page title="Preguntas frecuentes"><Hero label="Recursos" title="Todo empieza con una buena pregunta.">Respuestas sobre OpenMeld, el alcance actual del MVP y cómo aprovechar el código abierto.</Hero><section className="oml-shell om-faq">{FAQ.map(([q,a])=><details key={q}><summary>{q}<span aria-hidden="true">+</span></summary><p>{a}</p></details>)}</section><Closing title="¿Tienes una idea?" text="Prueba el flujo disponible o revisa nuestra documentación en GitHub."/></Page>;
}
