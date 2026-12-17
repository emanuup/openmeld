// En desarrollo la API va por el proxy de Vite; en producción, VITE_API_URL apunta al backend.
export const API = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? "";

export type Estado = "trabajando" | "entrevista" | "esperando_aprobacion" | "orquestacion" | "pausado" | "listo" | "error";

export type ProteccionControl={id:string;nombre:string;estado:string;detalle:string};
export type ProteccionRepo={repo:string;estado:string;commit?:string;detalle?:string;controles:ProteccionControl[]};
export type ProteccionResumen={estado:"analizando"|"finalizada";total:number;sugeridas?:number;repositorios:ProteccionRepo[]};
export interface EventoAgente {
  t: string;
  agente: string;
  estado: "trabajando" | "listo" | "pregunta" | "esperando" | "error";
  mensaje: string;
  datos?: Record<string, unknown> | null;
}

export interface Pregunta { id: string; pregunta: string; ejemplo: string }
export interface Criterio { nombre: string; ok: boolean; detalle: string }

export interface Candidato {
  bloqueo_seleccion?:string|null;
  repo: string;
  url: string;
  descripcion: string;
  estrellas: number;
  licencia: string;
  licencia_veredicto?: "aprobada" | "con_aviso" | "excluida";
  ultimo_cambio: string;
  constructor: string | null;
  riesgos: string[];
  criterios: Criterio[];
  puntos: number;
  calificacion?: {
    estado: "evaluada" | "pendiente";
    puntos?: number;
    cobertura?: string;
    calidad_arquitectura?: string;
    reutilizacion?: string;
    esfuerzo_adaptacion?: string;
    compatibilidad?: string;
    licencias?: string;
    referencias?: string[];
    complementos?: string[];
    priorizar?: boolean;
    decisiones_reuso?: {capacidad:string;decision:string;motivo:string;repos:string[];referencias:string[];delta_propio:string;estado_fuentes?:{repo:string;estado:string}[]}[];
    evidencias_reuso?: {id:string;repo:string;commit:string;ruta:string;desde:number;hasta:number}[];
  };
  excluido: boolean;
  razon_exclusion: string | null;
  verificada: boolean;
  recomendado: boolean;
  pertinente?: boolean;
  capacidades_spari?: string[];
  analisis_trasplante?:{estado:string;archivos?:number;paquetes?:string[];rutas?:number;sin_resolver?:number;truncado?:boolean;omitidos?:number;motivo?:string};
  motivo_coincidencia?:string;
  coincidencia_nivel?:string;
  evidencia_inspeccion?:{id:string;repo:string;commit:string;ruta:string;desde:number;hasta:number}[];
  sugerida?: boolean;
  commit?: string;
  stack?: string[];
  stack_compatibilidad?: {estado:string; faltantes:string[]};
  seguridad?: { estado: "pendiente" | "bloqueado" | "sin_hallazgos" | "con_avisos"; pruebas: {nombre:string; estado:string; detalle:string}[] };
  autenticacion?: { sso: string; api: string; evidencia_sso: string[]; evidencia_api: string[] };

}

export interface Cambio { archivo: string; motivo: string; aplicado: boolean; razon?: string; origen: string; buscar?: string; reemplazar?: string }
export interface Resultado { id: string; nombre: string; categoria: string; herramienta: string; estado: "ok" | "aviso" | "fallo" | "omitida"; detalle: string; segundos: number }
export interface Uso { entrada: number; salida: number; llamadas: number; tope: number | null; agotado: boolean; presupuesto_usuario?:boolean }

export interface Requisitos {
  nombre_negocio: string;
  tipo: string;
  productos: string[];
  publico: string;
  colores: string[];
  tono: string;
  funcionalidades: string[];
  textos: { eslogan: string; titular_portada: string; subtitulo_portada: string; boton_portada: string };
  fuera_de_alcance: string[];
  objetivo?: string;
  restricciones?: string[];
  stack_requerido?: string[];
  criterios_aceptacion?: string[];
  compatible_mvp?: boolean;
  motivo_limite?: string;
}

