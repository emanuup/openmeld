import { useEffect, useState, type CSSProperties, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowUp, MessageCircle, PenLine, Scale, Search, ShieldCheck, type LucideIcon } from "lucide-react";
import { OpenMeldMark } from "@/components/OpenMeldMark";
import { Progress, ProgressLabel, ProgressValue } from "@/components/ui/progress";
import { Skeleton } from "@/components/ui/skeleton";
import { Bubble, BubbleContent } from "@/components/ui/bubble";
import { Message, MessageContent } from "@/components/ui/message";
import { Input } from "@/components/ui/input";
import { api, type Candidato, type EventoAgente, type Proyecto as P, type Resultado } from "../api";
import "./Proyecto.css";

const FASES: { id: string; etiqueta: string; detalle: string; agentes: readonly string[]; icono: LucideIcon }[] = [
  { id: "entrevista", etiqueta: "Contarte", detalle: "Tu negocio", agentes: ["Entrevistador"], icono: MessageCircle },
  { id: "buscar", etiqueta: "Buscar", detalle: "Qué ya existe", agentes: ["Investigador"], icono: Search },
  { id: "elegir", etiqueta: "Elegir", detalle: "Tú decides", agentes: ["Evaluador", "Tú"], icono: Scale },
  { id: "adaptar", etiqueta: "Ajustar", detalle: "Tu marca", agentes: ["Adaptador"], icono: PenLine },
  { id: "probar", etiqueta: "Probar", detalle: "Que abra", agentes: ["Validación", "Tester"], icono: ShieldCheck },
];

const NOMBRES: Record<string, string> = {
  Entrevistador: "Contarte",
  Investigador: "Buscar",
  Evaluador: "Comparar",
  Tú: "Tú",
  Adaptador: "Ajustar",
  Validación: "Probar",
  Tester: "Revisar",
};

const TITULOS: Record<string, string> = {
  trabajando: "Estamos en ello",
  entrevista: "Cuéntanos un poco más",
  esperando_aprobacion: "Elige con cuál seguir",
  listo: "Lista para ver",
  error: "Nos detuvimos un momento",
};

type FaseEstado = "espera" | "activa" | "tuya" | "lista" | "error";

function oculto(nombre: string) {
  return /claude|antigravity/i.test(nombre);
}

function ultimoEstado(eventos: EventoAgente[], agente: string) {
  for (let i = eventos.length - 1; i >= 0; i--) {
    if (eventos[i].agente === agente) return eventos[i].estado;
  }
  return undefined;
}

function indiceActivo(eventos: EventoAgente[], status: string) {
  if (status === "listo") return FASES.length;
  if (status === "entrevista") return 0;
  if (status === "esperando_aprobacion") return 2;
  if (status === "error") {
    const err = eventos.find((e) => e.estado === "error");
    const i = err ? FASES.findIndex((f) => f.agentes.includes(err.agente)) : 0;
    return i < 0 ? 0 : i;
  }
  for (let i = eventos.length - 1; i >= 0; i--) {
    const idx = FASES.findIndex((f) => f.agentes.includes(eventos[i].agente));
    if (idx >= 0) return idx;
  }
  return 0;
}

function llenado(agentes: readonly string[], eventos: EventoAgente[]) {
  const listos = agentes.filter((a) => ultimoEstado(eventos, a) === "listo").length;
  if (listos === agentes.length) return 1;
  if (listos === 0) return 0.38;
  return 0.38 + (0.5 * listos) / agentes.length;
}

function presentar(i: number, activo: number, status: string, base: number): { estado: FaseEstado; fill: number } {
  if (status === "listo" || i < activo) return { estado: "lista", fill: 1 };
  if (i > activo) return { estado: "espera", fill: 0 };
  if (status === "error") return { estado: "error", fill: 0.4 };
  if (status === "entrevista" || status === "esperando_aprobacion") return { estado: "tuya", fill: 0.72 };
  if (base >= 1) return { estado: "lista", fill: 1 };
  return { estado: "activa", fill: base };
}

function nombreIa(id?: string | null) {
  if (id === "cursor") return "Cursor";
  if (id === "gemini") return "Gemini";
  return null;
}

