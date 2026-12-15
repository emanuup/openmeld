import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, History, Search, RefreshCw, ChevronDown, Trash2 } from "lucide-react";
import { api, type ProyectoResumen } from "../api";

function etiqueta(p: ProyectoResumen) {
  if (p.puede_retomar_entrevista) return "Entrevista por retomar";
  if (p.revision_requisitos) return "Requisitos por confirmar";
  switch (p.status) {
    case "entrevista": return "Entrevista en curso";
    case "esperando_aprobacion": return "Repositorios por elegir";
    case "orquestacion": return "Plan por preparar o confirmar";
    case "pausado": return "Construcción pausada";
    case "trabajando": return "En proceso";
    case "listo": return "Construcción disponible";
    case "error": return "Requiere atención";
    default: return "Proyecto guardado";
  }
}

function fecha(iso?: string | null) {
  if (!iso) return "";
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? "" : new Intl.DateTimeFormat("es", {
    day:"numeric", month:"short", year:"numeric", hour:"numeric", minute:"2-digit"
  }).format(d);
}

function titulo(p: ProyectoResumen) { return p.nombre?.trim() || p.descripcion.trim() || "Proyecto sin título"; }

export default function HistorialProyectos() {
  const [abierto, setAbierto] = useState(false);
  const [proyectos, setProyectos] = useState<ProyectoResumen[] | null>(null);
  const [error,setError] = useState("");
  const [cargando,setCargando] = useState(true);
  const [busqueda,setBusqueda] = useState("");
  const [confirmar,setConfirmar] = useState<ProyectoResumen|null>(null);
  const [eliminando,setEliminando] = useState(false);
  const [errorBorrado,setErrorBorrado] = useState("");
  const [aviso,setAviso] = useState("");
  const version = useRef(0);
  const borrando = useRef(false);
  const dialogo = useRef<HTMLDialogElement>(null);
  const disparador = useRef<HTMLButtonElement|null>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const cargar = useCallback(async (signal?:AbortSignal) => {
    if(borrando.current)return;
    const actual=++version.current;
    const vigente=()=>!signal?.aborted && actual===version.current;
    setCargando(true); setError("");
    try { const lista=await api.historial(signal); if(vigente())setProyectos(lista); }
    catch { if(vigente())setError("No pudimos cargar tu historial. Intenta de nuevo."); }
    finally { if(vigente())setCargando(false); }
  }, []);
  useEffect(() => {
    const abort=new AbortController();
    void cargar(abort.signal);
    const alVolver=()=>{if(document.visibilityState==="visible")void cargar(abort.signal);};
    document.addEventListener("visibilitychange",alVolver);
    return ()=>{abort.abort();document.removeEventListener("visibilitychange",alVolver);};
  },[cargar]);
  useEffect(()=>{
    if(confirmar && dialogo.current && !dialogo.current.open)dialogo.current.showModal();
  },[confirmar]);

  function cerrar(borrado=false){
    dialogo.current?.close();
    setConfirmar(null);
    setErrorBorrado("");
    if(borrado)toggleRef.current?.focus();
    else disparador.current?.focus();
  }

  async function eliminar(){
    if(!confirmar || borrando.current)return;
    const id=confirmar.id;
    borrando.current=true; ++version.current; setCargando(false);
    setEliminando(true);setErrorBorrado("");setAviso("");
    try {
      await api.eliminarProyecto(id);
      setProyectos(prev=>(prev??[]).filter(p=>p.id!==id));
      cerrar(true);
      setAviso("Proyecto eliminado.");
    } catch(e) {
      setErrorBorrado(e instanceof Error ? e.message : "No se completó la eliminación. Intenta de nuevo.");
    } finally {
      borrando.current=false;setEliminando(false);
    }
  }

  const ultimo=proyectos?.find(p=>p.status!=="listo" && (p.status!=="error" || p.puede_retomar_entrevista));
  const visibles=useMemo(()=>{
    const q=busqueda.trim().toLocaleLowerCase("es");
    return (proyectos??[]).filter(p=>!q || (titulo(p)+" "+p.descripcion+" "+etiqueta(p)).toLocaleLowerCase("es").includes(q));
  },[proyectos,busqueda]);

  return <section className="om-history mb-7" aria-label="Historial de proyectos">
    <div className="flex flex-wrap items-center justify-between gap-2">
      {ultimo ? <Link to={`/proyecto/${ultimo.id}`} className="om-history-resume min-w-0 flex-1"
        title={titulo(ultimo)}>
        <div className="min-w-0">
          <span className="block text-xs font-medium text-muted-foreground">Continuar último proyecto</span>
          <span className="block truncate text-sm font-medium">{titulo(ultimo)}</span>
        </div>
        <ArrowRight className="size-4 shrink-0" aria-hidden="true"/>
      </Link> : <span className="text-sm text-muted-foreground">{cargando ? "Cargando tus proyectos…" : "Tu espacio de trabajo"}</span>}
      <button ref={toggleRef} type="button" className="om-history-toggle" aria-expanded={abierto} aria-controls="om-history-list"
        onClick={()=>setAbierto(v=>!v)}>
        <History className="size-4" aria-hidden="true"/> Historial de proyectos
        <ChevronDown className={`size-3.5 transition-transform ${abierto?"rotate-180":""}`} aria-hidden="true"/>
      </button>
    </div>
    {abierto && <div id="om-history-list" className="mt-3 rounded-xl border bg-background p-3 sm:p-4" aria-busy={cargando}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-semibold">Mis proyectos{proyectos ? ` (${proyectos.length})` : ""}</h2>
        <button type="button" className="om-history-refresh" onClick={()=>void cargar()} disabled={cargando}>
          <RefreshCw className="size-3.5" aria-hidden="true"/> Actualizar
        </button>
      </div>
      {error && <p role="alert" className="mt-3 text-sm text-destructive">{error}</p>}
      {cargando && !proyectos && <p role="status" className="mt-3 text-sm text-muted-foreground">Cargando historial…</p>}
      {!cargando && !error && proyectos?.length===0 && <p className="mt-3 text-sm text-muted-foreground">Todavía no hay proyectos en esta sesión. Al crear uno, aparecerá aquí para que puedas retomarlo.</p>}
      {!!proyectos?.length && <>
        <label className="mt-3 flex items-center gap-2 rounded-lg border px-3 focus-within:ring-2 focus-within:ring-ring">
          <Search className="size-4 text-muted-foreground" aria-hidden="true"/>
          <input aria-label="Buscar en tus proyectos" placeholder="Buscar en tus proyectos…" className="min-w-0 flex-1 bg-transparent py-2 text-sm outline-none"
            value={busqueda} onChange={e=>setBusqueda(e.target.value)}/>
        </label>
        {visibles.length===0 && <p role="status" className="mt-3 text-sm text-muted-foreground">No encontramos proyectos con ese texto.</p>}
        <ul className="mt-2 divide-y">
          {visibles.map(p=><li key={p.id} className="om-history-row">
            <Link to={`/proyecto/${p.id}`} className="om-history-item" aria-label={`${p.status==="listo"?"Ver":"Abrir"} proyecto: ${titulo(p)}`}>
              <div className="min-w-0 flex-1">
                <p className="break-words text-sm font-medium">{titulo(p)}</p>
                {p.nombre && p.nombre!==p.descripcion && <p className="mt-0.5 line-clamp-2 break-words text-xs text-muted-foreground">{p.descripcion}</p>}
                <p className="mt-1 text-xs text-muted-foreground">{etiqueta(p)}{fecha(p.actualizado) ? ` · ${fecha(p.actualizado)}` : ""}</p>
              </div>
              <span className="flex shrink-0 items-center gap-1 text-xs font-medium">{p.status==="listo"?"Ver":"Abrir"}<ArrowRight className="size-3.5" aria-hidden="true"/></span>
            </Link>
            <button type="button" className="om-history-delete" aria-label={`Eliminar proyecto: ${titulo(p)}`}
              disabled={p.status==="trabajando" || eliminando}
              title={p.status==="trabajando"?"No se puede eliminar mientras está en proceso":"Eliminar proyecto"}
              onClick={e=>{disparador.current=e.currentTarget;setErrorBorrado("");setConfirmar(p);}}>
              <Trash2 className="size-4 shrink-0" aria-hidden="true"/> <span>Eliminar</span>
            </button>
          </li>)}
        </ul>
      </>}
      <p className="mt-3 text-xs text-muted-foreground">Se muestran los proyectos guardados de esta sesión. No necesitas volver a escribir tu idea.</p>
    </div>}
    {aviso && <p role="status" className="mt-2 text-sm text-muted-foreground">{aviso}</p>}
    {confirmar && <dialog ref={dialogo} className="om-history-dialog"
      aria-labelledby="om-delete-title" aria-describedby="om-delete-desc"
      onCancel={e=>{e.preventDefault();if(!eliminando)cerrar();}}>
      <h2 id="om-delete-title" className="text-lg font-semibold">¿Eliminar este proyecto?</h2>
      <p className="mt-2 break-words text-sm font-medium">{titulo(confirmar)}</p>
      <p id="om-delete-desc" className="mt-2 text-sm text-muted-foreground">Se borrarán la conversación, los archivos de trabajo y las entregas guardadas en OpenMeld. No se puede deshacer. Las copias que hayas descargado o publicado fuera de OpenMeld no se eliminarán.</p>
      {errorBorrado && <p role="alert" className="mt-3 text-sm text-destructive">{errorBorrado}</p>}
      <div className="mt-5 flex flex-wrap justify-end gap-2">
        <button type="button" autoFocus className="om-history-toggle" disabled={eliminando} onClick={()=>cerrar()}>Cancelar</button>
        <button type="button" className="om-history-confirm" disabled={eliminando} onClick={()=>void eliminar()}>{eliminando?"Eliminando…":"Eliminar definitivamente"}</button>
      </div>
    </dialog>}
  </section>;
}