export interface InformeEjecucion {
  titulo:string;proyecto:string;estado:string;veredicto:string;nota:string;
  secciones:{titulo:string;nota:string;metricas:{nombre:string;valor:number|null}[];filas:{titulo:string;detalle:string;estado:string|null}[]}[];
}
export interface RevisionEvidencias {
  id?:string;estado:"pendiente"|"en_curso"|"completada"|"interrumpida"|"desactualizada";
  tipo?:string;iniciada_en?:string|null;completada_en?:string|null;vigente?:boolean;motivo?:string;
  informe?:{
    version:number;estado:string;veredicto:string;conclusion:string;fecha:string;
    cobertura:Record<string,number>;
    cobertura_por_control?:Record<string,{total:number;vigente:number;pendiente:number;vencido:number;bloqueado:number;no_ejecutado:number}>;
    fuentes_reutilizadas:number;fuentes_revisadas:number;fuentes_sin_checkpoint:number;
    consumo:{entrada:number;salida:number;llamadas:number;tokens:number;por_tarea:Record<string,{entrada:number;salida:number;llamadas:number}>};
    contraste:string;motivo_interrupcion?:string|null;nota:string;validacion_ia?:{estado:"completada"|"error"|"en_curso"|"historica"|"no_ejecutada"|"fallida"|"interrumpida";decision:"continuar"|"revisar"|null;motivo:string;fuentes:string[];fecha?:string;fecha_original?:string;huella?:string}|null;
  }|null;
}

export interface ProyectoResumen {
  id: string;
  descripcion: string;
  nombre?: string | null;
  status: Estado;
  actualizado?: string | null;
  revision_requisitos?: boolean;
  puede_retomar_entrevista?: boolean;
}