function fraseAmable(eventos: EventoAgente[], status: string) {
  if (status === "error") return "No pudimos seguir. El motivo está aquí abajo.";
  if (status === "entrevista") return "Responde como puedas. Con una frase basta.";
  if (status === "esperando_aprobacion") return "Elige la que más se parezca a tu negocio.";
  if (status === "listo") return "Ya puedes verla, o llevártela.";
  const ultimo = [...eventos].reverse().find((e) => !oculto(e.agente));
  if (!ultimo) return "Un momento, estamos empezando…";
  if (ultimo.estado === "error") return ultimo.mensaje;
  if (ultimo.agente === "Entrevistador") return ultimo.estado === "pregunta" ? "Te dejamos unas preguntas fáciles." : "Estamos leyendo lo que contaste…";
  if (ultimo.agente === "Investigador") return ultimo.estado === "listo" ? "Ya hay opciones parecidas." : "Buscando algo que ya se parezca…";
  if (ultimo.agente === "Evaluador") return ultimo.estado === "listo" ? "Ya puedes comparar." : "Mirando cuál te conviene…";
  if (ultimo.agente === "Tú") return "Te toca elegir.";
  if (ultimo.agente === "Adaptador") return ultimo.estado === "listo" ? "Ya tiene tu marca." : "Poniéndole tu nombre y tus textos…";
  if (ultimo.agente === "Validación") return ultimo.estado === "listo" ? "La prueba principal ya pasó." : "Probando que abra bien…";
  if (ultimo.agente === "Tester") return ultimo.estado === "listo" ? "Ya tenemos el resultado." : "Revisando cómo quedó…";
  return "Seguimos con tu proyecto…";
}

const DETALLE: Record<FaseEstado, string> = {
  espera: "en espera",
  activa: "en curso",
  tuya: "te toca",
  lista: "listo",
  error: "se detuvo",
};

export default function Proyecto() {
  const { id = "" } = useParams();
  const [eventos, setEventos] = useState<EventoAgente[]>([]);
  const [proyecto, setProyecto] = useState<P | null>(null);
  const [ronda, setRonda] = useState(0);

  useEffect(() => {
    const fuente = api.eventos(id);
    const cargar = () => api.proyecto(id).then((p) => { setProyecto(p); setEventos(p.events); });
    setEventos([]);
    fuente.onmessage = (m) => setEventos((prev) => [...prev, JSON.parse(m.data)]);
    fuente.addEventListener("fin", () => { fuente.close(); cargar(); });
    fuente.onerror = () => { fuente.close(); cargar(); };
    return () => fuente.close();
  }, [id, ronda]);

  const nombre = proyecto?.requisitos?.nombre_negocio;
  useEffect(() => {
    const anterior = document.title;
    document.title = nombre ? `${nombre} — OpenMeld` : "OpenMeld — Tu proyecto";
    return () => { document.title = anterior; };
  }, [nombre]);

  const seguir = () => { if (proyecto) setProyecto({ ...proyecto, status: "trabajando" }); setRonda((r) => r + 1); };
  const error = eventos.find((e) => e.estado === "error");
  const status = !proyecto || proyecto.status === "trabajando" ? (error ? "error" : "trabajando") : proyecto.status;
  const activo = indiceActivo(eventos, status);
  const progreso = status === "listo" ? 1 : activo / (FASES.length - 1);
  const ia = nombreIa(proyecto?.proveedor_ia);

  return (
    <main className="om-work">
      <div className="om-col">
        <header className="om-top">
          <Link to="/" className="om-wordmark"><OpenMeldMark size={20}/>OpenMeld</Link>
          <p className="om-top-meta">
            {nombre ?? "Tu proyecto"}
            {ia ? ` · ${ia}` : ""}
            {proyecto?.uso?.agotado ? " · seguimos en un modo sencillo" : ""}
          </p>
        </header>

        <div className="om-progress-slot">
          <Progress value={Math.round(progreso * 100)} className="w-full">
            <ProgressLabel>Avance</ProgressLabel>
            <ProgressValue />
          </Progress>
        </div>

        <div className="om-rail-wrap" role="group" aria-label="Fases del proyecto" style={{ "--om-progreso": String(progreso) } as CSSProperties}>
          <span className="om-rail-track" aria-hidden="true" />
          <span className="om-rail-bar" aria-hidden="true" />
          <ol className="om-rail">
            {FASES.map((fase, i) => {
              const vista = presentar(i, activo, status, llenado(fase.agentes, eventos));
              const Icono = fase.icono;
              const detalle = vista.estado === "tuya" ? "Ahora tú" : vista.estado === "activa" ? "En curso" : vista.estado === "error" ? "Se detuvo" : fase.detalle;
              return (
                <li key={fase.id} className={`om-fase is-${vista.estado}`} aria-current={vista.estado === "activa" || vista.estado === "tuya" ? "step" : undefined}>
                  <span className="om-fase-icono" style={{ "--om-fill": String(vista.fill) } as CSSProperties}>
                    <span className="om-fase-level" />
                    <Icono className="om-fase-glyph" strokeWidth={1.5} aria-hidden="true" />
                  </span>
                  <span className="om-fase-nombre">{fase.etiqueta}<span className="sr-only">, {DETALLE[vista.estado]}</span></span>
                  <span className="om-fase-detalle">{detalle}</span>
                </li>
              );
            })}
          </ol>
        </div>

        <h1>{TITULOS[status] ?? "Tu proyecto"}</h1>
        <p className="om-ahora" aria-live="polite">{fraseAmable(eventos, status)}</p>

        <div key={status} className="om-stage">
          {proyecto?.status === "entrevista" && <Entrevista key={"ronda-" + (proyecto.ronda ?? 1)} proyecto={proyecto} alResponder={seguir} />}
          {proyecto?.status === "esperando_aprobacion" && <Eleccion proyecto={proyecto} alElegir={seguir} />}
          {proyecto?.status === "listo" && <Entrega proyecto={proyecto} />}
          {status === "trabajando" && <Buscando eventos={eventos} />}
          {status === "error" && <p className="om-error" role="alert">{error?.mensaje || proyecto?.error || "Algo se detuvo."}</p>}
        </div>

        <Bitacora eventos={eventos} />
        {proyecto?.requisitos && <RequisitosVista r={proyecto.requisitos} />}
      </div>
    </main>
  );
}

