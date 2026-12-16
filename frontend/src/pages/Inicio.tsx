import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { ArrowUp, Check, MessageSquareText, Search, ShieldCheck, Square } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  InputGroup,
  InputGroupAddon,
  InputGroupTextarea,
} from "@/components/ui/input-group";
import { Separator } from "@/components/ui/separator";
import { api, conexiones } from "../api";
import HistorialProyectos from "@/components/HistorialProyectos";
import ConectarIA, { type EleccionIA } from "@/components/ConectarIA";
import { SiteHeader, SiteFooter } from "@/components/SiteChrome";
import "./Inicio.css";

const EJEMPLOS = [
  "Quiero una tienda simple para SportZone, ropa y calzado deportivo.",
  "Un tablero para organizar tareas y prioridades.",
  "Un portafolio web para mostrar mis proyectos.",
];

export default function Inicio() {
  const borrador = useLocation().state as { descripcion?: string; proveedor?: string; modelo?: string | null } | null;
  const [descripcion, setDescripcion] = useState(() => typeof borrador?.descripcion === "string" ? borrador.descripcion : "");
  // The backend registry is authoritative; no duplicated provider list.
  const [iaElegida, setIaElegida] = useState<EleccionIA>(typeof borrador?.proveedor === "string" && borrador.proveedor !== "prueba" && /^[a-z][a-z0-9-]{0,63}$/.test(borrador.proveedor) ? borrador.proveedor : "");
  const [modeloElegido, setModeloElegido] = useState<string | null>(iaElegida ? borrador?.modelo || null : null);
  const elegirIA = useCallback((v: EleccionIA) => {
    setIaElegida(v);
    setModeloElegido(null);
  }, []);
  const [spari,setSpari]=useState(true);
  const [trasplante,setTrasplante]=useState(true);
  const [presupuesto,setPresupuesto]=useState("");
  const [presupuestoAplicado, setPresupuestoAplicado] = useState<number | null>(null);
  const presupuestoRef = useRef<HTMLDetailsElement>(null);
  const presupuestoValido=presupuesto===""||(/^[0-9]+$/.test(presupuesto)&&Number.isSafeInteger(Number(presupuesto))&&Number(presupuesto)>0);
  const valorPresupuesto = presupuesto === "" ? null : Number(presupuesto);
  const presupuestoPendiente = !presupuestoValido || valorPresupuesto !== presupuestoAplicado;
  const resumenPresupuesto = presupuestoAplicado === null ? "Sin límite interno" : `${presupuestoAplicado.toLocaleString("es-CO")} tokens`;
  const [enviando, setEnviando] = useState(false);
  const [enviado, setEnviado] = useState(false);
  const [error, setError] = useState("");
  const [probandoIA, setProbandoIA] = useState(false);
  const [resultadoIA, setResultadoIA] = useState<{ proveedor:string; modelo:string; ok:boolean; texto:string } | null>(null);
  const pruebaActual = resultadoIA?.proveedor === iaElegida && resultadoIA?.modelo === modeloElegido ? resultadoIA : null;

  async function probarIA() {
    if (!iaElegida || !modeloElegido || probandoIA || enviando) return;
    const proveedor = iaElegida, modelo = modeloElegido;
    setResultadoIA(null);
    setProbandoIA(true);
    try {
      const r = await conexiones.probar(proveedor, modelo);
      if (!r.ok || r.modelo !== modelo) throw new Error("No se confirmó una respuesta del modelo elegido.");
      setResultadoIA({proveedor, modelo, ok:true, texto:"El modelo respondió correctamente."});
    } catch (e) {
      setResultadoIA({proveedor, modelo, ok:false, texto:e instanceof Error ? e.message : "No se pudo comprobar la conexión."});
    } finally {
      setProbandoIA(false);
    }
  }
  const ir = useNavigate();
  const formRef = useRef<HTMLFormElement>(null);
  const ideaLista = descripcion.trim().length >= 10;
  const iaLista = !!iaElegida && !!modeloElegido;
  const listo = ideaLista && iaLista && !presupuestoPendiente && !probandoIA;

  useEffect(() => {
    const anterior = document.title;
    document.title = "OpenMeld";
    return () => {
      document.title = anterior;
    };
  }, []);

  function aplicarPresupuesto() {
    if (enviando || !presupuestoValido || !presupuestoPendiente) return;
    setPresupuestoAplicado(valorPresupuesto);
    const panel = presupuestoRef.current;
    if (panel) {
      panel.open = false;
      panel.querySelector("summary")?.focus();
    }
  }

  async function empezar(e?: FormEvent) {
    e?.preventDefault();
    if (enviando || probandoIA || !ideaLista || presupuestoPendiente) return;
    if (!iaLista) { setError("Elige un motor de IA y un modelo antes de buscar soluciones."); return; }
    setEnviado(true);
    setEnviando(true);
    setError("");
    const t0 = performance.now();
    try {
      const conexion = iaElegida;
      const { id } = await api.crear(descripcion.trim(), conexion, modeloElegido, presupuestoAplicado, spari, spari && trasplante);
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
            <HistorialProyectos />
            <div className="om-enter space-y-3 text-center">
              <h1 className="text-balance text-[2rem] font-semibold tracking-tight sm:text-4xl md:text-[2.85rem] md:leading-[1.08]">
                ¿Qué quieres crear?
              </h1>
              <p className="mx-auto max-w-lg text-pretty text-sm text-muted-foreground sm:text-base">
                Describe tu idea con tus propias palabras. Primero aclaramos lo que necesitas y buscamos bases y componentes existentes; tú eliges qué reutilizar y te ayudamos a integrarlos y probarlos.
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
                  placeholder="Cuéntanos qué quieres crear…"
                  disabled={enviando}
                  className="min-h-28 p-4 text-[15px] leading-relaxed"
                  aria-label="Describe tu idea"
                />
                <InputGroupAddon align="block-end" className="flex-wrap gap-2 px-3 pb-3">
                  <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
                    <ConectarIA valor={iaElegida} onElegir={elegirIA} modeloElegido={modeloElegido} onModelo={setModeloElegido} disabled={enviando || probandoIA} />
                  </div>
                  <div className="flex items-center gap-1.5">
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

              {iaLista && <div className="rounded-xl border border-border px-3 py-2 text-xs">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="flex-1 min-w-0 text-muted-foreground" role="status" aria-live="polite">
                    {probandoIA ? "Comprobando una respuesta real de tu IA…" : pruebaActual?.texto ?? "Modelo seleccionado. Su primera respuesta se comprobará al iniciar."}
                  </span>
                  <Button type="button" variant="outline" size="sm" disabled={probandoIA || enviando} onClick={probarIA}>
                    {probandoIA ? "Comprobando…" : pruebaActual?.ok ? "Probar de nuevo" : "Probar conexión"}
                  </Button>
                </div>
                <p className="mt-1 text-muted-foreground">La prueba opcional hace una llamada breve al modelo y puede usar cuota de tu proveedor. No crea un proyecto.</p>
              </div>}
              <p className="text-xs text-muted-foreground">{!iaLista ? "Elige un motor y un modelo de IA para comenzar. " : ""}Revisaremos las licencias de las bases que encontremos.</p>
              <label className="flex items-start gap-2 rounded-xl border border-border px-3 py-2 text-sm"><input type="checkbox" checked={spari} onChange={e=>setSpari(e.target.checked)} disabled={enviando} className="mt-1 accent-current"/><span>Reutilización inteligente (SPARI, experimental) <span className="text-xs font-medium text-muted-foreground">· Recomendado</span><span className="block text-xs text-muted-foreground">Recomendamos mantenerlo activo para aprovechar la reutilización inteligente. Desactívalo para usar el motor original.</span></span></label>
              <label className="flex items-start gap-2 rounded-xl border border-border px-3 py-2 text-sm"><input type="checkbox" checked={spari && trasplante} onChange={e=>setTrasplante(e.target.checked)} disabled={enviando || !spari} className="mt-1 accent-current"/><span>Trasplante de funcionalidades (experimental) <span className="text-xs font-medium text-muted-foreground">· Recomendado</span><span className="block text-xs text-muted-foreground">Analiza dependencias y vincula los cambios a un contrato revisable. Requiere SPARI.</span></span></label>
              <details ref={presupuestoRef} className="rounded-xl border border-border bg-background px-3 py-2 text-sm">
                <summary className="cursor-pointer rounded focus-visible:outline-2 focus-visible:outline-ring">
                  <span className="inline-flex max-w-full flex-wrap items-center gap-x-2 gap-y-1">
                    <span>Presupuesto de IA (opcional)</span>
                    <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2 py-1 text-xs text-muted-foreground">
                      {!presupuestoPendiente && <Check className="size-3" aria-hidden="true"/>}
                      {presupuestoPendiente ? "Cambios sin aplicar" : resumenPresupuesto}
                    </span>
                  </span>
                  <span className="mt-1 block text-xs text-muted-foreground">Si no necesitas un tope de consumo, recomendamos dejarlo vacío. Se aplican las cuotas y posibles cargos de tu proveedor de IA.</span>
                </summary>
                <div className="mt-3 space-y-2">
                  <label className="block font-medium" htmlFor="presupuesto-inicio">Límite estimado de tokens del proyecto</label>
                  <div className="flex flex-wrap items-center gap-2">
                    <input id="presupuesto-inicio" className="min-w-0 flex-1 basis-40 rounded-md border bg-background px-3 py-2 focus-visible:outline-2 focus-visible:outline-ring" inputMode="numeric" value={presupuesto} onChange={e=>setPresupuesto(e.target.value)} placeholder="Sin límite interno" disabled={enviando} aria-invalid={!presupuestoValido} aria-describedby="presupuesto-ayuda presupuesto-estado" onKeyDown={e=>{if(e.key==="Enter"){e.preventDefault();aplicarPresupuesto();}}}/>
                    <Button type="button" size="lg" className="rounded-full" disabled={enviando || !presupuestoValido || !presupuestoPendiente} onClick={aplicarPresupuesto}>
                      Aplicar presupuesto
                    </Button>
                  </div>
                  <p id="presupuesto-ayuda" className="text-xs text-muted-foreground">Déjalo vacío para continuar sin límite interno. Esto no equivale a $0: el límite se mide en tokens estimados, no en dinero. El presupuesto se guarda al crear el proyecto.</p>
                  {!presupuestoValido && <p role="alert" className="text-xs text-destructive">Escribe un entero positivo o déjalo vacío.</p>}
                  <p id="presupuesto-estado" className="text-xs text-muted-foreground">{presupuestoPendiente ? "Aplica los cambios antes de buscar soluciones." : `Configurado para el nuevo proyecto: ${resumenPresupuesto}.`}</p>
                </div>
              </details>
              <p className="text-xs text-muted-foreground" role="status">{presupuestoPendiente ? "Aplica el presupuesto antes de crear el proyecto." : presupuestoAplicado !== null ? `Presupuesto aplicado: ${resumenPresupuesto}. Se guardará al crear el proyecto.` : ""}</p>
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

            <p className="mt-4 text-center text-xs text-muted-foreground">Encuentra bases web de código abierto que se ajusten a tu idea.</p>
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
              Comprobando tu conexión y preparando tu proyecto…
            </div>
          </div>
        )}
      </main>
      {!enviado && <SiteFooter />}
    </div>
  );
}