export type RolIA="orquestador"|"planificador"|"ejecutores"|"validador";
export interface MotorRol { proveedor:string; modelo:string }
export interface HistoriaPlan {
  id:string; criterio:string; repos:string[]; enfoque:string; archivos:string[]; nuevos?:string[]; depende:string[];
  trasplante?:{estado:string;destinos:string[];activos?:{repo:string;ruta:string;destino:string;commit:string;sha256:string;bytes:number;formato:string;licencia:string}[];fuentes:{repo:string;commit:string;estrategia:string;mapa:{semillas:string[];archivos:{ruta:string}[];sin_resolver:unknown[];compartidos:string[];pruebas:string[]};compatibilidad:{paquete:string;estado:string;origen:string[];destino:string[]}[]}[]};
  spari?:boolean;delta_propio?:string;evidencias_reuso?:{id:string;repo:string;commit:string;ruta:string;desde:number;hasta:number}[];
  comprobacion?:{tipo:string;texto:string;boton:string;coleccion?:string;pasos?:{accion:string;rol:string;nombre:string;valor:string}[];argumentos?:string[];archivos?:{ruta:string;texto?:string;sha256?:string}[]}|null; tipo:string;
  subtareas?:{enfoque:string;referencias:string[];fragmentos:{archivo:string;desde:number;hasta:number}[]}[];
  modelo:MotorRol; estado:string; intentos:number; revision?:{decision:string;evidencia:string}|null;
  evidencia?:string|null; uso?:{entrada?:number;salida?:number;llamadas?:number};
}
export interface PlanIntegracion {
  esquema?:number; historias?:HistoriaPlan[];
  trasplante_version?:string;trasplante_hash?:string;
  runtime?:{perfil:string;contrato:{colecciones?:Record<string,unknown>;modo?:string;recursos_aux?:{cpus:number;memoria_mib:number;timeout_seg:number};
    servicios?:{nombre:string;imagen:string;comando?:string[];recursos_build?:{cpus:number;memoria_mib:number;timeout_seg:number};recursos_runtime?:{cpus:number;memoria_mib:number;timeout_seg:number}}[];
    aprovisionamiento?:{servicio:string;declaraciones:string[];registros:string[];avisos?:{purl:string;licencia:string}[];licencias_dinamicas?:string[];lock_artefactos?:string|null;comando:string[];verificar:string[];resolver?:string[]|null}[]}};
  capacidades?:{modo:string;subagentes_nativos:boolean;escritura:string;lecturas_independientes:boolean;presupuesto:string;pruebas:string[]};
  version:string; ciclos?:number|null; aprobado:boolean; alcance:string; bloqueos:string[]; criterios:string[];
  componentes:{repo:string;commit:string;licencia:string;estrategia?:string;seguridad:{estado:string}}[];
  tareas:{id:string;titulo:string;componente:string;depende:string[];rol:RolIA;prueba:string;estado:string}[];
  propuesta:{resumen:string;cobertura:{requisito:string;repos:string[];enfoque:string}[];pendientes:string[];coordinacion?:{resumen:string;riesgos:string[]}};
  roles:Record<RolIA,MotorRol>;
}
export interface FuenteRecomendada {
  repo:string; aporte:string; referencias:string[]; commit:string; licencia:string;
  seguridad:string; autenticacion?:Candidato["autenticacion"]; evidencias:NonNullable<Candidato["evidencia_inspeccion"]>;
}
export interface RecomendacionIA {
  revisados?:number;
  estado:"lista"|"alternativas"|"sin_fuentes"|"pendiente"|"desactualizada"|"error";
  origen:"ia"|"controles"; version?:string; fecha?:string; motivo:string;
  revision_informe?:{decision:"continuar"|"revisar";motivo:string;fuentes:string[]}|null;
  integracion?:string; pendientes?:string[]; orientacion?:string;
  base?:FuenteRecomendada|null; complementos?:FuenteRecomendada[];
  descartes?:{repo:string;motivo:string}[];
}
export interface Proyecto {
  id: string;
  descripcion: string;
  status: Estado;
  error?: string;
  events: EventoAgente[];
  requisitos_confirmados?:boolean;
  proteccion_reintento?:boolean;
  proteccion_repetible?:boolean;
  revalidacion_selectiva_disponible?:boolean;
  dictamen_evidencias?:{estado:string;origen:string;mensaje:string;total:number;calificados:number;sin_calificar:number;concluyentes:number;pendientes:number;bloqueados:number;vigentes:number;por_contrastar:number;cobertura_por_control?:Record<string,{total:number;vigente:number;pendiente:number;vencido:number;bloqueado:number;no_ejecutado:number}>};
  revision_evidencias?:RevisionEvidencias|null;
  investigacion_reintento?:boolean;
  investigacion_detener?:boolean;
  preguntas?: Pregunta[];
  ronda?: number;
  revision_requisitos?: boolean;
  puede_retomar_entrevista?: boolean;
  preguntas_previas?: Pregunta[];
  respuestas_previas?: Record<string, string>;
  requisitos?: Requisitos;
  candidatos?: Candidato[];
  seleccion?:string[];
  plan_integracion?:PlanIntegracion|null;
  roles_ia?:Partial<Record<RolIA,MotorRol>>;
  error_plan?:string|null;
  etapa_orquestacion?:string;
  pausa_solicitada?:boolean;
  correcciones?:number;
  aceptacion?:{criterio:string;estado:string;evidencia?:string;e2e?:{suite:string;casos:{escenario:string;estado:string;pasos:{paso:number;accion:string;nombre:string;estado:string}[]}[]};regresiones?:{caso:{id:string;motivo:string};estado:string}[];pasos?:{paso:number;accion:string;nombre:string;estado:string}[];exploracion?:{estado:string;detalle:string;pasos:{accion:string;nombre:string;estado:string}[]}}[];
  resultado_funcional?:"revision"|"verificado"|null;
  recomendado?: string | null;
  por_que?: string;
  motivo_calificacion?: string;
  recomendacion_ia?:RecomendacionIA;
  puede_generar_recomendacion?:boolean;
  calificaciones_pendientes?:string[];
  fuentes_admisibles_recomendacion?:string[];
  solo_complementos?:string[];
  ampliacion_disponible?:{verificar:number;evaluar:number}|null;
  resultado_ampliacion?:{mensaje:string;revisados:{repo:string;aporte:boolean;motivo?:string}[]}|null;
  base?: string;
  adaptacion?: { resumen: string; cambios: Cambio[]; vista_previa: Cambio[]; con_modelo: boolean; corregido?: boolean };
  validacion?: Resultado[];
  informe?: { resumen: string; problemas: { gravedad: string; problema: string; correccion: string }[] };
  veredicto?: "funciona" | "funciona_con_avisos" | "no_funciona";
  aislamiento?: string;
  vista_previa?: string | null;
  uso: Uso;
  entrega: boolean;
  carpeta_disponible?:boolean;
  runtime_version?:string|null;
  proveedor_ia?: string | null;
  modelo_ia?: string | null;
}

