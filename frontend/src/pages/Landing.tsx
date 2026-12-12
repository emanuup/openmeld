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
import { ArrowRight, ArrowUpRight, Monitor } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { Reveal } from "@/components/Reveal";
import { SiteHeader, SiteFooter } from "@/components/SiteChrome";
import "./Landing.css";

const WIKI = "https://github.com/felipevillamil200/openmeld/wiki";
const RELEASE = "https://github.com/felipevillamil200/openmeld/releases/tag/v0.1.0-alpha";
const HERO =
  "https://images.unsplash.com/photo-1441986300917-64674bd600d8?auto=format&fit=crop&w=2200&q=85";

const shots = [
  {
    k: "01",
    t: "Cuéntanos tu idea",
    d: "Describe con tus propias palabras qué quieres crear. No necesitas saber programar.",
    src: "/shots/sistema-inicio.jpg",
    alt: "OpenMeld inicio — composer tipo Codex",
  },
  {
    k: "02",
    t: "Define lo que necesitas",
    d: "Te hacemos algunas preguntas para entender tu negocio, tu marca y las funciones que buscas.",
    src: "/shots/sistema-entrevista.jpg",
    alt: "OpenMeld entrevista del proyecto",
  },
  {
    k: "03",
    t: "Encuentra y elige una base",
    d: "Comparamos proyectos existentes, sus posibilidades y permisos de uso. Tú decides con cuál continuar.",
    src: "/shots/sistema-buscar.jpg",
    alt: "OpenMeld búsqueda de bases",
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
    d: "Revisa los permisos de uso personal o comercial del software.",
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
              <em>Ahora es tu turno de crear.</em>
            </h1>
            <p className="oml-lead">
              Convierte tu idea en la base de una aplicación propia. OpenMeld encuentra software que ya existe y lo adapta a tus necesidades con inteligencia artificial, sin empezar desde cero.
            </p>
            <div className="oml-actions">
              <Btn to="/inicio">
                Crear mi proyecto <ArrowRight aria-hidden="true" />
              </Btn>
              <a href="#sistema" className={buttonVariants({ size: "lg", variant: "secondary", className: "oml-cta" })}>Cómo funciona</a>
            </div>
            <p className="oml-hero-note">No necesitas saber programar para empezar. Hoy puedes probar el flujo con tiendas en línea y páginas para cafeterías, restaurantes, servicios y más.</p>
          </div>
        </section>

        <section className="oml-shell oml-section oml-purpose" aria-labelledby="purpose-title">
          <Reveal><p className="oml-kicker">Tu idea. Tu herramienta. Tu negocio.</p><h2 id="purpose-title">Aprovecha lo que ya existe.</h2><p className="oml-section-lead">Las comunidades de código abierto comparten software que puede reutilizarse según sus licencias. OpenMeld te ayuda a encontrarlo, comprenderlo y adaptarlo antes de gastar tiempo y dinero creando todo de nuevo.</p></Reveal>
          <div className="oml-purpose-grid">
            <article><span>Para ti</span><h3>Una herramienta a tu medida.</h3><p>Adapta una aplicación para tus necesidades y reduce tu dependencia de otros servicios.</p></article>
            <article><span>Para tu negocio</span><h3>Una base para tu propia marca.</h3><p>Empieza con una tienda o la página de tu negocio y explora qué puedes personalizar y comercializar según sus licencias.</p></article>
          </div>
          <p className="oml-section-lead">El prototipo actual arma tiendas en línea y páginas para negocios locales. Sistemas de pedidos, viajes y otras herramientas son parte de nuestra visión futura.</p>
          <Link to="/nosotros" className="oml-codex-cta">Conoce nuestra visión <ArrowRight size={16}/></Link>
        </section>

        {/* 2 · Escenario Codex — producto al centro (no mock inventado: foto real) */}
        <section className="oml-codex-stage" aria-labelledby="codex-title">
          <div className="oml-shell">
            <Reveal>
              <p className="oml-kicker">Comienza con una idea</p>
              <h2 id="codex-title">¿Qué quieres construir hoy?</h2>
              <p className="oml-section-lead">
                Escribe lo que necesitas, por ejemplo: una tienda en línea para vender tu café. Te guiamos paso a paso para encontrar una solución.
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
                  <img src="/shots/sistema-inicio.jpg" alt="Composer OpenMeld en uso" />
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
            <h2>De tu idea a una base funcional.</h2><p className="oml-section-lead">Descubre, selecciona, ensambla, valida y decide. Tú mantienes el control del proceso.</p>
          </Reveal>
          <div className="oml-flow">
            {shots.map((s, i) => (
              <Reveal key={s.k} delay={i * 70}>
                <article className="oml-flow-item">
                  <figure>
                    <img src={s.src} alt={s.alt} loading="lazy" decoding="async" />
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
          <div className="oml-purpose-grid oml-next-steps"><article><span>04</span><h3>Adaptamos la solución</h3><p>Los agentes personalizan y configuran la base elegida, sin modificar el proyecto original.</p></article><article><span>05</span><h3>Comprueba y decide</h3><p>Revisa las pruebas, abre la vista previa y descarga tu proyecto cuando esté disponible. Decide qué mejorar o desarrollar después.</p></article></div>
          <p className="oml-section-lead">Un prototipo probado no garantiza que esté listo para producción. Mostramos los resultados y los pendientes para que puedas decidir con información.</p>
          <a href={WIKI} target="_blank" rel="noreferrer" className="oml-codex-cta">Lee nuestra filosofía <ArrowUpRight size={16}/></a>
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
                    El proyecto también cuenta con una aplicación de escritorio para ejecutar el sistema localmente. Consulta la publicación alpha y sus archivos disponibles en GitHub.
                  </p>
                </div>
                <div className="oml-actions">
                  <Btn href={RELEASE}>
                    <Monitor aria-hidden="true" /> Ver versión alpha <ArrowUpRight aria-hidden="true" />
                  </Btn>
                  <Btn to="/inicio" variant="secondary">
                    Usar en el navegador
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