function Buscando({ eventos }: { eventos: EventoAgente[] }) {
  const ultimo = [...eventos].reverse().find((e) => !oculto(e.agente));
  const pista = ultimo?.mensaje || "Buscando bases open source…";
  return (
    <div className="om-buscar" aria-live="polite">
      <div className="om-scan" aria-hidden="true" />
      <p className="om-buscar-msg">{pista}</p>
      <div className="om-buscar-skel">
        <Skeleton className="h-4 w-[72%]" />
        <Skeleton className="h-4 w-[58%]" />
        <Skeleton className="h-4 w-[84%]" />
        <Skeleton className="mt-2 h-20 w-full rounded-xl" />
      </div>
      <p className="om-espera">Puedes dejar esta página abierta.</p>
    </div>
  );
}

function Entrevista({ proyecto, alResponder }: { proyecto: P; alResponder: () => void }) {
  const [resp, setResp] = useState<Record<string, string>>({});
  const [enviando, setEnviando] = useState(false);
  const preguntas = proyecto.preguntas ?? [];
  const listas = preguntas.length > 0 && preguntas.every((q) => (resp[q.id] ?? "").trim());

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setEnviando(true);
    await api.responder(proyecto.id, resp);
    alResponder();
  }

  return (
    <form className="om-panel om-chat" onSubmit={enviar}>
      <h2>{(proyecto.ronda ?? 1) > 1 ? "Unos detalles más" : "Unas preguntas fáciles"}</h2>
      {(proyecto.ronda ?? 1) > 1 && <p className="om-agent-line">Gracias. Con tus respuestas ya casi está; solo nos falta esto:</p>}
      <div className="om-thread">
        {preguntas.map((q) => (
          <div key={q.id} className="om-turn">
            <Message>
              <MessageContent className="gap-2">
                <p className="om-agent-line">{q.pregunta}</p>
              </MessageContent>
            </Message>
            <Message align="end">
              <MessageContent>
                <Bubble align="end" variant="muted">
                  <BubbleContent className="w-full min-w-[min(100%,18rem)] p-0">
                    <Input
                      id={q.id}
                      className="border-0 bg-transparent shadow-none focus-visible:ring-0"
                      placeholder={`Por ejemplo: ${q.ejemplo}`}
                      value={resp[q.id] ?? ""}
                      onChange={(e) => setResp({ ...resp, [q.id]: e.target.value })}
                      aria-label={q.pregunta}
                    />
                  </BubbleContent>
                </Bubble>
              </MessageContent>
            </Message>
          </div>
        ))}
      </div>
      <div className="om-acciones">
        <button type="submit" className="om-chat-send" disabled={!listas || enviando}>
          {enviando ? "Enviando…" : "Ver opciones"}
          {!enviando && <ArrowUp aria-hidden="true" />}
        </button>
      </div>
    </form>
  );
}

