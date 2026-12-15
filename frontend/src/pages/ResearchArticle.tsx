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
    <p>Una idea, requisitos confirmados, investigación con evidencia, ensamblaje y una entrega sujeta a pruebas.</p>
    <figure className="om-research-map" aria-label="Flujo de reutilización de OpenMeld">
      <div className="om-map-input"><Lightbulb aria-hidden="true" size={24}/><strong>Tu idea</strong><span>Qué aplicación necesitas</span></div>
      <ArrowDown className="om-map-arrow" aria-hidden="true"/>
      <div className="om-map-engine">
        <div className="om-map-engine-title"><Workflow size={22} aria-hidden="true"/><div><strong>OpenMeld</strong><span>Coordina todo el proceso</span></div></div>
        <div className="om-map-node">
          <div className="om-map-node-title"><Lightbulb size={23} aria-hidden="true"/><div><strong>Grill Me</strong><span>Comprender qué necesita el usuario</span></div></div>
          <p>Confirma los requisitos y criterios de aceptación mediante preguntas antes de investigar soluciones.</p>
        </div>
        <ArrowDown className="om-map-arrow" aria-hidden="true"/>
        <div className="om-map-node">
          <div className="om-map-node-title"><Search size={23} aria-hidden="true"/><div><strong>Investigador v3 + SPARI</strong><span>Buscar, comprender y decidir</span></div></div>
          <div className="om-map-chips"><span>GitHub</span><span>Mapas de código</span><span>Lecturas exactas</span><span>Decisiones agrupadas</span></div>
          <p>Resultado: fuentes candidatas, commits fijados e indicios trazables.</p>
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
          <div className="om-map-node-title"><Blocks size={23} aria-hidden="true"/><div><strong>mini-SWE-agent V2</strong><span>Construir, integrar y reparar</span></div></div>
          <div className="om-map-chips"><span>Código reutilizado</span><span>Workspace autorizado</span><span>Checkpoints</span></div>
          <p>Adapta las piezas seleccionadas, elige la tecnología y sus herramientas, y puede resolver dependencias faltantes dentro del plan aprobado sin reiniciar el trabajo.</p>
        </div>
        <ArrowDown className="om-map-arrow" aria-hidden="true"/>
        <div className="om-map-node">
          <div className="om-map-node-title"><PackageCheck size={23} aria-hidden="true"/><div><strong>Docker · Aprovisionamiento nativo</strong><span>Instalar, conservar, reutilizar y ejecutar</span></div></div>
          <div className="om-map-deps">
            <strong>Aprovisionamiento general de dependencias</strong>
            <ul className="om-map-deps-grid" aria-label="Ejemplos de gestores nativos de dependencias">
              {[
                ["npm", "JavaScript"], ["pip", "Python"], ["Go Modules", "Go"],
                ["Cargo", "Rust"], ["Maven", "Java"], ["NuGet", ".NET"],
              ].map(([manager, language]) => <li key={manager}><strong>{manager}</strong><span>{language}</span></li>)}
            </ul>
            <p>Ejemplos de gestores, no una lista cerrada de tecnologías. Su uso está sujeto a compatibilidad y controles de seguridad.</p>
          </div>
          <div className="om-map-chips"><span>Descargas controladas</span><span>Volúmenes persistentes</span><span>Caché de solo lectura</span><span>Compilación y ejecución offline</span></div>
          <p>Docker reutiliza las dependencias verificadas cuando coincide el contrato; no instala paquetes globalmente en el equipo anfitrión.</p>
          <a className="om-map-deps-link" href="#native-dependencies">Ver cómo funciona y qué se ha comprobado</a>
        </div>
        <ArrowDown className="om-map-arrow" aria-hidden="true"/>
        <div className="om-map-gate"><ShieldCheck size={19} aria-hidden="true"/><span>Integridad, licencias, seguridad y ejecución aislada</span></div>
        <ArrowDown className="om-map-arrow" aria-hidden="true"/>
        <div className="om-map-node">
          <div className="om-map-node-title"><ListChecks size={23} aria-hidden="true"/><div><strong>Playwright Tester V4</strong><span>Agentes de prueba en un navegador real</span></div></div>
          <div className="om-map-chips"><span>Planner</span><span>Generator</span><span>Healer</span></div>
          <p>Planifica escenarios, ejecuta pruebas, observa controles reales y corrige localizadores. Un defecto de la aplicación vuelve al constructor; un fallo de la prueba vuelve al Tester.</p>
          <div className="om-map-chips"><span>Revisión independiente</span><span>Pruebas protegidas</span><span>Repetición y verificación</span></div>
        </div>
      </div>
      <ArrowDown className="om-map-arrow" aria-hidden="true"/>
      <div className="om-map-output"><PackageCheck size={26} aria-hidden="true"/><strong>Tu propia aplicación</strong><span>Código + documentación + evidencias + ZIP</span><small>Solo si supera las comprobaciones requeridas.</small></div>
      <figcaption>Figura 1. OpenMeld coordina el flujo: Grill Me define requisitos; SPARI y Repo Transplant orientan la reutilización; mini-SWE-agent construye y repara; Docker aprovisiona y conserva dependencias con gestores nativos, compila y ejecuta en aislamiento, y Playwright Tester V4 comprueba. Las capacidades externas se adaptan al motor y a sus controles, sin sustituir la autorización del usuario.</figcaption>
    </figure>
  </section>;
}

