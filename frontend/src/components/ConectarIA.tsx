import { useCallback, useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { ChevronDown, ExternalLink, Loader2, Lock, LockOpen, RefreshCw, Settings2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { conexiones, type ConexionIA, type ConexionClave, type IdentidadCLI, type CatalogoModelos, type MetadataModelos, type VersionCLI, type CatalogoLocalCLI, type MotorLLMLocal } from "../api";

export type EleccionIA = string;

type Props = {
  valor: EleccionIA;
  onElegir: (v: EleccionIA) => void;
  modeloElegido: string | null;
  onModelo: (v: string | null) => void;
  disabled?: boolean;
};
// Public provider names only. The backend remains authoritative for
// credentials, links, models and availability; this list is never a connection.
const API_FIJA: ConexionClave[] = [
  ["openai","OpenAI"], ["claude","Claude"], ["gemini","Gemini"],
  ["openrouter","OpenRouter"], ["deepseek","DeepSeek"], ["groq","Groq"],
  ["mistral","Mistral AI"], ["xai","Grok (xAI)"], ["together","Together AI"],
].map(([id,nombre])=>({id,nombre,modelo:null,conectado:false}));
const CLI_FIJA: ConexionIA[] = [
  ["codex","Codex (ChatGPT)"], ["claude","Claude Code"], ["gemini","Gemini CLI"],
  ["cursor","Cursor"], ["copilot","GitHub Copilot CLI"], ["opencode","OpenCode"],
  ["antigravity","Google Antigravity CLI"], ["grok","Grok Build (xAI)"], ["qwen","Qwen Code"],
  ["kimi","Kimi Code CLI"], ["kiro","Kiro CLI (AWS)"], ["auggie","Auggie (Augment Code)"], ["aider","Aider"],
].map(([id,nombre])=>({id,nombre,riesgo:"medio",conectado:false,estado_consulta:"no_verificado"}));
const LLM_FIJA: MotorLLMLocal[] = [
  ["local-ollama","Ollama"], ["local-lmstudio","LM Studio"],
].map(([id,nombre])=>({id,nombre,instalado:false,activo:false,version:null,estado:"no_verificado",modelos:[]}));
const NOMBRES: Record<string, string> = { cursor: "Cursor", gemini: "Gemini CLI", codex: "Codex (ChatGPT)" };

export default function ConectarIA({ valor, onElegir, modeloElegido, onModelo, disabled }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [vista, setVista] = useState<"motor" | "config">("config");
  const [identidad, setIdentidad] = useState<{ id: string; datos: IdentidadCLI } | null>(null);
  const [identidadCargando, setIdentidadCargando] = useState(false);
  const [catalogo, setCatalogo] = useState<{ id: string; datos: CatalogoModelos } | null>(null);
  const [metadata, setMetadata] = useState<{ id: string; datos: MetadataModelos } | null>(null);
  const [cargandoModelos, setCargandoModelos] = useState(false);
  const [errorModelos, setErrorModelos] = useState(false);
  const [buscarModelo, setBuscarModelo] = useState("");
  const [ultimaConsultaModelos, setUltimaConsultaModelos] = useState<number | null>(null);
  const refrescarModelos = useRef<() => void>(() => {});

  const [identidadError, setIdentidadError] = useState(false);
  const [confirmarCambio, setConfirmarCambio] = useState(false);
  const [lista, setLista] = useState<ConexionIA[]>([]);
  const cliVisible = CLI_FIJA.map(p=>lista.find(k=>k.id===p.id) || p);
  const [metodo, setMetodo] = useState<"api" | "cli" | "local">("api");
  const metodoActual = useRef(metodo); metodoActual.current=metodo;
  const [dialogAbierto,setDialogAbierto]=useState(false);
  const [llmLocales,setLlmLocales]=useState<MotorLLMLocal[]>([]);
  const llmVisible = LLM_FIJA.map(p=>llmLocales.find(k=>k.id===p.id) || p);
  const [llmError,setLlmError]=useState(false);
  const [llmCargando,setLlmCargando]=useState(false);
  const refrescarLLM=useRef<()=>void>(()=>{});
  useEffect(()=>{
    if(disabled || !dialogAbierto)return;
    const control=new AbortController();
    let ocupado=false;
    async function consultar(){
      if(ocupado || control.signal.aborted || document.visibilityState!=="visible")return;
      ocupado=true;setLlmCargando(true);
      try {
        const datos=await conexiones.llmLocales(control.signal);
        if(!Array.isArray(datos))throw new Error("Catálogo local inválido");
        if(!control.signal.aborted){setLlmLocales(datos);setLlmError(false);}
      } catch {
        if(!control.signal.aborted){setLlmLocales([]);setLlmError(true);}
      } finally {ocupado=false;if(!control.signal.aborted)setLlmCargando(false);}
    }
    refrescarLLM.current=()=>void consultar();
    void consultar();
    const timer=window.setInterval(()=>void consultar(),300_000);
    window.addEventListener("focus",consultar);
    document.addEventListener("visibilitychange",consultar);
    return ()=>{control.abort();window.clearInterval(timer);window.removeEventListener("focus",consultar);document.removeEventListener("visibilitychange",consultar);refrescarLLM.current=()=>{};};
  },[disabled,dialogAbierto]);
  const [keys, setKeys] = useState<ConexionClave[]>([]);
  const apiVisible = API_FIJA.map(p=>keys.find(k=>k.id===p.id) || p);
  const [keysError, setKeysError] = useState(false);
  const [buscarProveedor, setBuscarProveedor] = useState("");
  const [buscarCli, setBuscarCli] = useState("");
  const [editando, setEditando] = useState<string | null>(null);
  const [local,setLocal]=useState<{id:string;datos:CatalogoLocalCLI}|null>(null);
  const actualizarLocal=useRef<()=>void>(()=>{});
  useEffect(()=>{
    setLocal(null);
    if(disabled || vista!=="config" || metodo!=="cli" || !editando || !lista.some(p=>p.id===editando && p.instalado))return;
    const id=editando,control=new AbortController();
    let consultando=false;
    async function actualizar(){
      if(control.signal.aborted || consultando || document.visibilityState!=="visible")return;
      consultando=true;
      try {
        const datos=await conexiones.modelosLocalesCLI(id,control.signal);
        if(!control.signal.aborted)setLocal({id,datos});
      } catch {
        if(!control.signal.aborted)setLocal({id,datos:{estado:"no_disponible",modelos:[],seleccionable:false}});
      } finally {consultando=false;}
    }
    actualizarLocal.current=()=>void actualizar();
    void actualizar();
    const reloj=window.setInterval(()=>void actualizar(),300_000);
    document.addEventListener("visibilitychange",actualizar);
    return ()=>{control.abort();window.clearInterval(reloj);document.removeEventListener("visibilitychange",actualizar);actualizarLocal.current=()=>{};};
  },[disabled,vista,metodo,editando,lista.some(p=>p.id===editando && p.instalado)]);
  const [key, setKey] = useState("");
  const [recordar, setRecordar] = useState(true);
  const [modelo, setModelo] = useState("");
  const [modelosPrevios, setModelosPrevios] = useState<CatalogoModelos | null>(null);
  const [consultaPrevia, setConsultaPrevia] = useState(false);
  const [errorPrevio, setErrorPrevio] = useState("");
  const [modeloManual, setModeloManual] = useState(false);
  const revisionPrevia = useRef(0);
  useEffect(() => {
    revisionPrevia.current++;
    setModelosPrevios(null); setConsultaPrevia(false); setErrorPrevio(""); setModeloManual(false); setModelo("");
    return () => { revisionPrevia.current++; };
  }, [key, editando, metodo, vista]);
  async function consultarModelosClave(id: string) {
    const turno = ++revisionPrevia.current;
    setConsultaPrevia(true); setErrorPrevio("");
    try {
      const datos = await conexiones.modelosClave(id, key.trim());
      if (!Array.isArray(datos.modelos)) throw new Error("Catálogo inválido.");
      if (turno === revisionPrevia.current) {
        setModelosPrevios(datos);
        if (datos.modelos.length) setModeloManual(false);
      }
    } catch (e) {
      if (turno === revisionPrevia.current) setErrorPrevio(e instanceof Error ? e.message : "No se pudo consultar el catálogo.");
    } finally {
      if (turno === revisionPrevia.current) setConsultaPrevia(false);
    }
  }
  const [errorLista, setErrorLista] = useState(false);
  const [error, setError] = useState("");
  const [cargandoCli, setCargandoCli] = useState(true);
  const [cargandoApi, setCargandoApi] = useState(true);
  const cargando = cargandoCli || cargandoApi;
  const consultaCLI = useRef<Promise<void> | null>(null);
  const consultaAPI = useRef<Promise<void> | null>(null);
  const generacionCLI = useRef(0);
  const generacionAPI = useRef(0);
  const [ocupado, setOcupado] = useState<string | null>(null);
  const [auth, setAuth] = useState<{ id: string; url?: string; terminal?: boolean; codigo?: string; pide_codigo?: boolean } | null>(null);
  const authActual = useRef<typeof auth>(null);
  const comprobacion = useRef<typeof auth>(null);
  const [faseAuth, setFaseAuth] = useState<"pendiente" | "comprobando" | "pausada" | "error" | "finalizado">("pendiente");
  const [avisoAuth, setAvisoAuth] = useState("");
  const [codigoPegado, setCodigoPegado] = useState("");
  const [copiado, setCopiado] = useState(false);

  const refrescarCLI = useCallback((forzar = true): Promise<void> => {
    if (!forzar && consultaCLI.current) return consultaCLI.current;
    const turno = ++generacionCLI.current;
    setCargandoCli(true);
    const pendiente = conexiones.listar().then(datos => {
      if (turno !== generacionCLI.current) return;
      if (!Array.isArray(datos)) throw new Error("Catálogo CLI inválido");
      setLista(datos); setErrorLista(false);
    }).catch(() => {
      if (turno === generacionCLI.current) {
        setLista([]); setErrorLista(true);
        if (metodoActual.current==="cli") setEditando(null);
      }
    }).finally(() => { if (turno === generacionCLI.current) { setCargandoCli(false); consultaCLI.current=null; } });
    consultaCLI.current=pendiente;
    return pendiente;
  }, []);
  const refrescarAPI = useCallback((forzar = true): Promise<void> => {
    if (!forzar && consultaAPI.current) return consultaAPI.current;
    const turno = ++generacionAPI.current;
    setCargandoApi(true);
    const pendiente = conexiones.claves().then(datos => {
      if (turno !== generacionAPI.current) return;
      if (!Array.isArray(datos)) throw new Error("Catálogo API inválido");
      setKeys(datos); setKeysError(false);
    }).catch(() => {
      if (turno === generacionAPI.current) {
        setKeys([]); setKeysError(true);
        if (metodoActual.current==="api") {setEditando(null); setKey(""); setModelo("");}
      }
    }).finally(() => { if (turno === generacionAPI.current) { setCargandoApi(false); consultaAPI.current=null; } });
    consultaAPI.current=pendiente;
    return pendiente;
  }, []);
  const refrescar = useCallback((forzar=true)=>Promise.all([refrescarCLI(forzar),refrescarAPI(forzar)]).then(()=>{}),[refrescarCLI,refrescarAPI]);

  useEffect(() => { void refrescar(false); }, [refrescar]);

  const [versiones, setVersiones] = useState<Record<string, VersionCLI>>({});
  const [versionesError, setVersionesError] = useState(false);
  const [versionesCargando, setVersionesCargando] = useState(false);
  const comprobarVersiones = useRef<(forzar?: boolean) => void>(()=>{});
  const versionesPrevias = useRef<Record<string, VersionCLI>>({});

  useEffect(() => {
    if (disabled) return;
    const abortar = new AbortController();
    let ocupadoVersiones = false;
    async function comprobar(forzar = false) {
      if (abortar.signal.aborted || ocupadoVersiones || document.visibilityState !== "visible") return;
      ocupadoVersiones = true;
      setVersionesCargando(true);
      try {
        const rows = await conexiones.versionesCLI(forzar,abortar.signal);
        if (!Array.isArray(rows)) throw new Error("Versiones no disponibles");
        if (abortar.signal.aborted) return;
        const nuevas = Object.fromEntries(rows.map(r=>[r.id,r]));
        const previas = versionesPrevias.current;
        const cambio = rows.some(r=>previas[r.id] && (previas[r.id].version_instalada !== r.version_instalada || previas[r.id].instalada !== r.instalada || previas[r.id].huella_binario !== r.huella_binario));
        versionesPrevias.current = nuevas;
        setVersiones(nuevas); setVersionesError(false);

        if (cambio) {
          void refrescarCLI(false);
        }
      } catch { if (!abortar.signal.aborted) setVersionesError(true); }
      finally { ocupadoVersiones=false; if (!abortar.signal.aborted) setVersionesCargando(false); }
    }
    comprobarVersiones.current = forzar => { void comprobar(forzar); };
    const inicial=window.setTimeout(()=>void comprobar(), 3_000);
    const reloj=window.setInterval(()=>void comprobar(), 30*60_000);
    // Local PATH/version is probed every minute while the dialog is open;
    // public release data remains cached for 30 minutes in the backend.
    const local=window.setInterval(()=>{if(dialog.current?.open)void comprobar();},60_000);
    const alVolver=()=>{void comprobar();};
    document.addEventListener("visibilitychange",alVolver);
    window.addEventListener("focus",alVolver);
    return ()=>{
      abortar.abort();window.clearTimeout(inicial);window.clearInterval(reloj);window.clearInterval(local);
      document.removeEventListener("visibilitychange",alVolver);
      window.removeEventListener("focus",alVolver);
      comprobarVersiones.current=()=>{};
    };
  }, [disabled, refrescarCLI]);
  useEffect(()=>{if(dialogAbierto)comprobarVersiones.current();},[dialogAbierto]);

  // Keep authorized API snapshots warm even with the selector closed. Native
  // CLI accounts are not polled outside their explicit selector until their
  // account/workspace can be pinned by the adapter.
  const apisAutorizadas = keys.filter(p=>p.conectado).map(p=>p.id).sort().join(",");
  useEffect(() => {
    if (!apisAutorizadas || disabled) return;
    const controlador = new AbortController();
    let enCurso = false;
    async function actualizar() {
      if (controlador.signal.aborted || enCurso || document.visibilityState !== "visible") return;
      enCurso = true;
      try {
        for (const id of apisAutorizadas.split(",")) {
          if (controlador.signal.aborted || document.visibilityState !== "visible") break;
          // The backend verifies authorization and deduplicates with the UI.
          try { await conexiones.modelos("api-"+id, controlador.signal, false); } catch { /* UI reports errors on demand. */ }
        }
      } finally { enCurso = false; }
    }
    // Avoid competing with the initial connection list and composer render.
    const inicio = window.setTimeout(() => { void actualizar(); }, 15_000);
    const reloj = window.setInterval(() => { void actualizar(); }, 300_000);
    const volver = () => { void actualizar(); };
    document.addEventListener("visibilitychange", volver);
    return () => {
      controlador.abort(); window.clearTimeout(inicio); window.clearInterval(reloj);
      document.removeEventListener("visibilitychange", volver);
    };
  }, [apisAutorizadas, disabled]);

  const comprobarAuth = useCallback(async (intento: NonNullable<typeof auth>, manual = false) => {
    if (authActual.current !== intento || comprobacion.current === intento) return;
    comprobacion.current = intento;
    setFaseAuth("comprobando"); setAvisoAuth("");
    try {
      const r = await conexiones.estado(intento.id);
      if (authActual.current !== intento) return;
      if (r.estado === "conectado") {
        authActual.current = null;
        setAuth(null); setError(""); onElegir(intento.id); void refrescar();
      } else if (r.estado === "finalizado" || r.estado === "error") {
        setFaseAuth(r.estado);
        setAvisoAuth(r.mensaje || "No se pudo confirmar la sesión. Reintenta la comprobación.");
      } else {
        setFaseAuth("pendiente");
        setAvisoAuth(manual ? "Aún no se ha confirmado la cuenta. Completa el inicio de sesión y vuelve a comprobar." : "");
      }
    } catch (e) {
      if (authActual.current === intento) {
        setFaseAuth("error");
        setAvisoAuth(e instanceof Error ? e.message : "No se pudo comprobar la conexión.");
      }
    } finally {
      if (comprobacion.current === intento) comprobacion.current = null;
    }
  }, [onElegir, refrescar]);

  const faseAuthRef = useRef(faseAuth);
  faseAuthRef.current = faseAuth;
  useEffect(() => {
    if (!auth) return;
    const inicio = Date.now();
    const timer = window.setInterval(() => {
      if (authActual.current !== auth || comprobacion.current === auth) return;
      if (faseAuthRef.current === "error" || faseAuthRef.current === "finalizado" || faseAuthRef.current === "pausada") return;
      if (Date.now() - inicio >= 120000) {
        setFaseAuth("pausada");
        setAvisoAuth("La comprobación automática se pausó después de 2 minutos. Puedes comprobar manualmente sin perder tu autorización.");
        return;
      }
      void comprobarAuth(auth);
    }, 3000);
    return () => window.clearInterval(timer);
  }, [auth, comprobarAuth]);

  function salirAuth() {
    authActual.current = null; comprobacion.current = null;
    setAuth(null); setFaseAuth("pendiente"); setAvisoAuth(""); setCodigoPegado(""); setError("");
  }

  function abrir() {
    setVista("config"); setConfirmarCambio(false); setError(""); setMetodo(valor.startsWith("local-") ? "local" : valor.startsWith("api-") || !valor ? "api" : "cli"); setDialogAbierto(true); if (!dialog.current?.open) dialog.current?.showModal(); void refrescar(false);
  }
  function abrirMotor() {
    setDialogAbierto(true); setVista("motor"); setIdentidad(null); setConfirmarCambio(false); setError("");
    dialog.current?.showModal(); void refrescar(false);
  }
  function cerrar() { dialog.current?.close(); }
  function alCerrar() { setDialogAbierto(false); setVista("config"); setIdentidad(null); setConfirmarCambio(false); salirAuth(); setError(""); setCodigoPegado(""); setCopiado(false); setKey(""); setModelo(""); setEditando(null); }

  async function conectarApi(id: string) {
    setError(""); setOcupado(id);
    try {
      await conexiones.conectarClave(id, key.trim(), modelo.trim(), recordar && !!keys.find(p => p.id === id)?.guardado_disponible);
      const elegido = modelo.trim();
      setKey(""); setModelo(""); setEditando(null); onElegir("api-" + id); onModelo(elegido); await refrescarAPI();
    } catch (e) { setError(e instanceof Error ? e.message : "No se pudo conectar."); }
    finally { setOcupado(null); }
  }
  async function quitarApi(id: string) {
    setError(""); setOcupado(id);
    try { await conexiones.borrarClave(id); if (valor === "api-" + id) onElegir(""); await refrescarAPI(); }
    catch (e) { setError(e instanceof Error ? e.message : "No se pudo desconectar."); }
    finally { setOcupado(null); }
  }
  async function conectar(id: string, dispositivo = false) {
    setError(""); setOcupado(id);
    try {
      const r = await conexiones.iniciar(id, dispositivo);
      if (r.conectado) { if (dialog.current?.open) { onElegir(id); setEditando(null); } await refrescar(); return; }
      if (!r.terminal && (!r.url || !/^https:\/\//i.test(r.url))) throw new Error("La API no devolvió un enlace de autorización válido.");
      if (dialog.current?.open) {
        const intento = { id, ...r };
        authActual.current = intento; comprobacion.current = null;
        setCodigoPegado(""); setCopiado(false); setFaseAuth("pendiente"); setAvisoAuth(""); setAuth(intento);
      }
    } catch (e) { setError(e instanceof Error ? e.message : "No se pudo iniciar la conexión."); }
    finally { setOcupado(null); }
  }
  async function desconectar(id: string) {
    setError(""); setOcupado(id);
    try {
      await conexiones.borrar(id);
      if (valor === id) onElegir("");
      await refrescar();
    } catch (e) { setError(e instanceof Error ? e.message : "No se pudo desconectar."); }
    finally { setOcupado(null); }
  }
  async function cambiarCuenta(id: string) {
    setConfirmarCambio(false); setError(""); setOcupado(id); setIdentidad(null);
    try {
      await conexiones.borrar(id);
      if (valor === id) onElegir("");
      setVista("config"); setMetodo("cli"); setEditando(id);
      await refrescar();
      await conectar(id);
    } catch (e) { setError(e instanceof Error ? e.message : "No se pudo cambiar la cuenta."); }
    finally { setOcupado(null); }
  }

  async function comprobar() {
    if (auth) await comprobarAuth(auth, true);
  }
  async function reintentarAuth(dispositivo = false) {
    if (!auth || comprobacion.current === auth) return;
    const id = auth.id;
    salirAuth();
    await conectar(id, dispositivo);
  }
  async function enviarCodigo() {
    if (!auth || !codigoPegado.trim()) return;
    setError(""); setOcupado(auth.id);
    try { await conexiones.codigo(auth.id, codigoPegado.trim()); setCodigoPegado(""); }
    catch (e) { setError(e instanceof Error ? e.message : "No se pudo enviar el código."); }
    finally { setOcupado(null); }
  }
  async function copiar(texto: string) {
    try { await navigator.clipboard.writeText(texto); setCopiado(true); }
    catch { setError("No se pudo copiar. Selecciona el enlace y cópialo manualmente."); }
  }

  const nombreBase = "Elegir IA";
  const localElegido=valor.startsWith("local-");
  const motorLocal=llmLocales.find(p=>p.id===valor);
  const seleccionado = localElegido ? (motorLocal?.nombre || (valor==="local-ollama"?"Ollama":"LM Studio")) : !valor ? nombreBase : valor.startsWith("api-") ? `${keys.find(p => p.id === valor.slice(4))?.nombre ?? valor.slice(4)} · API` : lista.find(p => p.id === valor)?.nombre ?? NOMBRES[valor] ?? valor;
  const estadoSeleccion = lista.find((p) => p.id === valor);
  const cliActiva = !!(estadoSeleccion?.conectado && estadoSeleccion?.disponible);
  // Revalidate only the selected CLI when its own local binary changes.
  // A remote release announcement alone does not change account permissions.
  const versionMotor = cliActiva ? versiones[valor]?.version_instalada : undefined;
  const firmaMotor = cliActiva ? versiones[valor]?.huella_binario : undefined;
  const apiActiva = valor.startsWith("api-") ? keys.find(p => p.id === valor.slice(4) && p.conectado) : undefined;
  const idDatos = identidad?.id === valor ? identidad.datos : null;
  const cliConectadas = lista.filter(p => p.estado_consulta!=="no_verificado" && p.conectado && p.disponible);
  const apiConectadas = keys.filter(p => p.estado_consulta!=="no_verificado" && p.conectado);
  useEffect(() => {
    setIdentidad(null); setIdentidadError(false); setIdentidadCargando(false);
    if (vista !== "motor" || !cliActiva || cargandoCli) return;
    let vigente = true;
    setIdentidadCargando(true);
    conexiones.identidad(valor).then(datos => {
      if (vigente) setIdentidad({id: valor, datos});
    }).catch(() => { if (vigente) setIdentidadError(true); })
      .finally(() => { if (vigente) setIdentidadCargando(false); });
    return () => { vigente = false; };
  }, [vista, valor, cliActiva, cargandoCli]);
  useEffect(() => {
    setCatalogo(null); setBuscarModelo(""); setErrorModelos(false); setCargandoModelos(false); setUltimaConsultaModelos(null);
    refrescarModelos.current = () => {};
    if (vista !== "motor" || !(cliActiva || apiActiva || localElegido) || !dialog.current?.open) return;
    let vigente = true;
    let enCurso = false;
    let ultimoIntento = 0;
    const abortar = new AbortController();
    async function consultar() {
      if (!vigente || enCurso || !dialog.current?.open || document.visibilityState !== "visible") return;
      enCurso = true;
      ultimoIntento = Date.now();
      setCargandoModelos(true);
      try {
        const datos = await conexiones.modelos(valor, abortar.signal);
        if (!Array.isArray(datos.modelos)) throw new Error("Catálogo inválido");
        if (!vigente) return;
        setCatalogo({id: valor, datos});
        setErrorModelos(datos.estado === "no_disponible");
        if (datos.estado !== "no_disponible") setUltimaConsultaModelos(Date.now());
      } catch {
        if (vigente) setErrorModelos(true);
      } finally {
        enCurso = false;
        if (vigente) setCargandoModelos(false);
      }
    }
    function alVolver() {
      if (Date.now() - ultimoIntento >= 60_000) void consultar();
    }
    refrescarModelos.current = () => { void consultar(); };
    void consultar();
    const intervalo = window.setInterval(() => { void consultar(); }, 5 * 60_000);
    window.addEventListener("focus", alVolver);
    document.addEventListener("visibilitychange", alVolver);
    return () => {
      vigente = false; abortar.abort();
      window.clearInterval(intervalo);
      window.removeEventListener("focus", alVolver);
      document.removeEventListener("visibilitychange", alVolver);
      refrescarModelos.current = () => {};
    };
  }, [vista, valor, cliActiva, apiActiva?.id, versionMotor, firmaMotor, localElegido, motorLocal?.activo, dialogAbierto]);
  const modelosDatos = catalogo?.id === valor ? catalogo.datos : null;

  useEffect(() => {
    setMetadata(null);
    if (vista !== "motor" || !apiActiva || modelosDatos?.estado !== "listado" || !dialog.current?.open) return;
    const abortar = new AbortController();
    conexiones.metadatos(apiActiva.id, abortar.signal).then(datos => {
      if (!abortar.signal.aborted && datos && typeof datos.modelos === "object" && datos.modelos !== null) {
        setMetadata({id: valor, datos});
      }
    }).catch(() => { /* Optional public information must never block selection. */ });
    return () => abortar.abort();
  }, [vista, valor, apiActiva?.id, modelosDatos]);
  const metadataActual = metadata?.id === valor ? metadata.datos : null;
  const detalleModelo = metadataActual?.modelos[modeloElegido || modelosDatos?.actual || ""];
  const modelosFiltrados = (modelosDatos?.modelos || []).filter(m => (m.id + " " + m.nombre).toLowerCase().includes(buscarModelo.trim().toLowerCase()));
  const seleccionadoNoDisponible = !!valor && (localElegido ? !motorLocal?.activo : valor.startsWith("api-") ? !keys.find(p => p.id === valor.slice(4))?.conectado : !estadoSeleccion?.conectado || !estadoSeleccion?.disponible) && !cargando;

  return (
    <div className="min-w-0">
      <div className="flex flex-wrap items-center gap-1.5">
        <Button type="button" variant="default" className="h-9 rounded-full px-3" disabled={disabled}
          onClick={abrirMotor} aria-label={`Motor de IA: ${seleccionado}`} aria-haspopup="dialog">
          <span className="max-w-[180px] truncate" title={modeloElegido || seleccionado}>{modeloElegido || seleccionado}</span> <ChevronDown className="size-3.5" aria-hidden="true"/>
        </Button>
        <Button type="button" variant="ghost" className="h-9 rounded-full px-2.5 text-muted-foreground"
          onClick={abrir} disabled={disabled} aria-haspopup="dialog">
          <Settings2 className="size-4" /> Configurar IA
        </Button>
      </div>
      {seleccionadoNoDisponible && <p className="mt-1 text-xs text-destructive">Revisa la conexión seleccionada.</p>}
      {!!valor && !modeloElegido && <p className="mt-1 text-xs text-muted-foreground">Elige un modelo en el selector del motor.</p>}
      {createPortal(
        <dialog ref={dialog} onClose={alCerrar} aria-labelledby="ia-titulo" aria-describedby="ia-descripcion"
          className="fixed inset-0 m-auto max-h-[calc(100dvh-2rem)] w-[calc(100%-2rem)] max-w-lg overflow-y-auto rounded-2xl border border-border bg-background p-0 text-foreground shadow-xl backdrop:bg-black/35">
          <div className="p-5 sm:p-6">
            <header className="flex items-start justify-between gap-4">
              <div className="min-w-0">
                <h2 id="ia-titulo" className="text-lg font-semibold tracking-tight">{vista === "motor" ? "Motor de IA" : "Configurar IA"}</h2>
                <p id="ia-descripcion" className="mt-1 text-sm leading-relaxed text-muted-foreground">{vista === "motor" ? "Consulta la conexión activa y elige con qué cuenta trabajar." : "Elige cómo quieres que OpenMeld trabaje en tu proyecto."}</p>
                <a href="/documentacion#configurar-ia" target="_blank" rel="noreferrer" className="mt-2 inline-block text-xs text-muted-foreground underline underline-offset-4">Guía para conectar tu IA <ExternalLink className="inline size-3" aria-hidden="true"/></a>
              </div>
              <Button type="button" variant="ghost" size="icon" aria-label="Cerrar configuración" onClick={cerrar}><X /></Button>
            </header>
            {error && <p role="alert" className="mt-4 rounded-lg border border-destructive/30 p-3 text-sm text-destructive">{error}</p>}
            {vista === "motor" ? (
              <section className="mt-5 space-y-4" aria-label="Motor seleccionado">
                <div className="rounded-xl border p-4 space-y-3">
                  <div className="flex items-center gap-2">
                    {cliActiva || apiActiva || motorLocal?.activo ? <LockOpen className="size-4 text-emerald-700 dark:text-emerald-400" aria-hidden="true"/> : <Lock className="size-4 text-muted-foreground" aria-hidden="true"/>}
                    <div className="min-w-0 flex-1"><h3 className="font-medium text-sm">{seleccionado}</h3><p className="text-xs text-muted-foreground">{!valor ? "Motor pendiente de elegir" : localElegido ? (motorLocal?.activo ? "Servidor local activo" : "Servidor local no disponible") : cliActiva || apiActiva ? "Cuenta conectada" : cargando ? "Comprobando conexión…" : "Conexión no disponible"}</p></div>
                  </div>
                  {!valor ? <p className="text-sm text-muted-foreground">Elige un motor y un modelo disponibles. Puedes conectar una API Key, una CLI o un LLM local.</p> : localElegido ? <p className="text-sm text-muted-foreground">LLM local · {motorLocal?.version || "Versión sin confirmar"}. Usa el servidor de este PC, sin clave API externa.</p> : <>
                    <dl className="space-y-3 border-t pt-3 text-sm">
                      <div><dt className="text-xs text-muted-foreground">Método de conexión</dt><dd>{valor.startsWith("api-") ? "API Key" : estadoSeleccion?.cuenta_compartida ? "CLI · Cuenta local compartida" : "CLI · Sesión de OpenMeld"}</dd></div>
                      {valor.startsWith("api-") ? <>
                        <div><dt className="text-xs text-muted-foreground">Modelo</dt><dd className="break-all">{modeloElegido || apiActiva?.modelo || "Información no disponible"}</dd></div>
                        <div><dt className="text-xs text-muted-foreground">Guardado</dt><dd>{apiActiva ? apiActiva.recordar ? "Cifrado en este PC" : "Solo sesión" : "Información no disponible"}</dd></div>
                      </> : <>
                        <div><dt className="text-xs text-muted-foreground">Correo asociado</dt><dd className="break-words">{identidadCargando ? "Consultando…" : idDatos?.correo || (idDatos?.estado_identidad === "no_expuesta" ? "Consulta de identidad pendiente para esta CLI" : "No se pudo verificar el correo")}</dd>
                          {idDatos?.correo && <p className="mt-1 text-xs text-emerald-700 dark:text-emerald-400">Verificado por {idDatos.fuente || "la CLI oficial"}</p>}
                        </div>
                        <div><dt className="text-xs text-muted-foreground">Espacio de trabajo de la cuenta</dt><dd className="break-words">{identidadCargando ? "Consultando…" : idDatos?.workspace || "Organización no informada por la CLI"}</dd></div>
                        {idDatos?.plan && <div><dt className="text-xs text-muted-foreground">Plan informado por la CLI</dt><dd>{idDatos.plan}</dd></div>}
                        {idDatos?.modelo && <div><dt className="text-xs text-muted-foreground">Modelo informado por la CLI</dt><dd>{idDatos.modelo}</dd></div>}
                        {idDatos?.estado_identidad === "error" && <p role="status" className="text-xs text-destructive">La conexión y la identidad se comprueban por separado. No se pudo consultar el perfil; pulsa Actualizar conexiones para reintentar.</p>}
                        {idDatos?.conectado && !idDatos.correo && !identidadCargando && idDatos.guia && <a href={idDatos.guia} target="_blank" rel="noreferrer" className="text-xs underline underline-offset-2">Consultar la cuenta en la herramienta oficial</a>}
                        <div><dt className="text-xs text-muted-foreground">Directorio de ejecución</dt><dd>{idDatos?.directorio || "Información no disponible"}</dd></div>
                      </>}
                    </dl>
                    {cliActiva && !modeloElegido && estadoSeleccion?.bloqueo_ejecucion && <p role="status" className="text-xs text-muted-foreground">Cuenta autorizada. Ejecución pendiente: {estadoSeleccion.bloqueo_ejecucion}</p>}
                    {identidadError && <p className="text-xs text-destructive" role="status">No se pudo consultar la identidad. Actualiza las conexiones para reintentar.</p>}
                    {idDatos && !idDatos.conectado && <p className="text-xs text-destructive">La sesión ya no está autorizada. Actualiza las conexiones.</p>}
                    {cliActiva && estadoSeleccion?.cuenta_compartida && <p className="text-xs text-muted-foreground">Utiliza la cuenta de {valor === "antigravity" ? "Antigravity" : seleccionado} de Windows. Cambia la cuenta desde la CLI oficial; desconectar aquí no cierra esa sesión.</p>}
                    {(cliActiva || apiActiva) && <div className="flex flex-wrap gap-2 border-t pt-3">
                      {cliActiva && !estadoSeleccion?.cuenta_compartida && estadoSeleccion?.login_publico !== false && <Button type="button" size="sm" variant="outline" disabled={!!ocupado} onClick={() => setConfirmarCambio(true)}>Cambiar cuenta</Button>}
                      <Button type="button" size="sm" variant="ghost" disabled={!!ocupado} className="text-destructive" onClick={() => apiActiva ? void quitarApi(apiActiva.id) : void desconectar(valor)}>Desconectar</Button>
                    </div>}
                    {confirmarCambio && cliActiva && <div className="space-y-2 rounded-lg border p-3">
                      <p className="text-sm">Se cerrará la sesión de este proveedor en OpenMeld y tendrás que autorizar otra cuenta. Los proyectos que la usen pueden requerir reconexión.</p>
                      <div className="flex justify-end gap-2"><Button type="button" size="sm" variant="ghost" onClick={() => setConfirmarCambio(false)}>Cancelar</Button><Button type="button" size="sm" disabled={!!ocupado} onClick={() => void cambiarCuenta(valor)}>Continuar</Button></div>
                    </div>}
                  </>}
                </div>
                {(cliActiva || apiActiva || localElegido) && <section className="space-y-2 rounded-xl border p-3" aria-label="Modelos disponibles">
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-medium">Modelo del proyecto</h3>
                    <Button type="button" size="sm" variant="ghost" disabled={cargandoModelos} onClick={() => {if(cliActiva)comprobarVersiones.current();refrescarModelos.current();}} aria-label="Actualizar modelos"><RefreshCw className={cargandoModelos ? "size-4 animate-spin" : "size-4"} aria-hidden="true"/> <span className="text-xs">Actualizar</span></Button>
                  </div>
                  <p className="text-xs text-muted-foreground">Modelos de {seleccionado}{versionMotor ? ` · versión en uso ${versionMotor}` : ""}. Tu elección solo se aplica a este proyecto.{cliActiva && " Se consulta el ejecutable local detectado, no otra aplicación de escritorio."}</p>
                  <p role="status" className="text-xs text-muted-foreground">{cargandoModelos ? (modelosDatos ? "Actualizando catálogo…" : "Consultando catálogo oficial…") : errorModelos ? "No se pudo actualizar el catálogo. Reintenta antes de crear un proyecto." : ultimaConsultaModelos ? `Consultado a las ${new Date(ultimaConsultaModelos).toLocaleTimeString("es-CO", {hour:"2-digit", minute:"2-digit"})} · Se actualiza cada 5 min mientras está abierto.` : "Consultando disponibilidad…"}</p>
                  {modelosDatos?.estado === "no_expuesto" && <p className="text-xs text-muted-foreground">Esta versión no proporciona un catálogo verificable. No se puede elegir un modelo todavía.</p>}
                  {modelosDatos?.estado === "listado" && !modeloElegido && <p className="text-xs text-muted-foreground">Elige un modelo para fijarlo en el proyecto.</p>}
                  {((modelosDatos?.modelos.length || 0) > 8 || !!buscarModelo) && <Input aria-label="Buscar modelo" placeholder="Buscar modelo…" value={buscarModelo} onChange={e=>setBuscarModelo(e.target.value)} />}
                  <div className="max-h-60 overflow-y-auto divide-y rounded-lg border">
                    {!localElegido && modelosDatos?.estado === "listado" && modelosDatos.actual && modelosDatos.modelos.some(m=>m.id===modelosDatos.actual && !m.bloqueo) && <Button type="button" variant="ghost" className={`w-full h-auto justify-between rounded-md px-3 py-2 text-left whitespace-normal ${modeloElegido===modelosDatos.actual ? "bg-muted font-medium" : ""}`} disabled={errorModelos || cargandoModelos || !!estadoSeleccion?.bloqueo_ejecucion} aria-pressed={modeloElegido===modelosDatos.actual} onClick={()=>onModelo(modelosDatos.actual)}>
                      <span className="min-w-0 break-all">Predeterminado<span className="block text-xs font-normal text-muted-foreground">{modelosDatos.actual}</span></span><span className="text-xs text-muted-foreground">{modeloElegido===modelosDatos.actual ? "Elegido" : "Elegir"}</span>
                    </Button>}
                    {modelosFiltrados.map(m => <Button key={m.id} type="button" variant="ghost" disabled={!!m.bloqueo || errorModelos || cargandoModelos} aria-pressed={modeloElegido===m.id} className={`h-auto w-full justify-between rounded-md px-3 py-2 text-left whitespace-normal ${modeloElegido===m.id ? "bg-muted font-medium" : ""}`} onClick={()=>onModelo(m.id)}>
                      <span className="min-w-0 break-all">{m.nombre}<span className="block text-xs font-normal text-muted-foreground">{m.bloqueo || (m.verificado ? "Probado al conectar" : m.id)}</span></span><span className="shrink-0 text-xs text-muted-foreground">{m.bloqueo ? "Pendiente" : modeloElegido===m.id ? "Elegido" : "Elegir"}</span>
                    </Button>)}
                  </div>
                  {modelosDatos && modelosFiltrados.length === 0 && buscarModelo.trim() && <p className="text-xs text-muted-foreground">No hay modelos que coincidan con tu búsqueda.</p>}
                  {modelosDatos?.actual_listado === false && !modeloElegido && <p role="status" className="text-xs text-destructive">El modelo configurado ya no figura en este catálogo. Elige otro modelo.</p>}
                  {modeloElegido && modelosDatos && !errorModelos && !modelosDatos.modelos.some(m => m.id === modeloElegido && !m.bloqueo) && <p role="status" className="text-xs text-destructive">El modelo elegido ya no está confirmado en este catálogo. Selecciona otro modelo o el predeterminado.</p>}
                  {detalleModelo && !errorModelos && modelosDatos?.estado === "listado" && modelosDatos.modelos.some(m=>m.id===(modeloElegido || modelosDatos.actual)) && <details className="rounded-lg border px-3 py-2 text-xs">
                    <summary className="cursor-pointer font-medium">Información del modelo</summary>
                    <dl className="mt-2 space-y-1 text-muted-foreground">
                      {typeof detalleModelo.context_tokens === "number" && <div className="flex justify-between gap-2"><dt>Contexto publicado</dt><dd>{detalleModelo.context_tokens.toLocaleString("es-CO")} tokens</dd></div>}
                      {typeof detalleModelo.structured_output === "boolean" && <div className="flex justify-between gap-2"><dt>Salida estructurada</dt><dd>{detalleModelo.structured_output ? "Indicada" : "No indicada"}</dd></div>}
                      {typeof detalleModelo.reasoning === "boolean" && <div className="flex justify-between gap-2"><dt>Razonamiento</dt><dd>{detalleModelo.reasoning ? "Indicado" : "No indicado"}</dd></div>}
                      {detalleModelo.release_date && <div className="flex justify-between gap-2"><dt>Publicación</dt><dd>{detalleModelo.release_date}</dd></div>}
                    </dl>
                    <p className="mt-2 text-muted-foreground">Metadatos públicos: Models.dev{metadataActual?.estado === "no_actualizado" ? " (no actualizados)" : ""}. No certifican disponibilidad ni permisos de tu cuenta.</p>
                  </details>}

                  {modelosDatos?.estado === "listado" && <p className="text-xs text-muted-foreground">Fuente: {modelosDatos.fuente}. {modelosDatos.origen === "no_informado" ? "La CLI no informa si la lista proviene de red o caché. " : ""}Un modelo listado no garantiza permisos, cuota o compatibilidad de respuesta hasta utilizarlo.</p>}
                </section>}
                <div className="space-y-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{valor ? "Cambiar motor" : "Elegir motor"}</h3>
                  <div className="divide-y rounded-xl border">
                    {[...cliConectadas.map(p => ({id:p.id,nombre:p.nombre,detalle:"CLI"})), ...apiConectadas.map(p => ({id:"api-"+p.id,nombre:p.nombre,detalle:"API Key"})), ...llmLocales.filter(p=>p.activo && p.modelos.some(m=>m.disponible)).map(p=>({id:p.id,nombre:p.nombre,detalle:"LLM local"}))].map(p =>
                      <Button key={p.id} type="button" variant="ghost" className="h-auto w-full justify-between rounded-none px-3 py-2.5 text-left whitespace-normal" aria-pressed={valor===p.id} disabled={!!ocupado} onClick={() => {setIdentidad(null); setConfirmarCambio(false); setError(""); onElegir(p.id);}}>
                        <span>{p.nombre}<span className="block text-xs font-normal text-muted-foreground">{p.detalle}</span></span><span className="text-xs text-muted-foreground">{valor === p.id ? "Elegido" : "Elegir"}</span>
                      </Button>)}
                  </div>
                  {!cargando && !cliConectadas.length && !apiConectadas.length && !llmLocales.some(p=>p.activo && p.modelos.some(m=>m.disponible)) && <p className="text-xs text-muted-foreground">Todavía no hay cuentas conectadas. Añade una en Configurar IA.</p>}
                  {(errorLista || keysError) && <p className="text-xs text-destructive" role="status">No se pudieron consultar todas las conexiones.</p>}
                </div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <Button type="button" variant="ghost" size="sm" disabled={cargando || !!ocupado} onClick={() => void refrescar()}>Actualizar conexiones</Button>
                  <Button type="button" variant="outline" onClick={abrir} disabled={!!ocupado}>Configurar IA</Button>
                  <Button type="button" onClick={cerrar} className="rounded-full">Listo</Button>
                </div>
              </section>
            ) : auth ? (
              <section className="mt-5 space-y-4" aria-label="Autorización">
                <div>
                  <h3 className="text-sm font-semibold">Conectar {lista.find(p => p.id === auth.id)?.nombre ?? NOMBRES[auth.id] ?? auth.id}</h3>
                  <p className="mt-1 text-sm text-muted-foreground">{auth.terminal ? "Se abrió la terminal oficial. Completa el inicio de sesión allí y vuelve aquí." : "Abre la autorización, inicia sesión con tu cuenta y vuelve aquí."}</p>
                </div>
                <ol className="space-y-3 rounded-xl border p-3 text-sm" aria-label="Pasos de autorización">
                  <li className="flex gap-2"><span className="text-emerald-700 dark:text-emerald-400" aria-hidden="true">✓</span><span>CLI detectada y adaptador habilitado</span></li>
                  <li className="flex gap-2"><span className="text-emerald-700 dark:text-emerald-400" aria-hidden="true">✓</span><span>{auth.terminal ? "Proceso de autorización iniciado" : "Enlace de autorización recibido"}</span></li>
                  <li className="flex gap-2"><span className="text-muted-foreground" aria-hidden="true">○</span><span>Completa el inicio de sesión con tu cuenta.</span></li>
                  <li className="flex gap-2"><span className="text-muted-foreground" aria-hidden="true">○</span><span>Confirma la conexión en OpenMeld.</span></li>
                </ol>
                {auth.terminal && <p className="text-xs text-muted-foreground">¿No encuentras la terminal? Revisa las ventanas abiertas de tu equipo. No compartas tu contraseña ni tus códigos con OpenMeld fuera de este flujo oficial.</p>}
                {!auth.terminal && auth.url && <>
                  <Button type="button" className="w-full rounded-lg" onClick={() => window.open(auth.url, "_blank", "noopener,noreferrer")}>Abrir autorización</Button>
                  <div className="rounded-lg border p-3">
                    <p className="break-all text-xs text-muted-foreground">{auth.url}</p>
                    <Button type="button" variant="ghost" size="sm" className="mt-2" onClick={() => void copiar(auth.url!)}>{copiado ? "Copiado" : "Copiar enlace"}</Button>
                  </div>
                </>}
                {auth.codigo && <p className="text-sm">Código de autorización: <strong className="font-mono">{auth.codigo}</strong></p>}
                {auth.pide_codigo && <div className="space-y-2">
                  <label htmlFor="ia-codigo" className="text-sm font-medium">Código recibido</label>
                  <div className="flex gap-2">
                    <Input id="ia-codigo" value={codigoPegado} onChange={(e) => setCodigoPegado(e.target.value)} />
                    <Button type="button" disabled={!codigoPegado.trim() || !!ocupado} onClick={() => void enviarCodigo()}>Enviar</Button>
                  </div>
                </div>}
                <div role="status" className="space-y-1">
                  <p className="flex items-center gap-2 text-sm font-medium">
                    {faseAuth === "comprobando" && <Loader2 className="size-4 animate-spin" aria-hidden="true"/>}
                    {faseAuth === "comprobando" ? "Comprobando conexión…" : faseAuth === "pausada" ? "Comprobación pausada" : faseAuth === "error" ? "No se pudo comprobar" : faseAuth === "finalizado" ? "Autorización sin confirmar" : "Completa la autorización"}
                  </p>
                  {avisoAuth && <p className={faseAuth === "error" ? "text-xs text-destructive" : "text-xs text-muted-foreground"}>{avisoAuth}</p>}
                  {faseAuth === "pendiente" && !avisoAuth && <p className="text-xs text-muted-foreground">Comprobamos la conexión automáticamente cada 3 segundos.</p>}
                </div>
                {auth.id === "codex" && faseAuth === "finalizado" && <div className="space-y-2 rounded-lg border p-3">
                  <p className="text-xs text-muted-foreground">Si falla el inicio en navegador, prueba el código de dispositivo oficial. Tu cuenta o administrador debe permitir este método. Sigue las instrucciones de la terminal.</p>
                  <Button type="button" size="sm" variant="outline" disabled={!!ocupado} onClick={() => void reintentarAuth(true)}>Usar código de dispositivo</Button>
                </div>}
                <div className="flex flex-wrap justify-end gap-2">
                  <Button type="button" variant="ghost" onClick={salirAuth}>Volver</Button>
                  {(faseAuth === "error" || faseAuth === "finalizado" || faseAuth === "pausada") && <Button type="button" variant="outline" disabled={!!ocupado} onClick={() => void reintentarAuth()}>Reintentar autorización</Button>}
                  <Button type="button" disabled={!!ocupado || faseAuth === "comprobando"} onClick={() => void comprobar()}>Comprobar conexión</Button>
                </div>
              </section>
            ) : (
              <>
                <div className="mt-5 flex items-center justify-between gap-2">
                  <div role="group" aria-label="Método de conexión" className="flex flex-wrap gap-1 rounded-xl bg-muted p-1">
                    {([{id:"api",label:"API Key"},{id:"cli",label:"CLI"},{id:"local",label:"LLM local"}] as const).map(m =>
                      <Button key={m.id} type="button" size="sm" variant={metodo === m.id ? "default" : "ghost"} className="rounded-lg" aria-pressed={metodo === m.id}
                        disabled={!!ocupado} onClick={() => { setMetodo(m.id); setEditando(null); setKey(""); setModelo(""); setError(""); }}>{m.label}</Button>)}
                  </div>
                  <Button type="button" variant="ghost" size="sm" disabled={(metodo==="api"?cargandoApi:metodo==="cli"?cargandoCli:llmCargando) || !!ocupado} onClick={() => {if(metodo==="api")void refrescarAPI();else if(metodo==="cli")void refrescarCLI();else refrescarLLM.current();}} aria-label="Actualizar conexiones"><RefreshCw className={(metodo==="api"?cargandoApi:metodo==="cli"?cargandoCli:llmCargando) ? "animate-spin" : ""}/></Button>
                </div>
                {metodo === "api" && <section className="mt-4 space-y-3" aria-label="Proveedores por API">
                  <p className="text-sm text-muted-foreground">Usa tu propia clave y el modelo que prefieras. El proveedor puede cobrar por el uso.</p>
                  {apiVisible.length > 3 && <Input aria-label="Buscar proveedor" placeholder="Buscar proveedor…" value={buscarProveedor} onChange={e => setBuscarProveedor(e.target.value)} />}
                  {apiVisible.length > 0 && !editando && !apiVisible.some(p => p.nombre.toLowerCase().includes(buscarProveedor.trim().toLowerCase())) && <p role="status" className="text-sm text-muted-foreground">No hay proveedores con ese nombre.</p>}
                  {keysError && <p role="status" className="text-sm text-destructive">Los proveedores están disponibles en el catálogo, pero no se pudo comprobar la conexión local. Inicia OpenMeld con DESARROLLO.cmd y pulsa Actualizar.</p>}
                  <div className="divide-y divide-border rounded-xl border border-border">
                    {apiVisible.filter(p => p.id === editando || p.nombre.toLowerCase().includes(buscarProveedor.trim().toLowerCase())).map(p => <div key={p.id} className="p-3">
                      <div className="flex items-center justify-between gap-3">
                        <div className="min-w-0 flex-1"><p className="text-sm font-medium">{p.nombre}</p><p className="break-all text-xs text-muted-foreground">{p.conectado ? `${p.modelo} · ${p.recordar ? "Guardado en este PC" : "Solo sesión"}` : keysError || p.estado_consulta==="no_verificado" || !keys.some(k=>k.id===p.id) ? "Conexión sin verificar" : "Sin conectar"}</p></div>
                        {p.conectado ? <div className="flex flex-wrap gap-1">
                          <Button type="button" size="sm" className="rounded-full" variant={valor === "api-"+p.id ? "default" : "outline"} onClick={() => onElegir("api-"+p.id)}>{valor === "api-"+p.id ? "Elegido" : "Elegir"}</Button>
                          <Button type="button" size="sm" variant="ghost" disabled={!!ocupado} onClick={() => void quitarApi(p.id)}>Desconectar</Button>
                        </div> : <Button type="button" size="sm" variant="outline" disabled={!!ocupado || keysError || p.estado_consulta==="no_verificado" || !keys.some(k=>k.id===p.id)} onClick={() => { setEditando(p.id); setKey(""); setModelo(""); setRecordar(!!p.guardado_disponible); setError(""); }}>Configurar</Button>}
                      </div>
                      {editando === p.id && <div className="mt-3 space-y-3">
                        <div className="space-y-1"><label htmlFor="ia-key" className="text-sm font-medium">Clave API</label><Input id="ia-key" type="password" autoComplete="off" value={key} onChange={e => setKey(e.target.value)} placeholder="Pega tu clave" disabled={!!ocupado}/><a className="inline-flex items-center gap-1 text-xs underline underline-offset-2" href={p.url_clave} target="_blank" rel="noreferrer">Obtener mi API key <ExternalLink className="size-3"/></a></div>
                        <div className="space-y-2">
                          <div className="flex items-center justify-between gap-2"><label htmlFor="ia-modelo" className="text-sm font-medium">Modelo de {p.nombre}</label><Button type="button" size="sm" variant="outline" disabled={!!ocupado || consultaPrevia || key.trim().length < 8} onClick={() => void consultarModelosClave(p.id)}>{consultaPrevia ? "Consultando…" : modelosPrevios ? "Actualizar modelos" : "Buscar modelos"}</Button></div>
                          {!modeloManual && !!modelosPrevios?.modelos.length ? <select id="ia-modelo" className="h-9 w-full rounded-md border border-input bg-background px-3 text-sm outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50" value={modelosPrevios.modelos.some(m=>m.id===modelo)?modelo:""} onChange={e=>setModelo(e.target.value)} disabled={!!ocupado || !!errorPrevio}><option value="">Seleccionar modelo</option>{modelosPrevios.modelos.map(m=><option key={m.id} value={m.id}>{m.nombre === m.id ? m.id : `${m.nombre} · ${m.id}`}</option>)}</select> : <Input id="ia-modelo" value={modelo} onChange={e => setModelo(e.target.value)} placeholder="Identificador del modelo" disabled={!!ocupado}/>}
                          {!!modelosPrevios?.modelos.length && <Button type="button" size="sm" variant="link" className="h-auto px-0 text-xs" disabled={!!ocupado} onClick={()=>{setModeloManual(v=>!v);setModelo("")}}>{modeloManual ? "Elegir del catálogo" : "Escribir identificador manualmente"}</Button>}
                          {consultaPrevia && <p role="status" className="text-xs text-muted-foreground">Consultando catálogo de {p.nombre}…</p>}
                          {modelosPrevios && !consultaPrevia && !errorPrevio && <p className="text-xs text-muted-foreground" role="status">{modelosPrevios.modelos.length ? `${modelosPrevios.modelos.length} modelos del catálogo oficial.` : "No hay modelos listados. Introduce el identificador manualmente."}</p>}
                          {errorPrevio && <p role="status" className="text-xs text-destructive">{errorPrevio} Puedes introducir el identificador manualmente.</p>}
                          <p className="text-xs text-muted-foreground">Buscar modelos no guarda la clave ni ejecuta inferencia. {p.url_modelos && <a className="underline underline-offset-2" href={p.url_modelos} target="_blank" rel="noreferrer">Documentación oficial <ExternalLink className="inline size-3"/></a>}</p>
                        </div>
                        {p.guardado_disponible && <label className="flex items-start gap-2 text-sm"><input type="checkbox" checked={recordar} onChange={e => setRecordar(e.target.checked)} disabled={!!ocupado} className="mt-1 accent-foreground"/><span>Recordar en este equipo<span className="block text-xs text-muted-foreground">Cifrado con Windows, fuera del proyecto.</span></span></label>}
                        <div className="flex justify-end gap-2"><Button type="button" variant="ghost" disabled={!!ocupado} onClick={() => { setEditando(null); setKey(""); setModelo(""); }}>Cancelar</Button><Button type="button" disabled={!!ocupado || consultaPrevia || !key.trim() || !modelo.trim() || (!modeloManual && !!modelosPrevios?.modelos.length && (!!errorPrevio || !modelosPrevios.modelos.some(m=>m.id===modelo)))} onClick={() => void conectarApi(p.id)}>{ocupado === p.id ? "Comprobando…" : "Conectar y comprobar"}</Button></div>
                      </div>}
                    </div>)}
                  </div>
                  <p className="text-xs text-muted-foreground">Si eliges recordar, Windows cifra la clave en tu carpeta de usuario (.openmeld/credenciales). Si no, solo permanece en memoria durante la sesión. Nunca se guarda en Git ni en el navegador.</p>
                </section>}
                {metodo === "cli" && <section className="mt-4 space-y-3" aria-label="Proveedores CLI">
                  <p className="text-sm text-muted-foreground">Detectamos las CLI conocidas en este equipo. El candado abierto indica una cuenta conectada a OpenMeld, no solo una instalación.</p>
                  <div className="flex items-center justify-between gap-2">
                    <p className="text-xs text-muted-foreground" role="status">{versionesError ? "No se pudo comprobar las versiones oficiales." : versionesCargando ? "Consultando versiones oficiales…" : "PATH vigente: al abrir, al volver y cada minuto con el selector abierto. Modelos: cada 5 min."}</p>
                    <Button type="button" size="sm" variant="ghost" disabled={versionesCargando} aria-label="Comprobar versiones CLI" onClick={()=>comprobarVersiones.current(true)}><RefreshCw className={versionesCargando?"size-4 animate-spin":"size-4"} /></Button>
                  </div>
                  <Input aria-label="Buscar proveedor CLI" placeholder="Buscar proveedor…" value={buscarCli} onChange={e => setBuscarCli(e.target.value)} />
                  {errorLista && <p role="status" className="text-sm text-destructive">El catálogo CLI sigue visible, pero no se pudo comprobar el equipo. Pulsa Actualizar.</p>}
                  {cliVisible.length > 0 && !editando && !cliVisible.some(p => p.nombre.toLowerCase().includes(buscarCli.trim().toLowerCase())) && <p role="status" className="text-sm text-muted-foreground">No hay proveedores con ese nombre.</p>}
                  {(["detectada", "no_detectada", "no_verificada"] as const).map(grupoEstado => {
                    const verificada = (p:ConexionIA)=>!errorLista && p.estado_consulta!=="no_verificado" && lista.some(k=>k.id===p.id);
                    const grupo = cliVisible.filter(p => (verificada(p)?(p.instalado?"detectada":"no_detectada"):"no_verificada") === grupoEstado && (p.id === editando || p.nombre.toLowerCase().includes(buscarCli.trim().toLowerCase()))).sort((a,b) => Number(!!(b.conectado && b.disponible)) - Number(!!(a.conectado && a.disponible)));
                    if (!grupo.length) return null;
                    const titulo = grupoEstado==="detectada" ? "CLI detectadas en tu equipo" : grupoEstado==="no_detectada" ? "No detectadas" : "Sin verificar";
                    return <section key={grupoEstado} aria-label={titulo} className="space-y-2">
                      <h3 className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">{titulo}</h3>
                      {grupo.length ? <div className="divide-y divide-border rounded-xl border border-border">
                    {grupo.map(p => {
                      const comprobada=verificada(p);
                      const conectado = comprobada && p.conectado && p.disponible;
                      const v = comprobada ? versiones[p.id] : undefined;
                      const estado = !comprobada ? "Conexión sin verificar" : conectado ? "Cuenta conectada" : !p.instalado ? "CLI no detectada" : p.proximamente ? "Integración pendiente" : p.compatible === false ? "Compatibilidad pendiente" : p.disponible ? "Lista para conectar" : "Sin conectar";
                      return <div key={p.id} className="p-3">
                        <div className="flex items-center justify-between gap-3">
                          <div className="min-w-0 flex-1"><p className="flex items-center gap-2 text-sm font-medium">{conectado ? <LockOpen className="size-4 shrink-0 text-emerald-700 dark:text-emerald-400" aria-label="Cuenta conectada" /> : <Lock className="size-4 shrink-0 text-muted-foreground" aria-label="Cuenta sin conectar" />}{p.nombre}</p><p className="break-all text-xs text-muted-foreground">{p.instalado ? "Instalada · " : ""}{estado}</p></div>
                          {conectado ? <div className="flex flex-wrap gap-1">
                            <Button type="button" size="sm" className="rounded-full" variant={valor === p.id ? "default" : "outline"} aria-pressed={valor === p.id} onClick={() => onElegir(p.id)}>{valor === p.id ? "Elegido" : "Elegir"}</Button>
                            <Button type="button" size="sm" variant="ghost" disabled={!!ocupado} onClick={() => void desconectar(p.id)}>Desconectar</Button>
                          </div> : <Button type="button" size="sm" variant="outline" disabled={!!ocupado || !comprobada} onClick={() => { setEditando(editando === p.id ? null : p.id); setCopiado(false); setError(""); }}>{!comprobada ? "Sin verificar" : editando === p.id ? "Cerrar" : !p.instalado ? "Cómo instalar" : "Configurar"}</Button>}
                        </div>
                        {!p.instalado && v && <div className="mt-2 space-y-1 text-xs text-muted-foreground">
                          <p>{v.version_estable ? `${p.id === "cursor" ? "Canal sucesor Grok Build" : "Versión estable disponible"}: ${v.version_estable}` : "Versión oficial sin confirmar"}</p>
                          {v.version_estable && <a className="underline underline-offset-2" href={v.guia} target="_blank" rel="noreferrer">Ver publicación oficial</a>}

                        </div>}
                        {p.instalado && v && <div className="mt-2 space-y-1 text-xs text-muted-foreground">
                          <p>{v.version_instalada ? `Versión ${v.version_instalada}` : "Versión local sin confirmar"}{v.version_estable ? ` · Estable ${v.version_estable}` : ""}</p>
                          {v.estado === "actualizacion_disponible" || v.estado === "migracion" ? <p>{v.estado === "migracion" ? "Nueva distribución oficial." : "Actualización disponible."} <a className="underline underline-offset-2" href={v.guia} target="_blank" rel="noreferrer">Ver actualización oficial</a></p> : v.estado === "al_dia" ? <p>Al día en su canal oficial.</p> : v.estado === "fuente_no_integrada" ? <p>Canal remoto aún no integrado. <a className="underline underline-offset-2" href={v.guia} target="_blank" rel="noreferrer">Guía oficial</a></p> : v.estado === "error" ? <p>Versión remota sin confirmar.</p> : null}
                          <p>{v.fuente_local==="ubicacion_oficial"?"Detectada en su ubicación oficial (fuera del PATH persistente).":"Detectada en el PATH vigente."} Actualiza con la CLI o su instalador oficial.</p>
                        </div>}
                        {conectado && p.bloqueo_ejecucion && <p className="mt-2 text-xs text-muted-foreground">Ejecución pendiente: {p.bloqueo_ejecucion}</p>}
                        {comprobada && editando === p.id && <div className="mt-3 space-y-3">
                          <p className="text-sm text-muted-foreground">{p.aviso}</p>
                          {p.instalado && <div className="rounded-lg border p-3 text-xs space-y-2" aria-label="Modelos de la CLI local">
                            <p className="font-medium">Modelos de la CLI instalada (PATH)</p>
                            {local?.id!==p.id ? <p role="status">Consultando la CLI…</p> : local.datos.estado==="listado" ? <>
                              <p>{local.datos.modelos.length} modelos reportados por la CLI local.</p>
                              <details><summary className="cursor-pointer">Ver modelos de la CLI</summary><ul className="max-h-48 overflow-y-auto divide-y">{local.datos.modelos.map(m=><li key={m.id||m.nombre} className="py-1 break-all">{m.nombre}</li>)}</ul></details>
                              <p className="text-muted-foreground">Lista del comando local. La ejecución depende de los proveedores y permisos de la CLI.</p>
                            </> : <p role="status">{local.datos.estado==="conectar"?"Conecta la CLI para consultar sus modelos reales.":local.datos.estado==="no_expuesto"?"Esta CLI no tiene aún un comando de listado compatible con OpenMeld.":"La CLI no devolvió un catálogo válido."}</p>}
                            <Button type="button" size="sm" variant="outline" onClick={()=>actualizarLocal.current()}>Consultar CLI</Button>
                          </div>}
                          {p.compatible === false && !p.proximamente && <p className="text-xs text-muted-foreground">Este adaptador todavía no permite iniciar sesión desde OpenMeld en tu sistema operativo.</p>}
                          {p.url_instalacion && <a className="text-xs underline underline-offset-2" href={p.url_instalacion} target="_blank" rel="noreferrer">Guía oficial de instalación y configuración</a>}
                          {!p.instalado && p.comando_instalacion && <div className="rounded-lg border p-3">
                            <p className="break-all font-mono text-xs">{p.comando_instalacion}</p>
                            <Button type="button" variant="ghost" size="sm" className="mt-2" onClick={() => void copiar(p.comando_instalacion!)}>{copiado ? "Copiado" : "Copiar comando"}</Button>
                          </div>}
                          <div className="flex justify-end gap-2">
                            <Button type="button" variant="ghost" onClick={() => setEditando(null)}>Cancelar</Button>
                            {!p.proximamente && p.disponible && p.login_publico !== false ? <Button type="button" disabled={!!ocupado} onClick={() => void conectar(p.id)}>{ocupado === p.id ? "Conectando…" : "Conectar y comprobar"}</Button> : !p.proximamente && p.compatible !== false ? <Button type="button" variant="outline" disabled={cargando || !!ocupado} onClick={() => void refrescar()}>Comprobar instalación</Button> : null}
                          </div>
                        </div>}
                      </div>;
                    })}
                      </div> : null}
                    </section>;
                  })}
                  <p className="text-xs text-muted-foreground">Las cuentas CLI se autorizan mediante las herramientas oficiales. El correo y la organización se comprueban por separado en el selector del motor. OpenMeld no solicita contraseñas ni copia tokens de tus otras aplicaciones.</p>
                </section>}
                {metodo === "local" && <section className="mt-4 space-y-3" aria-label="Motores LLM locales">
                  <p className="text-sm text-muted-foreground">Usa los modelos que ya tienes en tu PC. OpenMeld no descarga modelos ni instala motores.</p>
                  <div className="flex items-center justify-between gap-2"><p role="status" className="text-xs text-muted-foreground">{llmCargando?"Comprobando motores locales…":llmError?"No se pudieron consultar los motores.":"Consulta directa al PC · cada 5 min."}</p><Button type="button" size="sm" variant="ghost" disabled={llmCargando} onClick={()=>refrescarLLM.current()} aria-label="Actualizar LLM locales"><RefreshCw className={llmCargando?"size-4 animate-spin":"size-4"}/></Button></div>
                  <div className="divide-y rounded-xl border">
                    {llmVisible.map(p=><div className="p-3 space-y-2" key={p.id}>
                      <div className="flex items-start justify-between gap-2"><div><p className="text-sm font-medium">{p.nombre}</p><p className="text-xs text-muted-foreground">{p.version||"Versión sin confirmar"}</p></div><span className={`text-xs ${p.activo?"text-emerald-700 dark:text-emerald-400":"text-muted-foreground"}`}>{p.estado==="no_verificado"?"Conexión sin verificar":p.activo?"Servidor activo":p.estado==="sin_acceso"?"Servidor activo · sin acceso":p.instalado?"Instalado · servidor apagado":"No detectado"}</span></div>
                      {p.estado!=="no_verificado" && !p.instalado && <p className="text-xs text-muted-foreground">Instala el motor con su herramienta oficial y vuelve a comprobar. <a className="underline" href={p.id==="local-ollama"?"https://ollama.com/download":"https://lmstudio.ai/download"} target="_blank" rel="noreferrer">Instalación oficial</a></p>}
                      {p.estado==="sin_acceso" && <p className="text-xs text-muted-foreground">Comprueba el puerto local 1234 y la configuración de acceso del servidor. OpenMeld no modifica la autenticación.</p>}
                      {p.instalado && !p.activo && p.estado!=="sin_acceso" && <p className="text-xs text-muted-foreground">{p.id==="local-ollama"?"Inicia Ollama (ollama serve).":"Inicia el servidor en Developer de LM Studio o ejecuta lms server start --bind 127.0.0.1 --port 1234."} Luego pulsa Actualizar.</p>}
                      {p.instalado && !p.modelos.length && <p className="text-xs text-muted-foreground">No se encontraron modelos de texto locales.</p>}
                      {p.modelos.length>0 && <div className="max-h-60 overflow-y-auto divide-y rounded-lg border">{p.modelos.map(m=><Button key={m.id} type="button" variant="ghost" disabled={!m.disponible || llmCargando || llmError} aria-pressed={valor===p.id && modeloElegido===m.id} onClick={()=>{onElegir(p.id);onModelo(m.id);}} className="w-full h-auto justify-between rounded-none px-3 py-2 text-left whitespace-normal"><span className="min-w-0 break-all">{m.nombre}<span className="block text-xs font-normal text-muted-foreground">{m.id} · {m.cargado?"Cargado":m.disponible?"Disponible":"Descargado"}</span></span><span className="text-xs text-muted-foreground">{valor===p.id && modeloElegido===m.id?"Elegido":m.disponible?"Elegir":"No disponible"}</span></Button>)}</div>}
                    </div>)}
                  </div>
                  <p className="text-xs text-muted-foreground">La ejecución depende de la memoria y compatibilidad del modelo. Sin cambios automáticos de motor.</p>
                </section>}
                {(metodo === "cli" ? cargandoCli : metodo === "api" ? cargandoApi : false) && <p role="status" className="mt-2 text-xs text-muted-foreground">{metodo === "cli" ? "Comprobando herramientas y sesiones CLI…" : "Consultando proveedores API…"}</p>}
                <div className="mt-5 flex justify-end"><Button type="button" className="rounded-full px-5" onClick={cerrar}>Listo</Button></div>
              </>
            )}
          </div>
        </dialog>, document.body)}
    </div>
  );
}
