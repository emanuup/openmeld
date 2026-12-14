import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ArrowUp, BadgeCheck, Check, Hand, MessageCircle, Paintbrush, Scale, Search, ShieldCheck, Workflow, type LucideIcon } from "lucide-react";
import OrquestacionProyecto from "@/components/OrquestacionProyecto";
import InformeEjecucion from "@/components/InformeEjecucion";
import { OpenMeldMark } from "@/components/OpenMeldMark";
import { Bubble, BubbleContent } from "@/components/ui/bubble";
import { Message, MessageContent } from "@/components/ui/message";
import { Input } from "@/components/ui/input";
import { buttonVariants } from "@/components/ui/button";
import { api, type Candidato, type EventoAgente, type Proyecto as P, type Resultado, type ProteccionResumen } from "../api";
import "./Proyecto.css";

/* Recorrido de ocho pasos, identificados por su función y no por su posición. */
type Paso = { id: string; etiqueta: string; detalle: string; agentes: readonly string[]; icono: LucideIcon; color: string; quien: string };
const PASOS: Paso[] = [
  { id: "entender", etiqueta: "Te entiende", detalle: "Tu idea", agentes: ["Entrevistador"], icono: MessageCircle, color: "#0a0a0a", quien: "Entrevistador" },
  { id: "buscar", etiqueta: "Busca lo que ya existe", detalle: "En GitHub", agentes: ["Investigador"], icono: Search, color: "#2563eb", quien: "Investigador" },
  { id: "calificar", etiqueta: "Califica", detalle: "Permisos y calidad", agentes: ["Evaluador"], icono: Scale, color: "#7c3aed", quien: "Evaluador" },
  { id:"proteger", etiqueta:"Verificador", detalle:"Diagnóstico de seguridad", agentes:["Protección"], icono:ShieldCheck, color:"#15803d", quien:"Verificador" },
  { id: "elegir", etiqueta: "Eliges", detalle: "Tú decides", agentes: ["Tú"], icono: Hand, color: "#ea580c", quien: "Tú" },
  { id:"orquestar", etiqueta:"Orquestación", detalle:"Plan y agentes", agentes:["Orquestador","Planificador"], icono:Workflow,color:"#0a0a0a",quien:"Planificador" },
  { id: "adaptar", etiqueta: "Construye e integra", detalle: "Componentes", agentes: ["Adaptador","Integrador"], icono: Paintbrush, color: "#db2777", quien: "Adaptador" },
  { id: "probar", etiqueta: "Lo prueba como cliente", detalle: "Validación funcional", agentes: ["Validación", "Tester"], icono: BadgeCheck, color: "#16a34a", quien: "Validación" },
];

const TITULOS: Record<string, string> = {
  trabajando: "Estamos en ello",
  entrevista: "Cuéntanos un poco más",
  esperando_aprobacion: "Elige qué reutilizar",
  orquestacion: "Orquestación",
  pausado:"Construcción pausada",
  listo: "¡Tu proyecto está listo!",
  error: "Nos detuvimos un momento",
};

const NOMBRES: Record<string, string> = { Entrevistador: "Te entiende", Investigador: "Busca", Evaluador: "Califica", Protección:"Verificador", Tú: "Tú", Adaptador: "Lo hace tuyo", Validación: "Lo prueba", Tester: "Revisa" };

type PasoEstado = "espera" | "activo" | "tuyo" | "listo" | "error" | "revision";
const indice=(id:string)=>PASOS.findIndex(p=>p.id===id);
const pasoPor=(id:string)=>PASOS[indice(id)];
function resumenProteccion(eventos:EventoAgente[]):ProteccionResumen|undefined{
  for(let i=eventos.length-1;i>=0;i--){
    const e=eventos[i];
    if(e.agente==="Evaluador" && e.estado==="trabajando")return undefined;
    if(e.agente==="Protección" && e.datos?.proteccion)return e.datos.proteccion as ProteccionResumen;
  }
}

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
  if (status === "entrevista") return indice("entender");
  if (status === "esperando_aprobacion") return indice("elegir");
  if (status === "orquestacion") return indice("orquestar");
  if (status === "pausado") return indice("adaptar");
  if (status === "error") {
    const err = [...eventos].reverse().find((e) => e.estado === "error");
    return Math.max(0, err ? pasoDe(err.agente) : 0);
  }
  for (let i = eventos.length - 1; i >= 0; i--) {
    const idx = pasoDe(eventos[i].agente);
    if (idx < 0) continue;
    if(PASOS[idx].id==="proteger" || PASOS[idx].id==="elegir")return indice("proteger");
    const terminado = PASOS[idx].agentes.every((a) => eventos.some((e) => e.agente === a && e.estado === "listo"));
    return terminado ? Math.min(idx + 1, PASOS.length - 1) : idx;
  }
  return 0;
}

function estadoPaso(i: number, activo: number, status: string): PasoEstado {
  if (status === "listo" || i < activo) return "listo";
  if (i > activo) return "espera";
  if (status === "error") return "error";
  if (status === "entrevista" || status === "esperando_aprobacion" || status === "orquestacion") return "tuyo";
  return "activo";
}

function nombreIa(id?: string | null) {
  if (id === "prueba") return "Modo de prueba (proyecto anterior)";
  if (id === "local-ollama") return "Ollama · LLM local";
  if (id === "local-lmstudio") return "LM Studio · LLM local";
  if (id === "api-openai") return "OpenAI · API";
  if (id === "api-claude") return "Claude · API";
  if (id === "api-gemini") return "Gemini · API";
  const extra: Record<string, string> = { "api-openrouter": "OpenRouter", "api-deepseek": "DeepSeek", "api-groq": "Groq", "api-mistral": "Mistral AI", "api-xai": "Grok", "api-together": "Together AI" };
  if (id && extra[id]) return extra[id] + " · API";
  if (id === "cursor") return "Cursor";
  if (id === "codex") return "Codex · CLI";
  if (id === "antigravity") return "Antigravity · CLI";
  if (id === "gemini") return "Gemini";
  return id ? id + " · CLI" : null;
}

/* Lo que dice el agente del paso, en sus palabras (el último mensaje real que mandó). */
function narracion(eventos: EventoAgente[], status: string, activo: number, proyecto: P | null): { paso: Paso; texto: string } {
  const paso = PASOS[Math.min(activo, PASOS.length - 1)];
  const visibles = eventos.filter((e) => !oculto(e.agente));
  const ultimo = visibles[visibles.length - 1];
  if (status === "error") return { paso, texto: proyecto?.puede_retomar_entrevista ? "Podemos continuar desde tus respuestas guardadas." : limpio([...eventos].reverse().find((e) => e.estado === "error")?.mensaje || proyecto?.error || "Algo se detuvo.") };
  if (status === "entrevista") {
    const ev = [...visibles].reverse().find(e=>e.agente==="Entrevistador" && e.estado==="pregunta");
    return { paso: pasoPor("entender"), texto: ev ? limpio(ev.mensaje) : "Aclaremos tu idea antes de buscar." };
  }
  if (status === "esperando_aprobacion") {
    return {paso:pasoPor("elegir"),texto:proyecto?.por_que||"Elige qué repositorios quieres reutilizar. No se instalará nada sin revisión y aprobación."};
  }
  if(status==="pausado")return {paso:pasoPor("adaptar"),texto:"Tu plan y los avances guardados siguen disponibles."};
  if (status === "orquestacion") return {paso:pasoPor("orquestar"),texto:proyecto?.plan_integracion?"Revisa el plan antes de construir.":"Configura cómo organizar el trabajo; no se ejecutará código todavía."};
  if (status === "listo") {
    const ev = [...visibles].reverse().find((e) => e.agente === "Tester" || e.agente === "Validación");
    return { paso: pasoPor("probar"), texto: ev ? limpio(ev.mensaje) : "Ya puedes verla, o llevártela." };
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
    { valor: numero(eventos, "Investigador", /(\d+)\s+(?:intentos de búsqueda|búsquedas?)/i), texto: "intentos de búsqueda" },
  ];
}

