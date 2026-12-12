/**
 * Primera ejecución / reparación: venv, pip, frontend dist, Playwright.
 * Idempotente: si ya está listo, sale rápido.
 */
const { spawn } = require("child_process");
const fs = require("fs");
const path = require("path");
const os = require("os");

function run(cmd, args, opts = {}) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args, {
      cwd: opts.cwd,
      env: { ...process.env, ...(opts.env || {}) },
      stdio: ["ignore", "pipe", "pipe"],
      shell: opts.shell === true,
    });
    let out = "";
    child.stdout.on("data", (d) => { out += d.toString(); opts.onData?.(d.toString()); });
    child.stderr.on("data", (d) => { out += d.toString(); opts.onData?.(d.toString()); });
    child.on("error", reject);
    child.on("close", (code) => {
      if (code === 0) resolve(out);
      else reject(new Error(`${cmd} ${args.join(" ")} → ${code}\n${out.slice(-800)}`));
    });
  });
}

function pythonBin(repoRoot) {
  const win = process.platform === "win32";
  const venvPy = path.join(
    repoRoot, "backend", ".venv", win ? "Scripts" : "bin", win ? "python.exe" : "python",
  );
  if (fs.existsSync(venvPy)) return venvPy;
  return win ? "python" : "python3";
}

async function ensureSetup(repoRoot, onProgress, opts = {}) {
  const say = (m) => onProgress?.(m);
  const packaged = !!opts.packaged;
  const backend = path.join(repoRoot, "backend");
  const frontend = path.join(repoRoot, "frontend");
  const bundledDist = path.join(repoRoot, "frontend-dist", "index.html");
  const venv = path.join(backend, ".venv");
  const win = process.platform === "win32";
  const pyCreate = win ? "python" : "python3";

  if (!fs.existsSync(path.join(venv, win ? "Scripts" : "bin"))) {
    say("Creando entorno Python…");
    await run(pyCreate, ["-m", "venv", venv], { cwd: backend });
  }

  const py = pythonBin(repoRoot);
  say("Instalando dependencias del backend…");
  await run(py, ["-m", "pip", "install", "-q", "-r", "requirements.txt"], { cwd: backend });

  say("Playwright Chromium (pruebas de navegador)…");
  try {
    await run(py, ["-m", "playwright", "install", "chromium"], { cwd: backend });
  } catch {
    say("Playwright opcional: se omitió (el resto sigue).");
  }

  if (packaged) {
    if (!fs.existsSync(bundledDist)) {
      throw new Error("Falta frontend-dist en el instalador. Reconstruye el .exe.");
    }
  } else {
    const dist = path.join(frontend, "dist", "index.html");
    if (!fs.existsSync(dist)) {
      say("Construyendo la interfaz (npm)…");
      const npm = process.platform === "win32" ? "npm.cmd" : "npm";
      if (!fs.existsSync(path.join(frontend, "node_modules"))) {
        await run(npm, ["ci"], { cwd: frontend, shell: win });
      }
      await run(npm, ["run", "build"], { cwd: frontend, shell: win });
    }
  }

  const envExample = path.join(backend, ".env.example");
  const envFile = path.join(backend, ".env");
  if (!fs.existsSync(envFile) && fs.existsSync(envExample)) {
    fs.copyFileSync(envExample, envFile);
  }

  const homeData = path.join(os.homedir(), ".openmeld");
  fs.mkdirSync(homeData, { recursive: true });
  say("Listo. Arrancando OpenMeld…");
  return { python: py, homeData };
}

module.exports = { ensureSetup, pythonBin };
