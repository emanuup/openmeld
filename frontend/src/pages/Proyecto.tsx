import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowUp, Check, Hand, MessageCircle, Paintbrush, Scale, Search, ShieldCheck, type LucideIcon } from "lucide-react";
import { OpenMeldMark } from "@/components/OpenMeldMark";
import { Bubble, BubbleContent } from "@/components/ui/bubble";
import { Message, MessageContent } from "@/components/ui/message";
import { Input } from "@/components/ui/input";
import { api, type Candidato, type EventoAgente, type Proyecto as P, type Resultado } from "../api";
import "./Proyecto.css";

/* El recorrido: seis pasos contados como los vive el cliente. */
type Paso = { id: string; etiqueta: string; detalle: string; agentes: readonly string[]; icono: LucideIcon; color: string; quien: string };
const PASOS: Paso[] = [
  { id: "entender", etiqueta: "Te entiende", detalle: "Tu negocio", agentes: ["Entrevistador"], icono: MessageCircle, color: "#0a0a0a", quien: "Entrevistador" },
  { id: "buscar", etiqueta: "Busca lo que ya existe", detalle: "En GitHub", agentes: ["Investigador"], icono: Search, color: "#2563eb", quien: "Investigador" },
  { id: "calificar", etiqueta: "Califica", detalle: "Permisos y calidad", agentes: ["Evaluador"], icono: Scale, color: "#7c3aed", quien: "Evaluador" },
  { id: "elegir", etiqueta: "Eliges", detalle: "Tú decides", agentes: ["Tú"], icono: Hand, color: "#ea580c", quien: "Tú" },
  { id: "adaptar", etiqueta: "Lo hace tuyo", detalle: "Nombre y colores", agentes: ["Adaptador"], icono: Paintbrush, color: "#db2777", quien: "Adaptador" },
  { id: "probar", etiqueta: "Lo prueba como cliente", detalle: "Que abra", agentes: ["Validación", "Tester"], icono: ShieldCheck, color: "#16a34a", quien: "Validación" },
];

const TITULOS: Record<string, string> = {
  trabajando: "Estamos en ello",
  entrevista: "Cuéntanos un poco más",
  esperando_aprobacion: "Elige con cuál seguir",
  listo: "¡Tu tienda está lista!",
  error: "Nos detuvimos un momento",
};

const NOMBRES: Record<string, string> = { Entrevistador: "Te entiende", Investigador: "Busca", Evaluador: "Califica", Tú: "Tú", Adaptador: "Lo hace tuyo", Validación: "Lo prueba", Tester: "Revisa" };

type PasoEstado = "espera" | "activo" | "tuyo" | "listo" | "error";

function oculto(nombre: string) {
  return /claude|antigravity/i.test(nombre);
}

function limpio(texto: string) {
  return texto.replace(/\s*\((sin modelo|IA: modo de prueba)[^)]*\)/gi, "").trim();
}

function pasoDe(agente: string) {
  return PASOS.findIndex((p) => p.agentes.includes(agente));
}

function pasoActivo(eventos: EventoAgente[], status: string) {
  if (status === "listo") return PASOS.length;
  if (status === "entrevista") return 0;
  if (status === "esperando_aprobacion") return 3;
  if (status === "error") {
    const err = eventos.find((e) => e.estado === "error");
    return Math.max(0, err ? pasoDe(err.agente) : 0);
  }
  for (let i = eventos.length - 1; i >= 0; i--) {
    const idx = pasoDe(eventos[i].agente);
    if (idx < 0) continue;
    const terminado = PASOS[idx].agentes.every((a) => eventos.some((e) => e.agente === a && e.estado === "listo"));
    return terminado ? Math.min(idx + 1, PASOS.length - 1) : idx;
  }
  return 0;
}

function estadoPaso(i: number, activo: number, status: string): PasoEstado {
  if (status === "listo" || i < activo) return "listo";
  if (i > activo) return "espera";
  if (status === "error") return "error";
  if (status === "entrevista" || status === "esperando_aprobacion") return "tuyo";
  return "activo";
}

