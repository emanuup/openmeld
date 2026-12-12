import { useCallback, useEffect, useState } from "react";
import { Copy, ExternalLink, Loader2, Unplug } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { conexiones, type ConexionIA } from "../api";
import { IconoCursor, IconoGemini, IconoPrueba } from "./IconosIA";

export type EleccionIA = "prueba" | "cursor" | "gemini" | string;

type Props = {
  valor: EleccionIA;
  onElegir: (v: EleccionIA) => void;
  disabled?: boolean;
};

const ICONOS: Record<string, typeof IconoPrueba> = {
  prueba: IconoPrueba,
  cursor: IconoCursor,
  gemini: IconoGemini,
};

export default function ConectarIA({ valor, onElegir, disabled }: Props) {
  const [lista, setLista] = useState<ConexionIA[]>([]);
  const [error, setError] = useState("");
  const [cargando, setCargando] = useState(true);
  const [conectando, setConectando] = useState<string | null>(null);
  const [modal, setModal] = useState<{
    id: string;
    url: string;
    codigo?: string;
    pide_codigo?: boolean;
  } | null>(null);
  const [codigoPegado, setCodigoPegado] = useState("");
  const [esperando, setEsperando] = useState(false);
  const [comprobando, setComprobando] = useState(false);

  const refrescar = useCallback(async () => {
    try {
      const data = await conexiones.listar();
      setLista(data);
      setError("");
    } catch (e) {
      // Sin API local (preview sin proxy) no ensuciamos el composer con 502.
      setError("");
      setLista([]);
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    void refrescar();
  }, [refrescar]);

  useEffect(() => {
    if (!modal || !esperando) return;
    let vivos = true;
    const t = window.setInterval(async () => {
      try {
        const { estado } = await conexiones.estado(modal.id);
        if (!vivos) return;
        if (estado === "conectado") {
          setEsperando(false);
          setModal(null);
          await refrescar();
          onElegir(modal.id);
        }
      } catch {
        /* sigue */
      }
    }, 3000);
    return () => {
      vivos = false;
      window.clearInterval(t);
    };
  }, [modal, esperando, onElegir, refrescar]);

  async function conectar(id: string) {
    setError("");
    setConectando(id);
    try {
      const r = await conexiones.iniciar(id);
      if (!r.url || !/^https:\/\//i.test(r.url)) {
        throw new Error("La API no devolvió un link de autorización válido");
      }
      setCodigoPegado("");
      setModal({ id, ...r });
      setEsperando(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo iniciar el login");
    } finally {
      setConectando(null);
    }
  }

  async function desconectar(id: string) {
    setError("");
    try {
      await conexiones.borrar(id);
      if (valor === id) onElegir("prueba");
      await refrescar();
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo desconectar");
    }
  }

  async function enviarCodigo() {
    if (!modal || !codigoPegado.trim()) return;
    try {
      await conexiones.codigo(modal.id, codigoPegado.trim());
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo enviar el código");
    }
  }

  async function comprobarAhora() {
    if (!modal) return;
    setComprobando(true);
    setError("");
    try {
      const { estado } = await conexiones.estado(modal.id);
      if (estado === "conectado") {
        setEsperando(false);
        const id = modal.id;
        setModal(null);
        await refrescar();
        onElegir(id);
      } else {
        setError("Todavía no aparece la sesión. Termina el login y pulsa otra vez.");
      }
    } catch (e) {
      setError(e instanceof Error ? e.message : "No se pudo comprobar");
    } finally {
      setComprobando(false);
    }
  }

  function abrirAuth(url: string) {
    const w = window.open(url, "_blank", "noopener,noreferrer");
    if (!w) setError("El navegador bloqueó la ventana. Copia el link.");
  }

  function copiar(texto: string) {
    void navigator.clipboard?.writeText(texto).then(
      () => setError(""),
      () => setError("No se pudo copiar; selecciona el link a mano."),
    );
  }

  const opciones: { id: string; nombre: string; hint: string; conectado?: boolean; disponible?: boolean }[] = [
    { id: "prueba", nombre: "Prueba", hint: "Sin cuenta", conectado: true, disponible: true },
    ...lista.map((p) => ({
      id: p.id,
      nombre: p.id === "cursor" ? "Cursor" : p.id === "gemini" ? "Gemini" : p.nombre,
      hint: p.conectado ? "Listo" : p.disponible ? "Conectar" : "No disponible",
      conectado: p.conectado,
      disponible: p.disponible,
    })),
  ];

  return (
    <fieldset className="min-w-0 space-y-2" disabled={disabled}>
      <legend className="sr-only">Motor de IA</legend>
      <div className="flex flex-wrap gap-2">
        {cargando && <span className="text-xs text-muted-foreground">Cargando…</span>}
        {opciones.map((o) => {
          const Icon = ICONOS[o.id] ?? IconoPrueba;
          const activo = valor === o.id;
          const puedeElegir = o.id === "prueba" || o.conectado;
          return (
            <button
              key={o.id}
              type="button"
              disabled={disabled || (!puedeElegir && !o.disponible)}
              onClick={() => {
                if (puedeElegir) onElegir(o.id);
                else if (o.disponible) void conectar(o.id);
              }}
              className={[
                "inline-flex h-9 items-center gap-2 rounded-full border px-3 text-sm transition-all duration-200",
                "animate-in fade-in zoom-in-95",
                activo
                  ? "border-foreground bg-foreground text-background shadow-sm"
                  : "border-border bg-background text-foreground hover:bg-muted/60",
              ].join(" ")}
            >
              <Icon className="size-3.5 shrink-0" />
              <span className="font-medium">{o.nombre}</span>
              {o.id !== "prueba" && o.conectado && (
                <button
                  type="button"
                  className="ml-0.5 opacity-70 hover:opacity-100"
                  aria-label={`Desconectar ${o.nombre}`}
                  onClick={(e) => {
                    e.stopPropagation();
                    void desconectar(o.id);
                  }}
                >
                  <Unplug className="size-3" />
                </button>
              )}
              {o.id !== "prueba" && !o.conectado && o.disponible && (
                <span className="text-[10px] opacity-70">
                  {conectando === o.id ? "…" : "→"}
                </span>
              )}
            </button>
          );
        })}
      </div>
      {error && (
        <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/5 px-3 py-2 text-xs text-destructive">
          {error}
        </p>
      )}

      {modal && (
        <div
          className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4 sm:items-center animate-in fade-in"
          role="dialog"
          aria-modal="true"
          aria-labelledby="login-ia-titulo"
        >
          <Card className="w-full max-w-md gap-0 p-5 shadow-lg animate-in slide-in-from-bottom-2 sm:zoom-in-95">
            <h2 id="login-ia-titulo" className="text-base font-semibold">
              Conectar {lista.find((x) => x.id === modal.id)?.nombre ?? modal.id}
            </h2>
            <p className="mt-2 text-sm text-muted-foreground">
              Abre el link, autoriza con <strong>tu</strong> cuenta y vuelve.
            </p>
            <div className="mt-4 flex flex-col gap-2">
              <Button type="button" className="w-full gap-2" onClick={() => abrirAuth(modal.url)}>
                Abrir autorización <ExternalLink className="size-4" />
              </Button>
              <div className="rounded-lg border bg-muted/40 p-2">
                <p className="mb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">Link</p>
                <p className="break-all font-mono text-[11px] leading-snug">{modal.url}</p>
                <Button type="button" size="sm" variant="outline" className="mt-2" onClick={() => copiar(modal.url)}>
                  <Copy className="size-3.5" /> Copiar
                </Button>
              </div>
              {modal.pide_codigo && (
                <div className="flex gap-2">
                  <input
                    className="min-w-0 flex-1 rounded-lg border bg-background px-3 py-2 text-sm"
                    value={codigoPegado}
                    onChange={(e) => setCodigoPegado(e.target.value)}
                    placeholder="Código"
                  />
                  <Button type="button" onClick={() => void enviarCodigo()} disabled={!codigoPegado.trim()}>
                    Enviar
                  </Button>
                </div>
              )}
            </div>
            <p className="mt-4 flex items-center gap-2 text-xs text-muted-foreground">
              <Loader2 className="size-3.5 animate-spin" /> Esperando autorización…
            </p>
            <div className="mt-4 flex justify-end gap-2">
              <Button type="button" variant="ghost" onClick={() => { setModal(null); setEsperando(false); }}>
                Cancelar
              </Button>
              <Button type="button" variant="outline" disabled={comprobando} onClick={() => void comprobarAhora()}>
                {comprobando ? "Comprobando…" : "Ya autoricé"}
              </Button>
            </div>
          </Card>
        </div>
      )}
    </fieldset>
  );
}
