/**
 * El cierre de las etapas de Eliges depende exclusivamente de la ejecución
 * técnica persistida y de un informe vigente. Los resultados parciales y la
 * validación IA (incluida una decisión histórica) son dimensiones separadas.
 */
export function eligesTecnicoCompletado(revision, estadoProyecto) {
  const informe = revision?.informe;
  return estadoProyecto === "esperando_aprobacion"
    && revision?.estado === "completada"
    && revision?.vigente === true
    && typeof revision?.completada_en === "string"
    && revision.completada_en.length > 0
    && informe?.estado === "completada"
    && typeof informe?.fecha === "string"
    && informe.fecha.length > 0;
}