function nombreIa(id?: string | null) {
  if (id === "cursor") return "Cursor";
  if (id === "gemini") return "Gemini";
  return null;
}

/* Lo que dice el agente del paso, en sus palabras (el último mensaje real que mandó). */
function narracion(eventos: EventoAgente[], status: string, activo: number, proyecto: P | null): { paso: Paso; texto: string } {
  const paso = PASOS[Math.min(activo, PASOS.length - 1)];
  const visibles = eventos.filter((e) => !oculto(e.agente));
  const ultimo = visibles[visibles.length - 1];
  if (status === "error") return { paso, texto: limpio(eventos.find((e) => e.estado === "error")?.mensaje || proyecto?.error || "Algo se detuvo.") };
  if (status === "entrevista") return { paso: PASOS[0], texto: "Te dejo unas preguntas fáciles. Con una frase basta en cada una." };
  if (status === "esperando_aprobacion") {
    const ev = [...visibles].reverse().find((e) => e.agente === "Evaluador");
    return { paso: PASOS[2], texto: ev ? `${limpio(ev.mensaje)}. ¿Cuál usamos?` : "Elige la que más se parezca a tu negocio." };
  }
  if (status === "listo") {
    const ev = [...visibles].reverse().find((e) => e.agente === "Tester" || e.agente === "Validación");
    return { paso: PASOS[5], texto: ev ? limpio(ev.mensaje) : "Ya puedes verla, o llevártela." };
  }
  if (!ultimo) return { paso, texto: "Un momento, estamos empezando…" };
  const idx = pasoDe(ultimo.agente);
  return { paso: idx >= 0 ? PASOS[idx] : paso, texto: limpio(ultimo.mensaje) };
}

function numero(eventos: EventoAgente[], agente: string, patron: RegExp) {
  for (let i = eventos.length - 1; i >= 0; i--) {
    if (eventos[i].agente !== agente) continue;
    const m = eventos[i].mensaje.match(patron);
    if (m) return Number(m[1]);
  }
  return null;
}

