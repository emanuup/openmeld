import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowUp, MessageSquareText, Search, ShieldCheck, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupTextarea,
} from "@/components/ui/input-group";
import { Separator } from "@/components/ui/separator";
import { api, type Modo } from "../api";
import ConectarIA, { type EleccionIA } from "@/components/ConectarIA";
import { SiteHeader, SiteFooter } from "@/components/SiteChrome";
import "./Inicio.css";

const EJEMPLOS = [
  "Quiero una tienda simple para SportZone, ropa y calzado deportivo.",
  "Una página para mi marca de café de altura.",
  "Catálogo con carrito para mi papelería.",
];

export default function Inicio() {
  const [descripcion, setDescripcion] = useState("");
  const [modo, setModo] = useState<Modo>("comercial");
  const [iaElegida, setIaElegida] = useState<EleccionIA>("prueba");
  const [enviando, setEnviando] = useState(false);
  const [enviado, setEnviado] = useState(false);
  const [error, setError] = useState("");
  const ir = useNavigate();
  const formRef = useRef<HTMLFormElement>(null);
  const listo = descripcion.trim().length >= 10;

  useEffect(() => {
    const anterior = document.title;
    document.title = "OpenMeld";
    return () => {
      document.title = anterior;
    };
  }, []);

  async function empezar(e?: FormEvent) {
    e?.preventDefault();
    if (enviando || !listo) return;
    setEnviado(true);
    setEnviando(true);
    setError("");
    const t0 = performance.now();
    try {
      const conexion = iaElegida === "prueba" ? null : iaElegida;
      const { id } = await api.crear(descripcion.trim(), modo, conexion);
      // Hold Grok-like sent hero long enough to read (~600ms)
      await new Promise((r) => setTimeout(r, Math.max(0, 620 - (performance.now() - t0))));
      ir(`/proyecto/${id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "No pudimos empezar. Intenta de nuevo.");
      setEnviando(false);
      setEnviado(false);
    }
  }

  function onKeyDown(ev: KeyboardEvent<HTMLTextAreaElement>) {
    if (ev.key === "Enter" && !ev.shiftKey) {
      ev.preventDefault();
      formRef.current?.requestSubmit();
    }
  }

  return (
    <div className="om-saas min-h-svh bg-background text-foreground">
      <SiteHeader />
      <main className="om-saas-main mx-auto flex w-full max-w-3xl flex-col px-4 pb-16 pt-10 sm:px-6 sm:pt-16">
        {!enviado ? (
          <>
            <div className="om-enter space-y-3 text-center">
              <p className="text-xs font-medium tracking-[0.14em] text-muted-foreground uppercase">
                OpenMeld
              </p>
              <h1 className="text-balance text-[2rem] font-semibold tracking-tight sm:text-4xl md:text-[2.85rem] md:leading-[1.08]">
                ¿Qué quieres crear?
              </h1>
              <p className="mx-auto max-w-lg text-pretty text-sm text-muted-foreground sm:text-base">
                Describe tu idea con tus propias palabras. Primero encontramos opciones que ya existen; tú eliges una y te ayudamos a adaptarla y probarla.
              </p>
            </div>

            <form
              ref={formRef}
              onSubmit={empezar}
              className="om-enter om-enter-delay mt-8 space-y-3"
              aria-busy={enviando}
            >
              <InputGroup
                className="om-composer rounded-[28px] border transition-[box-shadow] duration-300"
                data-live={listo ? "1" : undefined}
              >
                <InputGroupTextarea
                  value={descripcion}
                  onChange={(e) => setDescripcion(e.target.value)}
                  onKeyDown={onKeyDown}
                  placeholder="Ej. Quiero una tienda para vender mi café, con catálogo y carrito de compras…"
                  disabled={enviando}
                  className="min-h-28 p-4 text-[15px] leading-relaxed"
                  aria-label="Describe tu idea"
                />
                <InputGroupAddon align="block-end" className="flex-wrap gap-2 px-3 pb-3">
                  <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
                    <ConectarIA valor={iaElegida} onElegir={setIaElegida} disabled={enviando} />
                  </div>
                  <div className="flex items-center gap-1.5">
                    <div role="group" aria-label="Uso del proyecto" className="flex items-center rounded-full border bg-muted/40 p-0.5">
                      {(["comercial", "personal"] as Modo[]).map((m) => (
                        <button
                          key={m}
                          type="button"
                          disabled={enviando}
                          onClick={() => setModo(m)}
                          aria-pressed={modo === m}
                          className={[
                            "rounded-full px-2.5 py-1 text-xs font-medium transition-colors",
                            modo === m
                              ? "bg-background text-foreground shadow-sm"
                              : "text-muted-foreground",
                          ].join(" ")}
                        >
                          {m === "comercial" ? "Comercial" : "Personal"}
                        </button>
                      ))}
                    </div>
                    <button
                      type="submit"
                      className="om-send"
                      data-ready={listo ? "1" : "0"}
                      data-busy={enviando ? "1" : "0"}
                      disabled={!listo || enviando}
                      aria-label="Buscar soluciones"
                    >
                      {enviando ? (
                        <Square className="size-2.5 fill-current" aria-hidden="true" />
                      ) : (
                        <><span className="om-send-label">Buscar soluciones</span><ArrowUp className="size-4" strokeWidth={1.5} aria-hidden="true" /></>
                      )}
                    </button>
                  </div>
                </InputGroupAddon>
              </InputGroup>

              <p className="text-xs text-muted-foreground">Puedes probar sin conectar una cuenta de IA. Elige uso comercial si quieres vender el resultado, o personal para uso propio; se revisarán los permisos correspondientes.</p>
              {error && (
                <p
                  role="alert"
                  className="rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-sm text-destructive"
                >
                  {error}
                </p>
              )}

              <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
                {EJEMPLOS.map((t) => (
                  <Button
                    key={t}
                    type="button"
                    variant="outline"
                    size="sm"
                    className="om-chip-glass h-9 rounded-full text-xs font-medium"
                    disabled={enviando}
                    onClick={() => setDescripcion(t)}
                  >
                    {t}
                  </Button>
                ))}
              </div>
            </form>

            <p className="mt-4 text-center text-xs text-muted-foreground">Tiendas en línea y páginas para cafeterías, restaurantes, servicios, portafolios o eventos.</p>
            <Separator className="my-12" />

            <section className="om-enter om-enter-delay-2 grid gap-4 sm:grid-cols-3">
              {[
                { t: "1. Describe", d: "Cuéntanos tu idea y responde unas preguntas.", Icon: MessageSquareText },
                { t: "2. Encuentra y elige", d: "Compara soluciones existentes y sus permisos. Tú eliges.", Icon: Search },
                { t: "3. Adapta y revisa", d: "Comprueba el resultado, sus pendientes y descarga cuando esté disponible.", Icon: ShieldCheck },
              ].map(({ t, d, Icon }) => (
                <div
                  key={t}
                  className="om-step-glass rounded-2xl p-4 transition-transform duration-300 hover:-translate-y-0.5"
                >
                  <Icon className="om-icon mb-3 text-foreground/80" strokeWidth={1.5} aria-hidden="true" />
                  <p className="text-sm font-semibold tracking-tight">{t}</p>
                  <p className="mt-1 text-sm text-muted-foreground">{d}</p>
                </div>
              ))}
            </section>
          </>
        ) : (
          <div className="om-sent-hero mx-auto w-full max-w-xl pt-8" aria-live="polite">
            <div className="om-sent-user">{descripcion.trim()}</div>
            <div className="om-sent-status">
              <span className="om-sent-dot" aria-hidden="true">
                <i />
              </span>
              Preparando las preguntas sobre tu idea…
            </div>
          </div>
        )}
      </main>
      {!enviado && <SiteFooter />}
    </div>
  );
}