export default function Proyecto() {
  const { id = "" } = useParams();
  const [eventos, setEventos] = useState<EventoAgente[]>([]);
  const [proyecto, setProyecto] = useState<P | null>(null);
  const [ronda, setRonda] = useState(0);
  const streamActivo=useRef(false);

  useEffect(() => {
    const fuente = api.eventos(id);
    streamActivo.current=true;
    let vigente = true;
    let terminado = false;
    const cargar = () => {
      if (terminado) return;
      terminado = true;
      fuente.close();
      streamActivo.current=false;
      void api.proyecto(id).then((p) => { if (vigente) { setProyecto(p); setEventos(p.events); } }).catch(() => {});
    };
    setEventos([]);
    // Show the pinned engine/model while the agents are still working.
    void api.proyecto(id).then((p) => { if (vigente && !terminado) setProyecto(p); }).catch(() => {});
    fuente.onmessage = (m) => setEventos((prev) => [...prev, JSON.parse(m.data)]);
    fuente.addEventListener("fin", cargar);
    fuente.onerror = cargar;
    return () => { vigente = false; fuente.close(); streamActivo.current=false; };
  }, [id, ronda]);

  const nombre = proyecto?.requisitos?.nombre_negocio;
  useEffect(() => {
    const anterior = document.title;
    document.title = nombre ? `${nombre} — OpenMeld` : "OpenMeld — Tu proyecto";
    return () => { document.title = anterior; };
  }, [nombre]);

  const seguir = () => { if (proyecto) setProyecto({ ...proyecto, status: "trabajando" }); setRonda((r) => r + 1); };
  const error = [...eventos].reverse().find((e) => e.estado === "error");
  const status = proyecto?.status ?? "trabajando";
  useEffect(()=>{
    if(status!=="trabajando")return;
    let vigente=true,ocupado=false;
    const reloj=window.setInterval(async()=>{
      if(ocupado||document.visibilityState!=="visible")return;
      ocupado=true;
      try{const p=await api.proyecto(id);if(vigente){setProyecto(p);if(!streamActivo.current||p.status!=="trabajando")setEventos(p.events);}}catch{}finally{ocupado=false;}
    },2500);
    return ()=>{vigente=false;window.clearInterval(reloj);};
  },[id,status,proyecto?.etapa_orquestacion]);
  const activo = status==="trabajando"&&proyecto?.etapa_orquestacion==="plan"?indice("orquestar"):pasoActivo(eventos, status);
  const proteccion=resumenProteccion(eventos);
  const revisionProteccion=proteccion?.estado==="finalizada" && proteccion.repositorios.length>0 && proteccion.repositorios.every(r=>r.estado==="sin_hallazgos");
  const [operandoInvestigacion,setOperandoInvestigacion]=useState(false);
  const [errorInvestigacion,setErrorInvestigacion]=useState("");
  async function operarInvestigacion(retomar:boolean){
    setOperandoInvestigacion(true);setErrorInvestigacion("");
    try{
      if(retomar){await api.reintentarInvestigacion(id);seguir();}
      else{await api.detenerInvestigacion(id);setProyecto(p=>p?{...p,investigacion_detener:true}:p);}
    }catch(e){setErrorInvestigacion((e as Error).message);}
    finally{setOperandoInvestigacion(false);}
  }
  const [reintentando,setReintentando]=useState(false);
  const [errorProteccion,setErrorProteccion]=useState("");
  async function reintentar(){
    setReintentando(true);setErrorProteccion("");
    try{await api.reintentarProteccion(id);seguir();}
    catch(e){setErrorProteccion((e as Error).message);}
    finally{setReintentando(false);}
  }
  const ia = nombreIa(proyecto?.proveedor_ia);
  const voz = narracion(eventos, status, activo, proyecto);
  const llenado = Math.min(activo, PASOS.length - 1) / (PASOS.length - 1);

  return (
    <main className="om-work">
      <div className="om-col om-col-ancha">
        <header className="om-top">
          <div className="flex flex-wrap items-center gap-3">
            <Link to="/inicio"
              state={proyecto ? { descripcion: proyecto.descripcion, proveedor: proyecto.proveedor_ia, modelo: proyecto.modelo_ia } : undefined}
              className={buttonVariants({ variant: "outline", size: "sm", className: "om-volver h-9 rounded-full px-3" })}>
              <ArrowLeft aria-hidden="true" /> Volver al inicio
            </Link>
            <Link to="/" className="om-wordmark"><OpenMeldMark size={20}/>OpenMeld</Link>
            <Link to="/documentacion" target="_blank" rel="noreferrer" className="text-xs text-muted-foreground underline-offset-4 hover:underline" title="Abrir la documentación en otra pestaña">Documentación</Link>
          </div>
          <p className="om-top-meta">
            {nombre ?? "Tu proyecto"}
            {ia ? ` · ${ia}` : ""}
            {proyecto?.modelo_ia ? ` · ${proyecto.modelo_ia}` : ""}
            {proyecto?.uso ? ` · ${(proyecto.uso.entrada+proyecto.uso.salida).toLocaleString()} tokens registrados` : ""}
            {proyecto?.uso?.agotado ? " · presupuesto elegido alcanzado" : ""}
          </p>
        </header>

        <h1>{status==="listo" && (proyecto?.resultado_funcional==="revision" || proyecto?.aceptacion?.some(c=>c.estado==="pendiente_revision")) ? "Tu construcción está lista para revisar" : TITULOS[status] ?? "Tu proyecto"}</h1>

        <div className="om-r-track" role="group" aria-label="Pasos de tu proyecto" style={{ "--om-r-fill": String(llenado) } as CSSProperties}>
          <span className="om-r-rail" aria-hidden="true" />
          <span className="om-r-bar" aria-hidden="true" />
          <ol>
            {PASOS.map((paso, i) => {
              let est: PasoEstado = status==="listo" && proyecto?.resultado_funcional==="revision" && paso.id==="probar" ? "tuyo" : estadoPaso(i, activo, status);
              if(paso.id==="proteger" && est==="listo" && !revisionProteccion)est="revision";
              const Icono = paso.icono;
              return (
                <li key={paso.id} className={`om-r-paso is-${est}`} aria-current={est === "activo" || est === "tuyo" ? "step" : undefined}>
                  <span className="om-r-nodo">
                    {est === "listo" ? <Check className="om-r-check" strokeWidth={2.6} aria-hidden="true" /> : <Icono strokeWidth={2} aria-hidden="true" />}
                  </span>
                  <span className="om-r-nombre">{paso.etiqueta}</span>
                  <span className="om-r-detalle">{paso.id==="proteger" && est==="revision" ? (proteccion?(proteccion.repositorios.length?"Revisión con pendientes o bloqueos":"Sin candidatos elegibles"):"Sin registro de esta revisión") : est === "tuyo" ? (status==="listo"?"Por revisar":"Te toca") : est === "activo" ? (paso.id==="proteger"?paso.detalle:"Ahora") : est === "error" ? "Se detuvo" : paso.detalle}</span>
                </li>
              );
            })}
          </ol>
        </div>

        <div className={`om-r-escena ${status === "listo" ? "is-final" : status === "esperando_aprobacion" ? "is-elegir" : ""}`}>
          <div key={`${status}-${activo}`} className="om-r-lienzo">
            {proyecto?.status === "entrevista" && <Entrevista key={"ronda-" + (proyecto.ronda ?? 1)} proyecto={proyecto} alResponder={seguir} />}
            {proyecto?.status === "esperando_aprobacion" && <>
              <ProteccionPanel resumen={proteccion} compacto/>
              {proyecto.proteccion_reintento && <button type="button" className="om-btn-suave mb-3" disabled={reintentando} onClick={()=>void reintentar()}>Reintentar revisión pendiente</button>}
              {errorProteccion&&<p role="alert" className="om-error">{errorProteccion}</p>}
              <Eleccion proyecto={proyecto} alElegir={seguir}/>
            </>}
            {proyecto?.status === "orquestacion" && <OrquestacionProyecto proyecto={proyecto} alCambiar={seguir}/>}
            {proyecto?.status === "listo" && <Entrega proyecto={proyecto} />}
            {status === "trabajando" && <>{PASOS[activo]?.id==="proteger"?<ProteccionPanel resumen={proteccion}/>:<EscenaTrabajo paso={activo} proyecto={proyecto} />}{proyecto?.etapa_orquestacion==="construccion" && <ControlConstruccion proyecto={proyecto} alCambiar={seguir}/>}</>}
            {proyecto && (status==="pausado" || status==="error" && proyecto.plan_integracion?.aprobado) && <ControlConstruccion proyecto={proyecto} alCambiar={seguir}/>}
            {proyecto?.plan_integracion?.esquema===2 && (status==="error" || status==="listo" && proyecto.resultado_funcional==="revision") && <RevisarPlan proyecto={proyecto} alCambiar={seguir}/> }
            {status==="error" && proyecto?.proteccion_reintento && proyecto.etapa_orquestacion==="proteccion" && <>
              {PASOS[activo]?.id==="calificar"?<p className="om-nota">La calificación se interrumpió. Puedes continuar desde las valoraciones guardadas.</p>:<ProteccionPanel resumen={proteccion} interrumpida/>}
              <button type="button" className="om-btn-suave" disabled={reintentando} onClick={()=>void reintentar()}>Reintentar revisión pendiente</button>
              {errorProteccion&&<p role="alert" className="om-error">{errorProteccion}</p>}
            </>}
            {status === "error" && (proyecto?.puede_retomar_entrevista ? <RetomarEntrevista proyecto={proyecto} alResponder={seguir}/> : <p className="om-error" role="alert">{error?.mensaje || proyecto?.error || "Algo se detuvo."}</p>)}
            {proyecto?.etapa_orquestacion==="investigacion" && <>
              {status==="trabajando"&&<button type="button" className="om-btn-suave" disabled={operandoInvestigacion||proyecto.investigacion_detener} onClick={()=>void operarInvestigacion(false)}>{proyecto.investigacion_detener?"Detención solicitada…":"Detener investigación"}</button>}
              {status==="error"&&proyecto.investigacion_reintento&&<button type="button" className="om-btn-suave" disabled={operandoInvestigacion||proyecto.uso.agotado} onClick={()=>void operarInvestigacion(true)}>Retomar investigación</button>}
              {errorInvestigacion&&<p role="alert" className="om-error">{errorInvestigacion}</p>}
            </>}
            {proyecto && (status==="error"||status==="pausado")&&<InformeEjecucion id={proyecto.id} parcial/>}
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

        {proyecto?.plan_integracion?.aprobado && <section className="om-orq-box mt-5" aria-label="Avance del plan">
          <h2 className="font-semibold">Tareas de construcción</h2>
          <p className="om-nota">Los agentes realizan las correcciones y repiten las pruebas automáticamente. No necesitas revisar ni aprobar cambios de código.</p>
          <ul className="om-orq-list">{proyecto.plan_integracion.tareas.map(t=><li key={t.id}><span>{t.titulo}</span><span className="text-xs">{({listo:"Comprobada",trabajando:"En proceso",error:"Se detuvo",pendiente:"Pendiente"} as Record<string,string>)[t.estado]??t.estado}</span></li>)}</ul>
          {!!proyecto.plan_integracion.historias?.length && <div className="om-v2-historias">
            <h3 className="font-semibold">Avance por requisito</h3>
            <p className="om-nota">{proyecto.plan_integracion.historias.filter(h=>h.estado==="verificada").length} de {proyecto.plan_integracion.historias.length} comprobados</p>
            {proyecto.plan_integracion.historias.map(h=><details key={h.id} className="om-v2-historia">
              <summary><span>{h.criterio}</span><span className="om-v2-estado">{({pendiente:"Pendiente",trabajando:"En proceso",en_revision:"En revisión",revisada:"Por comprobar",verificada:"Comprobado",pendiente_revision:"Revisión necesaria",bloqueada:"Bloqueado"} as Record<string,string>)[h.estado]??h.estado}</span></summary>
              {h.revision && <p>{h.revision.evidencia}</p>}{h.evidencia && <p>{h.evidencia}</p>}
              {proyecto.aceptacion?.filter(a=>a.criterio===h.criterio).map((a,i)=><div key={i}>
                {!!a.pasos?.length && <><strong>Recorrido de aceptación</strong><ol className="om-orq-details">{a.pasos.map((p,j)=><li key={j}>{p.accion} · {p.nombre} — {p.estado==="ok"?"Comprobado":"No superado"}</li>)}</ol></>}
                {!!a.e2e?.casos.length && <><strong>Pruebas funcionales E2E</strong><ul className="om-orq-details">{a.e2e.casos.map(c=><li key={c.escenario}>{c.escenario} — {c.estado==="ok"?"Superada":"Corrección pendiente"} ({c.pasos.length} pasos ejecutados)</li>)}</ul></>}
                {!!a.regresiones?.length && <><strong>Defectos detectados y recomprobados</strong><ul className="om-orq-details">{a.regresiones.map(r=><li key={r.caso.id}>{r.caso.motivo} — {r.estado==="ok"?"Comprobación superada":"Corrección pendiente"}</li>)}</ul></>}
                {a.exploracion && <><strong>Exploración del Tester</strong><p className="om-nota">{a.exploracion.estado==="explorada"?"Exploración realizada":"Revisión necesaria"} · {a.exploracion.detalle}</p><ol className="om-orq-details">{a.exploracion.pasos.map((p,j)=><li key={j}>{p.accion} · {p.nombre} — {p.estado==="ok"?"Ejecutado":"No superado"}</li>)}</ol></>}
              </div>)}
              <p className="om-nota">{h.intentos} intento(s) · {(h.uso?.entrada??0)+(h.uso?.salida??0)} tokens registrados</p>
            </details>)}
          </div>}
          {!proyecto.plan_integracion.historias && !!proyecto.aceptacion?.length && <details><summary>Requisitos pendientes de revisión funcional</summary><ul className="om-orq-details">{proyecto.aceptacion.map((c,i)=><li key={i}>{c.criterio}</li>)}</ul></details>}
        </section>}
        {proyecto && status!=="trabajando" && <PresupuestoIA proyecto={proyecto} onGuardar={uso=>setProyecto(prev=>prev?{...prev,uso}:prev)}/>}
        {proyecto?.status === "listo" && <Detalles proyecto={proyecto} />}
        <Bitacora eventos={eventos} />
        {proyecto?.requisitos && !proyecto.revision_requisitos && <>
          <RequisitosVista r={proyecto.requisitos}/>
          {proyecto.requisitos_confirmados&&<InformeGrill proyecto={proyecto}/>}
        </>}
      </div>
    </main>
  );
}