function cifras(eventos: EventoAgente[], proyecto: P | null) {
  const validacion = proyecto?.validacion ?? [];
  if (validacion.length) {
    const bien = validacion.filter((r) => r.estado === "ok").length;
    const cambios = (proyecto?.adaptacion?.cambios ?? []).filter((c) => c.aplicado).length;
    return [
      { valor: bien, total: validacion.length, texto: "pruebas bien" },
      { valor: cambios, texto: "cambios para hacerla tuya" },
    ];
  }
  return [
    { valor: numero(eventos, "Investigador", /(\d+)\s+proyectos?/i), texto: "proyectos encontrados" },
    { valor: numero(eventos, "Investigador", /(\d+)\s+búsquedas?/i), texto: "búsquedas en GitHub" },
  ];
}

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
  const activo = pasoActivo(eventos, status);
  const ia = nombreIa(proyecto?.proveedor_ia);
  const voz = narracion(eventos, status, activo, proyecto);
  const llenado = Math.min(activo, PASOS.length - 1) / (PASOS.length - 1);

  return (
    <main className="om-work">
      <div className="om-col om-col-ancha">
        <header className="om-top">
          <Link to="/" className="om-wordmark"><OpenMeldMark size={20}/>OpenMeld</Link>
          <p className="om-top-meta">
            {nombre ?? "Tu proyecto"}
            {ia ? ` · ${ia}` : ""}
            {proyecto?.uso?.agotado ? " · seguimos en un modo sencillo" : ""}
          </p>
        </header>

        <h1>{TITULOS[status] ?? "Tu proyecto"}</h1>

        <div className="om-r-track" role="group" aria-label="Pasos de tu proyecto" style={{ "--om-r-fill": String(llenado) } as CSSProperties}>
          <span className="om-r-rail" aria-hidden="true" />
          <span className="om-r-bar" aria-hidden="true" />
          <ol>
            {PASOS.map((paso, i) => {
              const est = estadoPaso(i, activo, status);
              const Icono = paso.icono;
              return (
                <li key={paso.id} className={`om-r-paso is-${est}`} aria-current={est === "activo" || est === "tuyo" ? "step" : undefined}>
                  <span className="om-r-nodo">
                    {est === "listo" ? <Check className="om-r-check" strokeWidth={2.6} aria-hidden="true" /> : <Icono strokeWidth={2} aria-hidden="true" />}
                  </span>
                  <span className="om-r-nombre">{paso.etiqueta}</span>
                  <span className="om-r-detalle">{est === "tuyo" ? "Te toca" : est === "activo" ? "Ahora" : est === "error" ? "Se detuvo" : paso.detalle}</span>
                </li>
              );
            })}
          </ol>
        </div>

        <div className={`om-r-escena ${status === "listo" ? "is-final" : status === "esperando_aprobacion" ? "is-elegir" : ""}`}>
          <div key={`${status}-${activo}`} className="om-r-lienzo">
            {proyecto?.status === "entrevista" && <Entrevista key={"ronda-" + (proyecto.ronda ?? 1)} proyecto={proyecto} alResponder={seguir} />}
            {proyecto?.status === "esperando_aprobacion" && <Eleccion proyecto={proyecto} alElegir={seguir} />}
            {proyecto?.status === "listo" && <Entrega proyecto={proyecto} />}
            {status === "trabajando" && <EscenaTrabajo paso={activo} proyecto={proyecto} />}
            {status === "error" && <p className="om-error" role="alert">{error?.mensaje || proyecto?.error || "Algo se detuvo."}</p>}
          </div>

          <aside className="om-r-voz" aria-live="polite">
            <div className="om-r-quien">
              <Avatar paso={voz.paso} />
              <div><strong>{voz.paso.quien}</strong><span>{voz.paso.etiqueta}</span></div>
            </div>
            <Escribe texto={voz.texto} />
            {cifras(eventos, proyecto).some((c) => c.valor !== null) && <div className="om-r-cifras">
              {cifras(eventos, proyecto).map((c) => (
                <div key={c.texto} className="om-r-cifra">
                  <strong>{c.valor === null ? "—" : <Cuenta a={c.valor} />}{"total" in c && c.total ? <small> de {c.total}</small> : null}</strong>
                  <span>{c.texto}</span>
                </div>
              ))}
            </div>}
            {status === "trabajando" && <p className="om-espera">Puedes dejar esta ventana abierta.</p>}
          </aside>
        </div>

        {proyecto?.status === "listo" && <Detalles proyecto={proyecto} />}
        <Bitacora eventos={eventos} />
        {proyecto?.requisitos && <RequisitosVista r={proyecto.requisitos} />}
      </div>
    </main>
  );
}

function Avatar({ paso }: { paso: Paso }) {
  const Icono = paso.icono;
  return <span className="om-r-ava" style={{ background: paso.color }}><Icono strokeWidth={2.2} aria-hidden="true" /></span>;
}

/* El texto del agente aparece letra a letra. */
function Escribe({ texto }: { texto: string }) {
  const [n, setN] = useState(0);
  useEffect(() => {
    setN(0);
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setN(texto.length); return; }
    const t = setInterval(() => setN((v) => { if (v >= texto.length) { clearInterval(t); return v; } return v + 1; }), 22);
    return () => clearInterval(t);
  }, [texto]);
  return <p className="om-r-burbuja">{texto.slice(0, n)}{n < texto.length && <i className="om-r-cursor" aria-hidden="true" />}</p>;
}