export interface ConexionIA {
  id: string;
  nombre: string;
  riesgo: "bajo" | "medio" | "alto";
  conectado: boolean;
  disponible?: boolean;
  aviso?: string;
  proximamente?: boolean;
  instalado?: boolean;
  compatible?: boolean;
  url_instalacion?: string;
  comando_instalacion?: string;
  modo_equipo?: boolean;
  login_publico?: boolean;
  cuenta_compartida?: boolean;
  bloqueo_ejecucion?: string | null;
  estado_consulta?: "verificado" | "no_verificado";
}

const sesion = (() => {
  const alfabeto = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_-";
  let s = localStorage.getItem("openforge_sesion");
  // Regenerar si el id viejo no cumple el patrón del backend
  if (!s || !/^[A-Za-z0-9_-]{16,64}$/.test(s)) {
    const b = crypto.getRandomValues(new Uint8Array(24));
    s = Array.from(b, (n) => alfabeto[n % alfabeto.length]).join("");
    localStorage.setItem("openforge_sesion", s);
  }
  return s;
})();

const cabeceras = (extra?: HeadersInit): HeadersInit => ({
  "Content-Type": "application/json",
  "X-Sesion": sesion,
  ...extra,
});

async function json<T>(r: Response): Promise<T> {
  if (!r.ok) {
    const texto = await r.text().catch(() => "");
    let detalle = "";
    try {
      const cuerpo = JSON.parse(texto) as { detail?: unknown };
      detalle = typeof cuerpo.detail === "string" ? cuerpo.detail : "";
    } catch {
      detalle = texto.slice(0, 200);
    }
    throw new Error(detalle || `Error ${r.status}`);
  }
  return r.json();
}

async function pedir<T>(ruta: string, init?: RequestInit): Promise<T> {
  let r: Response;
  try {
    r = await fetch(`${API}${ruta}`, init);
  } catch {
    throw new Error("No pudimos hablar con la API. Espera unos segundos (puede estar despertando) e inténtalo de nuevo.");
  }
  return json<T>(r);
}

const enviar = (ruta: string, cuerpo: unknown) =>
  pedir(ruta, { method: "POST", headers: cabeceras(), body: JSON.stringify(cuerpo) });

export interface EstadoIA {
  modo_prueba: boolean;
  proveedores: { id: string; nombre: string; conectado: boolean; modelo: string | null }[];
  tareas: Record<string, string>;
  tope_tokens_por_proyecto: number | null;
}