function RevisarPlan({proyecto,alCambiar}:{proyecto:P;alCambiar:()=>void}){
  const [ocupado,setOcupado]=useState(false);
  const [error,setError]=useState("");
  async function revisar(){
    setOcupado(true);setError("");
    try{await api.seleccion(proyecto.id,proyecto.seleccion??[]);alCambiar();}
    catch(e){setError((e as Error).message);}finally{setOcupado(false);}
  }
  return <div className="om-orq-box mt-3">
    <p className="om-nota">Si no se pudo completar la entrega con las fuentes o el alcance autorizados, puedes ajustar la selección sin repetir tu entrevista. Los agentes se encargan de las correcciones técnicas.</p>
    <button type="button" className="om-btn-suave" disabled={ocupado} onClick={()=>void revisar()}>{ocupado?"Guardando…":"Revisar plan"}</button>
    {error&&<p role="alert" className="om-error">{error}</p>}
  </div>
}
function ControlConstruccion({proyecto,alCambiar}:{proyecto:P;alCambiar:()=>void}){
  const [ocupado,setOcupado]=useState(false);
  const [solicitada,setSolicitada]=useState(!!proyecto.pausa_solicitada);
  const [error,setError]=useState("");
  const trabajando=proyecto.status==="trabajando";
  async function actuar(){
    setOcupado(true);setError("");
    try{
      if(trabajando){await api.pausarPlan(proyecto.id);setSolicitada(true);}
      else{await api.retomarPlan(proyecto.id);alCambiar();}
    }catch(e){setError((e as Error).message);}finally{setOcupado(false);}
  }
  return <div className="om-orq-box mt-3">
    <p className="om-nota">{trabajando?"La pausa se aplica cuando termine la operación segura en curso.":"El plan aprobado y la copia de trabajo guardada se conservan. Se revisarán otra vez las fuentes antes de continuar."}</p>
    {error && <p className="om-error" role="alert">{error}</p>}
    <button type="button" className="om-btn-suave" disabled={ocupado||trabajando&&(solicitada||!!proyecto.pausa_solicitada)||!!proyecto.uso?.agotado||!trabajando&&!!proyecto.plan_integracion?.historias?.some(h=>h.estado==="bloqueada")} onClick={()=>void actuar()}>
      {trabajando?(solicitada||proyecto.pausa_solicitada?"Pausa solicitada":"Pausar construcción"):"Retomar construcción"}
    </button>
    {proyecto.uso?.agotado && <p className="om-nota">Se alcanzó el presupuesto de tokens.</p>}
  </div>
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
  if (PASOS[paso]?.id==="entender") {
    const palabras = (proyecto?.descripcion ?? "").split(/[,.;]/).map((s) => s.trim()).filter(Boolean).slice(0, 4);
    return (
      <div className="om-r-centro">
        <p className="om-r-rotulo">Leyendo lo que nos contaste</p>
        <div className="om-r-chips">{(palabras.length ? palabras : ["Tu idea"]).map((p, i) => <span key={p} className="om-r-chip om-r-pop" style={{ animationDelay: `${i * 90}ms` }}>{p}</span>)}</div>
      </div>
    );
  }
  if (PASOS[paso]?.id==="buscar") {
    return (
      <div className="om-r-buscar">
        <span className="om-r-lupa" aria-hidden="true" />
        <div className="om-r-repos">
          {TONOS.map(([c, f], i) => (
            <div key={c} className="om-r-repo om-r-entra" style={{ animationDelay: `${i * 140}ms` }}><Tienda color={c} fondo={f} /></div>
          ))}
        </div>
        <p className="om-r-rotulo">Buscando proyectos reutilizables</p>
      </div>
    );
  }
  if (PASOS[paso]?.id==="calificar") {
    return (
      <div className="om-r-centro om-r-medir">
        {["Licencia y obligaciones", "Mantenimiento", "Compatibilidad inicial"].map((t, i) => (
          <div key={t} className="om-r-fila om-r-entra" style={{ animationDelay: `${i * 120}ms` }}>
            <span>{t}</span>
            <span className="om-r-medidor"><i style={{ animationDelay: `${i * 300}ms` }} /></span>
          </div>
        ))}
      </div>
    );
  }
  if (PASOS[paso]?.id==="orquestar") return <div className="om-r-centro"><Workflow size={36} aria-hidden="true"/><p className="om-r-rotulo">Preparando la integración y revisando las fuentes</p></div>;
  if (PASOS[paso]?.id==="adaptar") {
    const color = req?.colores?.[0] ?? "#2563eb";
    return (
      <div className="om-r-centro">
        <div className="om-r-antes-despues">
          <Tienda color="#18181b" fondo="#f4f4f5" />
          <span className="om-r-flecha" aria-hidden="true">→</span>
          <div className="om-r-pop" style={{ animationDelay: "500ms" }}><Tienda color={color} fondo="#eef2ff" nombre={req?.nombre_negocio} /></div>
        </div>
        <p className="om-r-rotulo">Adaptando la base y conectando los componentes</p>
      </div>
    );
  }
  return (
    <div className="om-r-centro">
      <ul className="om-r-pruebas">
        {["Instalación aislada", "Construcción", "Pruebas funcionales", "Revisión de resultados"].map((t, i) => (
          <li key={t} style={{ animationDelay: `${i * 0.9}s` }}><i />{t}</li>
        ))}
      </ul>
      <p className="om-r-rotulo">Probándola como lo haría un cliente</p>
    </div>
  );
}

