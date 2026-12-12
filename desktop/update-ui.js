/**
 * Actualiza solo la UI del escritorio sin rehacer el instalador .exe.
 *
 * Flujo:
 *   1) npm run build en frontend/
 *   2) Copia frontend/dist → ~/.openmeld/frontend-dist
 *
 * El main.js de Electron prioriza esa carpeta si existe index.html.
 * Así iteras UI y refrescas el .exe instalado con: npm run update:ui && reabrir OpenMeld.
 */
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");
const os = require("os");

const win = process.platform === "win32";
const npm = win ? "npm.cmd" : "npm";
const root = path.resolve(__dirname, "..");
const frontend = path.join(root, "frontend");
const src = path.join(frontend, "dist");
const dest = path.join(os.homedir(), ".openmeld", "frontend-dist");

function run(cmd, args, cwd) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args, { cwd, stdio: "inherit", shell: win });
    child.on("error", reject);
    child.on("close", (code) => (code === 0 ? resolve() : reject(new Error(`${cmd} → ${code}`))));
  });
}

function copyDir(from, to) {
  fs.rmSync(to, { recursive: true, force: true });
  fs.mkdirSync(path.dirname(to), { recursive: true });
  fs.cpSync(from, to, { recursive: true });
}

(async () => {
  console.log("→ Build frontend…");
  if (!fs.existsSync(path.join(frontend, "node_modules"))) {
    await run(npm, ["ci"], frontend);
  }
  await run(npm, ["run", "build"], frontend);
  if (!fs.existsSync(path.join(src, "index.html"))) {
    throw new Error("No salió frontend/dist/index.html");
  }
  console.log(`→ Copiando a ${dest}`);
  copyDir(src, dest);
  console.log("Listo. Cierra y abre OpenMeld: usará la UI nueva sin reinstalar el .exe.");
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