function DiagnosisVisual() {
  return <section className="om-research-diagnosis" aria-labelledby="diagnosis-title">
    <h2 id="diagnosis-title">¿Qué cambió en la investigación?</h2>
    <div className="om-diagnosis-grid">
      <div><h3><Repeat size={19} aria-hidden="true"/> Antes de las optimizaciones</h3><ol><li>IA decide una operación</li><li>Consultar GitHub</li><li>Volver a decidir y leer</li><li>Reconstruir el contexto</li></ol><p>Más turnos y descargas repetidas; el primer piloto quedó interrumpido.</p></div>
      <div><h3><ListChecks size={19} aria-hidden="true"/> Investigador v3</h3><ol><li>IA decide su estrategia</li><li>Agrupar y explorar en paralelo</li><li>Mapear código y localizar evidencias</li><li>Analizar, clasificar y decidir el cierre</li></ol><p>La IA conserva el control. El piloto de etapa 2 terminó con evidencia real.</p></div>
    </div>
  </section>;
}

export function ResearchArticle() {
  return <div className="om-article-body om-research">
    <p className="om-research-note">Nota de investigación experimental · 14 de diciembre de 2026 · Actualizada el 15 de diciembre de 2026 · OpenMeld alpha. Informe técnico interno, sin revisión por pares.</p>
    <section className="om-research-summary" aria-labelledby="summary-title">
      <h2 id="summary-title">En pocas palabras</h2>
      <p><strong>Reutilizar antes de programar.</strong> OpenMeld combina decisiones de reutilización, análisis de código y pruebas para construir aplicaciones. Con Investigador v3, la IA dispone de mejores herramientas para comprender los repositorios públicos de GitHub sin repetir descargas ni perder la trazabilidad. El piloto de la etapa 2 con Codex concluyó desde cero en 5 min 13 s. Una prueba posterior con StockFlow y Antigravity reveló un bloqueo de búsqueda: SPARI exigía notas de estrategia innecesarias. La corrección devuelve al Investigador la libertad de buscar y fue comprobada mediante regresiones y una búsqueda real en GitHub. En otro piloto, mini-SWE-agent y Playwright Tester V4 permitieron completar la etapa 8: ensamblar repositorios reales, generar el ZIP y verificarlo mediante una reconstrucción independiente.</p>
      <nav className="om-research-jump" aria-label="En esta publicación">
        <a href="#overview-title">Cómo funciona</a><a href="#diagnosis-title">Qué mejoró</a><a href="#investigador-v3">Investigador v3</a><a href="#research-results">Resultados de investigación</a><a href="#stockflow-research">StockFlow: autonomía y corrección</a><a href="#construction-testing">Construcción y Tester V4</a><a href="#native-dependencies">Dependencias y Docker</a><a href="#delivery-evidence">Entrega verificada</a><a href="#research-method">Estudio completo</a>
      </nav>
    </section>
    <VisualOverview/>
    <DiagnosisVisual/>
    <section id="investigador-v3" aria-labelledby="v3-title">
      <h2 id="v3-title">Investigador v3: más herramientas, la misma autonomía</h2>
      <p>La mejora no consiste en incorporar otros agentes de IA ni en imponer un número fijo de repositorios. El mismo Investigador decide qué buscar, qué fuentes inspeccionar, qué pruebas estáticas necesita y cuándo finalizar. Las nuevas herramientas le ayudan a localizar código relevante y conservar su evidencia.</p>
      <div className="om-research-components">
        <div><h3>Tree-sitter · entender la estructura del código</h3><p>Analiza funciones, clases y componentes de Python, JavaScript, TypeScript y TSX sin ejecutar el código investigado. Las gramáticas son opcionales; existe una alternativa AST o léxica. El mapa permite localizar piezas útiles, pero no demuestra que funcionen.</p><Source href="https://github.com/tree-sitter/py-tree-sitter">Tree-sitter para Python · MIT</Source></div>
        <div><h3>HTTPX · descargar menos, reutilizar más</h3><p>OpenMeld reutiliza una conexión HTTP por investigación y conserva en memoria datos saneados por repositorio, commit y ruta. Consultar nuevos rangos del mismo archivo puede aprovechar una descarga anterior. La caché no autoriza nuevas fuentes ni conserva archivos completos entre sesiones.</p><Source href="https://github.com/encode/httpx">HTTPX</Source></div>
        <div><h3>Mapas y localizador de evidencias · implementación nativa</h3><p>Un mapa paginado indica rutas y símbolos. El localizador devuelve fragmentos de código exactos vinculados a un commit y a sus líneas. Solo las lecturas verificadas, no los mapas ni sus resúmenes, respaldan las clasificaciones. Se investigaron las ideas de contexto compacto de Repomix y RepoMap de Aider sin instalar esas aplicaciones completas.</p><Source href="https://github.com/yamadashy/repomix">Repomix · referencia conceptual</Source><Source href="https://aider.chat/docs/repomap.html">Aider RepoMap · referencia conceptual</Source></div>
        <div><h3>Capa común de motores · sin favorecer a una IA</h3><p>El contrato de investigación, la caché y los mapas son independientes del proveedor. Las comprobaciones de catálogo, identidad, modelo y ejecutable se conservan. Se puede reutilizar una validación del mismo turno, nunca una autorización antigua. ACP se evaluó como alternativa de transporte; la inferencia persistente no se activó porque aún falta verificar equivalencia de permisos, cancelación y consumo.</p><Source href="https://github.com/agentclientprotocol/python-sdk">Agent Client Protocol · tecnología evaluada</Source></div>
      </div>
      <p className="om-research-caption">SPARI orienta la decisión de reutilización sin imponer condiciones administrativas a las búsquedas. El Investigador puede explorar y clasificar fuentes libremente; las etiquetas de cobertura no confirmadas no acreditan requisitos. Repo Transplant sigue inspirando el análisis para la integración. Las herramientas de v3 enriquecen la evidencia en la etapa 2 sin sustituir las comprobaciones posteriores.</p>
    </section>
    <section id="research-results" aria-labelledby="result-title">
      <h2 id="result-title">Resultados experimentales de la etapa 2</h2>
      <p>Comparamos una versión de referencia y v3 desde cero, con el mismo gestor de tareas, ocho criterios confirmados, Codex (<code>gpt-6-sol</code>), GitHub real y los mismos límites experimentales: 360 segundos y un presupuesto estimado de 60.000 tokens por ejecución. La IA eligió libremente las fuentes y operaciones.</p>
      <figure className="om-research-figure">
        <figcaption>Figura 2. Tiempo de investigación hasta el cierre o el plazo experimental.</figcaption>
        <div className="om-research-bars">
          <div><span>Referencia · sin cierre</span><strong>360,06 s</strong><div className="om-research-track"><div style={{width:"100%"}}/></div></div>
          <div><span>Investigador v3 · completado</span><strong>313,41 s</strong><div className="om-research-track"><div style={{width:"87.04%"}}/></div></div>
        </div>
        <div className="om-research-metrics"><div><strong>5 min 13 s</strong><span>Cierre autónomo de la etapa 2</span></div><div><strong>6 de 8</strong><span>Criterios con indicios estáticos</span></div></div>
        <p className="om-research-caption">La referencia alcanzó el plazo sin finalizar; v3 llegó al límite de la etapa 3, interceptado para aislar la prueba. No son dos entregas completas equivalentes y no se puede calcular con ellos un porcentaje definitivo de aceleración.</p>
      </figure>
      <div className="om-research-table-wrap" role="region" aria-label="Comparación de investigación de referencia y v3" tabIndex={0}>
        <table className="om-research-table">
          <caption>Tabla 1. Investigación real desde cero.</caption>
          <thead><tr><th scope="col">Indicador</th><th scope="col">Referencia</th><th scope="col">V3</th></tr></thead>
          <tbody>{[
            ["Estado", "Sin cierre", "Completada"],
            ["Respuestas utilizables de IA", "14", "14"],
            ["Tokens estimados registrados", "13.128", "13.952"],
            ["Tiempo de IA y adaptador", "344,08 s", "307,73 s"],
            ["Tiempo de herramientas", "15,11 s", "4,60 s"],
            ["Repositorios encontrados", "54", "63"],
            ["Fuentes pertinentes", "2", "2"],
            ["Archivos inspeccionados", "11", "12"],
            ["Referencias de lectura", "20", "21"],
            ["Operaciones de herramientas GitHub", "35", "25"],
            ["Peticiones HTTP instrumentadas", "Sin medición", "22"],
          ].map(([label,before,after])=><tr key={label}><th scope="row">{label}</th><td>{before}</td><td>{after}</td></tr>)}</tbody>
        </table>
      </div>
      <p>Se comprobó el cierre autónomo de v3 y el traspaso de los candidatos. De las 63 fuentes descubiertas, dos fueron clasificadas como pertinentes; entre ellas se citaron 13 referencias. La investigación detectó indicios para seis criterios, pero no confirmó la creación con título obligatorio y descripción opcional ni la interfaz en español. Las conclusiones no equivalen a pruebas funcionales, verificación integral de licencias ni seguridad.</p>
      <p>Una relectura independiente de <Source href="https://github.com/Nirmalkoswatta/Todo-app/blob/2bb5644ef115c655ea27ed8183f2af6147cc462a/src/App.tsx#L1-L91">Todo-app · src/App.tsx, líneas 1–91</Source> coincidió con la evidencia guardada. La otra fuente pertinente fue <Source href="https://github.com/zaidmukaddam/vif/tree/797d51836a543516fd384a9a74795170861e90ec">zaidmukaddam/vif · revisión fijada</Source>.</p>
      <figure className="om-research-figure">
        <figcaption>Figura 3. Microprueba de tres lecturas disjuntas del mismo archivo y commit, con resultados idénticos.</figcaption>
        <div className="om-research-bars">
          <div><span>Sin reutilizar la descarga · 3 peticiones</span><strong>1,547 s</strong><div className="om-research-track"><div style={{width:"100%"}}/></div></div>
          <div><span>Con caché y conexión reutilizable · 1 petición</span><strong>0,235 s</strong><div className="om-research-track"><div style={{width:"15.19%"}}/></div></div>
        </div>
        <div className="om-research-metrics"><div><strong>−84,8 %</strong><span>Tiempo en esta microprueba</span></div><div><strong>−66,7 %</strong><span>Peticiones HTTP</span></div></div>
        <p className="om-research-caption">Prueba real con GitHub, sin inferencia de IA, sobre <Source href="https://github.com/Rahulbabar222/Donezo-LocalStorage/tree/d8f2a54279c76889ec68fcde7a969f89395ab771">Donezo-LocalStorage · commit fijado</Source>. No representa el ahorro total de la etapa ni de una aplicación entregada.</p>
      </figure>
      <div className="om-research-status-grid">
        <div><h3><ListChecks size={19} aria-hidden="true"/> Comprobado</h3><p>Cierre real de la etapa 2 con Codex; lecturas idénticas con menos peticiones; 15 de 15 scripts de regresión satisfactorios al cierre, incluidos SPARI y trasplante.</p></div>
        <div><h3><Workflow size={19} aria-hidden="true"/> Pendiente</h3><p>En el estudio original de etapa 2 quedaron pendientes la repetibilidad, el consumo total, la compatibilidad multimotor y la entrega. El piloto posterior de etapa 8 ya demuestra una entrega concreta; no resuelve las demás preguntas.</p></div>
      </div>
      <p className="om-research-caption">En el estudio original, la prueba real de Antigravity se interrumpió sin respuesta utilizable; Cursor y Gemini CLI no estaban disponibles y Claude CLI aún no estaba registrado. Los cuatro adaptadores de aquel estudio pasaron pruebas controladas del contrato común, no cuatro pilotos reales. La actualización posterior de Antigravity y el nuevo incidente de StockFlow se documentan por separado a continuación. El ahorro del 50 % en tokens no está demostrado: el registro de v3 fue superior al de la referencia inconclusa.</p>
    </section>
    <section id="stockflow-research" aria-labelledby="stockflow-title">
      <h2 id="stockflow-title">StockFlow: autonomía del Investigador frente a un fallo real</h2>
      <p>Actualización del 15 de diciembre de 2026. Una prueba híbrida de inventario y ventas, con seis criterios confirmados mediante Grill Me, utilizó Antigravity (<code>gemini-4-hydrogen-medium</code>) y los perfiles SPARI y trasplante activos. La entrevista fue aceptada por el usuario. La investigación, en cambio, se detuvo sin descubrir fuentes.</p>
      <figure className="om-research-figure">
        <figcaption>Diagnóstico del incidente: inferencia válida, herramientas sin ejecutar.</figcaption>
        <div className="om-research-metrics"><div><strong>7</strong><span>Respuestas válidas de IA</span></div><div><strong>34</strong><span>Operaciones registradas</span></div><div><strong>151.245</strong><span>Tokens registrados de investigación</span></div></div>
        <p>La investigación acumuló 220,188 segundos de IA y adaptador, pero realizó cero consultas a GitHub, cero peticiones HTTP y cero inspecciones de archivos. El usuario detuvo el proceso. No hay evidencia de que faltaran repositorios apropiados: las solicitudes se rechazaban antes de llegar a GitHub.</p>
      </figure>
      <div className="om-research-components">
        <div><h3>Causa · un requisito administrativo</h3><p>El esquema permitía omitir el campo <code>capacidad</code>, mientras que la validación de búsqueda exigía una capacidad confirmada, una pregunta de decisión y una condición de cierre. El campo vacío provocó rechazos repetidos, aunque la IA propusiera consultas utilizables.</p></div>
        <div><h3>Corrección · libertad de investigación</h3><p>Con SPARI activo, las notas de estrategia son opcionales. La IA decide qué buscar, qué repositorios inspeccionar y cuándo concluir según los requisitos confirmados. Las etiquetas de cobertura desconocidas se omiten sin atribuir requisitos inventados; no se bloquea por ello la pertinencia del repositorio.</p></div>
        <div><h3>Recuperación · sin repetir rechazos</h3><p>El agente recibe una oportunidad de corregir operaciones rechazadas. Dos turnos consecutivos íntegramente rechazados localmente y sin progreso interrumpen ese bucle y conservan el punto de recuperación. Las búsquedas válidas no tienen un límite artificial. No se puede declarar una investigación terminada sin haber buscado o haber observado una fuente.</p></div>
        <div><h3>Seguridad · misma frontera de confianza</h3><p>Se mantienen las comprobaciones de fuentes y referencias observadas, alcance autorizado, licencias, controles de seguridad y elección humana. La libertad de explorar no equivale a permiso para ejecutar o incorporar cualquier código.</p></div>
      </div>
      <div className="om-research-table-wrap" role="region" aria-label="Evidencia de la corrección de StockFlow" tabIndex={0}>
        <table className="om-research-table">
          <caption>Reproducción del defecto y comprobaciones posteriores.</caption>
          <thead><tr><th scope="col">Prueba</th><th scope="col">Resultado</th><th scope="col">Alcance</th></tr></thead>
          <tbody>
            <tr><th scope="row">Operación original rechazada</th><td>0 llamadas a GitHub</td><td>Diagnóstico y reproducción controlada del defecto</td></tr>
            <tr><th scope="row">Consultas antes rechazadas</th><td>6/6 ejecutadas</td><td>Regresión con respuestas y herramientas controladas</td></tr>
            <tr><th scope="row">Consulta «punto de venta inventario»</th><td>10 candidatos; 1 petición HTTP; 0 fallidas</td><td>GitHub real, decisión guardada, sin nueva inferencia</td></tr>
            <tr><th scope="row">Regresiones de investigación, SPARI y trasplante</th><td>9/9 superadas</td><td>Pruebas técnicas, no pilotos completos</td></tr>
          </tbody>
        </table>
      </div>
      <p>Los diez resultados son candidatos sin evaluar, no recomendaciones ni fuentes aprobadas. La reproducción demuestra que la consulta que antes se rechazaba ahora llega a GitHub. No demuestra aún que StockFlow complete la investigación autónoma ni la entrega; la prueba híbrida debe retomarse desde los requisitos confirmados.</p>
      <h3>Compatibilidad de transporte: un incidente distinto</h3>
      <p>Antes de esta investigación, Antigravity devolvía un objeto válido en <code>structured_output</code>, pero el adaptador intentaba interpretar el texto narrativo de <code>response</code>. Se corrigió el lector y se comprobó con inferencia real del mismo modelo: el Entrevistador generó una pregunta válida y se recuperó un proyecto detenido. Se verificaron posteriormente 13 suites y 21 esquemas reales de agentes mediante transporte controlado. Esta reparación no era la causa del bloqueo SPARI: en StockFlow las siete respuestas de investigación ya eran utilizables.</p>
      <div className="om-research-status-grid">
        <div><h3><ListChecks size={19} aria-hidden="true"/> Comprobado</h3><p>Recuperación real de la entrevista con Antigravity, eliminación del requisito administrativo de búsqueda, protección ante rechazos repetidos, regresiones satisfactorias y consulta real que devuelve candidatos.</p></div>
        <div><h3><Workflow size={19} aria-hidden="true"/> Pendiente</h3><p>Cierre autónomo de StockFlow, evaluación y verificación de sus fuentes, repetición con otros proveedores y entrega funcional. No hay certificación universal ni comparación de eficiencia entre estos casos distintos.</p></div>
      </div>
      <p className="om-research-caption">Evidencia agregada local: <code>qa/reports/stockflow-investigador-autonomia-20261215.json</code>. Regresiones reproducibles: <code>backend/tests/test_investigador_libertad_spari.py</code> y <code>backend/tests/test_antigravity_esquemas_etapas.py</code>. Sin datos privados de sesión ni nuevas llamadas de IA en la reproducción de búsqueda.</p>
    </section>
    <section id="construction-testing" aria-labelledby="construction-testing-title">
      <h2 id="construction-testing-title">Del repositorio al software funcional: construcción y agentes de prueba</h2>
      <p>OpenMeld coordina dos responsabilidades diferentes: un constructor que ensambla y repara el código, y un Tester que comprueba lo que la aplicación realmente hace. Ambos utilizan el contrato común de modelos de OpenMeld; no requieren que el usuario elija un proveedor específico para esta arquitectura.</p>
      <div className="om-research-components">
        <div><h3>mini-SWE-agent · Motor de construcción y reparación</h3><p>Reutilizamos el núcleo de mini-SWE-agent v2.4.6 (MIT), adaptado al entorno autorizado de OpenMeld. Su ciclo de consulta, acción y observación se integra en la orquestación existente: aplica cambios, incorpora código donante trazable, recibe diagnósticos de compilación y recupera avances guardados. No se instala la distribución completa ni se concede una terminal arbitraria al modelo.</p><Source href="https://github.com/SWE-agent/mini-swe-agent/tree/a83fcae82d2a08f0ee0c688f9d137b3566c097f8">mini-SWE-agent · núcleo y revisión fijada</Source></div>
        <div><h3>Docker · Aprovisionamiento y ejecución reproducible</h3><p>El constructor V2 elige el gestor nativo y Docker instala dependencias fijadas en un entorno aislado. Los volúmenes persistentes permiten reutilizar las descargas verificadas, sin un gestor propio ni una lista cerrada de lenguajes. Si falta una dependencia o hay un defecto del código, el diagnóstico vuelve al constructor, que puede resolverlo dentro del alcance revisado. <a href="#native-dependencies">Consulta la arquitectura y sus evidencias.</a></p></div>
        <div><h3>Playwright Test Agents · Tester V4</h3><p>Adaptamos las definiciones originales de Planner, Generator y Healer de Microsoft al backend Python existente. Playwright 1.66.0 ejecuta las interacciones en Chromium. Las referencias nativas de accesibilidad, utilizadas también por Playwright MCP, permiten identificar controles observados y convertirlos en localizadores reproducibles. No instalamos un servidor MCP externo.</p><Source href="https://playwright.dev/docs/test-agents">Playwright Test Agents · documentación</Source><Source href="https://github.com/microsoft/playwright/tree/3c14ce782706e0a5c474a7034e5eafbd4fe0b7a4">Playwright v1.66.0 · Apache-2.0</Source><Source href="https://github.com/microsoft/playwright-mcp/tree/6d2551e5868811e31f022f841de0edd282483dd2">Playwright MCP · referencia fijada</Source></div>
      </div>
      <ol className="om-research-flow">
        <li><strong>Planner</strong><span>Explora la interfaz y convierte los criterios de aceptación en escenarios normales, negativos y de límite.</span></li>
        <li><strong>Generator</strong><span>Genera cada recorrido de prueba con referencias verificadas, acciones controladas y resultados esperados. Guarda los casos válidos para recuperar el trabajo tras una interrupción.</span></li>
        <li><strong>Healer</strong><span>Reproduce el fallo y observa el estado dinámico del navegador. Solo repara un localizador de borrador cuando la identidad del elemento está demostrada; no cambia expectativas, omite pruebas obligatorias ni altera las suites protegidas.</span></li>
        <li><strong>Revisión y entrega</strong><span>Un revisor independiente evalúa la cobertura. La suite se protege y se vuelve a ejecutar, con exploración complementaria. OpenMeld habilita el ZIP únicamente al superar los controles exigidos.</span></li>
      </ol>
      <p className="om-research-caption">Implementaciones y procedencia: ADR-0036 (mini-SWE-agent) y ADR-0037 (Tester V4). La reducción del esquema compacto de generación fue de 2.940 a 787 bytes (73,23 %) en una prueba controlada; no representa un ahorro medido de tokens, coste ni tiempo total.</p>
    </section>
    <section id="native-dependencies" aria-labelledby="native-dependencies-title">
      <h2 id="native-dependencies-title">Dependencias sin una lista cerrada de tecnologías</h2>
      <p>OpenMeld no está diseñado únicamente para JavaScript o Python. Con el aprovisionamiento nativo de Docker, implementado en el constructor mini-SWE-agent V2 (ADR-0040), la IA puede elegir el lenguaje, las herramientas, la imagen Docker y el gestor de paquetes adecuados para cada aplicación. El usuario sigue siendo quien selecciona los repositorios; las decisiones técnicas se mantienen dentro del plan aprobado.</p>
      <p>npm, pip, Go Modules, Cargo, Maven y NuGet son ejemplos de gestores que el contrato puede expresar mediante comandos nativos, no una lista de tecnologías obligatorias ni una afirmación de compatibilidad certificada para todos ellos. No se necesita desarrollar otro motor por lenguaje ni instalar un gestor de paquetes propio.</p>
      <ol className="om-research-flow">
        <li><strong>Resolver e instalar</strong><span>Si falta una dependencia, el constructor puede solicitar su resolución nativa sobre una copia de las declaraciones. Los cambios autorizados se revisan; Docker descarga desde registros permitidos usando versiones fijadas, sin instalaciones globales en el anfitrión.</span></li>
        <li><strong>Conservar y reutilizar</strong><span>Docker conserva las dependencias en volúmenes persistentes. Al coincidir la imagen, los comandos, el entorno y las declaraciones, el sistema comprueba la integridad y reutiliza el volumen de solo lectura sin repetir la descarga. No comparte instalaciones modificables entre proyectos.</span></li>
        <li><strong>Verificar, construir y ejecutar</strong><span>Los controles de integridad, licencias y seguridad siguen siendo obligatorios. La construcción y el diagnóstico se ejecutan sin acceso a Internet; una dependencia faltante puede volver al ciclo del constructor sin perder el avance.</span></li>
        <li><strong>Entregar y reconstruir</strong><span>El ZIP incluye código, declaraciones fijadas, avisos de licencia, imágenes por digest y receta Docker Compose con instrucciones de reconstrucción. No incluye las cachés innecesarias: en otro equipo se pueden aprovisionar de nuevo las dependencias verificables desde los registros autorizados.</span></li>
      </ol>
      <h3>Qué se ha demostrado</h3>
      <div className="om-research-table-wrap" role="region" aria-label="Estado experimental por gestor de dependencias" tabIndex={0}>
        <table className="om-research-table">
          <caption>Evidencia del aprovisionamiento nativo al 15 de diciembre de 2026.</caption>
          <thead><tr><th scope="col">Gestor</th><th scope="col">Tecnología</th><th scope="col">Alcance comprobado</th></tr></thead>
          <tbody>{[
            ["npm", "JavaScript", "Regresión Node.js/PostgreSQL superada; no certifica todavía todo el nuevo aprovisionamiento npm."],
            ["pip", "Python", "Prueba real completa con colorama 0.4.6: 13/13 controles, reutilización sin descarga y reconstrucción desde el ZIP con un volumen nuevo."],
            ["Go Modules", "Go", "Descarga, reutilización, compilación offline y rechazo de caché alterada demostrados. Certificación final pendiente por vulnerabilidades de las imágenes Go examinadas."],
            ["Cargo", "Rust", "Ejemplo de gestor nativo; pendiente de validación específica."],
            ["Maven", "Java", "Ejemplo de gestor nativo; pendiente de validación específica."],
            ["NuGet", ".NET", "Ejemplo de gestor nativo; pendiente de validación específica."],
          ].map(([manager, language, evidence]) => <tr key={manager}><th scope="row">{manager}</th><td>{language}</td><td>{evidence}</td></tr>)}</tbody>
        </table>
      </div>
      <p>El mecanismo general ya está implementado y verificado con Python. La resolución nativa de una dependencia por V2 también se probó con pip, Docker y escáneres reales, con un revisor controlado. Otros ecosistemas pueden requerir configuraciones adicionales; sus imágenes, declaraciones, licencias y dependencias deben superar los controles antes de ejecutar o entregar. La arquitectura abierta no equivale a una certificación universal ni a un nuevo piloto público completo con IA real.</p>
      <p className="om-research-caption">Evidencia local: <code>docs/adr/0040-aprovisionamiento-nativo-docker.md</code>, <code>qa/reports/qa-pip-portable-df19b247a151cf16.json</code>, <code>qa/reports/qa-docker-deps-3fbdc3f58c532143.json</code> y <code>qa/reports/native-lock-v2.json</code>.</p>
    </section>
    <section id="delivery-evidence" aria-labelledby="delivery-evidence-title">
      <h2 id="delivery-evidence-title">Evidencia real: la etapa 8 ya alcanzó la entrega</h2>
      <p>Actualización del 15 de diciembre de 2026. El piloto público <code>7d93a61f24bc508e</code> combinó dos repositorios MIT reales: una aplicación React de tareas sin exportación CSV y una función donante de serialización CSV. OpenMeld adaptó esa función, la conectó a la interfaz, compiló el proyecto, superó las pruebas y generó su propio ZIP.</p>
      <div className="om-research-components">
        <div><h3>Fuente base</h3><Source href="https://github.com/ahmed62001/react-todo-app/tree/4a42a6171c522ca949a5ac70dd6d01875bebb8c8">ahmed62001/react-todo-app</Source><p>MIT · gestor de tareas React/Vite.</p></div>
        <div><h3>Fuente donante</h3><Source href="https://github.com/JomsCode21/JSON-to-CSV-lite/tree/511be0a85be8240c538a46778f8e52596b65448e">JomsCode21/JSON-to-CSV-lite</Source><p>MIT · función de escape CSV adaptada y verificada en el destino.</p></div>
      </div>
      <figure className="om-research-figure">
        <figcaption>Figura 4. Resultados del piloto completo de construcción y entrega.</figcaption>
        <div className="om-research-metrics"><div><strong>6/6</strong><span>Escenarios E2E protegidos superados</span></div><div><strong>2/2</strong><span>Criterios en la reconstrucción independiente</span></div><div><strong>110.937 bytes</strong><span>ZIP generado por OpenMeld</span></div></div>
        <p>Las exploraciones complementarias comprobaron el rechazo de títulos compuestos solo por espacios y la exportación de todas las tareas incluso con un filtro de búsqueda activo. Una segunda validación, sin inferencia de IA, extrajo el ZIP, instaló dependencias, reconstruyó en Docker y verificó los registros y el escape CSV con Chromium y un analizador CSV independiente.</p>
        <p className="om-research-caption">SHA-256 del ZIP: <code style={{overflowWrap:"anywhere"}}>2b3ed313b8ac2354b5ab124c147fc2faf079d91ed9fe3d47f4623daad44dbd6e</code>. Resultado del informe independiente: <code style={{overflowWrap:"anywhere"}}>independent_zip_functional_and_provenance_passed</code>.</p>
      </figure>
      <div className="om-research-status-grid">
        <div><h3><PackageCheck size={19} aria-hidden="true"/> Entrega comprobada</h3><p>Las dos historias quedaron verificadas. Se comprobaron instalación, licencias, controles de seguridad, compilación, pruebas funcionales y procedencia de la función donante. ESLint y npm test se registraron como omitidos por no disponer de esos scripts.</p></div>
        <div><h3><Workflow size={19} aria-hidden="true"/> Alcance de la evidencia</h3><p>Se demuestra la entrega autónoma en este piloto React/Vite, con Codex y requisitos previamente definidos. No se repitió toda la entrevista Grill Me desde una idea libre. No se certifican todas las arquitecturas, proveedores, integraciones externas ni el uso en producción. Tampoco se demuestra un ahorro general de tokens frente a entregas equivalentes.</p></div>
      </div>
      <p className="om-research-caption">Evidencias locales: <code>qa/reports/v4-real-pilot-7d93a61f24bc508e.md</code>, <code>qa/reports/tester-playwright-v4-verification.md</code> y <code>qa/reports/v4-independent-7d93a61f24bc508e.json</code>. Resultados de desarrollo, no certificación de un organismo externo.</p>
    </section>
    <section id="research-method" className="om-research-technical-heading">
      <h2>Estudio completo</h2>
      <p>Abre el apartado que te interese. Conservamos los estudios originales del planificador (etapa 6) y del Investigador v3 (etapa 2) como antecedentes, separados del piloto posterior de entrega completa.</p>
    </section>
    <details className="om-research-details">
      <summary>Resumen<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>Como antecedente del estudio de etapa 2, se investigó el planificador de etapa 6. ¿Puede un sistema de agentes construir software reutilizando componentes existentes y, al mismo tiempo, evitar gastar recursos en investigar dos veces la misma información? OpenMeld explora esta pregunta mediante tres piezas: su motor de orquestación, una adaptación de la metodología SPARI y un analizador inspirado en Repo Transplant. En un piloto acotado con dos repositorios públicos y un modelo real, la versión avance-v4 registró 2.342 tokens frente a 3.810 del flujo de referencia (−38,5 %) y ocho llamadas frente a doce (−33,3 %). Ambos intentos terminaron sin un contrato completo. Los datos son una se��al preliminar de menor trabajo redundante, no una demostración de ahorro por aplicación entregada.</p>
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
      <summary>2. Arquitectura original de reutilización: tres proyectos<ChevronDown size={18} aria-hidden="true"/></summary>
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
      <p>Las adaptaciones se integran en el flujo de ocho etapas. El núcleo de mini-SWE-agent y las capacidades de Playwright Test Agents se reutilizan bajo la orquestación y aprobación humana de OpenMeld.</p>
      <ol className="om-research-flow">
        {[
          ["Grill Me · Te entiende", "Formula preguntas para confirmar requisitos y criterios de aceptación."],
          ["Busca", "Investigador v3 explora GitHub, agrupa operaciones, localiza código exacto y conserva evidencias guiado por SPARI."],
          ["Califica", "Evalúa decisiones de reutilización y sus evidencias."],
          ["Verificador", "Comprueba licencias, dependencias y riesgos conforme a la política vigente."],
          ["Eliges", "El usuario selecciona las fuentes admisibles."],
          ["Orquestación", "Rastrea las piezas, conserva evidencias y calcula el contrato de integración."],
          ["mini-SWE-agent · Construye e integra", "Adapta y repara el código dentro del alcance aprobado, con revisión, atribución y ejecución en Docker."],
          ["Playwright Tester V4 · Prueba y entrega", "Planner, Generator y Healer exploran, generan y corrigen pruebas. Ejecuta la suite protegida y entrega únicamente con evidencia suficiente."],
        ].map(([title, description]) => <li key={title}><strong>{title}</strong><span>{description}</span></li>)}
      </ol>
      <p>El contrato vincula requisitos, commits, huellas SHA-256 de las fuentes, referencias verificadas, cambios propios y destinos autorizados. El usuario aprueba el plan exacto; el constructor comprueba el diff y las pruebas se vinculan al artefacto. En los perfiles compatibles, la entrega incluye código fuente, arquitectura, procedencia, evidencias y un runtime Docker independiente.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>4. Diseño experimental del planificador (etapa 6)<ChevronDown size={18} aria-hidden="true"/></summary>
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
      <p>El tercer intento llegó a ocho referencias, pero el modelo intentó completar campos reservados al servidor. Se separó el esquema de propuesta de los datos derivados. En avance-v4 el agente llegó a definir una subtarea, que fue rechazada por incluir varios fragmentos del mismo archivo. En avance-v5 el servidor divide esas referencias válidas conservando sus rangos exactos y el alcance aprobado. Esta corrección pasó regresiones controladas en ese momento. El piloto posterior de entrega real corresponde a otra evolución del motor y se documenta en el apartado de evidencia de etapa 8.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>6. Resultados históricos del planificador<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <div className="om-research-table-wrap" role="region" aria-label="Resultados de los cinco intentos" tabIndex={0}>
        <table className="om-research-table">
          <caption>Tabla 2. Intentos de planificación registrados.</caption>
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
      <p>El piloto externo del planificador utilizó repositorios, IA y escáneres reales, pero no completó el contrato ni llegó a construir la aplicación. La validación de avance-v5 es de regresión. En una prueba posterior e independiente, Investigador v3 sí completó la etapa 2 con GitHub e IA reales; esa prueba aislada no certificaba las etapas 3 a 8. El piloto posterior con mini-SWE-agent y Tester V4 sí produjo una entrega real reconstruida independientemente, dentro de su alcance concreto. No afirmamos que el sistema integre cualquier arquitectura, que reduzca siempre costes ni que una entrega validada esté lista para producción.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>8. Reproducibilidad y próximos experimentos<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>El siguiente paso consiste en repetir casos con las mismas revisiones, modelo, condiciones de seguridad y requisitos, incluyendo réplicas suficientes y comparaciones con perfiles desactivados. Las métricas primarias serán criterios E2E satisfechos y tiempo hasta una entrega verificable; después, tokens, llamadas, atribución de código y coste por resultado equivalente. Deben registrarse también los fallos, tiempos agotados y carencias, sin excluirlos del análisis.</p>
      <p>Los documentos internos que sustentan este informe son <code>docs/ESTADO.md</code> y los ADR-0027 a ADR-0031. La evidencia de v3 se conserva en <code>qa/reports/investigador-v3.md</code>, <code>stage2-v3-baseline.json</code>, <code>stage2-v3-optimized.json</code>, <code>v3-tools-real.json</code>, <code>v3-multimotor.json</code> y <code>v3-regressions.json</code>. Las regresiones se mantienen en el repositorio local de desarrollo:</p>
      <pre className="om-research-code"><code>{[
        "python backend/tests/test_investigador_v3.py",
        "python backend/tests/test_investigador_libertad_spari.py",
        "python backend/tests/test_antigravity_esquemas_etapas.py",
        "python backend/tests/test_canal_cli.py",
        "python backend/tests/test_planificador_avance.py",
        "python backend/tests/test_spari.py --trasplante",
        "python backend/tests/test_trasplante.py",
        "python backend/tests/test_construccion_entrega_docker.py --trasplante"
      ].join("\n")}</code></pre>
      <p className="om-research-caption">Ejecutar desde la raíz con el entorno de dependencias configurado y Docker para la última prueba. Los scripts permanentes validan regresiones, no reproducen por sí solos el piloto con IA real. Los datos temporales de los pilotos históricos se eliminaron; los checkpoints sintéticos de las pruebas de etapa 2 se conservan de forma privada, fuera del control de versiones, junto con los informes de QA. Esta revisión de desarrollo no se ha publicado en GitHub al redactar el informe.</p>
      </div>
    </details>
    <details className="om-research-details">
      <summary>Conclusión<ChevronDown size={18} aria-hidden="true"/></summary>
      <div className="om-research-detail-content">
      <p>OpenMeld investiga una forma de construir software que combina decisiones de reutilización, análisis de componentes y ejecución verificable. Investigador v3 demuestra en un piloto que la IA puede completar la investigación de etapa 2 con herramientas comunes más eficientes, conservando evidencia de código exacta y libertad de decisión. La mejora de lecturas idénticas es verificable. StockFlow mostró que un contrato excesivamente restrictivo puede anular esa autonomía incluso con respuestas de IA válidas. Se eliminó ese bloqueo y se verificó una consulta real; sigue pendiente repetir el ciclo completo. La igualdad de calidad global, la reducción de tokens y la compatibilidad real de todos los motores requieren más pruebas. El piloto posterior ya produjo y verificó una aplicación funcional mediante ensamblaje de dos repositorios públicos, mini-SWE-agent y Tester V4. La siguiente pregunta experimental es si el sistema puede repetir entregas equivalentes en otros proyectos y proveedores, con menos recursos y sin comprometer la seguridad, la trazabilidad ni la calidad.</p>
      </div>
    </details>
    <section>
      <h2>Referencias</h2>
      <ol className="om-research-references">
        <li><Source href="https://github.com/felipevillamil200/openmeld">OpenMeld. Repositorio del proyecto.</Source> Documentación de desarrollo: ADR-0027 a ADR-0031, ADR-0036, ADR-0037, ADR-0038, ADR-0039 y ADR-0040 (aprovisionamiento nativo Docker), ESTADO.md e informes experimentales de QA, 14–15 dic 2026.</li>
        <li><Source href="https://github.com/tonnestate/SPARI/tree/35c56e26e2f518678c4b98947c716449949cd5b7">SPARI. Revisión 35c56e2, versión documentada 0.1.7 experimental.</Source></li>
        <li><Source href="https://github.com/hs-hui/repo-transplant/tree/4e8b946ce5de1ee8edbb09fd7bbe22f939e11804">Repo Transplant. Revisión 4e8b946, versión 1.0.4.</Source></li>
        <li><Source href="https://github.com/taniarascia/mvc/tree/b4d5992a03efeaaac0d49bfe71d63ed3e0b85555">MVC. Fuente experimental base.</Source></li>
        <li><Source href="https://github.com/Ayushgautam16/Keep-your-records/tree/744bcaff2dfc7f4e98aa48421a279e3d1dff3e98">Keep-your-records. Fuente experimental donante.</Source></li>
        <li><Source href="https://github.com/tree-sitter/py-tree-sitter">Tree-sitter. Analizador estático incorporado.</Source> Versiones fijadas en requirements-investigador.txt.</li>
        <li><Source href="https://www.python-httpx.org/async/">HTTPX. Reutilización de clientes asíncronos.</Source></li>
        <li><Source href="https://github.com/yamadashy/repomix">Repomix</Source> y <Source href="https://aider.chat/docs/repomap.html">Aider RepoMap.</Source> Referencias de análisis y contexto compacto; no instalados como aplicaciones.</li>
        <li><Source href="https://github.com/agentclientprotocol/python-sdk">ACP Python SDK.</Source> Alternativa evaluada, sin inferencia persistente habilitada.</li>
        <li><Source href="https://github.com/SWE-agent/mini-swe-agent/tree/a83fcae82d2a08f0ee0c688f9d137b3566c097f8">mini-SWE-agent v2.4.6.</Source> Núcleo reutilizado, MIT; ADR-0036.</li>
        <li><Source href="https://playwright.dev/docs/test-agents">Playwright Test Agents</Source> y <Source href="https://github.com/microsoft/playwright-mcp/tree/6d2551e5868811e31f022f841de0edd282483dd2">Playwright MCP.</Source> Definiciones y referencias adaptadas, Apache-2.0; ADR-0037.</li>
        <li><Source href="https://github.com/ahmed62001/react-todo-app/tree/4a42a6171c522ca949a5ac70dd6d01875bebb8c8">React Todo App.</Source> Base del piloto de entrega.</li>
        <li><Source href="https://github.com/JomsCode21/JSON-to-CSV-lite/tree/511be0a85be8240c538a46778f8e52596b65448e">JSON-to-CSV-lite.</Source> Fuente donante del piloto de entrega.</li>
      </ol>
    </section>
  </div>;
}
