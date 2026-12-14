import { useEffect, useRef, useState } from "react";
import { ClipboardList, Download } from "lucide-react";
import { api, type InformeEjecucion as Informe } from "../api";

const ESTADOS:Record<string,string>={ok:"Sin hallazgos / correcto",sin_hallazgos:"Sin hallazgos",con_avisos:"Con advertencias de GuardDog",verificada:"Comprobado",bloqueado:"Bloqueado",pendiente:"Pendiente",pendiente_revision:"Por verificar",fallida:"Fallida",fallo:"Fallo",omitida:"No ejecutada",aviso:"Aviso",seleccionado:"Seleccionado",listo:"Completado",error:"Interrumpido",analizando:"Analizando",espera:"En espera",no_analizado:"No analizado",alta:"Alta",media:"Media",baja:"Baja"};
export default function InformeEjecucion({id,parcial=false}:{id:string;parcial?:boolean}){
  const [abierto,setAbierto]=useState(false);
  const [informe,setInforme]=useState<Informe|null>(null);
  const [ocupado,setOcupado]=useState(false);
  const [descargando,setDescargando]=useState(false);
  const [error,setError]=useState("");
  const panel=useRef<HTMLElement>(null);
  useEffect(()=>{
    if(abierto&&informe)panel.current?.focus();
  },[abierto,informe]);
  async function abrir(){
    if(abierto){setAbierto(false);return;}
    setAbierto(true);setOcupado(true);setError("");setInforme(null);
    try{setInforme(await api.informeEjecucion(id));}
    catch(e){setError((e as Error).message);}
    finally{setOcupado(false);}
  }
  async function descargar(){
    setDescargando(true);setError("");
    try{await api.descargarInformeEjecucion(id);}
    catch(e){setError((e as Error).message);}
    finally{setDescargando(false);}
  }
  return <div className="om-informe-ejecucion">
    <button type="button" className="om-btn-suave om-informe-abrir" aria-expanded={abierto} aria-controls="om-informe-panel" disabled={ocupado} onClick={()=>void abrir()}>
      <ClipboardList size={18} aria-hidden="true"/>{abierto?"Cerrar informe":parcial?"Ver informe de ejecución":"Ver informe final"}
    </button>
    {abierto&&<section className="om-informe-panel" id="om-informe-panel" ref={panel} tabIndex={-1} aria-label={parcial?"Informe de ejecución parcial":"Informe final de ejecución y entrega"}>
      {ocupado&&<p role="status" className="om-nota">Consultando los resultados registrados…</p>}
      {informe&&<>
        <header className="om-informe-cabeza">
          <div><p className="om-nota">{informe.proyecto}</p><h2>{informe.titulo}</h2>
          <p className={"om-informe-veredicto is-"+informe.estado}>{informe.veredicto}</p></div>
          <button type="button" className="om-btn-suave" disabled={descargando} onClick={()=>void descargar()}><Download size={16} aria-hidden="true"/>{descargando?"Descargando…":"Descargar informe (.md)"}</button>
        </header>
        <p className="om-nota">{informe.nota}</p>
        {informe.secciones.map((s,i)=><section key={s.titulo} className="om-informe-seccion">
          <h3>{s.titulo}</h3>
          {s.metricas.length>0&&<dl className="om-informe-metricas">
            {s.metricas.map(m=><div key={m.nombre}><dt>{m.nombre}</dt><dd>{m.valor==null?"No registrado":m.valor.toLocaleString()}</dd></div>)}
          </dl>}
          {s.filas.length>0&&(i===0||s.titulo==="Veredicto y recomendaciones"?<Filas filas={s.filas}/>:<details className="om-informe-detalles"><summary>Ver detalle ({s.filas.length})</summary><Filas filas={s.filas}/></details>)}
          {s.nota&&<p className="om-nota">{s.nota}</p>}
        </section>)}
      </>}
      {error&&<p role="alert" className="om-error">{error}</p>}
      {!ocupado&&!informe&&<button type="button" className="om-btn-suave" onClick={()=>{setAbierto(false);}}>Cerrar</button>}
    </section>}
  </div>;
}
function Filas({filas}:{filas:Informe["secciones"][number]["filas"]}){
  return <ul className="om-informe-filas">{filas.map((r,i)=><li key={i}>
    <div><strong>{r.titulo}</strong>{r.detalle&&<p>{r.detalle}</p>}</div>
    {r.estado&&<span className={"om-informe-estado is-"+r.estado}>{ESTADOS[r.estado]??r.estado}</span>}
  </li>)}</ul>;
}