function Eleccion({ proyecto, alElegir }: { proyecto: P; alElegir: () => void }) {
  const [elegido, setElegido] = useState(proyecto.recomendado ?? "");
  const [enviando, setEnviando] = useState(false);
  const [error, setError] = useState("");
  const actual = (proyecto.candidatos ?? []).find((c) => c.repo === elegido);

  async function aprobar() {
    setEnviando(true);
    try {
      await api.aprobar(proyecto.id, elegido);
      alElegir();
    } catch (e) {
      setError((e as Error).message);
      setEnviando(false);
    }
  }

  return (
    <section className="om-panel">
      <h2>Estas se parecen</h2>
      {proyecto.por_que && <p className="om-nota">{proyecto.por_que}</p>}
      <ul className="om-opciones">
        {(proyecto.candidatos ?? []).map((c) => (
          <CandidatoVista key={c.repo} c={c} marcado={elegido === c.repo} alMarcar={() => setElegido(c.repo)} />
        ))}
      </ul>
      <div className="om-acciones">
        <button type="button" className="om-btn" disabled={!elegido || !!actual?.excluido || enviando} onClick={aprobar}>
          {enviando ? "Ajustando…" : "Seguir con esta"}
        </button>
      </div>
      <p className="om-nota">Hacemos una copia y la ajustamos. El original no se toca.</p>
      {error && <p className="om-error">{error}</p>}
    </section>
  );
}

function CandidatoVista({ c, marcado, alMarcar }: { c: Candidato; marcado: boolean; alMarcar: () => void }) {
  return (
    <li className={`om-opcion ${marcado ? "marcada" : ""} ${c.excluido ? "excluida" : ""}`}>
      <label>
        <input type="radio" name="base" checked={marcado} disabled={c.excluido} onChange={alMarcar} />
        <div>
          <div className="cabeza">
            <strong>{c.repo}</strong>
            {c.recomendado && <span className="om-insignia">La que más encaja</span>}
            {c.verificada && <span className="om-insignia-suave">Ya la probamos</span>}
            {!c.excluido && <span className="om-puntos">{c.puntos}/100</span>}
          </div>
          <p>{c.descripcion || "Sin descripción"}</p>
          <div className="om-meta">
            <span className="om-lic">{c.licencia}</span>
            <span aria-label={`${c.estrellas} estrellas`}>★ {c.estrellas}</span>
            <span>último cambio {c.ultimo_cambio}</span>
            <a href={c.url} target="_blank" rel="noreferrer">ver en GitHub</a>
          </div>
          {c.excluido ? (
            <span className="om-aviso-txt">No se puede usar: {c.razon_exclusion}</span>
          ) : (
            <ul className="om-criterios">
              {c.criterios.map((k) => (
                <li key={k.nombre} className={k.ok ? "ok" : "mal"}><span>{k.ok ? "✓" : "!"}</span> {k.nombre}: {k.detalle}</li>
              ))}
            </ul>
          )}
        </div>
      </label>
    </li>
  );
}

const ICONO = { ok: "✓", aviso: "!", fallo: "✗", omitida: "–" };
const VEREDICTO = { funciona: "Funciona", funciona_con_avisos: "Funciona, con avisos", no_funciona: "Todavía no abre bien" };

