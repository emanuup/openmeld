/**
 * UI ledger (loop refs → lock → paste):
 * - Cal.com float pill geometry + dark glass over photo hero (matches scene); light glass after scroll.
 * - Codex: white/#f5f5f7 stage, centered product, hairline chrome.
 * - Deska: deep product frame 0 18px 48px + glass cards blur(24) saturate(1.15).
 * - Linear: multi-layer button shadows + inset highlight.
 * - Resend: gradient clipped headline + radial section atmosphere.
 * Reject: pricing, nosotros, FAQ, flat white sticky nav on dark hero, fake Codex mock.
 */
import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Monitor } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { Reveal } from "@/components/Reveal";
import { SiteHeader, SiteFooter } from "@/components/SiteChrome";
import "./Landing.css";



const HERO =
  "https://images.unsplash.com/photo-1441986300917-64674bd600d8?auto=format&fit=crop&w=2200&q=85";

const shots = [
  {
    k: "TU IDEA",
    t: "Cuéntanos tu idea",
    d: "Describe con tus propias palabras qué quieres crear. No necesitas saber programar.",
    src: "/shots/sistema-inicio-actual.jpg",
    alt: "Interfaz actual de OpenMeld: describe tu idea, elige IA y configura el presupuesto opcional",
  },
  {
    k: "TUS REQUISITOS",
    t: "Define lo que necesitas",
    d: "OpenMeld conversa contigo para entender tu idea y definir lo que tu aplicación debe hacer.",
    src: "/shots/sistema-entrevista-actual.jpg",
    alt: "Entrevista de OpenMeld con una pregunta y respuesta de ejemplo",
  },
  {
    k: "TUS FUENTES",
    t: "Encuentra y elige qué reutilizar",
    d: "Los agentes investigan y comparan repositorios según tus necesidades. Tú eliges las fuentes que quieres reutilizar.",
    src: "/shots/sistema-buscar-actual.jpg",
    alt: "Interfaz actual de diagnóstico de seguridad y selección de repositorios con datos de ejemplo",
  },
];

const deska = [
  {
    t: "Sigue el avance",
    d: "Consulta el trabajo de los agentes y el resultado de las pruebas desde Deska.",
    src: "/shots/deska-estado.jpg",
    alt: "Panel OpenMeld estado en Deska",
  },
  {
    t: "Licencias",
    d: "Revisa las licencias y sus obligaciones antes de elegir una base.",
    src: "/shots/deska-licencias.jpg",
    alt: "Panel OpenMeld licencias en Deska",
  },
  {
    t: "Marketplace",
    d: "Accede a los paneles de OpenMeld desde el espacio de trabajo de Deska.",
    src: "/shots/deska-marketplace.jpg",
    alt: "Marketplace Deska con paneles OpenMeld",
  },
];

function Btn({
  to,
  href,
  children,
  variant = "default",
}: {
  to?: string;
  href?: string;
  children: ReactNode;
  variant?: "default" | "outline" | "secondary";
}) {
  const cls = buttonVariants({ size: "lg", variant, className: "oml-cta" });
  if (to)
    return (
      <Link to={to} className={cls}>
        {children}
      </Link>
    );
  return (
    <a href={href} className={cls} target="_blank" rel="noreferrer">
      {children}
    </a>
  );
}