export interface IdentidadCLI {
  correo: string | null; workspace: string | null; plan: string | null; tipo: string | null;
  directorio: string; conectado: boolean; modelo?: string | null; fuente?: string | null;
  origen?: string; guia?: string;
  estado_identidad?: "verificada" | "parcial" | "no_expuesta" | "no_disponible" | "error" | "sin_conexion" | "no_integrada";
}
export interface ConexionClave { id: string; nombre: string; modelo: string | null; conectado: boolean; recordar?: boolean; guardado_disponible?: boolean; estado_consulta?: "verificado" | "no_verificado"; url_clave?: string; url_modelos?: string }
export interface ModeloIA { id: string; nombre: string; verificado?: boolean; bloqueo?: string }
export interface MetadataModelo { reasoning?: boolean; structured_output?: boolean; tool_call?: boolean; context_tokens?: number; output_tokens?: number; release_date?: string; last_updated?: string; input?: string[]; output?: string[] }
export interface MetadataModelos { fuente: string; estado: string; actualizado_en?: number; modelos: Record<string, MetadataModelo> }
export interface CatalogoModelos { modelos: ModeloIA[]; actual: string | null; fuente: string; estado: "listado" | "no_disponible" | "no_expuesto"; origen?: string; consultado_en?: string; completo?: boolean; actual_listado?: boolean | null; error?: string; ultima_respuesta_correcta?: string | null }
export interface VersionCLI { id: string; instalada: boolean; version_instalada?: string | null; huella_binario?: string | null; version_estable?: string | null; estado: string; estado_publicacion?: string; fuente?: string | null; fuente_local?: string | null; consultado_en?: string; guia: string; }
export interface CatalogoLocalCLI { estado: string; modelos: ModeloIA[]; seleccionable: false; fuente?: string; origen?: string }
export interface ModeloLLMLocal extends ModeloIA { cargado: boolean; disponible: boolean }
export interface MotorLLMLocal { id:string; nombre:string; instalado:boolean; activo:boolean; version:string|null; estado:string; modelos:ModeloLLMLocal[] }
export const conexiones = {
  probar: (p:string,modelo:string,signal?:AbortSignal) => pedir<{ok:boolean;modelo:string;entrada:number;salida:number}>(`/api/conexiones/${encodeURIComponent(p)}/probar`, {method:"POST",headers:cabeceras(),body:JSON.stringify({modelo}),cache:"no-store",signal:signal?AbortSignal.any([signal,AbortSignal.timeout(330000)]):AbortSignal.timeout(330000)}),
  llmLocales: (signal?:AbortSignal) => pedir<MotorLLMLocal[]>("/api/conexiones/llm-locales",{headers:cabeceras(),cache:"no-store",signal:signal?AbortSignal.any([signal,AbortSignal.timeout(18000)]):AbortSignal.timeout(18000)}),
  modelosLocalesCLI: (p:string,signal:AbortSignal) => pedir<CatalogoLocalCLI>(`/api/conexiones/modelos-locales-cli/${p}`,{headers:cabeceras(),cache:"no-store",signal:AbortSignal.any([signal,AbortSignal.timeout(35000)])}),
  versionesCLI: (forzar = false, signal?: AbortSignal) => pedir<VersionCLI[]>(`/api/conexiones/versiones-cli?forzar=${forzar}`, { headers: cabeceras(), cache: "no-store", signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(65000)]) : AbortSignal.timeout(65000) }),
  metadatos: (p: string, signal?: AbortSignal) => pedir<MetadataModelos>(`/api/conexiones/api-key/${p}/metadatos`, { headers: cabeceras(), cache: "no-store", signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(40000)]) : AbortSignal.timeout(40000) }),
  modelosClave: (p: string, clave: string) => pedir<CatalogoModelos>(`/api/conexiones/api-key/${p}/modelos`, { method: "POST", headers: cabeceras(), body: JSON.stringify({clave}), cache: "no-store", signal: AbortSignal.timeout(25000) }),
  modelos: (p: string, signal?: AbortSignal, forzar = true) => pedir<CatalogoModelos>(`/api/conexiones/${p}/modelos${forzar ? "" : "?forzar=false"}`, { headers: cabeceras(), cache: "no-store", signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(45000)]) : AbortSignal.timeout(45000) }),
  claves: () => pedir<ConexionClave[]>("/api/conexiones/api-key", { headers: cabeceras(), cache:"no-store", signal:AbortSignal.timeout(15000) }),
  conectarClave: (id: string, clave: string, modelo: string, recordar: boolean) => enviar(`/api/conexiones/api-key/${id}`, { clave, modelo, recordar }),
  borrarClave: (id: string) => pedir(`/api/conexiones/api-key/${id}`, { method: "DELETE", headers: cabeceras() }),
  salud: () => pedir<{ ia: EstadoIA }>("/api/health").then((r) => r.ia),
  listar: () => pedir<ConexionIA[]>("/api/conexiones", { headers: cabeceras(), cache:"no-store", signal:AbortSignal.timeout(40000) }),
  iniciar: (p: string, dispositivo = false) =>
    pedir<{ conectado?: boolean; url?: string; terminal?: boolean; codigo?: string; pide_codigo?: boolean }>(`/api/conexiones/${p}/iniciar${dispositivo ? "?dispositivo=true" : ""}`, {
      method: "POST",
      headers: cabeceras(),
      signal: AbortSignal.timeout(65000),
    }),
  codigo: (p: string, codigo: string) =>
    pedir(`/api/conexiones/${p}/codigo`, { method: "POST", headers: cabeceras(), body: JSON.stringify({ codigo }) }),
  identidad: (p: string) => pedir<IdentidadCLI>(`/api/conexiones/${p}/identidad`, { headers: cabeceras(), cache: "no-store", signal: AbortSignal.timeout(40000) }),
  estado: (p: string) => pedir<{ estado: string; mensaje?: string }>(`/api/conexiones/${p}/estado`, { headers: cabeceras(), cache: "no-store", signal: AbortSignal.timeout(15000) }),
  borrar: (p: string) => pedir(`/api/conexiones/${p}`, { method: "DELETE", headers: cabeceras() }),
};