function PresupuestoIA({proyecto,onGuardar}:{proyecto:P;onGuardar:(uso:P["uso"])=>void}){
  const [valor,setValor]=useState(proyecto.uso.tope==null?"":String(proyecto.uso.tope));
  const [ocupado,setOcupado]=useState(false);
  const [mensaje,setMensaje]=useState("");
  const valido=valor===""||(/^[0-9]+$/.test(valor)&&Number.isSafeInteger(Number(valor))&&Number(valor)>0);
  useEffect(()=>setValor(proyecto.uso.tope==null?"":String(proyecto.uso.tope)),[proyecto.id,proyecto.uso.tope]);
  async function guardar(){
    setOcupado(true);setMensaje("");
    try{const uso=await api.presupuesto(proyecto.id,valor===""?null:Number(valor));onGuardar(uso);setMensaje("Presupuesto actualizado.");}
    catch(e){setMensaje((e as Error).message);}
    finally{setOcupado(false);}
  }
  return <details className="om-details" open={proyecto.uso.agotado||undefined}>
    <summary>Consumo de IA y presupuesto opcional</summary>
    <p className="om-nota">{(proyecto.uso.entrada+proyecto.uso.salida).toLocaleString()} tokens registrados · {proyecto.uso.llamadas} llamadas · {proyecto.uso.tope==null?"Sin límite interno":`Presupuesto elegido: ${proyecto.uso.tope.toLocaleString()} tokens`}</p>
    <p className="om-nota">Consumo orientativo; depende de lo que informa el proveedor. El límite de contexto y las cuotas de tu motor siguen aplicándose.</p>
    <label className="om-nota">Presupuesto de tokens (vacío = sin límite interno)
      <input className="w-full rounded-md border p-2" inputMode="numeric" value={valor} onChange={e=>setValor(e.target.value)} disabled={ocupado}/>
    </label>
    <button type="button" className="om-btn-suave" disabled={ocupado||!valido} onClick={()=>void guardar()}>Guardar presupuesto</button>
    {mensaje&&<p role="status" className="om-nota">{mensaje}</p>}
  </details>;
}

