import {useState} from "react";
import {ArrowLeft, ArrowRight, Check, Workflow} from "lucide-react";
import ConectarIA from "./ConectarIA";
import {api, type Proyecto, type RolIA, type MotorRol} from "../api";

const ROLES: {id:RolIA;titulo:string;detalle:string}[]=[
  {id:"orquestador",titulo:"Orquestador",detalle:"Coordina el plan y sus riesgos"},
  {id:"planificador",titulo:"Planificador",detalle:"Define cómo reutilizar los componentes"},
  {id:"ejecutores",titulo:"Ejecutores",detalle:"Adaptan y conectan el código"},
  {id:"validador",titulo:"Validador",detalle:"Interpreta las pruebas reales"},
];

export default function OrquestacionProyecto({proyecto,alCambiar}:{proyecto:Proyecto;alCambiar:()=>void}){
  const [modo,setModo]=useState(Object.keys(proyecto.roles_ia??{}).length?"manual":"auto");
  const [roles,setRoles]=useState<Partial<Record<RolIA,MotorRol>>>(proyecto.roles_ia??{});
  const [editando,setEditando]=useState<RolIA|null>(null);
  const [ajuste,setAjuste]=useState("");
  const [ciclos,setCiclos]=useState<number|null>(proyecto.plan_integracion?.ciclos??null);
  const [sucio,setSucio]=useState(false);
  const [ocupado,setOcupado]=useState(false);
  const [error,setError]=useState("");
  const plan=proyecto.plan_integracion;
  const seleccion=proyecto.seleccion??[];
  const fuentes=new Map(proyecto.candidatos?.map(c=>[c.repo,c]));
  const permitidos=seleccion.filter(repo=>!fuentes.get(repo)?.bloqueo_seleccion);
  const principal={proveedor:proyecto.proveedor_ia??"",modelo:proyecto.modelo_ia??""};
  const incompleto=modo==="manual" && Object.values(roles).some(c=>!c.proveedor||!c.modelo);
  async function accion(fn:()=>Promise<unknown>){
    if(ocupado)return;
    setOcupado(true);setError("");
    try{await fn();alCambiar();}
    catch(e){setError((e as Error).message);setOcupado(false);}
  }
  function elegir(rol:RolIA,c:MotorRol){
    setRoles(prev=>({...prev,[rol]:c}));setSucio(true);
  }
  return <section className="om-orq" aria-label="Orquestación del proyecto">
    <div className="om-orq-head">
      <Workflow size={22} aria-hidden="true"/>
      <div><h2>Organiza la construcción</h2><p>Revisa cómo se utilizarán los repositorios que elegiste. Todavía no se instalará nada.</p></div>
    </div>
    <div className="om-orq-box">
      <h3>Repositorios seleccionados</h3>
      <ul className="om-orq-list">
        {seleccion.map((repo,i)=>{
          const c=fuentes.get(repo);
          const motivo=c?.bloqueo_seleccion||(c?.licencia_veredicto==="excluida"?"La licencia impide reutilizar el c\u00f3digo autom\u00e1ticamente.":c?.seguridad?.estado==="bloqueado"?"Hallazgo por resolver antes de reutilizar.":c?.seguridad?.estado==="pendiente"?"Diagn\u00f3stico pendiente; puedes continuar con el an\u00e1lisis.":"");
          return <li key={repo}><span className="break-all">{repo}{motivo&&<small className="block text-amber-800">{motivo}</small>}</span><span className="text-xs text-muted-foreground">{i===0?"Base principal":"Componente"}</span></li>})}
      </ul>
      <button type="button" className="om-btn-suave" disabled={ocupado} onClick={()=>void accion(()=>api.seleccion(proyecto.id,permitidos))}><ArrowLeft size={15}/> Cambiar selección</button>
    </div>
    <div className="om-orq-box">
      <h3>¿Cómo quieres que trabajen los agentes?</h3>
      <div role="group" aria-label="Modo de orquestación" className="om-orq-tabs">
        {(["auto","manual"] as const).map(v=><button type="button" key={v} disabled={ocupado} aria-pressed={modo===v} onClick={()=>{setModo(v);setEditando(null);setSucio(true);}}>{v==="auto"?"Automática":"Personalizada"}</button>)}
      </div>
      {modo==="auto"?<p className="om-nota">OpenMeld utiliza el modelo autorizado del proyecto ({principal.modelo||"sin modelo confirmado"}). Organiza, ejecuta y revisa las tareas por ti. No se conectarán otras cuentas.</p>:
        <div className="om-orq-roles">{ROLES.map(r=>{
          const c=roles[r.id]??principal;
          return <div key={r.id} className="om-orq-role">
            <div><strong>{r.titulo}</strong><p className="om-nota">{r.detalle}</p><p className="om-orq-model">{c.proveedor} · {c.modelo||"Elige un modelo"}</p></div>
            <button type="button" className="om-btn-suave" disabled={ocupado} aria-expanded={editando===r.id} onClick={()=>setEditando(editando===r.id?null:r.id)}>{editando===r.id?"Cerrar":"Cambiar"}</button>
            {editando===r.id && <div className="om-orq-picker">
              <ConectarIA valor={c.proveedor} modeloElegido={c.modelo||null} disabled={ocupado}
                onElegir={proveedor=>elegir(r.id,{proveedor,modelo:proveedor===c.proveedor?c.modelo:""})}
                onModelo={modelo=>{setSucio(true);setRoles(prev=>({...prev,[r.id]:{proveedor:prev[r.id]?.proveedor??c.proveedor,modelo:modelo??""}}));}}/>
              <button type="button" className="om-btn-suave" onClick={()=>{setRoles(prev=>{const copia={...prev};delete copia[r.id];return copia;});setSucio(true);setEditando(null);}}>Usar modelo principal</button>
            </div>}
          </div>
        })}</div>}
      <details><summary>Opciones de ejecución</summary>
        <label className="om-orq-check mt-2"><input type="checkbox" checked={ciclos!==null} disabled={ocupado} onChange={e=>{setCiclos(e.target.checked?3:null);setSucio(true);}}/> Limitar ciclos de revisión</label>
        {ciclos!==null && <label className="om-orq-adjust mt-2">Ciclos de revisión por tarea
          <input type="number" min={0} max={Number.MAX_SAFE_INTEGER} step={1} value={ciclos} disabled={ocupado} onChange={e=>{setCiclos(Math.max(0,Math.min(Number.MAX_SAFE_INTEGER,Math.trunc(Number(e.target.value)||0))));setSucio(true);}}/>
        </label>}
        <p className="om-nota">Sin límite fijo por defecto. Se detiene por presupuesto, pausa, repetición o bloqueo de la revisión.</p>
      </details>
      <p className="om-nota">Los cambios de archivos se realizan en orden para evitar conflictos. Las lecturas independientes pueden solaparse. Esta versión utiliza los roles internos de OpenMeld.</p>
      <p className="om-nota">Consumo acumulado: {((proyecto.uso?.entrada??0)+(proyecto.uso?.salida??0)).toLocaleString("es")} tokens. El consumo final depende del trabajo y el proveedor.</p>
    </div>
    {plan && <div className="om-orq-box">
      <h3>Plan de integración</h3>
      <p className="om-nota">{plan.propuesta.resumen}</p>
      {plan.propuesta.coordinacion && <p>{plan.propuesta.coordinacion.resumen}</p>}
      <p className="om-nota">{plan.alcance}</p>
      {plan.runtime?.perfil==="docker-general-v1" ? <div className="om-orq-box"><h4>Servicios Docker</h4><p className="om-nota">Entorno definido por los agentes y dimensionado según la capacidad de Docker de este equipo. Los recursos aprobados se mantienen al retomar.</p>
        <ul className="om-orq-details">{plan.runtime.contrato.servicios?.map(s=><li key={s.nombre}><strong>{s.nombre}</strong><p className="om-nota break-all">{s.imagen}</p>{s.recursos_build&&<p className="om-nota">Construcción: {s.recursos_build.cpus} CPU · {s.recursos_build.memoria_mib} MiB · {s.recursos_build.timeout_seg} s</p>}{s.recursos_runtime&&<p className="om-nota">Ejecución: {s.recursos_runtime.cpus} CPU · {s.recursos_runtime.memoria_mib} MiB · {s.recursos_runtime.timeout_seg} s</p>}</li>)}</ul>
        {plan.runtime.contrato.recursos_aux&&<p className="om-nota">Ayudantes de dependencias: {plan.runtime.contrato.recursos_aux.cpus} CPU · {plan.runtime.contrato.recursos_aux.memoria_mib} MiB · {plan.runtime.contrato.recursos_aux.timeout_seg} s</p>}
        {plan.runtime.contrato.aprovisionamiento?.map(p=><div key={p.servicio} className="om-orq-box">
          <h4>Dependencias · {p.servicio}</h4>
          {p.licencias_dinamicas?.length?<><p><strong>Resolución autónoma dentro de una política aprobada</strong></p><p className="om-nota">Al confirmar, autorizas incorporar nuevas identidades de dependencias en las declaraciones y registros indicados, únicamente si superan las auditorías y estas licencias. No autoriza nuevos repositorios, permisos ni registros.</p><p className="om-nota">Licencias admitidas: {p.licencias_dinamicas.join(", ")}</p></>:<p className="om-nota">Dependencias fijadas: {p.avisos?.map(a=>a.purl+" ("+a.licencia+")").join(", ")||"Sin identidades declaradas"}</p>}
          <p className="om-nota break-all">Registros autorizados: {p.registros.join(", ")}</p><p className="om-nota break-all">Declaraciones: {p.declaraciones.join(", ")}</p>{p.lock_artefactos&&<p className="om-nota break-all">Lock de artefactos e integridad SHA-256: {p.lock_artefactos}</p>}
          <details><summary>Comandos técnicos autorizados</summary><p className="om-nota break-all">Adquirir: {JSON.stringify(p.comando)}</p>{p.resolver&&<p className="om-nota break-all">Resolver: {JSON.stringify(p.resolver)}</p>}<p className="om-nota break-all">Verificar: {JSON.stringify(p.verificar)}</p></details>
        </div>)}
      </div> : plan.runtime?.perfil==="node-postgres-v1" ? <div className="om-orq-box"><h4>Aplicación local con PostgreSQL (experimental)</h4><p className="om-nota">Backend y base de datos en Docker Compose, con datos de prueba separados.</p></div> : plan.runtime && <div className="om-orq-box"><h4>Aplicación local con datos</h4><p className="om-nota">OpenMeld iniciará el panel y su API en un único enlace local. Los datos de prueba se separan de los datos de uso. Este perfil no incluye autenticación ni SSO: no introducir información sensible.</p><p className="om-nota">Registros: {Object.keys(plan.runtime.contrato.colecciones??{}).join(", ")}</p></div>}
      {!!plan.bloqueos.length && <div role="status" className="om-orq-warning"><strong>Antes de continuar</strong><ul>{plan.bloqueos.map((b,i)=><li key={i}>{b}</li>)}</ul></div>}
      <ul className="om-orq-list">
        {plan.componentes.map(c=><li key={c.repo}><span className="break-all">{c.repo}<small className="block text-muted-foreground">{c.licencia} · {c.commit.slice(0,12)}{c.estrategia==="fuente"?" · Fuente de reutilización (sin instalación)":""}</small></span><span className="text-xs">{c.seguridad.estado==="sin_hallazgos"?"Sin hallazgos":c.seguridad.estado==="con_avisos"?"Con advertencias de GuardDog":"Revisión pendiente o bloqueada"}</span></li>)}
      </ul>
      {!!plan.propuesta.cobertura.length && <details><summary>Cómo se cubrirán los requisitos</summary><ul className="om-orq-details">{plan.propuesta.cobertura.map((c,i)=><li key={i}><strong>{c.requisito}</strong><p>{c.enfoque}</p><small>{c.repos.join(", ")||"Sin base identificada"}</small></li>)}</ul></details>}
      {!!plan.propuesta.pendientes.length && <div><h4>Pendientes identificados</h4><ul className="om-orq-details">{plan.propuesta.pendientes.map((c,i)=><li key={i}>{c}</li>)}</ul></div>}
      {plan.historias && <div className="om-v2-historias">
        <h4>Lo que vamos a comprobar</h4>
        <p className="om-nota">Cada requisito tiene su propia revisión. Una prueba pendiente no cuenta como completada.</p>
        {plan.historias.map(h=><details key={h.id} className="om-v2-historia">
          <summary><span>{h.criterio}</span><span className="om-v2-estado">{h.comprobacion?"Prueba prevista":"Revisión necesaria"}</span></summary>
          <p>{h.enfoque}</p>
          {h.trasplante&&<details><summary>Contrato de trasplante ({h.trasplante.estado})</summary><p className="om-nota">Destinos autorizados: {h.trasplante.destinos.join(", ")||"sin cambios"}</p>{h.trasplante.fuentes.map(f=><div key={f.repo}><strong>{f.repo}</strong><p className="om-nota">{f.estrategia} · {f.mapa.archivos.length} archivos · {f.mapa.sin_resolver.length} referencias sin resolver</p><ul className="om-orq-details">{f.mapa.semillas.map(r=><li key={r}>{r}</li>)}{f.compatibilidad.map(d=><li key={d.paquete}>{d.paquete}: {d.estado} ({d.origen.join(", ")||"?"} → {d.destino.join(", ")||"no declarado"})</li>)}</ul></div>)}</details>}
            {h.delta_propio&&<p className="om-nota"><strong>Delta propio (SPARI):</strong> {h.delta_propio}</p>}
          {!!h.evidencias_reuso?.length&&<details><summary>Evidencias de reutilización</summary><ul className="om-orq-details">{h.evidencias_reuso.map(e=><li key={e.id}><a href={`https://github.com/${e.repo}/blob/${e.commit}/${e.ruta.split("/").map(encodeURIComponent).join("/")}`} target="_blank" rel="noreferrer">{e.repo}/{e.ruta}</a> <small>fragmento {e.desde}–{e.hasta}</small></li>)}</ul></details>}
          {!!h.trasplante?.activos?.length&&<details><summary>Activos donantes por autorizar ({h.trasplante.activos.length})</summary><ul className="om-orq-details">{h.trasplante.activos.map(a=><li key={a.destino}><strong className="break-all">{a.destino}</strong><p className="om-nota break-all">{a.repo}/{a.ruta} · {a.formato.toUpperCase()} · {a.bytes} bytes · {a.licencia}</p><p className="om-nota break-all">Commit: {a.commit} · SHA-256: {a.sha256}</p></li>)}</ul><p className="om-nota">Copia exacta del activo aprobado. La integración funcional se comprueba después.</p></details>}
          <p className="om-nota">{h.repos.length?`Reutiliza: ${h.repos.join(", ")}`:"Sin fuente confirmada"}</p>
          {h.comprobacion?.tipo==="recorrido" && <ol className="om-orq-details">{h.comprobacion.pasos?.map((p,i)=><li key={i}>{p.accion} · {p.nombre}{p.valor?" · "+p.valor:""}</li>)}</ol>}
          {h.comprobacion && h.comprobacion.tipo!=="recorrido" && <p className="om-nota">{h.comprobacion.tipo==="dato_persistente"?`Comprobar lectura, escritura y reinicio del registro «${h.comprobacion.coleccion}»`:h.comprobacion.tipo==="boton_y_texto"?`Pulsar «${h.comprobacion.boton}» y comprobar «${h.comprobacion.texto}»`:h.comprobacion.tipo==="comando"?`Ejecutar la entrada aprobada con argumentos ${JSON.stringify(h.comprobacion.argumentos??[])} y comprobar salida exacta: «${h.comprobacion.texto}»`:`Comprobar texto visible: «${h.comprobacion.texto}»`}</p>}
          {!!h.comprobacion?.archivos?.length&&<details><summary>Archivos de resultado esperados ({h.comprobacion.archivos.length})</summary><ul className="om-orq-details">{h.comprobacion.archivos.map(a=><li key={a.ruta}><strong className="break-all">{a.ruta}</strong>{a.sha256?<p className="om-nota break-all">SHA-256: {a.sha256}</p>:<pre className="whitespace-pre-wrap break-all text-xs">{a.texto}</pre>}</li>)}</ul></details>}
          <p className="om-nota">{h.archivos.length?`Archivos autorizados: ${h.archivos.join(", ")}`:"Sin cambios de archivo autorizados"}</p>
          {!!h.nuevos?.length && <p className="om-nota">Archivos nuevos por autorizar: {h.nuevos.join(", ")}</p>}
          {!!h.subtareas?.length && <ol className="om-orq-details">{h.subtareas.map((t,i)=><li key={i}><strong>{t.enfoque}</strong><small className="block text-muted-foreground">{t.fragmentos.map(f=>f.archivo+" ("+f.desde+"–"+f.hasta+")").join(", ")}</small></li>)}</ol>}
          {!!h.depende.length && <p className="om-nota">Depende de: {h.depende.join(", ")}</p>}
          <p className="om-nota">Ejecutor: {h.modelo.modelo}</p>
        </details>)}
      </div>}
      <details><summary>Tareas técnicas</summary><ol className="om-orq-details">{plan.tareas.map(t=><li key={t.id}>{t.titulo}<small className="block text-muted-foreground">{t.prueba}</small></li>)}</ol></details>
      {!!plan.criterios.length && <details><summary>Criterios de aceptación (por verificar)</summary><ul className="om-orq-details">{plan.criterios.map((c,i)=><li key={i}>{c}</li>)}</ul></details>}
      <label className="om-orq-adjust">¿Quieres ajustar el plan?
        <textarea rows={3} maxLength={2000} value={ajuste} disabled={ocupado} onChange={e=>{setAjuste(e.target.value);setSucio(true);}} placeholder="Describe lo que cambiarías…"/>
      </label>
    </div>}
    {(error||proyecto.error_plan) && <p role="alert" className="om-error">{error||proyecto.error_plan}</p>}
    <div className="om-acciones">
      <button type="button" className="om-btn-suave" disabled={ocupado||incompleto} onClick={()=>void accion(()=>api.plan(proyecto.id,modo==="manual"?roles:{},ajuste,ciclos))}>{ocupado?"Enviando…":plan?"Actualizar plan":"Preparar plan"}</button>
      {plan && <button type="button" className="om-chat-send" disabled={ocupado||sucio||!!plan.bloqueos.length||incompleto}
        onClick={()=>void accion(()=>api.confirmarPlan(proyecto.id,plan.version))}><Check size={16}/> Confirmar plan y construir</button>}

    </div>
  </section>
}
