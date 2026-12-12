import { useEffect, useState } from "react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { ArrowRight, ArrowUpRight, Menu } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { OpenMeldMark } from "@/components/OpenMeldMark";
import "../pages/Landing.css";
import "./SiteChrome.css";

export const GITHUB = "https://github.com/felipevillamil200/openmeld";
export const RELEASES = GITHUB + "/releases/latest";
export const WIKI = GITHUB + "/wiki";
export const RELEASE = GITHUB + "/releases/tag/v0.1.0-alpha";

export function StartLink({ texto = "Comenzar", secundario = false }: { texto?: string; secundario?: boolean }) {
  return (
    <Link
      to="/inicio"
      className={buttonVariants({
        size: "lg",
        variant: secundario ? "secondary" : "default",
        className: "oml-cta",
      })}
    >
      {texto}
      <ArrowRight aria-hidden="true" />
    </Link>
  );
}

export function SiteHeader() {
  const { pathname } = useLocation();
  const onLanding = pathname === "/";
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    if (!onLanding) return;
    const onScroll = () => {
      // Stay dark-glass while over photo hero; flip to light pill in Codex stage+
      const hero = document.querySelector(".oml-hero") as HTMLElement | null;
      const threshold = hero ? Math.max(120, hero.offsetHeight - 72) : window.innerHeight * 0.72;
      setScrolled(window.scrollY > threshold);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("resize", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("resize", onScroll);
    };
  }, [onLanding]);

  return (
    <header
      className={[
        "om-site-header",
        onLanding ? "om-site-header--float" : "",
        onLanding && scrolled ? "is-scrolled" : "",
      ]
        .filter(Boolean)
        .join(" ")}
    >
      <div className="oml-shell oml-nav om-site-pill">
        <Link to="/" className="oml-brand" aria-label="OpenMeld, portada">
          <span className="oml-brand-icon">
            <OpenMeldMark size={16} />
          </span>
          OpenMeld
          <span className="oml-brand-dot">.</span>
        </Link>
        <nav aria-label="Navegación principal" className="om-site-nav">
          <Link to="/#sistema">Cómo funciona</Link>
          <NavLink to="/nosotros" className={({ isActive }) => (isActive ? "om-site-active" : "")}>Nosotros</NavLink>
          <NavLink to="/precio" className={({ isActive }) => (isActive ? "om-site-active" : "")}>Precios</NavLink>
          <NavLink to="/blog" className={({ isActive }) => (isActive ? "om-site-active" : "")}>Blog</NavLink>
          <NavLink to="/faq" className={({ isActive }) => (isActive ? "om-site-active" : "")}>Ayuda</NavLink>
        </nav>
        <details key={pathname} className="om-site-mobile-menu">
          <summary aria-label="Abrir menú"><Menu size={20} aria-hidden="true"/></summary>
          <nav aria-label="Navegación móvil" onClick={e => e.currentTarget.closest("details")?.removeAttribute("open")}>
            <Link to="/#sistema">Cómo funciona</Link><Link to="/nosotros">Nosotros</Link><Link to="/precio">Precios</Link><Link to="/blog">Blog</Link><Link to="/faq">Ayuda</Link><Link to="/#descargar">Escritorio</Link>
          </nav>
        </details>
        <StartLink />
      </div>
    </header>
  );
}

export function SiteFooter() {
  return (
    <footer className="oml-footer om-site-footer">
      <div className="oml-shell om-footer-grid">
        <div className="om-footer-brand">
          <Link to="/" className="oml-brand">
            <OpenMeldMark size={18} />
            OpenMeld.
          </Link>
          <p>Don't reinvent. Assemble.</p>
        </div>
        <div className="om-footer-column">
          <strong>Sistema</strong>
          <Link to="/inicio">Crear mi proyecto</Link><Link to="/#sistema">Cómo funciona</Link>
          <Link to="/#descargar">Escritorio</Link><Link to="/precio">Precios</Link>
        </div>
        <div className="om-footer-column">
          <strong>Conócenos</strong><Link to="/nosotros">Nosotros</Link><Link to="/blog">Blog</Link><Link to="/faq">Preguntas frecuentes</Link></div><div className="om-footer-column"><strong>Proyecto abierto</strong>
          <a href={GITHUB} target="_blank" rel="noreferrer">
            GitHub ↗
          </a>
          <a href={WIKI} target="_blank" rel="noreferrer">Wiki ↗</a><a href={RELEASE} target="_blank" rel="noreferrer">
            Versión alpha ↗
          </a>
        </div>
      </div>
      <div className="oml-shell om-footer-bottom">
        <span>OpenMeld · Deskathon 2026</span>
        <span>Alpha · local-first</span>
      </div>
    </footer>
  );
}

export function SiteScroll() {
  const { pathname, hash } = useLocation();
  useEffect(() => {
    if (!hash) window.scrollTo(0, 0);
    else requestAnimationFrame(() => document.getElementById(hash.slice(1))?.scrollIntoView());
  }, [pathname, hash]);
  return null;
}
