const API = "https://openforge-api.onrender.com"
const $ = (id) => document.getElementById(id)

const init = await deska.ready()
let saved = (await deska.storage.get("pid")) ?? ""
$("pid").value = saved

function showError(msg) {
  const el = $("error")
  if (!msg) { el.hidden = true; el.textContent = ""; return }
  el.hidden = false
  el.textContent = msg
}

async function cargar() {
  showError("")
  const pid = $("pid").value.trim()
  if (!pid || pid.length < 8) {
    showError("Pega un id de proyecto válido.")
    return
  }
  try {
    await deska.storage.set("pid", pid)
  } catch (_) { /* storage_full etc. */ }

  let data
  try {
    const r = await fetch(`${API}/api/projects/${encodeURIComponent(pid)}`)
    if (!r.ok) throw new Error(`HTTP ${r.status}`)
    data = await r.json()
  } catch (err) {
    showError(`No pude leer la API (${err.message || err}). ¿Está despierto Render?`)
    return
  }

  $("out").hidden = false
  $("status").textContent = `Estado: ${data.status || "—"}`
  $("veredicto").textContent = data.veredicto ? `Veredicto: ${data.veredicto}` : ""
  $("resumen").textContent = data.informe?.resumen || data.error || ""
  $("base").textContent = data.base ? `Base: ${data.base}` : (data.recomendado ? `Recomendado: ${data.recomendado}` : "")
  const prev = data.vista_previa
  $("abrir").hidden = !prev
  $("abrir").dataset.url = prev ? `${API}${prev}` : ""
  try {
    await deska.setTitle(`${data.status || "OpenMeld"}`)
  } catch (_) {}
}

$("cargar").addEventListener("click", () => { void cargar() })
$("abrir").addEventListener("click", async () => {
  const url = $("abrir").dataset.url
  if (!url) return
  try {
    await deska.openUrl(url)
  } catch (err) {
    showError(`No pude abrir el link (${err.code || err})`)
  }
})

if (saved) void cargar()
void init