export default function Landing() {
  return (
    <div className="oml">
      <SiteHeader />
      <main>
        {/* 1 · Héroe escena — agarra atención */}
        <section className="oml-hero" aria-labelledby="oml-title">
          <div className="oml-hero-media" aria-hidden="true">
            <img src={HERO} alt="" className="oml-hero-photo" />
            <div className="oml-hero-scrim" />
          </div>
          <div className="oml-hero-inner oml-shell">
            <h1 id="oml-title">
              El mundo ya escribió el código.
              <em>OpenMeld lo convierte en tu aplicación.</em>
            </h1>
            <p className="oml-lead">
              Describe tu idea. Los agentes de OpenMeld buscan software de código abierto en GitHub, lo adaptan, integran y prueban. Si el resultado supera las comprobaciones requeridas, recibes una aplicación funcional.
            </p>
            <div className="oml-actions">
              <Btn to="/inicio">
                Crear mi proyecto <ArrowRight aria-hidden="true" />
              </Btn>
              <a href="#sistema" className={buttonVariants({ size: "lg", variant: "secondary", className: "oml-cta" })}>Cómo funciona</a>
            </div>
            <p className="oml-hero-note">Reutiliza antes de crear. Tú eliges qué reutilizar; los agentes hacen el trabajo técnico. Versión alpha: entrega sujeta a las comprobaciones de cada proyecto.</p>
          </div>
        </section>

        <section className="oml-shell oml-section oml-purpose" aria-labelledby="purpose-title">
          <Reveal><p className="oml-kicker">No reinventes. Ensambla.</p><h2 id="purpose-title">Más allá de generar código.</h2><p className="oml-section-lead">A esta propuesta la llamamos Vibe Assembly: antes de generar código, los agentes investigan qué funcionalidades ya existen, adaptan las que encajan y construyen lo que falta. El objetivo es evitar reinventar software, no ahorrar tokens. Investigar, integrar y verificar también consume IA; el consumo total puede ser igual o mayor.</p></Reveal>
          <div className="oml-purpose-grid">
            <article><span>Reutilización inteligente</span><h3>No vuelvas a resolver lo resuelto.</h3><p>Los agentes investigan GitHub y evalúan componentes según tus requisitos, no solo por su popularidad.</p></article>
            <article><span>Autonomía</span><h3>Tu idea, no tu trabajo de programación.</h3><p>Los agentes integran, prueban y corrigen dentro del alcance autorizado, sin pedirte que supervises cada cambio.</p></article>
            <article><span>Seguridad</span><h3>Verificar antes de ejecutar.</h3><p>Revisión de licencias, fuentes y dependencias, construcción aislada y bloqueo cuando no se superan los controles obligatorios.</p></article>
            <article><span>Transparencia</span><h3>El resultado y sus evidencias.</h3><p>Cuando se comprueban los requisitos, recibes acceso a la aplicación, su código fuente y el informe de ejecución.</p></article>
          </div>
          <p className="oml-section-lead">El sistema actual se centra en aplicaciones web compatibles. No prometemos que funcione con cualquier proyecto ni que reduzca el coste, el tiempo o el consumo de IA.</p>
          <Link to="/blog/vibe-assembly" className="oml-codex-cta">Descubre Vibe Assembly <ArrowRight size={16}/></Link>
        </section>

        {/* 2 · Escenario Codex — producto al centro (no mock inventado: foto real) */}
        <section className="oml-codex-stage" aria-labelledby="codex-title">
          <div className="oml-shell">
            <Reveal>
              <p className="oml-kicker">Comienza con una idea</p>
              <h2 id="codex-title">¿Qué quieres construir hoy?</h2>
              <p className="oml-section-lead">
                Una herramienta para tu negocio, un inventario o una aplicación web. Describe tu necesidad y confirma los requisitos; los agentes se ocupan de investigar las soluciones compatibles.
              </p>
            </Reveal>
            <Reveal delay={80}>
              <div className="oml-codex-wrap">
                <Link to="/inicio" className="oml-codex-frame" aria-label="Abrir OpenMeld">
                  <span className="oml-codex-chrome">
                    <i />
                    <i />
                    <i />
                    <span>openmeld · inicio</span>
                  </span>
                  <img src="/shots/sistema-inicio-actual.jpg" alt="Interfaz actual de inicio de OpenMeld" />
                </Link>
                <Link to="/inicio" className="oml-codex-cta">
                  Empezar mi proyecto <ArrowRight size={16} aria-hidden="true" />
                </Link>
              </div>
            </Reveal>
          </div>
        </section>

        {/* 3 · Prueba visual del flujo */}
        <section id="sistema" className="oml-shell oml-section">
          <Reveal>
            <p className="oml-kicker">Así se usa</p>
            <h2>De tu idea a una aplicación comprobada.</h2><p className="oml-section-lead">Ocho etapas, una sola misión: convertir software existente en una solución que cumpla tus requisitos. Tú tomas las decisiones importantes; los agentes realizan el trabajo técnico.</p>
          </Reveal>
          <div className="oml-flow">
            {shots.map((s, i) => (
              <Reveal key={s.k} delay={i * 70}>
                <article className="oml-flow-item">
                  <figure className={s.k !== "TU IDEA" ? "oml-demo-shot" : undefined}>
                    <img src={s.src} alt={s.alt} loading="lazy" decoding="async" />
                    {s.k !== "TU IDEA" && <figcaption>Interfaz actual · Datos de ejemplo</figcaption>}
                  </figure>
                  <div className="oml-flow-copy">
                    <span>{s.k}</span>
                    <h3>{s.t}</h3>
                    <p>{s.d}</p>
                  </div>
                </article>
              </Reveal>
            ))}
          </div>
          <div className="oml-workflow" aria-labelledby="workflow-title">
            <h3 id="workflow-title">Así trabajan los agentes de OpenMeld</h3>
            <ol className="oml-purpose-grid oml-next-steps">
              {[
                ["01", "Te entiende", "OpenMeld te hace preguntas para entender y confirmar lo que necesitas."],
                ["02", "Busca lo que ya existe", "Investiga soluciones y código reutilizable en GitHub."],
                ["03", "Califica", "Evalúa cobertura, arquitectura, compatibilidad y licencias."],
                ["04", "Verificador", "Analiza riesgos en fuentes y dependencias antes de construir."],
                ["05", "Eliges", "Tú decides qué repositorios utilizar."],
                ["06", "Orquestación", "Los agentes preparan el plan; tú autorizas su alcance antes de construir."],
                ["07", "Construye e integra", "Reutilizan, adaptan y conectan los componentes compatibles, y preparan las dependencias en Docker según el entorno del proyecto."],
                ["08", "Lo prueba como cliente", "Ejecutan pruebas E2E, corrigen defectos y repiten las comprobaciones."]
              ].map(([n,t,d])=><li key={n}><article><span>{n}</span><h3>{t}</h3><p>{d}</p></article></li>)}
            </ol>
          </div>
          <div className="oml-delivery">
            <p className="oml-kicker">El resultado que importa</p>
            <h2>Una aplicación para usar. No una lista de tareas por terminar.</h2>
            <p className="oml-section-lead">Cuando los requisitos superan las comprobaciones requeridas, OpenMeld habilita la entrega. Si hay un bloqueo, conserva el avance y explica qué falta, sin presentar una aplicación incompleta como terminada.</p>
            <div className="oml-purpose-grid">
              <article><span>01 · Aplicación</span><h3>Abre tu solución</h3><p>Accede al resultado comprobado desde el entorno disponible.</p></article>
              <article><span>02 · Código e informe</span><h3>Conserva lo que construimos</h3><p>Obtén el código fuente y consulta las evidencias, licencias, pruebas y consumo de IA.</p></article>
            </div>
            <Btn to="/inicio">Crear mi proyecto <ArrowRight aria-hidden="true" /></Btn>
          </div>
          <p className="oml-section-lead"><strong>Ya existe una prueba real de este enfoque.</strong> Un piloto con IA integró dos repositorios públicos para añadir exportación CSV a un gestor de tareas. Superó 6/6 escenarios funcionales y 2/2 criterios al reconstruir el ZIP de forma independiente.</p>
          <Link to="/blog/reutilizacion-inteligente-evidencia" className="oml-codex-cta">Conoce la evidencia del piloto <ArrowRight size={16}/></Link>
          <p className="oml-section-lead">OpenMeld está en alpha. Este caso demuestra la viabilidad del enfoque, no garantiza otros proyectos. Una entrega comprobada dentro de su alcance no equivale a una certificación de seguridad ni de producción.</p>

        </section>

        {/* 4 · Deska */}
        <section id="deska" className="oml-band">
          <div className="oml-shell oml-section">
            <Reveal>
              <p className="oml-kicker">Integración adicional · Deska</p>
              <h2>También en tu espacio de trabajo.</h2>
              <p className="oml-section-lead">Si utilizas Deska, puedes consultar el avance y las licencias desde sus paneles. No necesitas Deska para iniciar el flujo web.</p>
            </Reveal>
            <div className="oml-deska">
              {deska.map((d, i) => (
                <Reveal key={d.t} delay={i * 60}>
                  <article className="oml-deska-card">
                    <img src={d.src} alt={d.alt} loading="lazy" decoding="async" />
                    <h3>{d.t}</h3>
                    <p>{d.d}</p>
                  </article>
                </Reveal>
              ))}
            </div>
          </div>
        </section>

        {/* 5 · Solo el sistema en .exe */}
        <section id="descargar" className="oml-band oml-band--dl">
          <div className="oml-shell oml-section">
            <Reveal>
              <div className="oml-dl">
                <div>
                  <p className="oml-kicker">Escritorio</p>
                  <h2>OpenMeld en tu computadora.</h2>
                  <p>
                    Próximamente, podrás instalar OpenMeld en Windows. Estamos preparando el instalador y sus pruebas.
                  </p>
                </div>
                <div className="oml-actions">
                  <Btn to="/descargar">
                    <Monitor aria-hidden="true" /> Próximamente en Windows <ArrowRight aria-hidden="true" />
                  </Btn>

                </div>
              </div>
            </Reveal>
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  );
}
