// En desarrollo la API va por el proxy de Vite; en producción, VITE_API_URL apunta al backend.
export const API = (import.meta.env.VITE_API_URL as string | undefined)?.replace(/\/$/, "") ?? "";

export type Modo = "personal" | "comercial";
export type Estado = "trabajando" | "entrevista" | "esperando_aprobacion" | "listo" | "error";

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
  repo: string;
  url: string;
  descripcion: string;
  estrellas: number;
  licencia: string;
  ultimo_cambio: string;
  constructor: string | null;
  riesgos: string[];
  criterios: Criterio[];
  puntos: number;
  excluido: boolean;
  razon_exclusion: string | null;
  verificada: boolean;
  recomendado: boolean;
}

export interface Cambio { archivo: string; motivo: string; aplicado: boolean; razon?: string; origen: string; buscar?: string; reemplazar?: string }
export interface Resultado { id: string; nombre: string; categoria: string; herramienta: string; estado: "ok" | "aviso" | "fallo" | "omitida"; detalle: string; segundos: number }
export interface Uso { entrada: number; salida: number; llamadas: number; tope: number; agotado: boolean }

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
}

export interface Proyecto {
  id: string;
  descripcion: string;
  modo: Modo;
  status: Estado;
  error?: string;
  events: EventoAgente[];
  preguntas?: Pregunta[];
  ronda?: number;
  requisitos?: Requisitos;
  candidatos?: Candidato[];
  recomendado?: string | null;
  por_que?: string;
  base?: string;
  adaptacion?: { resumen: string; cambios: Cambio[]; vista_previa: Cambio[]; con_modelo: boolean; corregido?: boolean };
  validacion?: Resultado[];
  informe?: { resumen: string; problemas: { gravedad: string; problema: string; correccion: string }[] };
  veredicto?: "funciona" | "funciona_con_avisos" | "no_funciona";
  aislamiento?: string;
  vista_previa?: string | null;
  uso: Uso;
  entrega: boolean;
  proveedor_ia?: string | null;
}

export interface ConexionIA {
  id: string;
  nombre: string;
  riesgo: "bajo" | "medio" | "alto";
  conectado: boolean;
  disponible?: boolean;
  aviso?: string;
  proximamente?: boolean;
  modo_equipo?: boolean;
  login_publico?: boolean;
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

export const conexiones = {
  listar: () => pedir<ConexionIA[]>("/api/conexiones", { headers: cabeceras() }),
  iniciar: (p: string) =>
    pedir<{ url: string; codigo?: string; pide_codigo?: boolean }>(`/api/conexiones/${p}/iniciar`, {
      method: "POST",
      headers: cabeceras(),
    }),
  codigo: (p: string, codigo: string) =>
    pedir(`/api/conexiones/${p}/codigo`, { method: "POST", headers: cabeceras(), body: JSON.stringify({ codigo }) }),
  estado: (p: string) => pedir<{ estado: string }>(`/api/conexiones/${p}/estado`, { headers: cabeceras() }),
  borrar: (p: string) => pedir(`/api/conexiones/${p}`, { method: "DELETE", headers: cabeceras() }),
};

export const api = {
  crear: (descripcion: string, modo: Modo, conexion?: string | null) =>
    enviar("/api/projects", { descripcion, modo, ...(conexion ? { conexion } : {}) }) as Promise<{ id: string }>,
  proyecto: (id: string) => pedir<Proyecto>(`/api/projects/${id}`),
  responder: (id: string, respuestas: Record<string, string>) => enviar(`/api/projects/${id}/answers`, { respuestas }),
  aprobar: (id: string, repo: string) => enviar(`/api/projects/${id}/approve`, { repo }),
  eventos: (id: string) => new EventSource(`${API}/api/projects/${id}/events`),
  entregaUrl: (id: string) => `${API}/api/projects/${id}/entrega.zip`,
  previaUrl: (ruta: string) => `${API}${ruta}`,
};
