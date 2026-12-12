/**
 * OpenMeld Desktop (Electron)
 *
 * - Un solo puerto dinámico (API + SPA desde FastAPI) → no hay desfase front/API.
 * - Espera /api/health antes de cargar la UI.
 * - Mata el backend al cerrar; una sola instancia.
 */
const { app, BrowserWindow, shell, dialog } = require("electron");
const { spawn } = require("child_process");
const path = require("path");
const fs = require("fs");
const net = require("net");
const http = require("http");
const os = require("os");
const { ensureSetup, pythonBin } = require("./setup");

let mainWindow = null;
let backend = null;
let chosenPort = null;
let shuttingDown = false;

function repoRoot() {
  // Empaquetado: backend + frontend-dist viven en resources/
  if (app.isPackaged) return process.resourcesPath;
  return path.resolve(__dirname, "..");
}

function sideloadUiDir() {
  // UI actualizable sin reinstalar el .exe (npm run update:ui)
  return path.join(os.homedir(), ".openmeld", "frontend-dist");
}

function frontendDist(root) {
  const fromEnv = (process.env.OPENFORGE_FRONTEND || "").trim();
  if (fromEnv && fs.existsSync(path.join(fromEnv, "index.html"))) return path.resolve(fromEnv);
  const side = sideloadUiDir();
  if (fs.existsSync(path.join(side, "index.html"))) return side;
  if (app.isPackaged) return path.join(root, "frontend-dist");
  return path.join(root, "frontend", "dist");
}

/** Dev live: OPENMELD_UI=http://127.0.0.1:5173 → Vite HMR dentro de Electron */
function liveUiUrl() {
  const u = (process.env.OPENMELD_UI || "").trim();
  return u || null;
}

function freePort() {
  const fixed = Number(process.env.OPENMELD_FIXED_PORT || process.env.PORT || 0);
  if (fixed > 0) {
    return new Promise((resolve, reject) => {
      const srv = net.createServer();
      srv.once("error", reject);
      srv.listen(fixed, "127.0.0.1", () => {
        srv.close((err) => (err ? reject(err) : resolve(fixed)));
      });
    });
  }
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.listen(0, "127.0.0.1", () => {
      const addr = srv.address();
      const port = typeof addr === "object" && addr ? addr.port : null;
      srv.close((err) => {
        if (err || !port) reject(err || new Error("sin puerto"));
        else resolve(port);
      });
    });
    srv.on("error", reject);
  });
}

function waitHealth(port, tries = 60, ms = 500) {
  const url = `http://127.0.0.1:${port}/api/health`;
  return new Promise((resolve, reject) => {
    let n = 0;
    const tick = () => {
      n += 1;
      const req = http.get(url, { timeout: 2000 }, (res) => {
        res.resume();
        if (res.statusCode === 200) resolve();
        else if (n >= tries) reject(new Error(`health ${res.statusCode}`));
        else setTimeout(tick, ms);
      });
      req.on("error", () => {
        if (n >= tries) reject(new Error("backend no respondió a tiempo"));
        else setTimeout(tick, ms);
      });
      req.on("timeout", () => {
        req.destroy();
        if (n >= tries) reject(new Error("timeout health"));
        else setTimeout(tick, ms);
      });
    };
    tick();
  });
}

function splashSet(msg) {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  const safe = JSON.stringify(String(msg || ""));
  mainWindow.webContents.executeJavaScript(
    `window.openmeldSplash && window.openmeldSplash.set(${safe})`,
  ).catch(() => {});
}

