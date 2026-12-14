import type { ReactNode } from "react";
import { ArrowUpRight, ArrowDown, Blocks, ChevronDown, GitMerge, Lightbulb, ListChecks, PackageCheck, Repeat, Search, ShieldCheck, Workflow } from "lucide-react";

const trials = [
  ["Referencia inicial", "12", "3.810", "180,0 s", "Sin contrato"],
  ["Registro y lectura inicial", "3", "574", "43,5 s", "Reserva estimada insuficiente"],
  ["Fragmentos compactos", "6", "1.610", "107,9 s", "Reserva estimada insuficiente"],
  ["avance-v3", "7", "3.160", "180,1 s", "Campos derivados rechazados; 8 referencias"],
  ["avance-v4", "8", "2.342", "180,0 s", "Fragmentos de una subtarea rechazados; 7 referencias"],
];

function Source({ href, children }: { href: string; children: ReactNode }) {
  return <a className="om-research-source" href={href} target="_blank" rel="noopener noreferrer">{children} <ArrowUpRight size={13} aria-hidden="true"/></a>;
}

function VisualOverview() {
  return <section className="om-research-overview" aria-labelledby="overview-title">
    <h2 id="overview-title">Cómo trabajan juntos</h2>
    <p>Una idea, tres aportes complementarios y una entrega sujeta a pruebas.</p>
    <figure className="om-research-map" aria-label="Flujo de reutilización de OpenMeld">
      <div className="om-map-input"><Lightbulb aria-hidden="true" size={24}/><strong>Tu idea</strong><span>Qué aplicación necesitas</span></div>
      <ArrowDown className="om-map-arrow" aria-hidden="true"/>
      <div className="om-map-engine">
        <div className="om-map-engine-title"><Workflow size={22} aria-hidden="true"/><div><strong>OpenMeld</strong><span>Coordina todo el proceso</span></div></div>
        <div className="om-map-node">
          <div className="om-map-node-title"><Search size={23} aria-hidden="true"/><div><strong>SPARI + GitHub</strong><span>Buscar y decidir</span></div></div>
          <div className="om-map-chips"><span>Encontrar opciones</span><span>Elegir qué reutilizar</span></div>
          <p>Resultado: fuentes candidatas con evidencias.</p>
        </div>
        <ArrowDown className="om-map-arrow" aria-hidden="true"/>
        <div className="om-map-gate"><ShieldCheck size={19} aria-hidden="true"/><span>Licencias, seguridad y elección del usuario</span></div>
        <ArrowDown className="om-map-arrow" aria-hidden="true"/>
        <div className="om-map-node">
          <div className="om-map-node-title"><GitMerge size={23} aria-hidden="true"/><div><strong>Repo Transplant</strong><span>Localizar las piezas</span></div></div>
          <div className="om-map-chips"><span>Archivos</span><span>Dependencias</span><span>Rutas y módulos</span></div>
          <p>Resultado: mapa de código y contrato de integración.</p>
        </div>
        <ArrowDown className="om-map-arrow" aria-hidden="true"/>
        <div className="om-map-node">
          <div className="om-map-node-title"><Blocks size={23} aria-hidden="true"/><div><strong>OpenMeld</strong><span>Ensamblar y comprobar</span></div></div>
          <div className="om-map-chips"><span>Tu aprobación</span><span>Adaptar código</span><span>Probar y corregir</span></div>
          <p>Resultado: cambios revisados y pruebas.</p>
        </div>
      </div>
      <ArrowDown className="om-map-arrow" aria-hidden="true"/>
      <div className="om-map-output"><PackageCheck size={26} aria-hidden="true"/><strong>Tu propia aplicación</strong><span>Código + documentación + evidencias + ZIP</span><small>Solo si supera las comprobaciones requeridas.</small></div>
      <figcaption>Figura 1. SPARI aporta la metodología de decisión; Repo Transplant inspira el análisis de código; OpenMeld ejecuta el flujo. Las adaptaciones son nativas, no tres servicios externos instalados.</figcaption>
    </figure>
  </section>;
}