function Entrega({ proyecto }: { proyecto: P }) {
  const cambios = [...(proyecto.adaptacion?.cambios ?? []), ...(proyecto.adaptacion?.vista_previa ?? [])];
  return (
    <section className="om-panel">
      <h2 className={`om-veredicto ${proyecto.veredicto ?? "no_funciona"}`}>{VEREDICTO[proyecto.veredicto ?? "no_funciona"]}</h2>
      <p className="om-nota">{proyecto.informe?.resumen}</p>
      <div className="om-acciones">
        {proyecto.vista_previa && (
          <a className="om-btn" href={api.previaUrl(proyecto.vista_previa)} target="_blank" rel="noreferrer">Abrir vista previa</a>
        )}
        {proyecto.entrega && <a className="om-btn-suave" href={api.entregaUrl(proyecto.id)}>Descargar tu proyecto (.zip)</a>}
        <button type="button" className="om-btn-suave" disabled title="El conector de Vercel está en camino">Desplegar en Vercel · pronto</button>
      </div>
      {proyecto.vista_previa && (
        <iframe className="om-previa" src={api.previaUrl(proyecto.vista_previa)} title="Vista previa" />
      )}

      <div className="om-bloque">
        <h3>Qué revisamos</h3>
        <p className="om-nota">Partimos de {proyecto.base}.</p>
        <ul className="om-checks">
          {(proyecto.validacion ?? []).map((r: Resultado) => (
            <li key={r.id}>
              <span className={r.estado === "ok" ? "om-marca-ok" : r.estado === "fallo" ? "om-marca-mal" : "om-marca-aviso"}>{ICONO[r.estado]}</span>
              <div>
                <strong>{r.nombre}</strong> <small>{r.herramienta}{r.segundos ? ` · ${r.segundos} s` : ""}</small>
                <p>{r.detalle}</p>
              </div>
            </li>
          ))}
        </ul>
      </div>

      {!!proyecto.informe?.problemas.length && (
        <div className="om-bloque">
          <h3>Qué habría que retocar</h3>
          <ul className="om-lista">
            {proyecto.informe.problemas.map((p, i) => (
              <li key={i} className={p.gravedad}><strong>{p.problema}</strong><p>{p.correccion}</p></li>
            ))}
          </ul>
        </div>
      )}

      <div className="om-bloque">
        <h3>Qué le cambiamos {proyecto.adaptacion?.corregido && <small>(hubo que rehacer una parte)</small>}</h3>
        <ul className="om-lista">
          {cambios.map((c, i) => (
            <li key={i} className={c.aplicado ? "ok" : "mal"}>
              {c.motivo} <code>{c.archivo}</code>{!c.aplicado && <em> — no se aplicó: {c.razon}</em>}
            </li>
          ))}
        </ul>
      </div>
      <p className="om-nota">
        {proyecto.uso.llamadas
          ? `Usamos ${proyecto.uso.llamadas} pasadas, ${(proyecto.uso.entrada + proyecto.uso.salida).toLocaleString()} de ${proyecto.uso.tope.toLocaleString()} del cupo.`
          : "Modo de prueba, sin usar tu cuenta."}
      </p>
    </section>
  );
}

function Bitacora({ eventos }: { eventos: EventoAgente[] }) {
  const visibles = eventos.filter((e) => !oculto(e.agente));
  if (!visibles.length) return null;
  return (
    <details className="om-details">
      <summary>Qué va pasando</summary>
      <ul className="om-bitacora">
        {visibles.map((e, i) => (
          <li key={`${e.t}-${i}`}>
            <strong>{NOMBRES[e.agente] ?? e.agente}</strong>
            <p>{e.mensaje}</p>
          </li>
        ))}
      </ul>
    </details>
  );
}

function RequisitosVista({ r }: { r: NonNullable<P["requisitos"]> }) {
  return (
    <details className="om-details">
      <summary>Lo que entendimos de tu negocio</summary>
      <dl className="om-req">
        <dt>Productos</dt><dd>{r.productos.join(", ")}</dd>
        <dt>Público</dt><dd>{r.publico}</dd>
        <dt>Colores</dt><dd>{r.colores.map((c) => <span key={c} className="om-muestras" style={{ background: c }} title={c} />)}</dd>
        <dt>Funciones</dt><dd>{r.funcionalidades.join(", ")}</dd>
        <dt>Portada</dt><dd>{r.textos.titular_portada} — {r.textos.subtitulo_portada}</dd>
        <dt>Para después</dt><dd>{r.fuera_de_alcance.join(", ") || "—"}</dd>
      </dl>
    </details>
  );
}