function InformeGrill({proyecto}:{proyecto:P}){
  const [ocupado,setOcupado]=useState(false);
  const [error,setError]=useState("");
  async function descargar(){
    setOcupado(true);setError("");
    try{await api.descargarInforme(proyecto.id);}
    catch(e){setError((e as Error).message);}
    finally{setOcupado(false);}
  }
  return <div className="om-orq-box">
    <h3 className="font-semibold">Informe de requisitos · Grill Me</h3>
    <p className="om-nota">{proyecto.requisitos_confirmados?"Confirmado por ti":"Borrador para revisar"} · {Object.keys(proyecto.respuestas_previas??{}).length} respuestas guardadas. Incluye requisitos y conversación original.</p>
    <button type="button" className="om-btn-suave" disabled={ocupado} onClick={()=>void descargar()}>{ocupado?"Descargando…":"Descargar informe"}</button>
    {error&&<p role="alert" className="om-error">{error}</p>}
  </div>;
}

function RetomarEntrevista({ proyecto, alResponder }: { proyecto: P; alResponder: () => void }) {
  const [enviando,setEnviando]=useState(false);
  const [error,setError]=useState("");
  async function retomar(){
    setEnviando(true);setError("");
    try { await api.responder(proyecto.id, {}); alResponder(); }
    catch(e){setError((e as Error).message);setEnviando(false);}
  }
  return <section className="om-panel om-chat">
    <h2>Tu conversación está guardada</h2>
    <p>Retoma desde tus respuestas anteriores. No necesitas empezar otra vez.</p>
    {proyecto.error&&<p className="om-nota">{proyecto.error}</p>}
    {proyecto.uso.agotado&&<p className="om-nota">Amplía o elimina tu presupuesto opcional abajo para retomar.</p>}
    <HistorialEntrevista proyecto={proyecto}/>
    {error && <p role="alert" className="om-error">{error}</p>}
    <button type="button" className="om-chat-send" disabled={enviando||proyecto.uso.agotado} onClick={retomar}>{enviando?"Retomando…":"Retomar entrevista"}</button>
  </section>;
}

function HistorialEntrevista({proyecto}:{proyecto:P}) {
  return <>{(proyecto.preguntas_previas ?? []).filter(q=>q.id in (proyecto.respuestas_previas ?? {})).map(q=>(
    <div className="om-turn" key={"prev-"+q.id}>
      <Message><MessageContent><p className="om-agent-line">{q.pregunta}</p></MessageContent></Message>
      <Message align="end"><MessageContent><Bubble align="end" variant="muted"><BubbleContent>{proyecto.respuestas_previas?.[q.id]}</BubbleContent></Bubble></MessageContent></Message>
    </div>
  ))}</>;
}