/* Los números suben desde el valor anterior. */
function Cuenta({ a }: { a: number }) {
  const [v, setV] = useState(0);
  const desde = useRef(0);
  useEffect(() => {
    const ini = desde.current, t0 = performance.now(), dur = 900;
    let raf = 0;
    const paso = (t: number) => {
      const k = Math.min(1, (t - t0) / dur);
      setV(Math.round(ini + (a - ini) * (1 - (1 - k) ** 3)));
      if (k < 1) raf = requestAnimationFrame(paso); else desde.current = a;
    };
    raf = requestAnimationFrame(paso);
    return () => cancelAnimationFrame(raf);
  }, [a]);
  return <>{v}</>;
}

/* Dibujo de una tienda en miniatura. */
function Tienda({ color = "#18181b", fondo = "#eef2ff", nombre }: { color?: string; fondo?: string; nombre?: string }) {
  return (
    <div className="om-r-tienda" style={{ "--c": color, "--c2": fondo } as CSSProperties}>
      <div className="om-r-tienda-h"><i>{nombre}</i><i /></div>
      <div className="om-r-tienda-hero" />
      <div className="om-r-tienda-grid"><i /><i /><i /></div>
    </div>
  );
}

const TONOS = [["#111111", "#e7efff"], ["#1e3a8a", "#e0f2fe"], ["#7c2d12", "#ffedd5"], ["#334155", "#f1f5f9"], ["#065f46", "#d1fae5"], ["#4c1d95", "#ede9fe"], ["#9f1239", "#ffe4e6"], ["#0f766e", "#ccfbf1"]];
function tono(texto: string) {
  let h = 0;
  for (const ch of texto) h = (h * 31 + ch.charCodeAt(0)) >>> 0;
  return TONOS[h % TONOS.length];
}

