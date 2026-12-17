import { useEffect, useRef, useState, type CSSProperties, type FormEvent } from "react";
import { createPortal } from "react-dom";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, ArrowRight, ArrowUp, BadgeCheck, Check, ChevronDown, Hand, LoaderCircle, MessageCircle, Paintbrush, Scale, Search, ShieldCheck, Sparkles, Workflow, type LucideIcon } from "lucide-react";
import OrquestacionProyecto from "@/components/OrquestacionProyecto";
import InformeEjecucion from "@/components/InformeEjecucion";
import { OpenMeldMark } from "@/components/OpenMeldMark";
import { Bubble, BubbleContent } from "@/components/ui/bubble";
import { Message, MessageContent } from "@/components/ui/message";
import { Input } from "@/components/ui/input";
import { buttonVariants } from "@/components/ui/button";
import { api, type Candidato, type EventoAgente, type Proyecto as P, type Resultado, type ProteccionResumen, type FuenteRecomendada } from "../api";
import { eligesTecnicoCompletado } from "../lib/estadoEjecucionEliges.mjs";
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
function resumenProteccion(eventos:EventoAgente[], proyecto:P|null):ProteccionResumen|undefined{
  let reevaluando=false;
  for(let i=eventos.length-1;i>=0;i--){
    const e=eventos[i];
    if(e.agente==="Investigador")return undefined;
    if(e.agente==="Evaluador" && e.estado==="trabajando")reevaluando=true;
    const resumen=e.datos?.proteccion as ProteccionResumen|undefined;
    if(e.agente!=="Protección" || !resumen)continue;
    // Un reintento fallido puede dejar intacto el catálogo anterior.
    if(reevaluando && proyecto?.status!=="esperando_aprobacion" && proyecto?.etapa_orquestacion!=="recomendacion")return undefined;
    if(resumen.estado!=="finalizada" || !proyecto?.candidatos?.length)return reevaluando ? undefined : resumen;
    const actuales=new Map(proyecto.candidatos.map(c=>[c.repo,c]));
    if(reevaluando && resumen.total!==actuales.size)return undefined;
    const mismoCommit=resumen.repositorios.every(r=>{
      const c=actuales.get(r.repo);
      return reevaluando ? Boolean(c && c.commit===r.commit) : (!c || !c.commit || !r.commit || c.commit===r.commit);
    });
    if(!mismoCommit)return undefined;
    return {
      ...resumen,
      repositorios:resumen.repositorios.map(r=>{
        const seg=actuales.get(r.repo)?.seguridad;
        if(!seg?.estado)return r;
        const pruebas=seg.pruebas??[];
        return {
          ...r,
          estado:seg.estado,
          controles:pruebas.length ? r.controles.map(ctrl=>{
            const p=pruebas.find(x=>x.nombre===ctrl.nombre);
            return p ? {...ctrl,estado:p.estado,detalle:p.detalle} : ctrl;
          }) : r.controles,
        };
      }),
    };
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
  const [proyectoCargado, setProyecto] = useState<P | null>(null);
  const proyecto = proyectoCargado?.id === id ? proyectoCargado : null;
  const [carga, setCarga] = useState<{id:string; mensaje:string} | null>(null);
  const errorCarga = carga?.id === id ? carga.mensaje : "";
  const [ronda, setRonda] = useState(0);
  const streamActivo=useRef(false);

  useEffect(() => {
    setCarga(null);
    const fuente = api.eventos(id);
    streamActivo.current=true;
    let vigente = true;
    let terminado = false;
    const fallar = (e:unknown) => {
      if (vigente) setCarga({id,mensaje:e instanceof Error ? e.message : "No se pudo consultar el proyecto."});
    };
    const guardar = (p:P,conEventos:boolean) => {
      if (!vigente) return;
      setProyecto(p);setCarga(null);
      if(conEventos)setEventos(p.events);
    };
    const cargar = () => {
      if (terminado) return;
      terminado = true;
      fuente.close();
      streamActivo.current=false;
      void api.proyecto(id).then(p=>guardar(p,true)).catch(fallar);
    };
    setEventos([]);
    // Show the pinned engine/model while the agents are still working.
    void api.proyecto(id).then(p=>{
      if(!vigente||terminado)return;
      if(p.status==="esperando_aprobacion"){
        // La lista y sus diagnósticos deben pertenecer a la misma revisión guardada.
        terminado=true;
        fuente.close();
        streamActivo.current=false;
        guardar(p,true);
      }else guardar(p,false);
    }).catch(e=>{if(!terminado)fallar(e);});
    fuente.onmessage = (m) => {
      if(!vigente||terminado)return;
      try{const evento=JSON.parse(m.data);setEventos(prev=>[...prev,evento]);}
      catch{cargar();}
    };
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
  const status = proyecto?.status ?? (errorCarga ? "error" : "trabajando");
  useEffect(()=>{
    if(!proyecto||status!=="trabajando")return;
    let vigente=true,ocupado=false;
    const reloj=window.setInterval(async()=>{
      if(ocupado||document.visibilityState!=="visible")return;
      ocupado=true;
      try{const p=await api.proyecto(id);if(vigente){setProyecto(p);setCarga(null);if(!streamActivo.current||p.status!=="trabajando")setEventos(p.events);}}catch(e){if(vigente)setCarga({id,mensaje:e instanceof Error?e.message:"No se pudo actualizar el proyecto."});}finally{ocupado=false;}
    },2500);
    return ()=>{vigente=false;window.clearInterval(reloj);};
  },[id,status,proyecto?.etapa_orquestacion,!!proyecto]);
  const activo = status==="trabajando"&&proyecto?.etapa_orquestacion==="recomendacion"?indice("elegir"):status==="trabajando"&&proyecto?.etapa_orquestacion==="plan"?indice("orquestar"):pasoActivo(eventos, status);
  const proteccion=resumenProteccion(eventos,proyecto);
  const enRecomendacion=status==="trabajando" && proyecto?.etapa_orquestacion==="recomendacion";
  const mostrarCobertura=["buscar","calificar","proteger","elegir"].includes(PASOS[activo]?.id) && status!=="entrevista";
  const revisionProteccion=proteccion?.estado==="finalizada" && proteccion.repositorios.length>0 && proteccion.repositorios.every(r=>r.estado==="sin_hallazgos");
  const revisionEvidencias=proyecto?.revision_evidencias;
  const informeRevision=revisionEvidencias?.informe;
  const contraste=informeRevision?.validacion_ia;
  // Distinguish technical completion, historical IA and a current IA result.
  // A historical "revisar" is never a current AI certification.
  const revalidacionTecnicaFinalizada=eligesTecnicoCompletado(revisionEvidencias,status);
  const contrasteHistorico=contraste?.estado==="historica" && contraste?.decision==="revisar";
  const segundaValidacionIAActual=contraste?.estado==="completada" && !!contraste?.fecha && !contrasteHistorico;
  const validacionIAFallida=["error","fallida","interrumpida"].includes(contraste?.estado??"");
  const revisionConPendientes=!!(informeRevision?.cobertura?.pendientes || informeRevision?.cobertura?.bloqueados || informeRevision?.cobertura?.sin_calificar);
  // Las tres etapas técnicas se cierran con el informe persistido y vigente;
  // la validación IA se presenta por separado y nunca condiciona este cierre.
  const cierreEtapasEliges=revalidacionTecnicaFinalizada;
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
  const [panelSeleccion,setPanelSeleccion]=useState<HTMLDivElement|null>(null);
  const [operandoEleccion,setOperandoEleccion]=useState(false);
  async function reintentar(){
    if(reintentando)return;
    setReintentando(true);setErrorProteccion("");
    try{await api.reintentarProteccion(id);seguir();}
    catch(e){setErrorProteccion((e as Error).message);}
    finally{setReintentando(false);}
  }
  async function alternativas(orientacion=""){
    setReintentando(true);setErrorProteccion("");
    try{await api.buscarAlternativas(id,orientacion);seguir();}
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

        <h1>{enRecomendacion?"La IA está preparando tus opciones":!proyecto && errorCarga ? "No pudimos abrir tu proyecto" : status==="listo" && (proyecto?.resultado_funcional==="revision" || proyecto?.aceptacion?.some(c=>c.estado==="pendiente_revision")) ? "Tu construcción está lista para revisar" : TITULOS[status] ?? "Tu proyecto"}</h1>

        {errorCarga && <section className="om-orq-box" role="alert">
          <p className="om-error">{proyecto ? "No se pudo actualizar el proyecto. " : ""}{errorCarga}</p>
          {proyecto && <p className="om-nota">Mostramos el último estado conocido.</p>}
          <button type="button" className="om-btn-suave" onClick={()=>setRonda(r=>r+1)}>Reintentar conexión</button>
        </section>}
        {(!errorCarga || proyecto) && <>
        <div className="om-r-track" role="group" aria-label="Pasos de tu proyecto" style={{ "--om-r-fill": String(llenado) } as CSSProperties}>
          <span className="om-r-rail" aria-hidden="true" />
          <span className="om-r-bar" aria-hidden="true" />
          <ol>
            {PASOS.map((paso, i) => {
              let est: PasoEstado = status==="listo" && proyecto?.resultado_funcional==="revision" && paso.id==="probar" ? "tuyo" : estadoPaso(i, activo, status);
              if(paso.id==="proteger" && est==="listo" && !revisionProteccion)est="revision";
              if(paso.id==="calificar" && est==="listo" && (proyecto?.dictamen_evidencias?.sin_calificar??0)>0)est="revision";
              const Icono = paso.icono;
              return (
                <li key={paso.id} className={`om-r-paso is-${est}`} aria-current={est === "activo" || est === "tuyo" ? "step" : undefined}>
                  <span className="om-r-nodo">
                    {est === "listo" ? <Check className="om-r-check" strokeWidth={2.6} aria-hidden="true" /> : <Icono strokeWidth={2} aria-hidden="true" />}
                  </span>
                  <span className="om-r-nombre">{paso.etiqueta}</span>
                  <span className="om-r-detalle">{paso.id==="proteger" && est==="revision" ? (proteccion?(proteccion.repositorios.length?"Revisión con avisos, pendientes o bloqueos":"Sin fuentes diagnosticadas"):"Sin registro de esta revisión") : est === "tuyo" ? (status==="listo"?"Por revisar":"Te toca") : est === "activo" ? (enRecomendacion?"Revisión en curso":paso.id==="proteger"?paso.detalle:"Ahora") : est === "error" ? "Se detuvo" : paso.detalle}</span>
                </li>
              );
            })}
          </ol>
        </div>

        {enRecomendacion ? <RevisionActual proyecto={proyecto} eventos={eventos} resumen={proteccion}/> :
        <div className={`om-r-escena ${status==="listo"?"is-final":status==="esperando_aprobacion"?"is-elegir":""}`}>
          <div key={`${status}-${activo}`} className="om-r-lienzo">
            {proyecto?.status === "entrevista" && <Entrevista key={"ronda-" + (proyecto.ronda ?? 1)} proyecto={proyecto} alResponder={seguir} />}
            {proyecto?.status === "esperando_aprobacion" && <>
              <ProteccionPanel resumen={proteccion} compacto>
                <section className="om-contraste" aria-label="Informe de revisión de evidencias">
                  {contraste ? <details>
                    <summary>{contraste.estado==="historica"?"La IA pidi\u00f3 revisar estos puntos (contraste hist\u00f3rico)":contraste.estado==="error"?"La IA no pudo validar el informe":contraste.estado==="en_curso"?"Validando el informe\u2026":contraste.decision==="continuar"?"La IA coincide con el informe":"La IA pide revisar estos puntos"}</summary>
                    <p>{contraste.motivo}</p>
                    {contraste.estado==="historica"&&<p>Este dictamen pertenece al informe anterior. No se repiti\u00f3 la llamada de IA y no constituye una aprobaci\u00f3n de la revisi\u00f3n actual.</p>}
                    {!!contraste.fuentes.length&&<p>{contraste.fuentes.join(" · ")}</p>}
                  </details>:proyecto.proteccion_reintento&&<div className="om-contraste-accion">
                    <button type="button" className={buttonVariants({variant:"outline"})} disabled={reintentando||operandoEleccion||(revisionEvidencias?.estado!=="interrumpida"&&proyecto.uso.agotado)} onClick={()=>void reintentar()}>
                      {revisionEvidencias?.estado==="interrumpida"?<><ShieldCheck size={16} aria-hidden="true"/>{reintentando?"Retomando…":"Retomar revisión técnica"}</>:<><Sparkles size={16} aria-hidden="true"/>{reintentando?"Validando…":"Validar informe con IA"}</>}
                    </button>
                    <p>{revisionEvidencias?.estado==="interrumpida"?"Continúa desde los controles ya guardados sin consumir tokens de IA.":proyecto.uso.agotado?"Ajusta el presupuesto de IA para validar.":"Opcional. La IA comprueba el informe una sola vez e indica qué corregir. Consume tokens."}</p>
                  </div>}
                  {informeRevision&&<details>
                    <summary>Informe del Verificador</summary>
                    <strong>{informeRevision.veredicto}</strong>
                    <p>{informeRevision.conclusion}</p>
                    {revisionEvidencias?.tipo!=="historico"&&<p>{informeRevision.consumo.tokens.toLocaleString("es-CO")} tokens en esta revisión</p>}
                  </details>}
                  {revisionEvidencias?.estado==="desactualizada"&&<p className="om-contraste-aviso">Informe anterior. Cambiaron los datos o venció la revisión.</p>}
                  {proyecto.revalidacion_selectiva_disponible&&<div className="om-contraste-accion">
                    <button type="button" className={buttonVariants({variant:"outline"})} disabled={reintentando||operandoEleccion} onClick={()=>void reintentar()}>
                      <ShieldCheck size={16} aria-hidden="true"/>{reintentando?"Actualizando…":"Actualizar revisión técnica"}
                    </button>
                    <p>Revalida solo los controles pendientes o vencidos y conserva el contraste histórico sin consumir tokens de IA.</p>
                  </div>}
                </section>
              </ProteccionPanel>

              {errorProteccion&&<p role="alert" className="om-error">{errorProteccion}</p>}
              <Eleccion panel={panelSeleccion} proyecto={proyecto} alElegir={seguir} alAlternativas={(orientacion)=>void alternativas(orientacion)} buscando={reintentando} alOcupar={setOperandoEleccion}/>
            </>}
            {proyecto?.status === "orquestacion" && <>
              {!proyecto.plan_integracion?.aprobado && !!proyecto.plan_integracion?.bloqueos.length && proyecto.requisitos_confirmados && <button type="button" className="om-btn-suave mb-3" disabled={reintentando||proyecto.uso.agotado} onClick={()=>void alternativas()}>Buscar alternativas</button>}
              {errorProteccion&&<p role="alert" className="om-error">{errorProteccion}</p>}
              <OrquestacionProyecto proyecto={proyecto} alCambiar={seguir}/>
            </>}

            {proyecto?.status === "listo" && <Entrega proyecto={proyecto} />}
            {status === "trabajando" && proyecto?.etapa_orquestacion!=="recomendacion" && <>{PASOS[activo]?.id==="proteger"?<ProteccionPanel resumen={proteccion}/>:<EscenaTrabajo paso={activo} proyecto={proyecto} />}{proyecto?.etapa_orquestacion==="construccion" && <ControlConstruccion proyecto={proyecto} alCambiar={seguir}/>}</>}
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
            {proyecto && (status==="error"||status==="pausado"||status==="esperando_aprobacion"||status==="orquestacion"||(status==="trabajando"&&proyecto.requisitos_confirmados))&&<InformeEjecucion id={proyecto.id} parcial/>}
          </div>

          <aside className="om-r-voz" aria-live="polite">
            {status==="esperando_aprobacion"&&<div ref={setPanelSeleccion} className="om-destino-seleccion"/>}
            {status!=="esperando_aprobacion"&&<div className="om-r-quien">
              <Avatar paso={voz.paso} />
              <div><strong>{voz.paso.quien}</strong><span>{voz.paso.etiqueta}</span></div>
            </div>}
            {mostrarCobertura && <CoberturaCatalogo eventos={eventos} proyecto={proyecto} resumen={proteccion} cierreEtapasEliges={cierreEtapasEliges} revisionEvidencias={revisionEvidencias}/>}
            {status!=="esperando_aprobacion"&&<Escribe texto={voz.texto} />}
            {!mostrarCobertura && cifras(eventos, proyecto).some((c) => c.valor !== null) && <div className="om-r-cifras">
              {cifras(eventos, proyecto).map((c) => (
                <div key={c.texto} className="om-r-cifra">
                  <strong>{c.valor === null ? "—" : <Cuenta a={c.valor} />}{"total" in c && c.total ? <small> de {c.total}</small> : null}</strong>
                  <span>{c.texto}</span>
                </div>
              ))}
            </div>}
            {status === "trabajando" && <p className="om-espera">Puedes dejar esta ventana abierta.</p>}
          </aside>
        </div>}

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


type AvanceIA = {
  titulo:string; detalle:string; hora?:string;
  progreso?:{ nombre:string; completos:number; total:number; texto:string };
};
function progresoRecomendacion(eventos:EventoAgente[],proyecto:P):AvanceIA{
  const preparando={titulo:"Preparando la comparación",detalle:"La IA reunirá las notas y los diagnósticos para compararlos con tus requisitos."};
  // El historial guardado puede ir por delante de los eventos al reconectar.
  const historial=proyecto.events.length>eventos.length?proyecto.events:eventos;
  for(let i=historial.length-1;i>=0;i--){
    const e=historial[i];
    if(e.estado==="esperando"||e.estado==="error"||e.agente==="Protección")break;
    const d=e.datos?.recomendacion_progreso as {fase?:string;pagina:number;total:number;completados?:number;detalle:string}|undefined;
    if(!d)continue;
    const hora=e.t;
    if(d.fase==="exploracion"){
      // Esta versión del servidor transmite la posición y el repo en el detalle.
      const ronda=d.detalle.match(/^Calificando repositorios · (\d+) de (\d+) · (.+)$/);
      if(!ronda)return {titulo:"Revisando repositorios",detalle:d.detalle,hora};
      const [,posicion,cantidad,repo]=ronda;
      const total=Number(cantidad);
      // El evento marca el inicio de la revisión. Solo los resultados guardados cuentan.
      const completos=proyecto.resultado_ampliacion?.revisados.length??0;
      if(completos>=total)return {...preparando,hora};
      return {titulo:`Calificando el repositorio ${posicion} de ${total}`,detalle:repo,hora,
        progreso:{nombre:"Revisión actual",completos,total,texto:`${completos} de ${total} revisados en esta ronda`}};
    }
    if(d.fase==="lista")return {titulo:"Recomendación lista",detalle:"Abriendo la lista de repositorios…",hora};
    if(d.fase==="validacion"||d.fase==="correccion"){
      return {titulo:d.fase==="validacion"?"Comprobando la recomendación":"Ajustando la recomendación",detalle:d.detalle,hora};
    }
    if(!d.pagina)return {...preparando,hora};
    const completos=d.completados??d.pagina-1;
    const calificados=proyecto.resultado_ampliacion?.revisados.length&&!proyecto.calificaciones_pendientes?.length;
    return {titulo:"Comparando los repositorios",hora,
      detalle:(calificados?"La IA terminó de calificar. ":"")+(d.total>1
        ?"Ahora lee las fichas por partes para decidir qué repositorios conviene combinar."
        :"Está revisando qué aporta cada opción y cómo encaja con tus requisitos."),
      progreso:d.total>1?{nombre:"Lectura del catálogo",completos,total:d.total,
        texto:`${completos} de ${d.total} partes leídas`}:undefined};
  }
  return preparando;
}

function RevisionActual({eventos,proyecto,resumen}:{eventos:EventoAgente[];proyecto:P;resumen?:ProteccionResumen}){
  const {titulo,detalle,progreso,hora}=progresoRecomendacion(eventos,proyecto);
  const pct=progreso?Math.floor(100*progreso.completos/progreso.total):0;
  const fecha=hora?new Date(hora):null;
  const total=proyecto.candidatos?.length;
  return <section className="om-revision-actual" aria-label="Recomendación en curso">
    <div className="om-revision-foco">
      <div role="status" aria-atomic="true">
        <h2><LoaderCircle className="om-r-giro" size={22} aria-hidden="true"/>{titulo}</h2>
        <p>{detalle}</p>
        {progreso&&<>
          <div className="om-r-progreso-barra" role="progressbar" aria-label={progreso.nombre} aria-valuenow={pct} aria-valuetext={progreso.texto}>
            <span style={{width:pct+"%"}}/>
          </div>
          <p className="om-revision-cuenta">{progreso.texto}</p>
        </>}
        {fecha&&Number.isFinite(fecha.getTime())&&<small>Última actividad registrada a las <time dateTime={hora}>{fecha.toLocaleTimeString("es-CO",{hour:"2-digit",minute:"2-digit",second:"2-digit"})}</time></small>}
      </div>
      <div className="om-revision-siguiente">
        <h3>Por ahora, solo espera</h3>
        <p>La lista aparecerá aquí automáticamente. Podrás elegir una base y sus complementos antes de pasar a Orquestación.</p>
      </div>
    </div>
    <details>
      <summary>Totales y diagnósticos del proyecto{total?` (${total} repositorios)`:""}</summary>
      <div className="om-revision-total">
        <CoberturaCatalogo eventos={eventos} proyecto={proyecto} resumen={resumen}/>
        <ProteccionPanel resumen={resumen} compacto/>
      </div>
      {proyecto.requisitos_confirmados&&<InformeEjecucion id={proyecto.id} parcial/>}
    </details>
  </section>;
}

const PROTECCION_ESTADOS:Record<string,string>={espera:"En espera",analizando:"Analizando",ok:"Sin hallazgos",sin_hallazgos:"Sin hallazgos",con_avisos:"Con advertencias",aviso:"Con advertencias",pendiente:"Requiere revisión",bloqueado:"Bloqueado por seguridad",no_analizado:"No analizado"};
function CoberturaCatalogo({eventos,proyecto,resumen,cierreEtapasEliges=false,revisionEvidencias}:{eventos:EventoAgente[];proyecto:P|null;resumen?:ProteccionResumen;cierreEtapasEliges?:boolean;revisionEvidencias?:P["revision_evidencias"]}){
  // Los reintentos conservan el historial. Solo cuenta la búsqueda actual.
  const recientes=[...eventos].reverse();
  const fin=recientes.findIndex(e=>e.agente==="Investigador");
  const busqueda=recientes[fin];
  const stats=busqueda?.datos?.investigacion as {total?:number;consultas?:number}|undefined;
  const buscando=busqueda?.estado==="trabajando" && !resumen;
  const candidatos=proyecto?.candidatos??[];
  const informe=revisionEvidencias?.informe;
  const contraste=informe?.validacion_ia;
  const revalidacionTecnicaFinalizada=cierreEtapasEliges;
  const contrasteHistorico=contraste?.estado==="historica" && contraste?.decision==="revisar";
  const segundaValidacionIAActual=contraste?.estado==="completada" && !!contraste?.fecha && !contrasteHistorico;
  const validacionIAFallida=["error","fallida","interrumpida"].includes(contraste?.estado??"");
  const revisionConPendientes=!!(informe?.cobertura?.pendientes || informe?.cobertura?.bloqueados || informe?.cobertura?.sin_calificar);
  const total=proyecto?.dictamen_evidencias?.total ?? resumen?.total ?? stats?.total ?? numero(eventos,"Investigador",/(\d+)\s+proyectos?/i) ?? candidatos.length;
  const intentos=stats?.consultas ?? numero(eventos,"Investigador",/(\d+)\s+(?:intentos de búsqueda|búsquedas?)/i);
  const avance=recientes.slice(0,fin<0?undefined:fin).find(e=>
    e.agente==="Evaluador" && Number(e.mensaje.match(/^\d+ candidatos calificados de (\d+)/)?.[1])===total
  );
  const guardados=candidatos.filter(c=>puntosIA(c)!==null).length;
  const enCurso=proyecto?.etapa_orquestacion==="proteccion" || !candidatos.length;
  const registro=proyecto?.dictamen_evidencias?.total===total?proyecto.dictamen_evidencias:undefined;
  const calificados=registro?registro.calificados:enCurso && avance ? parseInt(avance.mensaje,10) : guardados;
  const filas=resumen?.repositorios??[];
  const pendientesRonda=filas.filter(r=>r.estado==="pendiente").length;
  const concluyentesRonda=filas.filter(r=>["sin_hallazgos","con_avisos","bloqueado"].includes(r.estado)).length;
  const pendientes=registro?registro.pendientes:pendientesRonda;
  const concluyentes=registro?registro.concluyentes:concluyentesRonda;
  const bloqueados=registro?registro.bloqueados:filas.filter(r=>r.estado==="bloqueado").length;
  const procesados=concluyentesRonda+pendientesRonda;
  const actual=filas.find(r=>r.estado==="analizando");
  function fila(nombre:string,n:number,detalle:string){
    // El cierre del proceso y la cobertura son métricas distintas: nunca inflar la barra.
    const etapaCerrada=revalidacionTecnicaFinalizada;
    const pct=total ? Math.min(100,Math.round(100*n/total)) : 0;
    const estadoEtapa=etapaCerrada?"COMPLETADA · ":"";
    return <div className="om-r-progreso-wrap">
      <div className="om-cobertura-titulo"><strong>{nombre}</strong><span>{`${estadoEtapa}${n} de ${total} \u00b7 ${pct}%`}</span></div>
      <div className="om-r-progreso-barra" data-pendiente={nombre.startsWith("Verificaci")&&pendientes>0} role="progressbar" aria-label={nombre} aria-valuenow={pct} aria-valuetext={`${estadoEtapa}${n} de ${total} \u00b7 ${detalle}`}>
        <span style={{width:`${pct}%`}}/>
      </div>
      <span className="om-r-progreso-meta">{detalle}</span>
    </div>;
  }
  const encontrados=`Proyectos encontrados${intentos==null?"":` · ${intentos} intentos de búsqueda`}`;
  return <section className="om-cobertura" aria-label="Cobertura del catálogo">
    {buscando || !total ? <div><strong>Investigación · {total} encontrados</strong><div className="om-r-progreso-meta">{encontrados}</div></div> : <>
      {fila("Investigación",total,encontrados)}
      {fila("Calificación",calificados,`${total-calificados} sin calificar`)}
      {fila("Verificación",concluyentes,resumen
        ? `${concluyentes} ${concluyentes===1?"concluyente":"concluyentes"} \u00b7 ${pendientes} ${pendientes===1?"pendiente":"pendientes"}${bloqueados>0?` \u00b7 ${bloqueados} ${bloqueados===1?"bloqueado":"bloqueados"}`:""}${total>filas.length?` \u00b7 ${total-filas.length} fuera de la revisi\u00f3n`:""}`
        : proyecto?.status==="trabajando"?"Aún sin resultados":"Sin registro de esta revisión")}
      {revalidacionTecnicaFinalizada && <p className="om-r-progreso-meta" role="status">Revalidación técnica finalizada{revisionConPendientes?"; quedan pendientes o bloqueos visibles.":"."}</p>}
      {contrasteHistorico && <p className="om-r-progreso-meta">Contraste IA histórico: {contraste?.decision}. No certifica una segunda validación actual.</p>}
      {segundaValidacionIAActual && <p className="om-r-progreso-meta">Segunda validación IA actual completada.</p>}
      {cierreEtapasEliges && <p className="om-r-progreso-meta" role="status">Investigación, Calificación y Verificación: ejecución técnica completada; los porcentajes y resultados permanecen independientes.</p>}
      {validacionIAFallida && <p className="om-r-progreso-meta" role="alert">Validación IA fallida; la revalidación técnica se muestra por separado.</p>}
      {contraste?.estado==="no_ejecutada" && <p className="om-r-progreso-meta">Segunda validación IA no ejecutada.</p>}
      {(informe?.cobertura_por_control || proyecto?.dictamen_evidencias?.cobertura_por_control) && <div className="om-r-progreso-meta" aria-label="Cobertura independiente por control">
        <strong>Cobertura por control</strong>
        {Object.entries(informe?.cobertura_por_control || proyecto?.dictamen_evidencias?.cobertura_por_control || {}).map(([control,m])=><div key={control}>
          {control}: {m.vigente} vigentes · {m.pendiente} pendientes · {m.vencido} vencidos · {m.bloqueado} bloqueados · {m.no_ejecutado} no ejecutados
        </div>)}
      </div>}
      {resumen?.estado==="analizando" && <div className="om-r-progreso-meta">
        {procesados} de {filas.length} procesados en esta ronda
        {actual && proyecto?.status==="trabajando" && <div>En análisis · {actual.repo}</div>}
      </div>}
    </>}
  </section>;
}

function ProteccionPanel({resumen,compacto=false,interrumpida=false,children}:{children?:React.ReactNode;resumen?:ProteccionResumen;compacto?:boolean;interrumpida?:boolean}){
  const [expandido,setExpandido]=useState(false);
  const filas=resumen?.repositorios??[];
  const completos=filas.filter(r=>r.estado==="sin_hallazgos").length;
  const avisos=filas.filter(r=>r.estado==="con_avisos").length;
  const bloqueados=filas.filter(r=>r.estado==="bloqueado").length;
  const pendientes=filas.filter(r=>r.estado==="pendiente" || interrumpida&&["analizando","espera"].includes(r.estado)).length;
  const final=!!resumen && resumen.estado==="finalizada"&&!interrumpida;
  const ordenadas=final||interrumpida?filas:[...filas].sort((a,b)=>Number(b.estado==="analizando")-Number(a.estado==="analizando"));
  const titulo="Diagnóstico de seguridad";
  function estado(s:string){return interrumpida && ["espera","analizando"].includes(s)?"pendiente":s;}
  return <section className={"om-orq-box om-proteccion"+(compacto?" is-compacta":"")} aria-label={titulo}>
    <div className="om-proteccion-cabeza"><ShieldCheck size={28} aria-hidden="true"/><div><h2>{titulo}</h2><p className="om-nota">{interrumpida?"La revisión se interrumpió. Los resultados incompletos no se aprueban.":final?compacto?"":"Revisión inicial finalizada. Sin hallazgos no garantiza ausencia de malware.":compacto?"Sin registro de esta revisión. Se comprobará la seguridad antes de construir.":"Analizamos el código antes de recomendarte repositorios."}</p></div></div>
    {resumen && <p role="status" className="om-nota">{!final&&!interrumpida&&<>{filas.filter(r=>r.estado==="analizando").length} en análisis · {filas.filter(r=>r.estado==="espera").length} en espera · </>}{completos} sin hallazgos · {avisos} con advertencias · {bloqueados} {bloqueados===1?"bloqueado":"bloqueados"} · {pendientes} {pendientes===1?"pendiente":"pendientes"}{resumen.total>filas.length&&` · ${resumen.total-filas.length} fuera de la revisión inicial`}</p>}
    {final&&!filas.length&&<p className="om-nota">No se diagnosticaron fuentes en esta revisión. Si hay una evaluación guardada pendiente, puedes ejecutar el diagnóstico sin repetir la investigación.</p>}
    {!compacto&&!resumen&&<p className="om-nota">Preparando la revisión…</p>}
    {compacto&&filas.length>0&&<button type="button" className="om-ver-informe" aria-expanded={expandido} onClick={()=>setExpandido(v=>!v)}>{expandido?"Ocultar diagnósticos":`Ver diagnósticos (${filas.length})`}</button>}
    {(!compacto||expandido)&&ordenadas.map(r=><details key={r.repo} className="om-v2-historia" open={!compacto&&(r.estado==="analizando"||filas.length===1)?true:undefined}>
      <summary><span>{r.repo}</span><span className={"om-proteccion-estado is-"+estado(r.estado)}>{PROTECCION_ESTADOS[estado(r.estado)]??"Pendiente"}</span></summary>
      {r.commit&&<p className="om-nota">Commit: {r.commit.slice(0,12)}</p>}
      {r.detalle&&<p className="om-nota">{r.detalle}</p>}
      <ul className="om-orq-list">{r.controles.map(c=><li key={c.id}><span>{c.nombre}{c.detalle&&<small className="om-proteccion-detalle">{c.detalle}</small>}</span><span className={"om-proteccion-estado is-"+estado(c.estado)}>{c.id==="guarddog"&&estado(c.estado)==="aviso"?"GuardDog recomienda revisar":PROTECCION_ESTADOS[estado(c.estado)]??"Pendiente"}</span></li>)}</ul>
    </details>)}
    {final&&(!compacto||expandido)&&<p className="om-nota">Consulta el resultado de cada herramienta antes de elegir. Los hallazgos heurísticos o vulnerabilidades no prueban que exista malware. GuardDog informa indicios y recomienda revisar o evitar fuentes, pero no bloquea por sí solo. Los demás controles obligatorios mantienen sus bloqueos.</p>}
    {children}
  </section>;
}

function avisoParaPlan(c:Candidato){
  if(c.licencia_veredicto==="excluida")return "Puedes elegirlo para revisión. Su licencia impide reutilizar el código automáticamente.";
  if(c.seguridad?.estado==="bloqueado")return "Puedes seleccionarlo para analizarlo. No se autoriza su reutilización o instalación hasta resolver los hallazgos.";
  if(!c.seguridad||c.seguridad.estado==="pendiente")return "Falta un diagnóstico de seguridad concluyente.";
  if(c.stack_compatibilidad?.estado==="incompatible")return "La tecnología puede requerir adaptación.";
  if(puntosIA(c)===null)return "Sin calificación de la IA.";
  return "";
}

function puntosIA(c:Candidato){
  if(c.calificacion?.estado!=="evaluada")return null;
  const puntos=c.calificacion.puntos;
  return typeof puntos==="number"&&Number.isInteger(puntos)&&puntos>=0&&puntos<=100?puntos:null;
}

function Eleccion({ panel, proyecto, alElegir, alAlternativas, buscando, alOcupar }: { panel:HTMLDivElement|null; proyecto: P; alElegir: () => void; alAlternativas:(orientacion:string)=>void; buscando:boolean; alOcupar:(ocupado:boolean)=>void }) {
  const [enviando, setEnviando] = useState("");
  const [error, setError] = useState("");
  const [guardados,setSeleccion]=useState<string[]>(proyecto.seleccion??[]);
  const [listaAbierta,setListaAbierta]=useState(false);
  const todos = proyecto.candidatos ?? [];
  const [diagnosticoRepo,setDiagnosticoRepo]=useState<string|null>(null);
  const [tipoInforme,setTipoInforme]=useState<"seguridad"|"tecnica">("seguridad");
  function abrirInforme(repo:string,tipo:"seguridad"|"tecnica"){setTipoInforme(tipo);setDiagnosticoRepo(repo);}
  const dialogoDiagnostico=useRef<HTMLDialogElement>(null);
  const diagnostico=todos.find(c=>c.repo===diagnosticoRepo);
  useEffect(()=>{
    if(diagnosticoRepo && dialogoDiagnostico.current && !dialogoDiagnostico.current.open)dialogoDiagnostico.current.showModal();
  },[diagnosticoRepo]);
  const ocupado=!!enviando||buscando;
  useEffect(()=>{
    alOcupar(!!enviando);
    return ()=>alOcupar(false);
  },[enviando,alOcupar]);
  const recomendacion=proyecto.recomendacion_ia;
  const fuentes=recomendacion?.estado==="lista"&&recomendacion.origen==="ia"&&recomendacion.base
    ? [recomendacion.base,...(recomendacion.complementos??[])]:[];
  const donantes=new Set(proyecto.solo_complementos??[]);
  const pendientes=new Set(proyecto.calificaciones_pendientes??[]);
  const propuestas=new Map(fuentes.map((f,orden)=>[f.repo,{aporte:f,orden}]));
  const senaladas=proyecto.revision_evidencias?.informe?.validacion_ia;
  const filas=todos.map(c=>{
    const bloqueo=c.bloqueo_seleccion||"";
    const propuesta=!bloqueo?propuestas.get(c.repo):undefined;
    const aporte=propuesta?.aporte;
    const orden=propuesta?.orden??(fuentes.length+(!bloqueo?0:pendientes.has(c.repo)?1:2));
    const descarte=recomendacion?.descartes?.find(x=>x.repo===c.repo)?.motivo;
    const analisis=proyecto.resultado_ampliacion?.revisados.find(x=>x.repo===c.repo)?.motivo;
    const motivo=aporte?.aporte||descarte||c.calificacion?.reutilizacion||c.calificacion?.cobertura||analisis;
    return {c,bloqueo,aporte,orden,motivo};
  }).sort((a,b)=>a.orden-b.orden);
  const aptos=filas.filter(x=>!x.bloqueo);
  const bloqueados=filas.filter(x=>!!x.bloqueo);
  const diagnosticosPendientes=filas.filter(({c})=>!c.seguridad||["pendiente","no_analizado","espera","analizando"].includes(c.seguridad.estado)).length;
  const porTipoBloqueo={
    malware:bloqueados.filter(x=>/openssf|malicious package|paquete malicioso/i.test(x.bloqueo)),
    virus:bloqueados.filter(x=>/antivirus|virus confirmado/i.test(x.bloqueo)),
    redireccion:bloqueados.filter(x=>/enlace|redirecci|direcci.n de la fuente/i.test(x.bloqueo)),
  };
  const seleccion=guardados.filter(repo=>aptos.some(x=>x.c.repo===repo));
  const inactivos=guardados.filter(repo=>!seleccion.includes(repo));
  const seleccionValida=seleccion.length>0&&!inactivos.length;
  const recomendados=filas.filter(x=>x.aporte).length;
  const puedeCalificarPendientes=pendientes.size>0&&Boolean(proyecto.ampliacion_disponible)&&!proyecto.uso.agotado;
  const puedeCompararIA=!puedeCalificarPendientes&&Boolean(proyecto.puede_generar_recomendacion)&&!proyecto.uso.agotado;

  async function guardar(repos:string[]) {
    setEnviando("seleccion");setError("");
    try {
      await api.seleccion(proyecto.id,repos);
      setSeleccion(repos);
      if(!repos.length)setListaAbierta(false);
    }
    catch(e){setError((e as Error).message);}
    finally{setEnviando("");}
  }
  async function calificarPendientes(){
    if(ocupado||!pendientes.size)return;
    setEnviando("calificar");setError("");
    try{
      await api.calificarPendientes(proyecto.id);
      alElegir();
    }catch(e){setError((e as Error).message);}
    finally{setEnviando("");}
  }
  async function compararConIA(){
    if(ocupado||!proyecto.puede_generar_recomendacion)return;
    setEnviando("recomendar");setError("");
    try{
      await api.recomendar(proyecto.id,true);
      alElegir();
    }catch(e){setError((e as Error).message);}
    finally{setEnviando("");}
  }
  async function continuar(){
    if(ocupado||!seleccionValida)return;
    setEnviando("continuar");setError("");
    try{
      await api.abrirOrquestacion(proyecto.id);
      alElegir();
    }
    catch(e){setError((e as Error).message);setEnviando("");}
  }

  return (
    <section className="om-r-elegir" aria-busy={ocupado}>
        <header className="om-elegir-titulo">
          <h2>{recomendados?"Elige una base y sus complementos":"Repositorios"}</h2>
          <p>{aptos.length} de {todos.length} disponibles para elegir {recomendados>0&&<>· {recomendados} {recomendados===1?"recomendado":"recomendados"} por la IA</>}</p>
          <p>Marca los repositorios que quieras revisar en Orquestación. Antes de usar su código se comprobarán los permisos y la seguridad.</p>
          {recomendacion?.estado==="alternativas"&&<p>{recomendacion.motivo}</p>}
          {recomendacion?.estado==="error"&&<p>La IA no pudo completar la comparación. Puedes elegir según los diagnósticos disponibles.</p>}
          {recomendacion?.estado==="desactualizada"&&<p>Cambiaron los datos. La recomendación anterior ya no se aplica.</p>}
        </header>
        {panel&&createPortal(
          <section className="om-seleccion-actual" aria-label="Tu selección" data-abierta={listaAbierta} data-vacia={!seleccion.length&&!error&&!inactivos.length&&!puedeCalificarPendientes&&!puedeCompararIA}>
            <h2>Tu selección ({seleccion.length})</h2>
            <button type="button" className="om-ver-seleccion" aria-expanded={listaAbierta} aria-controls="om-elegidos" onClick={()=>setListaAbierta(!listaAbierta)}>
              Tu selección ({seleccion.length}) <ChevronDown size={18} aria-hidden="true"/>
            </button>
            <div id="om-elegidos">
              {inactivos.length>0&&<p>Fuentes bloqueadas o fuera de esta búsqueda · {inactivos.join(", ")}</p>}
              {seleccion.length?<ul>{seleccion.map((repo,i)=>{
                const fila=filas.find(x=>x.c.repo===repo);
                const esBase=i===0;
                return <li key={repo}>
                  <div className="om-elegido-rol">
                    <span>{esBase?"Base":"Complemento"}</span>
                    <button type="button" aria-label={`Quitar ${repo}`} disabled={ocupado} onClick={()=>void guardar(seleccion.filter(r=>r!==repo))}>Quitar</button>
                  </div>
                  <strong>{repo}</strong>
                  {fila?.aporte&&<small className="om-r-recomendada">Recomendado por la IA</small>}
                  {i>0&&fila&&!fila.bloqueo&&<button type="button" disabled={ocupado} onClick={()=>void guardar([repo,...seleccion.filter(r=>r!==repo)])}>Hacer base</button>}
                </li>;
              })}</ul>:<p>Marca los repositorios que quieras llevar a Orquestación.</p>}
            </div>
            {error&&<p role="alert" className="om-error">{error}</p>}
            {inactivos.length>0?<button className="om-btn-suave" type="button" disabled={ocupado} onClick={()=>void guardar(seleccion)}>Quitar fuentes no disponibles</button>:seleccion.length>0&&<button type="button" className="om-ir-plan" disabled={ocupado||!seleccionValida} onClick={()=>void continuar()}>
              {enviando==="continuar"?"Abriendo Orquestación…":"Continuar a Orquestación"} <ArrowRight size={18} aria-hidden="true"/>
            </button>}
            {puedeCalificarPendientes&&<div className="om-pendientes-ia">
              <button type="button" className="om-btn-suave" disabled={ocupado} onClick={()=>void calificarPendientes()}>
                {enviando==="calificar"?"Calificando…":"Calificar "+pendientes.size+(pendientes.size===1?" pendiente":" pendientes")+" con IA"}
              </button>
              <p>Opcional. Califica las fuentes verificadas sin nota y puede actualizar la recomendación.</p>
            </div>}
            {puedeCompararIA&&<div className="om-pendientes-ia">
              <button type="button" className="om-btn-suave" disabled={ocupado} onClick={()=>void compararConIA()}>
                {enviando==="recomendar"?"Comparando…":recomendacion?.estado==="desactualizada"||recomendacion?.estado==="error"?"Volver a comparar con IA":"Comparar repositorios con IA"}
              </button>
              <p>Opcional. Usa tokens para proponer una base y complementos con las evidencias actuales.</p>
            </div>}
          </section>,panel)}
        {todos.length>0&&<ul className="om-r-cartas" aria-label="Repositorios">
          {filas.map(({c,bloqueo,aporte,orden,motivo},indice)=>{
            const elegido=seleccion.includes(c.repo);
            const soloComplemento=donantes.has(c.repo);
            const aviso=proyecto.revision_evidencias?.estado==="completada"&&senaladas?.decision==="revisar"&&senaladas.fuentes.includes(c.repo);
            return <Carta key={c.repo} numero={indice+1} c={c} bloqueo={bloqueo} aporte={aporte} base={orden===0&&!!aporte} motivo={motivo}
              justificacion={aporte?recomendacion?.motivo:undefined} aviso={aviso?senaladas?.motivo:undefined} soloComplemento={soloComplemento}
              ocupado={ocupado} elegido={elegido} alDiagnostico={()=>abrirInforme(c.repo,"seguridad")} alEvaluacion={()=>abrirInforme(c.repo,"tecnica")}
              alUsar={()=>void guardar(elegido?seleccion.filter(r=>r!==c.repo):donantes.has(seleccion[0])&&!soloComplemento?[c.repo,...seleccion]:[...seleccion,c.repo])}/>;
          })}
        </ul>}
        {todos.length>0&&<section className="om-r-politica" aria-labelledby="om-r-politica-titulo" role="status">
          <h3 id="om-r-politica-titulo">Resumen de seguridad y selección</h3>
          <p><strong>{todos.length}</strong> repositorios encontrados · <strong>{aptos.length}</strong> disponibles para elegir · <strong>{bloqueados.length}</strong> {bloqueados.length===1?"bloqueado":"bloqueados"} por la política.</p>
          <p>OpenMeld solo impide seleccionar por estos tres motivos:</p>
          <ul>
            <li><strong>Malware confirmado</strong> en el repositorio o sus dependencias: {porTipoBloqueo.malware.length?porTipoBloqueo.malware.map(x=>x.c.repo).join(", "):"ningún bloqueo confirmado registrado"}.</li>
            <li><strong>Virus confirmado por antivirus</strong>: {porTipoBloqueo.virus.length?porTipoBloqueo.virus.map(x=>x.c.repo).join(", "):"ningún bloqueo confirmado registrado"}.</li>
            <li><strong>Redirección o enlace externo indebido</strong>: {porTipoBloqueo.redireccion.length?porTipoBloqueo.redireccion.map(x=>x.c.repo).join(", "):"ningún bloqueo registrado"}.</li>
          </ul>
          {bloqueados.length>0&&<p><strong>Fuentes no seleccionables:</strong> {bloqueados.map(x=><span key={x.c.repo}>{x.c.repo}: {x.bloqueo} </span>)}</p>}
          {!bloqueados.length&&<p className="om-r-politica-resultado">No hay repositorios bloqueados por esos criterios en los resultados disponibles. Puedes elegir cualquiera de los {aptos.length} repositorios.</p>}
          {diagnosticosPendientes>0&&<p className="om-r-politica-aviso">{diagnosticosPendientes} repositorios tienen diagnósticos pendientes o incompletos. Que no estén bloqueados no significa que hayan superado todos los análisis.</p>}
          <p className="om-r-politica-nota">Seleccionar permite estudiar la fuente en Orquestación; no autoriza instalar dependencias, ejecutar código ni reutilizarlo. Las licencias, credenciales y riesgos se resuelven antes de incorporar código.</p>
        </section>}
        {!todos.length&&<p>No se encontraron repositorios para estos requisitos.</p>}
        {proyecto.requisitos_confirmados&&<button type="button" className="om-btn-suave" disabled={ocupado||proyecto.uso.agotado} onClick={()=>alAlternativas(recomendacion?.orientacion??"")}>Buscar alternativas</button>}
      <dialog ref={dialogoDiagnostico} className={`om-diagnostico-dialog ${tipoInforme==="tecnica"?"om-evaluacion-dialog":""} bg-background text-foreground border-border`} aria-labelledby="om-diagnostico-titulo" aria-describedby="om-diagnostico-repo" onClose={()=>setDiagnosticoRepo(null)}>
        <header className="om-diagnostico-cabeza border-border">
          <div className="min-w-0">
            <h2 id="om-diagnostico-titulo">{tipoInforme==="seguridad"?<ShieldCheck size={22} aria-hidden="true"/>:<Scale size={22} aria-hidden="true"/>}{tipoInforme==="seguridad"?"Diagnóstico de seguridad":"Evaluación técnica"}</h2>
            <p id="om-diagnostico-repo" className="text-muted-foreground">{diagnosticoRepo}</p>
          </div>
          <button type="button" className="om-btn-suave" onClick={()=>dialogoDiagnostico.current?.close()}>Cerrar</button>
        </header>
        <div className="om-diagnostico-contenido">
          {diagnostico ? (tipoInforme==="seguridad"?<DiagnosticoCandidato c={diagnostico} razon={filas.find(x=>x.c===diagnostico)?.bloqueo}/>:<EvaluacionCandidato c={diagnostico} razon={filas.find(x=>x.c===diagnostico)?.bloqueo}/>) : <p className="om-nota">No hay resultados disponibles para esta fuente.</p>}
        </div>
      </dialog>
    </section>
  );
}

// The diagnosis is a read-only view of the actual persisted scanner results.
// An absent check is never displayed as a successful check.
const HERRAMIENTAS_DIAGNOSTICO=[
  {nombre:"Manifiesto de dependencias",alias:["Manifiesto npm","Manifiesto de fuente","Manifiesto"]},
  {nombre:"Antivirus",alias:["Antivirus","Microsoft Defender","ClamAV"]},
  {nombre:"Semgrep",alias:["Semgrep"]},
  {nombre:"Trivy",alias:["Trivy"]},
  {nombre:"GuardDog",alias:["GuardDog"]},
  {nombre:"OpenSSF Malicious Packages",alias:["OpenSSF Malicious Packages","OpenSSF"]},
];

function estadoAutenticacion(estado?:string){
  return estado==="indicios"?"Indicios detectados":estado==="no_detectado"?"No detectado":"Pendiente";
}

function AutenticacionFuente({c,detalle=false}:{c:Candidato;detalle?:boolean}){
  const datos=c.autenticacion;
  const filas=[
    {nombre:"SSO",estado:datos?.sso,evidencia:datos?.evidencia_sso??[]},
    {nombre:"API auth",estado:datos?.api,evidencia:datos?.evidencia_api??[]},
  ];
  return <div className={detalle?"om-auth-detalle":"om-auth-resumen"} aria-label="Autenticación del repositorio">
    {filas.map(f=><div key={f.nombre} className="om-auth-campo" data-estado={f.estado??"pendiente"}>
      <span className="om-auth-nombre">{f.nombre}</span>
      <span className="om-auth-valor">{estadoAutenticacion(f.estado)}</span>
      {detalle&&<p className="om-auth-evidencia">{f.evidencia.length?f.evidencia.join(" · "):f.estado==="no_detectado"?"No se encontraron indicios en los archivos inspeccionados.":"No hay evidencia registrada."}</p>}
    </div>)}
    {detalle&&<p className="om-nota">Inspección estática: los indicios orientan la integración, pero no prueban que la autenticación funcione ni que sea segura. No detectado no equivale a ausencia.</p>}
  </div>;
}

function DiagnosticoCandidato({c,razon}:{c:Candidato;razon?:string}){
  const pruebas=c.seguridad?.pruebas??[];
  const seg=c.seguridad?.estado??"pendiente";
  const herramientas=HERRAMIENTAS_DIAGNOSTICO.map(h=>({
    nombre:h.nombre,
    prueba:pruebas.find(p=>h.alias.includes(p.nombre))
  }));
  const adicionales=pruebas.filter(p=>!HERRAMIENTAS_DIAGNOSTICO.some(h=>h.alias.includes(p.nombre)));
  const filas=[...herramientas,...adicionales.map(prueba=>({nombre:prueba.nombre,prueba}))];
  const licenciaNoAdmitida=c.licencia_veredicto==="excluida";
  const titulo=razon?"No seleccionable":seg==="pendiente"?"Diagnóstico pendiente":seg==="bloqueado"?"Requiere revisión antes de reutilizar":"Disponible para seleccionar";
  const detalle=razon||avisoParaPlan(c)||(seg==="con_avisos"?"Hay advertencias. Puedes seleccionar la fuente y valorar su adaptación.":"La selección requiere aprobar el plan y completar los controles de construcción.");
  const licencia=c.criterios.find(k=>k.nombre==="Licencia")?.detalle;
  return <>
    <section className="om-diagnostico-resumen border-border" aria-label="Veredicto de la fuente">
      <h3 className={"om-proteccion-estado is-"+(razon&&seg!=="pendiente"?"bloqueado":seg)}>{titulo}</h3>
      <p>{detalle}</p>
      <p><strong>Licencia:</strong> {c.licencia||"No identificada"} · {licenciaNoAdmitida?"No admitida":c.licencia_veredicto==="aprobada"?"Permisiva":c.licencia_veredicto==="con_aviso"?"Con obligaciones":"Pendiente de verificar"}</p>
      {licencia&&<p className="text-muted-foreground">{licencia}</p>}
      {c.commit&&<p className="text-muted-foreground">Revisión de código asociada: <code className="break-all">{c.commit.slice(0,12)}</code></p>}
    </section>
    <h3 className="om-diagnostico-subtitulo">Autenticación e integración</h3>
    <AutenticacionFuente c={c} detalle/>
    <h3 className="om-diagnostico-subtitulo">Resultados por herramienta</h3>
    {!pruebas.length&&<p className="om-nota">Todavía no hay resultados de escáneres registrados para este repositorio. Puedes ejecutar el diagnóstico pendiente si está disponible.</p>}
    <ul className="om-diagnostico-lista">
      {filas.map(({nombre,prueba},i)=>{
        const estado=prueba?.estado??"no_analizado";
        const veredicto=estado==="ok"
          ? (nombre==="Manifiesto de dependencias"?"Correcto":nombre==="OpenSSF Malicious Packages"?"Sin avisos registrados":"Sin hallazgos")
          : (PROTECCION_ESTADOS[estado]??"Resultado no concluyente");
        return <li key={nombre+"-"+i} className="border-border">
          <div className="om-diagnostico-fila">
            <strong>{nombre}</strong>
            <span className={"om-proteccion-estado is-"+estado}>{veredicto}</span>
          </div>
          <p className="text-muted-foreground">{prueba?.detalle||"No hay resultado registrado de esta herramienta."}</p>
        </li>;
      })}
    </ul>
    <p className="om-nota">GuardDog informa indicios heurísticos; no determina el bloqueo por sí solo. Los hallazgos de vulnerabilidades no confirman malware y la ausencia de hallazgos no garantiza seguridad absoluta. Los controles obligatorios se mantienen antes de ensamblar.</p>
  </>;
}

type EvidenciaFuente=NonNullable<Candidato["evidencia_inspeccion"]>[number];
function EnlaceEvidencia({e,mostrarRepo=false}:{e:EvidenciaFuente;mostrarRepo?:boolean}){
  return <a className="om-informe-evidencia" href={`https://github.com/${e.repo}/blob/${e.commit}/${e.ruta.split("/").map(encodeURIComponent).join("/")}#L${e.desde}-L${e.hasta}`} target="_blank" rel="noreferrer">
    <span>{mostrarRepo?`${e.repo}/`:""}{e.ruta}</span>
    <small>Líneas {e.desde}–{e.hasta} · {e.commit.slice(0,12)}</small>
  </a>;
}

function EvaluacionCandidato({c,razon}:{c:Candidato;razon?:string}){
  const v=c.calificacion;
  const puntos=puntosIA(c);
  const evaluada=puntos!==null;
  const valoraciones=[
    ["Cobertura de requisitos",v?.cobertura],
    ["Reutilización",v?.reutilizacion],
    ["Esfuerzo de adaptación",v?.esfuerzo_adaptacion],
    ["Calidad y arquitectura",v?.calidad_arquitectura],
    ["Compatibilidad",v?.compatibilidad],
    ["Licencias",v?.licencias],
    ["Posibles complementos",v?.complementos?.join(", ")],
  ].filter(([,valor])=>!!valor);
  const capacidades=[...new Set(c.capacidades_spari??[])];
  const evidencias=c.evidencia_inspeccion??[];
  const tr=c.analisis_trasplante;
  return <article className="om-evaluacion-informe">
    <section className="om-informe-intro" aria-label="Resumen de evaluación">
      <div>
        <h3>{razon?"No seleccionable":"Disponible para seleccionar"}</h3>
        <p>{razon||(evaluada?"Consulta qué aporta esta fuente y qué ajustes requiere.":"Falta la evaluación técnica de la IA.")}</p>
      </div>
      <div className="om-informe-score">{evaluada?<><strong>{puntos}<small>/100</small></strong><span>Valoración IA</span></>:<span>Sin calificar</span>}</div>
    </section>
    <section className="om-informe-seccion" aria-labelledby="om-eval-auth">
      <h3 id="om-eval-auth">Autenticación para el ensamblaje</h3>
      <p className="om-informe-ayuda">Comprueba si hay señales de inicio de sesión único (SSO) o autenticación de API que el Constructor pueda aprovechar.</p>
      <AutenticacionFuente c={c} detalle/>
    </section>
    <section className="om-informe-seccion" aria-labelledby="om-eval-adecuacion">
      <h3 id="om-eval-adecuacion">Adecuación al proyecto</h3>
      {c.motivo_coincidencia?<p>{c.motivo_coincidencia}</p>:<p className="om-informe-ayuda">No hay una justificación de coincidencia registrada.</p>}
      {c.pertinente===false&&<p className="om-informe-ayuda">El Investigador no clasificó esta fuente como pertinente.</p>}
      <dl className="om-informe-fichas">
        <div><dt>Tecnologías confirmadas</dt><dd>{c.stack?.length?c.stack.join(" · "):"Pendiente de inspección"}</dd></div>
        {c.constructor&&<div><dt>Estrategia prevista de construcción</dt><dd>{c.constructor}</dd></div>}
        {!!c.stack_compatibilidad?.faltantes.length&&<div><dt>Tecnologías pendientes</dt><dd>{c.stack_compatibilidad.faltantes.join(", ")}</dd></div>}
      </dl>
      {!!capacidades.length&&<><h4>Capacidades investigadas</h4><ul className="om-informe-capacidades">{capacidades.map(cap=><li key={cap}>{cap}</li>)}</ul></>}
    </section>
    <section className="om-informe-seccion" aria-labelledby="om-eval-valoracion">
      <h3 id="om-eval-valoracion">Valoración del Evaluador</h3>
      <p className="om-informe-ayuda">Análisis de IA basado en la información disponible; no certifica funcionamiento ni seguridad.</p>
      {evaluada&&valoraciones.length?<dl className="om-informe-criterios">{valoraciones.map(([nombre,valor])=><div key={nombre}><dt>{nombre}</dt><dd>{valor}</dd></div>)}</dl>:<p>No hay una valoración técnica completa registrada.</p>}
    </section>
    {(!!v?.decisiones_reuso?.length||tr)&&<section className="om-informe-seccion" aria-labelledby="om-eval-reuso">
      <h3 id="om-eval-reuso">Reutilización y ensamblaje</h3>
      {v?.decisiones_reuso?.map((d,i)=><div className="om-informe-decision" key={d.capacidad+"-"+i}>
        <h4>{d.capacidad}</h4><p className="om-informe-ayuda">{d.decision}</p><p>{d.motivo}</p>
        {d.repos.length>0&&<p><strong>Fuentes propuestas:</strong> {d.repos.join(", ")}</p>}
        {d.estado_fuentes?.some(f=>!["sin_hallazgos","con_avisos"].includes(f.estado))&&<p className="om-informe-ayuda">Fuentes pendientes o bloqueadas: esta propuesta no autoriza su uso.</p>}
        {d.delta_propio&&<p><strong>Código faltante:</strong> {d.delta_propio}</p>}
        {d.referencias.map(ref=>{const e=v.evidencias_reuso?.find(x=>x.id===ref);return e?<EnlaceEvidencia key={ref} e={e} mostrarRepo/>:null;})}
      </div>)}
      {tr&&<div className="om-informe-decision"><h4>Análisis de trasplante</h4><p>Estado: {tr.estado} · {tr.archivos??0} archivos rastreados · {tr.sin_resolver??0} referencias sin resolver.</p>{tr.motivo&&<p>{tr.motivo}</p>}<p className="om-informe-ayuda">Evidencia estática, no garantía funcional.</p></div>}
    </section>}
    <section className="om-informe-seccion" aria-labelledby="om-eval-controles">
      <h3 id="om-eval-controles">Comprobaciones técnicas y licencia</h3>
      <dl className="om-informe-criterios">{c.criterios.map(k=><div key={k.nombre}>
        <dt><span>{k.nombre}</span><small className={k.ok?"om-informe-control":"om-informe-control is-revisar"}>{k.ok?"Comprobación registrada":"Requiere revisión"}</small></dt>
        <dd>{k.detalle}</dd>
      </div>)}</dl>
    </section>
    <section className="om-informe-seccion" aria-labelledby="om-eval-evidencia">
      <h3 id="om-eval-evidencia">Evidencia en GitHub <span className="om-informe-ayuda">({evidencias.length})</span></h3>
      <p className="om-informe-ayuda">{evidencias.length?"Archivos y líneas inspeccionados. Los enlaces apuntan a la revisión de código registrada. No son pruebas de funcionamiento.":c.coincidencia_nivel==="metadatos"?"Coincidencia por metadatos; falta inspección de código.":"No hay referencias de código registradas."}</p>
      {evidencias.length>0&&<ul className="om-informe-evidencias">{evidencias.map(e=><li key={e.id}><EnlaceEvidencia e={e}/></li>)}</ul>}
      {c.commit&&<p className="om-informe-ayuda">Commit: <code className="break-all">{c.commit}</code></p>}
    </section>
  </article>;
}

function Carta({numero,c,bloqueo,aporte,base,motivo,justificacion,aviso,soloComplemento,ocupado,elegido,alUsar,alDiagnostico,alEvaluacion}:{
  numero:number; c:Candidato; bloqueo:string; aporte?:FuenteRecomendada; base:boolean; motivo?:string; justificacion?:string; aviso?:string;
  soloComplemento:boolean; ocupado:boolean; elegido:boolean; alUsar:()=>void; alDiagnostico:()=>void; alEvaluacion:()=>void;
}){
  const estado=c.seguridad?.estado??"pendiente";
  const puntos=puntosIA(c);
  const rol=base?"Base recomendada por la IA":aporte?"Complemento recomendado por la IA":soloComplemento?"Sugerido como complemento":"Disponible para elegir";
  return <li className={"om-r-carta"+(elegido?" is-selected":"")+(bloqueo?" is-blocked":"")}>
    <div className="om-r-carta-cabeza">
      <div className="om-r-identidad">
        <span className="om-r-numero" aria-label={`Repositorio ${numero}`}>{String(numero).padStart(2,"0")}</span>
        {bloqueo?<strong className="om-r-repo-nombre">{c.repo}</strong>:<a className="om-r-repo-nombre" href={"https://github.com/"+c.repo} target="_blank" rel="noreferrer">{c.repo}</a>}
        {!bloqueo&&<span className={aporte?"om-r-recomendada":"om-r-repo-meta"}>{rol}</span>}
      </div>
      <label className="om-r-seleccionar">
        <input type="checkbox" checked={elegido} aria-label={`Seleccionar ${c.repo}`} disabled={ocupado||!!bloqueo&&!elegido} onChange={alUsar}/>
        <span>{elegido?"Seleccionado":bloqueo?"No seleccionable":"Seleccionar"}</span>
      </label>
    </div>
    {bloqueo&&<p className="om-r-bloqueo"><strong>Bloqueado</strong><span>{bloqueo}</span></p>}
    {!bloqueo&&avisoParaPlan(c)&&<p className="om-fila-motivo">{avisoParaPlan(c)}</p>}
    {motivo||puntos!==null||aviso?<details className="om-motivo-ia" open={elegido}>
      <summary>
        {puntos!==null&&<span className="om-nota-ia"><Sparkles size={16} aria-hidden="true"/>IA <strong>{puntos}/100</strong></span>}
        <span>{aporte?"¿Por qué lo recomienda?":puntos===null?"Ver análisis previo":"Ver valoración"}</span><ChevronDown size={16} aria-hidden="true"/>
      </summary>
      {motivo&&<p><strong>{aporte?"Qué aporta. ":"Evaluación. "}</strong>{motivo}</p>}
      {justificacion&&justificacion!==motivo&&<p><strong>Motivo de la recomendación. </strong>{justificacion}</p>}
      {aviso&&<p><strong>Revisar antes de elegir. </strong>{aviso}</p>}
      {puntos!==null&&<p className="om-nota">La puntuación evalúa el repositorio completo. La IA puede recomendar solo una de sus piezas.</p>}
      {!!aporte?.evidencias.length&&<details className="om-rec-evidencias"><summary>Evidencias de la IA ({aporte.evidencias.length})</summary>
        {aporte.evidencias.map(e=><EnlaceEvidencia key={e.id} e={e}/>)}
      </details>}
    </details>:null}
    <div className="om-r-resumen-estados">
      {aviso&&<span className="om-r-estado is-con_avisos">La IA pide revisar esta fuente</span>}
      <span className="om-r-estado">{c.licencia||"Licencia sin identificar"}{c.licencia_veredicto==="con_aviso"&&" · Con obligaciones"}</span>
      <span className={"om-r-estado is-"+estado}><ShieldCheck size={15} aria-hidden="true"/>{estado==="sin_hallazgos"?"Sin hallazgos":estado==="bloqueado"?"Requiere revisión":estado==="con_avisos"?"Seguridad con advertencias":"Seguridad pendiente"}</span>
    </div>
    <div className="om-fila-detalles">
      <button type="button" aria-haspopup="dialog" onClick={alDiagnostico}>Ver diagnóstico</button>
      <button type="button" aria-haspopup="dialog" onClick={alEvaluacion}>Ver evaluación técnica</button>
    </div>
  </li>;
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