async function startBackend(port, py) {
  const root = repoRoot();
  const backendDir = path.join(root, "backend");
  const dist = frontendDist(root);
  const dataDir = path.join(os.homedir(), ".openmeld");
  fs.mkdirSync(dataDir, { recursive: true });

  const env = {
    ...process.env,
    OPENFORGE_LOCAL: "1",
    OPENFORGE_DATA: path.join(dataDir, "db.json"),
    OPENFORGE_SESIONES: path.join(dataDir, "sesiones"),
    OPENFORGE_FRONTEND: dist,
    OPENFORGE_SANDBOX: process.env.OPENFORGE_SANDBOX || "local",
    OPENFORGE_FAST: process.env.OPENFORGE_FAST || "1",
    API_URL: `http://127.0.0.1:${port}`,
    PORT: String(port),
    CORS_ORIGINS: "*",
    PYTHONUNBUFFERED: "1",
  };
  // No forzar MOCK: si hay Cursor/clave, se usa; si no, modo prueba.

  backend = spawn(
    py,
    ["-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", String(port)],
    { cwd: backendDir, env, stdio: ["ignore", "pipe", "pipe"] },
  );

  backend.stdout.on("data", (d) => {
    const t = d.toString();
    if (/Uvicorn running|Application startup complete/i.test(t)) splashSet(`API en puerto ${port}…`);
  });
  backend.stderr.on("data", (d) => {
    const t = d.toString();
    if (/error|exception|traceback/i.test(t)) console.error("[backend]", t.slice(0, 400));
  });
  backend.on("exit", (code) => {
    backend = null;
    if (!shuttingDown && mainWindow && !mainWindow.isDestroyed()) {
      dialog.showErrorBox(
        "OpenMeld",
        `El backend se detuvo (código ${code}). Cierra y vuelve a abrir la app.`,
      );
    }
  });

  await waitHealth(port);
}

function stopBackend() {
  shuttingDown = true;
  if (!backend || backend.killed) return;
  try {
    if (process.platform === "win32") {
      spawn("taskkill", ["/pid", String(backend.pid), "/f", "/t"]);
    } else {
      backend.kill("SIGTERM");
      setTimeout(() => {
        try { backend && !backend.killed && backend.kill("SIGKILL"); } catch { /* */ }
      }, 2000);
    }
  } catch { /* */ }
  backend = null;
}

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 840,
    minWidth: 900,
    minHeight: 600,
    show: false,
    title: "OpenMeld",
    backgroundColor: "#fafafa",
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWindow.once("ready-to-show", () => mainWindow.show());
  mainWindow.webContents.setWindowOpenHandler(({ url }) => {
    // Login Cursor/Google: abrir en navegador del sistema
    if (/^https?:/i.test(url)) {
      shell.openExternal(url);
      return { action: "deny" };
    }
    return { action: "deny" };
  });
  mainWindow.loadFile(path.join(__dirname, "splash.html"));
}

async function boot() {
  createWindow();
  const root = repoRoot();
  try {
    splashSet("Comprobando instalación…");
    const { python } = await ensureSetup(root, splashSet, { packaged: app.isPackaged });
    splashSet("Buscando un puerto libre…");
    chosenPort = await freePort();
    splashSet(`Puerto ${chosenPort}. Arrancando backend…`);
    await startBackend(chosenPort, python || pythonBin(root));
    splashSet("Cargando interfaz…");
    const live = liveUiUrl();
    const url = live
      ? live.replace(/\/$/, "") + "/inicio"
      : `http://127.0.0.1:${chosenPort}/inicio`;
    if (live) {
      splashSet(`UI live ${live} (API :${chosenPort})…`);
      // Vite proxy debe apuntar a este puerto (ver npm run start:dev)
    } else {
      const dist = frontendDist(repoRoot());
      splashSet(`UI desde ${dist}…`);
    }
    await mainWindow.loadURL(url);
  } catch (err) {
    console.error(err);
    splashSet(String(err.message || err));
    dialog.showErrorBox("OpenMeld no pudo arrancar", String(err.message || err));
    stopBackend();
    app.quit();
  }
}

// GPU flaky en VMs/headless: evita pantallas negras
app.disableHardwareAcceleration();
app.commandLine.appendSwitch("disable-gpu");

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
  app.whenReady().then(boot);
  app.on("window-all-closed", () => {
    stopBackend();
    app.quit();
  });
  app.on("before-quit", stopBackend);
  process.on("exit", stopBackend);
  process.on("SIGINT", () => { stopBackend(); process.exit(0); });
  process.on("SIGTERM", () => { stopBackend(); process.exit(0); });
}