function DiagnosisVisual() {
  return <section className="om-research-diagnosis" aria-labelledby="diagnosis-title">
    <h2 id="diagnosis-title">¿Qué cambió en la investigación?</h2>
    <div className="om-diagnosis-grid">
      <div><h3><Repeat size={19} aria-hidden="true"/> Antes</h3><ol><li>Buscar</li><li>Encontrar código</li><li>Volver a buscar y leer</li><li>Plan inconcluso</li></ol><p>Consultas y lecturas repetidas.</p></div>
      <div><h3><ListChecks size={19} aria-hidden="true"/> Ahora</h3><ol><li>Buscar</li><li>Guardar referencias</li><li>Reutilizar y rastrear</li><li>Proponer un contrato</li></ol><p>Menos repeticiones; validación real aún pendiente.</p></div>
    </div>
  </section>;
}

export function ResearchArticle() {
  return <div className="om-article-body om-research">
    <p className="om-research-note">Nota de investigación experimental · 14 de diciembre de 2026 · OpenMeld alpha. Informe técnico interno, sin revisión por pares.</p>
    <section className="om-research-summary" aria-labelledby="summary-title">
      <h2 id="summary-title">En pocas palabras</h2>
      <p><strong>Reutilizar antes de programar.</strong> OpenMeld combina decisiones de reutilización, análisis de código y pruebas para construir aplicaciones. La investigación explora cómo evitar que la IA repita trabajo.</p>
      <nav className="om-research-jump" aria-label="En esta publicación">
        <a href="#overview-title">Cómo funciona</a><a href="#diagnosis-title">Qué mejoró</a><a href="#research-results">Resultados</a><a href="#research-method">Estudio completo</a>
      </nav>
    </section>
    <VisualOverview/>
    <DiagnosisVisual/>
    <section id="research-results" aria-labelledby="result-title">
      <h2 id="result-title">Lo que observamos</h2>
      <figure className="om-research-figure">
        <figcaption>Figura 2. Tokens registrados en los dos pilotos comparados (misma ventana de planificación).</figcaption>
        <div className="om-research-bars">
          <div><span>Referencia inicial</span><strong>3.810</strong><div className="om-research-track"><div style={{width:"100%"}}/></div></div>
          <div><span>avance-v4</span><strong>2.342</strong><div className="om-research-track"><div style={{width:"61.47%"}}/></div></div>
        </div>
        <div className="om-research-metrics"><div><strong>−38,5 %</strong><span>Tokens registrados</span></div><div><strong>−33,3 %</strong><span>Llamadas de IA (12 → 8)</span></div></div>
        <p className="om-research-caption">Ambos pilotos fueron inconclusos. El porcentaje no representa ahorro por una aplicación terminada.</p>
      </figure>
      <div className="om-research-status-grid">
        <div><h3><ListChecks size={19} aria-hidden="true"/> Comprobado</h3><p>Rastreo, contratos, pruebas en Docker y ZIP independiente con fuentes controladas.</p></div>
        <div><h3><Workflow size={19} aria-hidden="true"/> Pendiente</h3><p>Completar una aplicación con repositorios externos e IA real. El ahorro por entrega aún no está demostrado.</p></div>
      </div>
    </section>
    <section id="research-method" className="om-research-technical-heading">
      <h2>Estudio completo</h2>
      <p>Abre solo el apartado que te interese. Aquí están la metodología, las cifras y las fuentes originales.</p>
    </section>
    <details className="om-research-details">
      <summary>Resumen<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>¿Puede un sistema de agentes construir software reutilizando componentes existentes y, al mismo tiempo, evitar gastar recursos en investigar dos veces la misma información? OpenMeld explora esta pregunta mediante tres piezas: su motor de orquestación, una adaptación de la metodología SPARI y un analizador inspirado en Repo Transplant. En un piloto acotado con dos repositorios públicos y un modelo real, la versión avance-v4 registró 2.342 tokens frente a 3.810 del flujo de referencia (−38,5 %) y ocho llamadas frente a doce (−33,3 %). Ambos intentos terminaron sin un contrato completo. Los datos son una señal preliminar de menor trabajo redundante, no una demostración de ahorro por aplicación entregada.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>1. Problema e hipótesis<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>Generar código no es el único coste de construir software con IA. Localizar funcionalidades, comprender dependencias, resolver incompatibilidades y validar cambios también consumen tiempo y tokens. Una investigación que no conserva su estado puede repetir consultas o reenviar fragmentos ya examinados.</p>
      <p><strong>Hipótesis:</strong> mantener un registro verificable de las evidencias y coordinar búsqueda, lectura, rastreo y planificación puede reducir operaciones redundantes sin ampliar permisos ni eliminar controles de calidad. La hipótesis solo se confirmará plenamente cuando comparemos entregas funcionales equivalentes.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>2. Tres repositorios, responsabilidades distintas<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <div className="om-research-components">
        <div><h3>OpenMeld · Orquestación y ejecución</h3><p>Es el motor principal. Convierte requisitos en decisiones, selecciona fuentes con autorización del usuario, construye dentro de un alcance aprobado, ejecuta comprobaciones y prepara la entrega. No delega su política de seguridad a los otros proyectos.</p><Source href="https://github.com/felipevillamil200/openmeld">Repositorio OpenMeld</Source></div>
        <div><h3>SPARI · Decisión de reutilización</h3><p>La metodología inspira la evaluación por funcionalidad: adoptar, adaptar, componer, usar como referencia, rechazar, construir o bloquear. Exige justificar las decisiones con evidencias y distinguir qué reutilizar de qué desarrollar. OpenMeld adapta sus principios en instrucciones propias; no instala la skill externa ni la usa como buscador independiente.</p><Source href="https://github.com/tonnestate/SPARI/tree/35c56e26e2f518678c4b98947c716449949cd5b7">SPARI 0.1.7 · Apache-2.0 · revisión fijada</Source></div>
        <div><h3>Repo Transplant · Análisis de funcionalidades</h3><p>Inspira el rastreo de archivos, dependencias y superficie del backend. La adaptación nativa de OpenMeld analiza JS/TS de forma léxica y Python mediante AST, registra paquetes, rutas, indicios de modelos, migraciones y referencias no resueltas. No ejecuta los módulos donantes durante el análisis ni instala el servidor MCP externo. Los mapas son indicios estáticos, no garantías de compatibilidad.</p><Source href="https://github.com/hs-hui/repo-transplant/tree/4e8b946ce5de1ee8edbb09fd7bbe22f939e11804">Repo Transplant 1.0.4 · MIT · revisión fijada</Source></div>
      </div>
      </div>
    </details>
    <details className="om-research-details">
      <summary>3. Arquitectura del sistema<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>Las adaptaciones se integran en el flujo de ocho etapas, sin añadir un agente externo ni reemplazar la aprobación humana.</p>
      <ol className="om-research-flow">
        {[
          ["Te entiende", "Confirma requisitos y criterios de aceptación."],
          ["Busca", "Localiza proyectos y funcionalidades mediante investigación guiada por SPARI."],
          ["Califica", "Evalúa decisiones de reutilización y sus evidencias."],
          ["Verificador", "Comprueba licencias, dependencias y riesgos conforme a la política vigente."],
          ["Eliges", "El usuario selecciona las fuentes admisibles."],
          ["Orquestación", "Rastrea las piezas, conserva evidencias y calcula el contrato de integración."],
          ["Construye e integra", "Adapta el código dentro del alcance aprobado, con revisión y atribución."],
          ["Lo prueba como cliente", "Ejecuta pruebas protegidas; entrega únicamente cuando existe la evidencia exigida."],
        ].map(([title, description]) => <li key={title}><strong>{title}</strong><span>{description}</span></li>)}
      </ol>
      <p>El contrato vincula requisitos, commits, huellas SHA-256 de las fuentes, referencias verificadas, cambios propios y destinos autorizados. El usuario aprueba el plan exacto; el constructor comprueba el diff y las pruebas se vinculan al artefacto. En los perfiles compatibles, la entrega incluye código fuente, arquitectura, procedencia, evidencias y un runtime Docker independiente.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>4. Diseño experimental<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>Se seleccionó una tarea pequeña y verificable: reutilizar el filtrado de tareas completadas y pendientes del repositorio donante en una aplicación MVC. Se fijaron las revisiones para evitar que cambios externos alteraran las fuentes durante la comparación.</p>
      <div className="om-research-components">
        <div><h3>Fuente base</h3><Source href="https://github.com/taniarascia/mvc/tree/b4d5992a03efeaaac0d49bfe71d63ed3e0b85555">taniarascia/mvc</Source><p>MIT · <code>b4d5992</code></p></div>
        <div><h3>Fuente donante</h3><Source href="https://github.com/Ayushgautam16/Keep-your-records/tree/744bcaff2dfc7f4e98aa48421a279e3d1dff3e98">Ayushgautam16/Keep-your-records</Source><p>MIT · <code>744bcaf</code></p></div>
      </div>
      <p>Se usó Codex con el modelo identificado localmente como <code>gpt-6-sol</code>, un presupuesto de prueba de 35.000 tokens y una ventana de 180 segundos para la planificación. Estos límites pertenecen al experimento, no al producto. Las llamadas incluyen una comprobación de conectividad; los tokens son los registrados por el adaptador de OpenMeld, no una factura ni una medición independiente del proveedor.</p>
      <p>Se realizaron verificaciones reales de Microsoft Defender, Semgrep, Trivy y OpenSSF/OSV. GuardDog quedó pendiente por ausencia de manifiestos de paquetes compatibles: las fuentes se admitieron con avisos según la política existente, no como certificadas libres de riesgos. Los espacios de prueba fueron temporales y se eliminaron al finalizar. No se ejecutó una campaña estadística de réplicas independientes.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>5. Diagnóstico y evolución del planificador<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>El piloto inicial terminó por tiempo sin contrato válido. El registro de operaciones mostró búsquedas sucesivas y poca transición hacia la definición. La primera intervención fue conservar candidatos, referencias P (lecturas verificadas por el servidor), rastreos y criterios pendientes en una memoria estructurada que puede recuperarse al reanudar.</p>
      <p>La inspección compuesta permitió leer y rastrear varias fuentes en una operación, pero los primeros intentos agotaron la reserva estimada de contexto. Se compactaron y paginaron los fragmentos, se añadió caché de consultas y se evitó reenviar código ya cubierto por referencias. La detección de redundancia es léxica y por rutas observadas, no una comprensión semántica perfecta.</p>
      <p>El tercer intento llegó a ocho referencias, pero el modelo intentó completar campos reservados al servidor. Se separó el esquema de propuesta de los datos derivados. En avance-v4 el agente llegó a definir una subtarea, que fue rechazada por incluir varios fragmentos del mismo archivo. En avance-v5 el servidor divide esas referencias válidas conservando sus rangos exactos y el alcance aprobado. Esta última corrección pasó regresiones controladas; todavía no tiene un nuevo piloto externo completo.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>6. Resultados preliminares<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <div className="om-research-table-wrap" role="region" aria-label="Resultados de los cinco intentos" tabIndex={0}>
        <table className="om-research-table">
          <caption>Tabla 1. Intentos de planificación registrados.</caption>
          <thead><tr>{["Versión","Llamadas","Tokens","Tiempo","Resultado"].map(t=><th key={t} scope="col">{t}</th>)}</tr></thead>
          <tbody>{trials.map(row=><tr key={row[0]}>{row.map((value,i)=>i===0?<th scope="row" key={i}>{value}</th>:<td key={i}>{value}</td>)}</tr>)}</tbody>
        </table>
      </div>
      <p>La reducción de tokens se calcula como (3.810 − 2.342) / 3.810 × 100 = 38,53 %. La reducción de llamadas es (12 − 8) / 12 × 100 = 33,33 %. No se observó una reducción de tiempo hasta un plan válido: ninguna de las dos ejecuciones comparadas alcanzó ese resultado. El flujo de referencia ya incluía los perfiles SPARI y trasplante; la comparación mide la optimización del planificador, no el efecto aislado de incorporar los dos repositorios.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>7. Qué está comprobado y qué no<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>En pruebas controladas, OpenMeld verificó rastreo estático, rechazo de referencias inventadas, reanudación, adaptación de código y protección del contrato. La prueba integral en avance-v4 construyó dos fuentes de fixture en Docker, ejecutó la interacción en Chromium, verificó API y persistencia y arrancó el ZIP independiente con datos persistentes tras reinicio. En esas pruebas el modelo y los escáneres eran controlados; Docker, el navegador y la ejecución sí fueron reales.</p>
      <p>El piloto externo utilizó repositorios, IA y escáneres reales, pero no completó el contrato ni llegó a construir la aplicación. La validación de avance-v5 es de regresión. No afirmamos que el sistema integre cualquier arquitectura, que reduzca siempre costes ni que una entrega validada esté lista para producción.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>8. Reproducibilidad y próximos experimentos<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>El siguiente paso consiste en repetir casos con las mismas revisiones, modelo, condiciones de seguridad y requisitos, incluyendo réplicas suficientes y comparaciones con perfiles desactivados. Las métricas primarias serán criterios E2E satisfechos y tiempo hasta una entrega verificable; después, tokens, llamadas, atribución de código y coste por resultado equivalente. Deben registrarse también los fallos, tiempos agotados y carencias, sin excluirlos del análisis.</p>
      <p>Los documentos internos que sustentan este informe son <code>docs/ESTADO.md</code> y los ADR-0027, ADR-0028 y ADR-0029. Las regresiones se mantienen en el repositorio local de desarrollo:</p>
      <pre className="om-research-code"><code>{[
        "python backend/tests/test_planificador_avance.py",
        "python backend/tests/test_spari.py --trasplante",
        "python backend/tests/test_trasplante.py",
        "python backend/tests/test_construccion_entrega_docker.py --trasplante"
      ].join("\n")}</code></pre>
      <p className="om-research-caption">Ejecutar desde la raíz con el entorno de dependencias configurado y Docker para la última prueba. Los scripts permanentes validan regresiones, no reproducen por sí solos el piloto con IA real. Los datos crudos temporales del piloto se eliminaron; se conservan los resultados resumidos. Esta revisión de desarrollo no se ha publicado en GitHub al redactar el informe.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>Conclusión<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>OpenMeld investiga una forma de construir software que combina decisiones de reutilización, análisis de componentes y ejecución verificable. El hallazgo preliminar no es que la IA pueda construir con un ahorro garantizado del 38,5 %, sino que conservar y reutilizar evidencias permite reducir trabajo repetido en un caso concreto. La siguiente prueba decisiva será obtener una aplicación funcional equivalente con menos recursos, sin comprometer los controles de seguridad, trazabilidad ni calidad.</p>
      </div>
    </details>
    <section>
      <h2>Referencias</h2>
      <ol className="om-research-references">
        <li><Source href="https://github.com/felipevillamil200/openmeld">OpenMeld. Repositorio del proyecto.</Source> Documentación de desarrollo: ADR-0027, 0028, 0029 y ESTADO.md, 14 dic 2026.</li>
        <li><Source href="https://github.com/tonnestate/SPARI/tree/35c56e26e2f518678c4b98947c716449949cd5b7">SPARI. Revisión 35c56e2, versión documentada 0.1.7 experimental.</Source></li>
        <li><Source href="https://github.com/hs-hui/repo-transplant/tree/4e8b946ce5de1ee8edbb09fd7bbe22f939e11804">Repo Transplant. Revisión 4e8b946, versión 1.0.4.</Source></li>
        <li><Source href="https://github.com/taniarascia/mvc/tree/b4d5992a03efeaaac0d49bfe71d63ed3e0b85555">MVC. Fuente experimental base.</Source></li>
        <li><Source href="https://github.com/Ayushgautam16/Keep-your-records/tree/744bcaff2dfc7f4e98aa48421a279e3d1dff3e98">Keep-your-records. Fuente experimental donante.</Source></li>
      </ol>
    </section>
  </div>;
}