function Entrevista({ proyecto, alResponder }: { proyecto: P; alResponder: () => void }) {
  const [resp, setResp] = useState<Record<string, string>>({});
  const [ajustando,setAjustando]=useState(false);
  const [ajuste,setAjuste]=useState("");
  const [enviando, setEnviando] = useState(false);
  const preguntas = proyecto.preguntas ?? [];
  const revision = !!proyecto.revision_requisitos && !!proyecto.requisitos;
  const compatible = proyecto.requisitos?.compatible_mvp !== false;
  const listas = preguntas.every((q) => (resp[q.id] ?? "").trim()) && (!revision || (ajustando ? !!ajuste.trim() : compatible));
  const [error, setError] = useState("");

  async function enviar(e: FormEvent) {
    e.preventDefault();
    setEnviando(true);
    setError("");
    try { await api.responder(proyecto.id, resp, ajustando ? ajuste.trim() : undefined); alResponder(); }
    catch (e) { setError(e instanceof Error ? e.message : "No se pudo enviar. Inténtalo de nuevo."); setEnviando(false); }
  }

  return (
    <form className="om-panel om-chat" onSubmit={enviar}>
      <h2>{revision ? "Confirma lo que acordamos" : "Definamos tu proyecto"}</h2>
      <p className="om-agent-line">{revision ? "Revisa si esto representa lo que quieres construir. Puedes corregirlo las veces que necesites." : "Antes de buscar en GitHub, aclaremos qué necesitas."}</p>
      <div className="om-thread">
        <HistorialEntrevista proyecto={proyecto}/>
        {revision && proyecto.requisitos && <>
          <RequisitosVista r={proyecto.requisitos} abierto/>
          <InformeGrill proyecto={proyecto}/>
          {!compatible && <p className="om-nota" role="status">{proyecto.requisitos.motivo_limite || "El alcance todavía excede las capacidades actuales. Puedes ajustarlo."}</p>}
          {ajustando && <label className="om-agent-line">¿Qué quieres corregir o añadir?
            <textarea className="w-full rounded-md border p-2" rows={3} maxLength={2000} value={ajuste} onChange={e=>setAjuste(e.target.value)}/>
          </label>}
        </>}
        {!revision && !preguntas.length && <p className="om-agent-line">Ya hay información para preparar los requisitos. Revísalos antes de buscar.</p>}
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
                      placeholder={q.ejemplo ? `Por ejemplo: ${q.ejemplo}` : "Tu respuesta…"}
                      maxLength={500}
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
      {error && <p role="alert" className="text-sm text-red-600">{error}</p>}
      <div className="om-acciones">
        {revision && <button type="button" className="om-btn-suave" disabled={enviando} onClick={()=>setAjustando(v=>!v)}>{ajustando?"Cancelar ajuste":"Ajustar requisitos"}</button>}
        <button type="submit" className="om-chat-send" disabled={!listas || enviando || proyecto.uso.agotado}>
          {enviando ? "Enviando…" : revision ? ajustando ? "Enviar ajuste" : "Confirmar y buscar" : preguntas.length ? "Continuar" : "Revisar requisitos"}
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


const PROTECCION_ESTADOS:Record<string,string>={espera:"En espera",analizando:"Analizando",ok:"Sin hallazgos",sin_hallazgos:"Sin hallazgos",con_avisos:"Con advertencias",aviso:"GuardDog recomienda revisar",pendiente:"Requiere revisión",bloqueado:"Bloqueado por seguridad",no_analizado:"No analizado"};
function ProteccionPanel({resumen,compacto=false,interrumpida=false}:{resumen?:ProteccionResumen;compacto?:boolean;interrumpida?:boolean}){
  const filas=resumen?.repositorios??[];
  const completos=filas.filter(r=>r.estado==="sin_hallazgos").length;
  const avisos=filas.filter(r=>r.estado==="con_avisos").length;
  const bloqueados=filas.filter(r=>r.estado==="bloqueado").length;
  const pendientes=filas.filter(r=>r.estado==="pendiente" || interrumpida&&["analizando","espera"].includes(r.estado)).length;
  const final=!!resumen && resumen.estado==="finalizada"&&!interrumpida;
  const titulo="Diagnóstico de seguridad";
  function estado(s:string){return interrumpida && ["espera","analizando"].includes(s)?"pendiente":s;}
  return <section className={"om-orq-box om-proteccion"+(compacto?" is-compacta":"")} aria-label={titulo}>
    <div className="om-proteccion-cabeza"><ShieldCheck size={28} aria-hidden="true"/><div><h2>{titulo}</h2><p className="om-nota">{interrumpida?"La revisión se interrumpió. Los resultados incompletos no se aprueban.":final?"Revisión inicial finalizada. Sin hallazgos no garantiza ausencia de malware.":compacto?"Sin registro de esta revisión. Se comprobará la seguridad antes de construir.":"Analizamos el código antes de recomendarte repositorios."}</p></div></div>
    {resumen && <p role="status" className="om-nota">{completos} sin hallazgos · {avisos} con advertencias · {bloqueados} bloqueados · {pendientes} pendientes · {Math.max(0,resumen.total-filas.length)} fuera de la revisión inicial</p>}
    {final&&!filas.length&&<p className="om-nota">Ningún candidato cumplió los filtros iniciales. No se ejecutaron escáneres.</p>}
    {!compacto&&!resumen&&<p className="om-nota">Preparando la revisión…</p>}
    {filas.map(r=><details key={r.repo} className="om-v2-historia" open={!compacto&&(r.estado==="analizando"||filas.length===1)?true:undefined}>
      <summary><span>{r.repo}</span><span className={"om-proteccion-estado is-"+estado(r.estado)}>{PROTECCION_ESTADOS[estado(r.estado)]??"Pendiente"}</span></summary>
      {r.commit&&<p className="om-nota">Commit: {r.commit.slice(0,12)}</p>}
      {r.detalle&&<p className="om-nota">{r.detalle}</p>}
      <ul className="om-orq-list">{r.controles.map(c=><li key={c.id}><span>{c.nombre}{c.detalle&&<small className="om-proteccion-detalle">{c.detalle}</small>}</span><span className={"om-proteccion-estado is-"+estado(c.estado)}>{PROTECCION_ESTADOS[estado(c.estado)]??"Pendiente"}</span></li>)}</ul>
    </details>)}
    {final&&<p className="om-nota">Consulta el resultado de cada herramienta antes de elegir. Los hallazgos heurísticos o vulnerabilidades no prueban que exista malware. GuardDog informa indicios y recomienda revisar o evitar fuentes, pero no bloquea por sí solo. Los demás controles obligatorios mantienen sus bloqueos.</p>}
  </section>;
}

function Eleccion({ proyecto, alElegir }: { proyecto: P; alElegir: () => void }) {
  const [enviando, setEnviando] = useState("");
  const [error, setError] = useState("");
  const [seleccion,setSeleccion]=useState<string[]>(proyecto.seleccion??[]);
  const todos = proyecto.candidatos ?? [];
  const [vista, setVista] = useState<"sugerencias" | "todos">("sugerencias");
  const sugeridas = todos.filter(c=>c.sugerida && !c.excluido && ["sin_hallazgos","con_avisos"].includes(c.seguridad?.estado??""));
  const visibles = (vista === "sugerencias" ? sugeridas : todos).slice().sort((a,b)=>
    Number(b.repo===proyecto.recomendado && b.sugerida) - Number(a.repo===proyecto.recomendado && a.sugerida) ||
    Number(!!b.sugerida)-Number(!!a.sugerida) || a.puntos*-1+b.puntos);

  async function guardar(repos:string[]) {
    setEnviando("seleccion");setError("");
    try {await api.seleccion(proyecto.id,repos);setSeleccion(repos);}
    catch(e){setError((e as Error).message);}
    finally{setEnviando("");}
  }
  async function continuar(){
    setEnviando("continuar");setError("");
    try{await api.abrirOrquestacion(proyecto.id);alElegir();}
    catch(e){setError((e as Error).message);setEnviando("");}
  }

  return (
    <section className="om-r-elegir">
      <div role="group" aria-label="Filtrar repositorios" className="inline-flex max-w-full items-center rounded-full border bg-muted/40 p-0.5">
        {(["todos","sugerencias"] as const).map(v=><button type="button" key={v} aria-pressed={vista===v}
          onClick={()=>setVista(v)} className={`rounded-full px-3 py-1.5 text-sm transition-colors ${vista===v?"bg-background text-foreground shadow-sm":"text-muted-foreground"}`}>
          {v==="todos"?"Todos":"Sugerencias"} ({v==="todos"?todos.length:sugeridas.length})
        </button>)}
      </div>
      <p className="om-nota">{vista==="sugerencias"
        ?"Bases pertinentes con controles previos completados. Sin hallazgos no significa ausencia de malware."
        :"Todos los resultados, incluidos los que tienen advertencias o bloqueos. Tú eliges qué reutilizar o solicitar para revisión; ninguna elección autoriza instalar código con controles pendientes o riesgos sin resolver."}</p>
      {!visibles.length && <p className="om-nota" role="status">No hay sugerencias con revisión completa. Puedes consultar Todos y revisar los motivos.</p>}
      {proyecto.motivo_calificacion && <details className="om-r-porque"><summary>Conclusiones del Evaluador</summary><p className="om-nota">{proyecto.motivo_calificacion}</p></details>}
      <ul className="om-r-cartas">
        {visibles.map((c, i) => (
          <Carta key={c.repo} c={c} mejor={!!c.sugerida && c.repo===proyecto.recomendado} orden={i} enviando={enviando} elegido={seleccion.includes(c.repo)} alUsar={()=>void guardar(seleccion.includes(c.repo)?seleccion.filter(r=>r!==c.repo):[...seleccion,c.repo])}/>
        ))}
      </ul>
      <div className="om-orq-box">
        <h3>{seleccion.length} {seleccion.length===1?"repositorio seleccionado":"repositorios seleccionados"}</h3>
        <ul className="om-orq-list">{seleccion.map((repo,i)=><li key={repo}><span className="break-all">{repo}</span>{i===0?<small>Base principal</small>:<button type="button" disabled={!!enviando} className="om-btn-suave" onClick={()=>void guardar([repo,...seleccion.filter(r=>r!==repo)])}>Hacer base principal</button>}</li>)}</ul>
        <p className="om-nota">No se instalará nada hasta que revises y confirmes el plan.</p>
        <button type="button" className="om-chat-send" disabled={!seleccion.length||!!enviando} onClick={()=>void continuar()}>Continuar a Orquestación <ArrowUp aria-hidden="true"/></button>
      </div>
      {error && <p className="om-error">{error}</p>}
    </section>
  );
}

function Carta({ c, mejor, orden, enviando, elegido, alUsar }: { c: Candidato; mejor: boolean; orden: number; enviando: string; elegido:boolean; alUsar: () => void }) {
  const libre = c.licencia_veredicto === "aprobada";
  const condiciones = c.criterios.find(k=>k.nombre==="Licencia")?.detalle;
  const corto_ = c.repo.split("/").pop() ?? c.repo;
  const seg = c.seguridad?.estado ?? "pendiente";
  const auth = (s?:string) => s==="indicios"?"Indicios":s==="no_detectado"?"No detectado":"Pendiente";
  return (
    <li className={`om-r-carta om-r-entra ${mejor ? "is-mejor" : ""}`} style={{ animationDelay: `${orden * 90}ms` }}>
      {mejor && <span className="om-r-cinta">Recomendada</span>}
      <div className="om-r-carta-cabeza">
        <div>
          <strong title={c.repo}>{corto_}</strong>
          <a href={c.url} target="_blank" rel="noreferrer">{c.repo.split("/")[0]} · ★ {c.estrellas}</a>
        </div>
        {c.calificacion?.estado==="pendiente"
          ? <span className="om-r-chip is-aviso">Sin calificar</span>
          : <span className="om-r-anillo" title={c.calificacion?"Valoración orientativa de IA":"Puntuación histórica"} style={{ "--p": c.puntos } as CSSProperties}><b>{c.puntos}</b></span>}
      </div>
      <p className="om-r-carta-desc">{corto(c.descripcion || "Sin descripción", 110)}</p>
      <div className="om-r-chips">
        <span className={`om-r-chip ${libre ? "is-ok" : "is-aviso"}`}>{libre ? "Licencia permisiva" : c.licencia_veredicto==="excluida"?"Licencia no admitida":"Con obligaciones"} · {c.licencia}</span>
        <span className="om-r-chip">Último cambio {c.ultimo_cambio}</span>
        <span className="om-r-chip">{c.stack?.length ? c.stack.join(" · ") : c.constructor ?? "Stack no confirmado"}</span>
        {!!c.stack_compatibilidad?.faltantes.length && <span className="om-r-chip is-aviso">Stack pendiente: {c.stack_compatibilidad.faltantes.join(", ")}</span>}
        <span className={`om-r-chip ${seg==="sin_hallazgos"?"is-ok":"is-aviso"}`}>{seg==="sin_hallazgos"?"Sin hallazgos":seg==="bloqueado"?"Riesgo detectado":seg==="con_avisos"?"Advertencia de GuardDog":"Seguridad pendiente"}</span>
        <span className="om-r-chip">SSO: {auth(c.autenticacion?.sso)}</span>
        <span className="om-r-chip">API auth: {auth(c.autenticacion?.api)}</span>
        {c.calificacion?.estado==="evaluada" && <span className="om-r-chip">Valoración IA · {c.calificacion.priorizar?"Prioriza revisar":"No priorizada"}</span>}
        {c.pertinente === false && <span className="om-r-chip is-aviso">Investigador: no clasificada como pertinente</span>}
      </div>

      {condiciones && <p className="om-nota">{condiciones}</p>}
      {c.excluido && <p className="om-nota" role="status">Bloqueada: {c.razon_exclusion ?? "No cumple los controles."}</p>}
      <details className="om-r-porque">
        <summary>Por qué</summary>
        {c.motivo_coincidencia&&<p className="om-nota">{c.motivo_coincidencia}</p>}
        {c.analisis_trasplante&&<p className="om-nota">Trasplante: {c.analisis_trasplante.estado}; {c.analisis_trasplante.archivos??0} archivos rastreados, {c.analisis_trasplante.sin_resolver??0} referencias sin resolver. Evidencia estatica, no garantia funcional.</p>}
        {!!c.capacidades_spari?.length&&<p className="om-nota">Capacidades investigadas: {c.capacidades_spari.join("; ")}</p>}
        {c.calificacion?.estado==="evaluada" && <div>
          <p className="om-nota">Valoración de IA, no certificación de funcionamiento ni seguridad.</p>
          <ul>{([
            ["Cobertura de requisitos", c.calificacion.cobertura],
            ["Calidad y arquitectura", c.calificacion.calidad_arquitectura],
            ["Reutilización", c.calificacion.reutilizacion],
            ["Esfuerzo de adaptación", c.calificacion.esfuerzo_adaptacion],
            ["Compatibilidad", c.calificacion.compatibilidad],
            ["Licencias", c.calificacion.licencias],
            ["Posibles complementos", c.calificacion.complementos?.join(", ")],
          ]).filter(([,v])=>!!v).map(([k,v])=><li key={k}>{k}: {v}</li>)}</ul>
          {!!c.calificacion.decisiones_reuso?.length && <section className="mt-2"><strong>Decisiones de reutilización (SPARI)</strong><ul>{c.calificacion.decisiones_reuso.map(d=><li key={d.capacidad}><strong>{d.decision}</strong> · {d.capacidad}: {d.motivo}{d.repos.length>0&&<small className="block">{d.repos.join(", ")}</small>}{d.estado_fuentes?.some(f=>!["sin_hallazgos","con_avisos"].includes(f.estado))&&<small className="block text-muted-foreground">Propuesta con fuentes pendientes o bloqueadas; no autoriza su uso.</small>}{d.delta_propio&&<small className="block">Código faltante: {d.delta_propio}</small>}{d.referencias.map(ref=>{const e=c.calificacion?.evidencias_reuso?.find(x=>x.id===ref);return e?<a key={ref} className="block" href={`https://github.com/${e.repo}/blob/${e.commit}/${e.ruta.split("/").map(encodeURIComponent).join("/")}#L${e.desde}-L${e.hasta}`} target="_blank" rel="noreferrer">{e.repo}/{e.ruta} · {e.desde}–{e.hasta}</a>:null;})}</li>)}</ul></section>}
        </div>}
        {c.coincidencia_nivel&&<p className="om-nota">{c.evidencia_inspeccion?.length?"Indicios en archivos inspeccionados; no son pruebas de funcionamiento.":c.coincidencia_nivel==="metadatos"?"Coincidencia por metadatos; falta inspección de código.":"No clasificado por la IA."}</p>}
        {!!c.evidencia_inspeccion?.length&&<ul>{c.evidencia_inspeccion.map(e=><li key={e.id}><a href={`https://github.com/${e.repo}/blob/${e.commit}/${e.ruta.split("/").map(encodeURIComponent).join("/")}#L${e.desde}-L${e.hasta}`} target="_blank" rel="noreferrer">{e.ruta} · líneas {e.desde}–{e.hasta}</a></li>)}</ul>}
        <ul>
          {c.criterios.map((k) => <li key={k.nombre} className={k.ok ? "ok" : "mal"}><span>{k.ok ? "✓" : "!"}</span> {k.nombre}: {corto(k.detalle, 120)}</li>)}
          {c.seguridad?.pruebas.map(k=><li key={k.nombre} className={k.estado==="ok"?"ok":k.nombre==="GuardDog"&&k.estado==="aviso"?"":"mal"}>{k.nombre}: {k.detalle}</li>)}
          {!!c.autenticacion?.evidencia_sso.length && <li>Indicios SSO: {c.autenticacion.evidencia_sso.join(", ")}</li>}
          {!!c.autenticacion?.evidencia_api.length && <li>Indicios API auth: {c.autenticacion.evidencia_api.join(", ")}</li>}
          {c.commit && <li>Commit: {c.commit.slice(0,12)}</li>}
        </ul>
      </details>
      <label className="om-orq-check">
        <input type="checkbox" checked={elegido} aria-label={`Seleccionar ${c.repo}`}
          disabled={!!enviando||c.excluido||seg==="bloqueado"} onChange={alUsar}/>
        <span>{c.excluido||seg==="bloqueado"?"No disponible":elegido?"Seleccionado":seg==="sin_hallazgos"||seg==="con_avisos"?"Seleccionar":"Seleccionar para revisión"}</span>
      </label>
    </li>
  );
}

const ICONO = { ok: "✓", aviso: "!", fallo: "✗", omitida: "–" };
const VEREDICTO = { funciona: "Funciona", funciona_con_avisos: "Funciona, con avisos", no_funciona: "Todavía no abre bien" };

function Entrega({ proyecto }: { proyecto: P }) {
  const [ruta,setRuta]=useState("");
  const [avisoCarpeta,setAvisoCarpeta]=useState("");
  const [ocupadoCarpeta,setOcupadoCarpeta]=useState(false);
  const [descargando,setDescargando]=useState(false);
  const [errorDescarga,setErrorDescarga]=useState("");
  async function descargar(){
    setDescargando(true);setErrorDescarga("");
    try{await api.descargarEntrega(proyecto.id);}
    catch(e){setErrorDescarga((e as Error).message);}
    finally{setDescargando(false);}
  }
  const [runtime,setRuntime]=useState<{estado:string;url?:string}|null>(null);
  const [runtimeError,setRuntimeError]=useState("");
  const [runtimeOcupado,setRuntimeOcupado]=useState(false);
  useEffect(()=>{
    if(!proyecto.runtime_version)return;
    let vivo=true;
    setRuntime(null);setRuntimeError("");
    api.runtime(proyecto.id).then(r=>{if(vivo)setRuntime(r);}).catch(e=>{if(vivo)setRuntimeError((e as Error).message);});
    return ()=>{vivo=false;};
  },[proyecto.id,proyecto.runtime_version]);
  async function operarRuntime(iniciar:boolean){
    setRuntimeOcupado(true);setRuntimeError("");
    try{setRuntime(await (iniciar?api.iniciarRuntime(proyecto.id):api.detenerRuntime(proyecto.id)));}
    catch(e){setRuntimeError((e as Error).message);}
    finally{setRuntimeOcupado(false);}
  }
  async function carpeta(accion:"ver"|"abrir"|"copiar"){
    setOcupadoCarpeta(true);setAvisoCarpeta("");
    try{
      const {ruta:real}=await api.carpeta(proyecto.id);
      setRuta(real);
      if(accion==="abrir")await api.abrirCarpeta(proyecto.id);
      if(accion==="copiar"){await navigator.clipboard.writeText(real);setAvisoCarpeta("Ruta copiada.");}
    }catch(e){setAvisoCarpeta((e as Error).message);}
    finally{setOcupadoCarpeta(false);}
  }
  return (
    <section className="om-r-entrega">
      <div className="om-r-entrega-cabeza">
        {proyecto.resultado_funcional==="revision"?<span className="om-nota">Vista previa para revisión</span>:<span className={`om-veredicto ${proyecto.veredicto ?? "no_funciona"}`}>{VEREDICTO[proyecto.veredicto ?? "no_funciona"]}</span>}
        <p className="om-nota">{proyecto.resultado_funcional==="revision"?"Explora la construcción y revisa los requisitos pendientes.":"Explora el resultado y conserva tu código para seguir trabajando con libertad."}</p>
        {runtime?.estado==="activo" && runtime.url
          ? <a className="om-r-usar om-entrega-principal" href={runtime.url} target="_blank" rel="noreferrer">Probar mi aplicación</a>
          : !proyecto.runtime_version && proyecto.vista_previa
            ? <a className="om-r-usar om-entrega-principal" href={api.previaUrl(proyecto.vista_previa)} target="_blank" rel="noreferrer">Probar mi aplicación</a>
            : null}
      </div>
      <InformeEjecucion id={proyecto.id}/>
      {proyecto.entrega && !proyecto.carpeta_disponible && proyecto.resultado_funcional!=="revision" && <div className="om-acciones">
        <button type="button" className="om-btn-suave" disabled={descargando} onClick={()=>void descargar()}>{descargando?"Descargando…":"Descargar código fuente"}</button>
      </div>}
      {proyecto.carpeta_disponible && proyecto.resultado_funcional!=="revision" && <div className="om-orq-box">
        <h3 className="font-semibold">Tu código, en tu equipo</h3>
        <p className="om-nota">La carpeta editable es independiente de la copia de construcción. Puedes continuar con el editor o agente que prefieras.</p>
        <div className="om-acciones">
          <button type="button" className="om-btn-suave" disabled={ocupadoCarpeta} onClick={()=>void carpeta("abrir")}>Abrir carpeta</button>
          <button type="button" className="om-btn-suave" disabled={ocupadoCarpeta} onClick={()=>void carpeta("ver")}>Ver ubicación</button>
          <button type="button" className="om-btn-suave" disabled={ocupadoCarpeta} onClick={()=>void carpeta("copiar")}>Copiar ruta</button>
          {proyecto.entrega && <button type="button" className="om-btn-suave" disabled={descargando} onClick={()=>void descargar()}>{descargando?"Descargando…":"Descargar código fuente"}</button>}
        </div>
        {ruta&&<p className="om-nota break-all"><code>{ruta}</code></p>}
        {avisoCarpeta&&<p className="om-nota" role="status">{avisoCarpeta}</p>}
      </div>}
      {proyecto.runtime_version && <div className="om-orq-box">
        <h3 className="font-semibold">Aplicación local</h3>
        <p className="om-nota">{runtime?.estado==="activo"?"Activa en tu equipo":runtime?.estado==="detenido"?"Detenida; tus datos se conservan.":runtime?"No disponible. Revisa Docker.":"Comprobando el entorno local…"}</p>
        {runtime?.url&&<p className="om-nota break-all"><code>{runtime.url}</code></p>}
        <div className="om-acciones">
          {runtime?.estado==="activo"?<button type="button" className="om-btn-suave" disabled={runtimeOcupado} onClick={()=>void operarRuntime(false)}>Detener aplicación</button>:<button type="button" className="om-btn-suave" disabled={runtimeOcupado||!runtime&&!runtimeError} onClick={()=>void operarRuntime(true)}>Iniciar aplicación</button>}
        </div>
        <p className="om-nota">Enlace local, no público. API de registros sin autenticación: usa solo datos no sensibles.</p>
        {runtimeError&&<p role="alert" className="om-error">{runtimeError}</p>}
      </div>}
      {errorDescarga&&<p role="alert" className="om-error">{errorDescarga}</p>}
      {proyecto.resultado_funcional==="revision" && <p className="om-nota">La construcción abre, pero aún hay requisitos sin comprobar. La entrega definitiva y la publicación no están disponibles.</p>}
      {proyecto.vista_previa
        ? <iframe className="om-r-previa om-r-pop" src={api.previaUrl(proyecto.vista_previa)} title="Vista previa de tu proyecto" sandbox="allow-scripts" />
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
          ? `Usamos ${proyecto.uso.llamadas} pasadas, ${(proyecto.uso.entrada + proyecto.uso.salida).toLocaleString()} tokens registrados${proyecto.uso.tope==null?". Sin límite interno.":` de un presupuesto elegido de ${proyecto.uso.tope.toLocaleString()}.`}`
          : proyecto.proveedor_ia === "prueba" ? "Modo de prueba, sin usar tu cuenta." : "No se registraron llamadas al modelo."}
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

function RequisitosVista({ r, abierto=false }: { r: NonNullable<P["requisitos"]>; abierto?:boolean }) {
  return (
    <details className="om-details" open={abierto || undefined}>
      <summary>Requisitos de tu proyecto</summary>
      <dl className="om-req">
        {r.objetivo && <><dt>Objetivo</dt><dd>{r.objetivo}</dd></>}
        {r.publico && <><dt>Usuarios</dt><dd>{r.publico}</dd></>}
        {r.productos.length > 0 && <><dt>Productos</dt><dd>{r.productos.join(", ")}</dd></>}
        {r.colores.length > 0 && <><dt>Colores</dt><dd>{r.colores.map((c) => <span key={c} className="om-muestras" style={{ background: c }} title={c} />)}</dd></>}
        <dt>Funciones</dt><dd>{r.funcionalidades.join(", ")}</dd>
        {!!r.stack_requerido?.length && <><dt>Stack requerido</dt><dd>{r.stack_requerido.join(", ")}</dd></>}
        {!!r.restricciones?.length && <><dt>Restricciones</dt><dd>{r.restricciones.join("; ")}</dd></>}
        {!!r.criterios_aceptacion?.length && <><dt>Criterios de aceptación</dt><dd>{r.criterios_aceptacion.join("; ")}</dd></>}
        {r.textos.titular_portada && <><dt>Portada</dt><dd>{r.textos.titular_portada} — {r.textos.subtitulo_portada}</dd></>}
        <dt>Fuera de alcance</dt><dd>{r.fuera_de_alcance.join(", ") || "—"}</dd>
      </dl>
    </details>
  );
}
