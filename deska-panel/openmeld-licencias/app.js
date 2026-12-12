/** Mismas reglas que backend/app/herramientas/licencias.py (sin red). */
const PERMISIVAS = new Set(["MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "0BSD", "Unlicense", "CC0-1.0"])
const COPYLEFT_DEBIL = new Set(["MPL-2.0", "LGPL-2.1", "LGPL-3.0", "EPL-2.0"])

function revisar(spdx, modo = "comercial") {
  const lic = (spdx || "NOASSERTION").trim() || "NOASSERTION"
  const m = modo === "personal" ? "personal" : "comercial"
  const fuerte = lic.startsWith("AGPL") || lic.startsWith("GPL")
  let veredicto, razon
  if (PERMISIVAS.has(lic)) {
    veredicto = "aprobada"
    razon = `${lic} es permisiva: se puede usar y vender, conservando el aviso de autor.`
  } else if (COPYLEFT_DEBIL.has(lic)) {
    veredicto = "con_aviso"
    razon = `${lic} permite usarla, pero si se modifica esa pieza hay que publicar sus cambios.`
  } else if (fuerte && m === "personal") {
    veredicto = "con_aviso"
    razon = `${lic}: para uso personal sí se puede. Si un día lo vendes o lo publicas como servicio, tendrías que liberar el código completo.`
  } else if (lic.startsWith("AGPL")) {
    veredicto = "excluida"
    razon = `${lic}: al publicar en internet habría que ofrecer el código fuente completo.`
  } else if (lic.startsWith("GPL")) {
    veredicto = "excluida"
    razon = `${lic}: obliga a liberar el producto completo bajo GPL. Se excluye en uso comercial.`
  } else {
    veredicto = "excluida"
    razon = "Licencia desconocida o ausente: sin permiso claro no se usa."
  }
  return { licencia: lic, modo: m, veredicto, razon }
}

const $ = (id) => document.getElementById(id)

deska.on("agent.action", async ({ callId, action, input }) => {
  if (action === "revisar_licencia") {
    const out = revisar(input?.spdx, input?.modo)
    await deska.agent.respond(callId, out)
    return
  }
  await deska.agent.respond(callId, { ok: false, error: "unknown_action" })
})

await deska.ready()

function pintar(r) {
  $("out").hidden = false
  $("veredicto").textContent = r.veredicto
  $("razon").textContent = r.razon
  try { void deska.setTitle(r.veredicto) } catch (_) {}
}

$("revisar").addEventListener("click", () => {
  pintar(revisar($("spdx").value, $("modo").value))
})