export type EstadoRuntime={estado:"activo"|"detenido"|"no_disponible";url?:string};
export const api = {
  eliminarProyecto: (id: string) => pedir<{ok:boolean}>(`/api/projects/${encodeURIComponent(id)}`, {method:"DELETE",headers:cabeceras(),cache:"no-store"}),
  historial: (signal?:AbortSignal) => pedir<ProyectoResumen[]>("/api/projects", {headers:cabeceras(), cache:"no-store", signal:signal ? AbortSignal.any([signal,AbortSignal.timeout(10000)]) : AbortSignal.timeout(10000)}),
  crear: (descripcion: string, conexion?: string | null, modelo?: string | null,presupuesto_tokens:number|null=null, spari=false, trasplante=false) =>
    enviar("/api/projects", { descripcion, ...(conexion ? { conexion } : {}), ...(modelo ? { modelo } : {}), presupuesto_tokens, spari, trasplante }) as Promise<{ id: string }>,
  presupuesto:(id:string,tokens:number|null)=>pedir<Uso>(`/api/projects/${encodeURIComponent(id)}/budget`,{method:"PUT",headers:cabeceras(),body:JSON.stringify({tokens})}),
  informeEjecucion:(id:string)=>pedir<InformeEjecucion>(`/api/projects/${encodeURIComponent(id)}/execution-report`,{headers:cabeceras(),cache:"no-store"}),
  descargarInformeEjecucion:async(id:string)=>{
    const r=await fetch(`${API}/api/projects/${encodeURIComponent(id)}/execution-report?formato=md`,{headers:cabeceras(),cache:"no-store"});
    if(!r.ok){await json(r);return;}
    const url=URL.createObjectURL(await r.blob());
    try{
      const a=document.createElement("a");a.href=url;a.download=`informe-openmeld-${id.slice(0,8)}.md`;
      document.body.appendChild(a);a.click();a.remove();
    }finally{window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  },
  descargarInforme:async(id:string)=>{
    const r=await fetch(`${API}/api/projects/${encodeURIComponent(id)}/requirements-report`,{headers:cabeceras(),cache:"no-store"});
    if(!r.ok){await json(r);return;}
    const url=URL.createObjectURL(await r.blob());
    try{
      const a=document.createElement("a");a.href=url;a.download=`requisitos-${id.slice(0,8)}.md`;
      document.body.appendChild(a);a.click();a.remove();
    }finally{window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  },
  proyecto: (id: string) => pedir<Proyecto>(`/api/projects/${encodeURIComponent(id)}`,{cache:"no-store",signal:AbortSignal.timeout(15000)}),
  reintentarInvestigacion:(id:string)=>enviar(`/api/projects/${encodeURIComponent(id)}/investigation/retry`,{}),
  buscarAlternativas:(id:string,orientacion="")=>enviar(`/api/projects/${encodeURIComponent(id)}/investigation/alternatives`,{orientacion}),
  calificarPendientes:(id:string)=>enviar("/api/projects/"+encodeURIComponent(id)+"/assembly/explore?solo_calificar=true",{}),
  explorarPiezas:(id:string)=>enviar(`/api/projects/${encodeURIComponent(id)}/assembly/explore`,{}),
  recomendar:(id:string,forzar=false)=>enviar(`/api/projects/${encodeURIComponent(id)}/recommendation${forzar?"?forzar=true":""}`,{}),
  detenerInvestigacion:(id:string)=>enviar(`/api/projects/${encodeURIComponent(id)}/investigation/stop`,{}),
  reintentarProteccion:(id:string,repetir=false)=>enviar(`/api/projects/${encodeURIComponent(id)}/protection/retry${repetir?"?repetir=true":""}`,{}),
  responder: (id: string, respuestas: Record<string, string>, ajuste?: string) => enviar(`/api/projects/${id}/answers`, { respuestas, ...(ajuste ? {ajuste} : {}) }),
  seleccion: (id:string,repos:string[],recomendacion_version?:string)=>pedir<{ok:boolean}>(`/api/projects/${id}/selection`,{method:"PUT",headers:cabeceras(),body:JSON.stringify({repos,recomendacion_version})}),
  abrirOrquestacion: (id:string)=>enviar(`/api/projects/${id}/orchestration`,{}),
  plan: (id:string,roles:Partial<Record<RolIA,MotorRol>>,ajuste:string,ciclos:number|null=null)=>enviar(`/api/projects/${id}/plan`,{roles,ajuste,ciclos}),
  pausarPlan:(id:string)=>enviar(`/api/projects/${id}/pause`,{}),
  retomarPlan:(id:string)=>enviar(`/api/projects/${id}/resume`,{}),
  confirmarPlan: (id:string,version:string)=>enviar(`/api/projects/${id}/confirm-plan`,{version}),
  aprobar: (id: string, repo: string) => enviar(`/api/projects/${id}/approve`, { repo }),
  eventos: (id: string) => new EventSource(`${API}/api/projects/${encodeURIComponent(id)}/events`),
  runtime:(id:string)=>pedir<EstadoRuntime>(`/api/projects/${encodeURIComponent(id)}/runtime`,{headers:cabeceras(),cache:"no-store"}),
  iniciarRuntime:(id:string)=>pedir<EstadoRuntime>(`/api/projects/${encodeURIComponent(id)}/runtime/start`,{method:"POST",headers:cabeceras()}),
  detenerRuntime:(id:string)=>pedir<EstadoRuntime>(`/api/projects/${encodeURIComponent(id)}/runtime/stop`,{method:"POST",headers:cabeceras()}),
  carpeta:(id:string)=>pedir<{ruta:string}>(`/api/projects/${encodeURIComponent(id)}/folder`,{headers:cabeceras(),cache:"no-store"}),
  abrirCarpeta:(id:string)=>enviar(`/api/projects/${encodeURIComponent(id)}/folder/open`,{}),
  descargarEntrega: async (id:string) => {
    const r=await fetch(`${API}/api/projects/${encodeURIComponent(id)}/entrega.zip`,{headers:cabeceras(),cache:"no-store"});
    if(!r.ok){await json(r);return;}
    const url=URL.createObjectURL(await r.blob());
    try{
      const a=document.createElement("a");
      a.href=url;a.download=`openmeld-${id.slice(0,8)}.zip`;
      document.body.appendChild(a);a.click();a.remove();
    }finally{window.setTimeout(()=>URL.revokeObjectURL(url),1000);}
  },
  previaUrl: (ruta: string) => `${API}${ruta}`,
};