/* La escena grande: enseña lo que hace el agente en este momento. */
function EscenaTrabajo({ paso, proyecto }: { paso: number; proyecto: P | null }) {
  const req = proyecto?.requisitos;
  if (paso === 0) {
    const palabras = (proyecto?.descripcion ?? "").split(/[,.;]/).map((s) => s.trim()).filter(Boolean).slice(0, 4);
    return (
      <div className="om-r-centro">
        <p className="om-r-rotulo">Leyendo lo que nos contaste</p>
        <div className="om-r-chips">{(palabras.length ? palabras : ["Tu idea"]).map((p, i) => <span key={p} className="om-r-chip om-r-pop" style={{ animationDelay: `${i * 90}ms` }}>{p}</span>)}</div>
      </div>
    );
  }
  if (paso === 1) {
    return (
      <div className="om-r-buscar">
        <span className="om-r-lupa" aria-hidden="true" />
        <div className="om-r-repos">
          {TONOS.map(([c, f], i) => (
            <div key={c} className="om-r-repo om-r-entra" style={{ animationDelay: `${i * 140}ms` }}><Tienda color={c} fondo={f} /></div>
          ))}
        </div>
        <p className="om-r-rotulo">Buscando tiendas que ya funcionan</p>
      </div>
    );
  }
  if (paso === 2) {
    return (
      <div className="om-r-centro om-r-medir">
        {["Licencia: ¿se puede vender?", "Mantenimiento: ¿está al día?", "Riesgos: ¿es segura?"].map((t, i) => (
          <div key={t} className="om-r-fila om-r-entra" style={{ animationDelay: `${i * 120}ms` }}>
            <span>{t}</span>
            <span className="om-r-medidor"><i style={{ animationDelay: `${i * 300}ms` }} /></span>
          </div>
        ))}
      </div>
    );
  }
  if (paso === 4) {
    const color = req?.colores?.[0] ?? "#2563eb";
    return (
      <div className="om-r-centro">
        <div className="om-r-antes-despues">
          <Tienda color="#18181b" fondo="#f4f4f5" />
          <span className="om-r-flecha" aria-hidden="true">→</span>
          <div className="om-r-pop" style={{ animationDelay: "500ms" }}><Tienda color={color} fondo="#eef2ff" nombre={req?.nombre_negocio} /></div>
        </div>
        <p className="om-r-rotulo">Poniéndole tu nombre, tus textos y tus colores</p>
      </div>
    );
  }
  return (
    <div className="om-r-centro">
      <ul className="om-r-pruebas">
        {["Instala y construye la tienda", "Abre la tienda", "Abre un producto", "Agrega al carrito", "Revisa que no haya errores"].map((t, i) => (
          <li key={t} style={{ animationDelay: `${i * 0.9}s` }}><i />{t}</li>
        ))}
      </ul>
      <p className="om-r-rotulo">Probándola como lo haría un cliente</p>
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


function corto(texto: string, max: number) {
  const t = texto.replace(/\s+/g, " ").trim();
  return t.length > max ? `${t.slice(0, max - 1).trimEnd()}…` : t;
}

const LIBRES = /^(mit|apache|bsd|isc|0bsd|unlicense|zlib|mpl)/i;

function Eleccion({ proyecto, alElegir }: { proyecto: P; alElegir: () => void }) {
  const [enviando, setEnviando] = useState("");
  const [error, setError] = useState("");
  const todos = proyecto.candidatos ?? [];
  const usables = todos.filter((c) => !c.excluido).sort((a, b) => Number(b.repo === proyecto.recomendado) - Number(a.repo === proyecto.recomendado) || b.puntos - a.puntos);
  const top = usables.slice(0, 3);
  const resto = [...usables.slice(3), ...todos.filter((c) => c.excluido)];

  async function usar(repo: string) {
    setEnviando(repo);
    try {
      await api.aprobar(proyecto.id, repo);
      alElegir();
    } catch (e) {
      setError((e as Error).message);
      setEnviando("");
    }
  }

  return (
    <section className="om-r-elegir">
      <ul className="om-r-cartas">
        {top.map((c, i) => (
          <Carta key={c.repo} c={c} mejor={c.repo === proyecto.recomendado} orden={i} enviando={enviando} alUsar={() => usar(c.repo)} />
        ))}
      </ul>
      {!!resto.length && (
        <details className="om-details om-r-resto">
          <summary>Ver las otras {resto.length}</summary>
          <ul>
            {resto.map((c) => (
              <li key={c.repo}>
                <strong>{c.repo}</strong>
                {c.excluido ? <span className="om-aviso-txt">No se puede usar: {corto(c.razon_exclusion ?? "", 120)}</span> : <span>{c.puntos}/100 · {c.licencia}</span>}
                {!c.excluido && <button type="button" className="om-btn-suave" disabled={!!enviando} onClick={() => usar(c.repo)}>Usar esta</button>}
              </li>
            ))}
          </ul>
        </details>
      )}
      <p className="om-nota">Hacemos una copia y la ajustamos. El original no se toca.</p>
      {error && <p className="om-error">{error}</p>}
    </section>
  );
}

function Carta({ c, mejor, orden, enviando, alUsar }: { c: Candidato; mejor: boolean; orden: number; enviando: string; alUsar: () => void }) {
  const [color, fondo] = tono(c.repo);
  const libre = LIBRES.test(c.licencia);
  const corto_ = c.repo.split("/").pop() ?? c.repo;
  return (
    <li className={`om-r-carta om-r-entra ${mejor ? "is-mejor" : ""}`} style={{ animationDelay: `${orden * 90}ms` }}>
      {mejor && <span className="om-r-cinta">Recomendada</span>}
      <Tienda color={color} fondo={fondo} />
      <div className="om-r-carta-cabeza">
        <div>
          <strong title={c.repo}>{corto_}</strong>
          <a href={c.url} target="_blank" rel="noreferrer">{c.repo.split("/")[0]} · ★ {c.estrellas}</a>
        </div>
        <span className="om-r-anillo" style={{ "--p": c.puntos } as CSSProperties}><b>{c.puntos}</b></span>
      </div>
      <p className="om-r-carta-desc">{corto(c.descripcion || "Sin descripción", 110)}</p>
      <div className="om-r-chips">
        <span className={`om-r-chip ${libre ? "is-ok" : "is-aviso"}`}>{libre ? "Puedes venderla" : "Revisa los permisos"} · {c.licencia}</span>
        <span className="om-r-chip">Último cambio {c.ultimo_cambio}</span>
        {c.verificada && <span className="om-r-chip is-ok">Ya la probamos</span>}
      </div>
      <details className="om-r-porque">
        <summary>Por qué</summary>
        <ul>
          {c.criterios.map((k) => <li key={k.nombre} className={k.ok ? "ok" : "mal"}><span>{k.ok ? "✓" : "!"}</span> {k.nombre}: {corto(k.detalle, 120)}</li>)}
        </ul>
      </details>
      <button type="button" className={`om-r-usar ${mejor ? "is-mejor" : ""}`} disabled={!!enviando} onClick={alUsar}>
        {enviando === c.repo ? "Empezando…" : "Usar esta"}
      </button>
    </li>
  );
}

const ICONO = { ok: "✓", aviso: "!", fallo: "✗", omitida: "–" };
const VEREDICTO = { funciona: "Funciona", funciona_con_avisos: "Funciona, con avisos", no_funciona: "Todavía no abre bien" };

function Entrega({ proyecto }: { proyecto: P }) {
  return (
    <section className="om-r-entrega">
      <div className="om-r-entrega-cabeza">
        <span className={`om-veredicto ${proyecto.veredicto ?? "no_funciona"}`}>{VEREDICTO[proyecto.veredicto ?? "no_funciona"]}</span>
        <div className="om-acciones">
          {proyecto.vista_previa && <a className="om-r-usar is-mejor" href={api.previaUrl(proyecto.vista_previa)} target="_blank" rel="noreferrer">Ver mi tienda</a>}
          {proyecto.entrega && <a className="om-btn-suave" href={api.entregaUrl(proyecto.id)}>Descargar (.zip)</a>}
        </div>
      </div>
      {proyecto.vista_previa
        ? <iframe className="om-r-previa om-r-pop" src={api.previaUrl(proyecto.vista_previa)} title="Vista previa de tu tienda" />
        : <p className="om-nota">{proyecto.informe?.resumen}</p>}
    </section>
  );
}

function Detalles({ proyecto }: { proyecto: P }) {
  const cambios = [...(proyecto.adaptacion?.cambios ?? []), ...(proyecto.adaptacion?.vista_previa ?? [])];
  const problemas = proyecto.informe?.problemas ?? [];
  return (
    <div className="om-r-detalles">
      <details className="om-details" open>
        <summary>Qué revisamos</summary>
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
      </details>
      {!!problemas.length && (
        <details className="om-details">
          <summary>Qué habría que retocar ({problemas.length})</summary>
          <ul className="om-lista">
            {problemas.map((p, i) => <li key={i} className={p.gravedad}><strong>{p.problema}</strong><p>{p.correccion}</p></li>)}
          </ul>
        </details>
      )}
      <details className="om-details">
        <summary>Qué le cambiamos ({cambios.length}){proyecto.adaptacion?.corregido ? " · hubo que rehacer una parte" : ""}</summary>
        <ul className="om-lista">
          {cambios.map((c, i) => (
            <li key={i} className={c.aplicado ? "ok" : "mal"}>
              {c.motivo} <code>{c.archivo}</code>{!c.aplicado && <em> — no se aplicó: {c.razon}</em>}
            </li>
          ))}
        </ul>
      </details>
      <p className="om-nota">
        {proyecto.uso.llamadas
          ? `Usamos ${proyecto.uso.llamadas} pasadas, ${(proyecto.uso.entrada + proyecto.uso.salida).toLocaleString()} de ${proyecto.uso.tope.toLocaleString()} del cupo.`
          : "Modo de prueba, sin usar tu cuenta."}
      </p>
    </div>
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
