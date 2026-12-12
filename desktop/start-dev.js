/**
 * Escritorio con UI en vivo (Vite HMR) — sin empaquetar ni rebuild del .exe.
 *
 * 1) Arranca Vite en un puerto libre con proxy /api → backend Electron.
 * 2) Lanza Electron con OPENMELD_UI=http://127.0.0.1:<vite>.
 *
 * Uso: npm run start:dev
 */
const { spawn } = require("child_process");
const net = require("net");
const path = require("path");
const http = require("http");

const win = process.platform === "win32";
const npm = win ? "npm.cmd" : "npm";
const root = path.resolve(__dirname, "..");
const frontend = path.join(root, "frontend");

function freePort() {
  return new Promise((resolve, reject) => {
    const srv = net.createServer();
    srv.listen(0, "127.0.0.1", () => {
      const port = srv.address().port;
      srv.close((err) => (err ? reject(err) : resolve(port)));
    });
    srv.on("error", reject);
  });
}

function waitHttp(url, tries = 40, ms = 400) {
  return new Promise((resolve, reject) => {
    let n = 0;
    const tick = () => {
      n += 1;
      const req = http.get(url, { timeout: 1500 }, (res) => {
        res.resume();
        resolve();
      });
      req.on("error", () => (n >= tries ? reject(new Error("Vite no arrancó")) : setTimeout(tick, ms)));
      req.on("timeout", () => {
        req.destroy();
        n >= tries ? reject(new Error("Vite timeout")) : setTimeout(tick, ms);
      });
    };
    tick();
  });
}

(async () => {
  const vitePort = await freePort();
  // Electron elegirá otro puerto para el API; Vite necesita proxy dinámico.
  // Truco: Electron arranca primero el backend… pero aquí Vite parte antes.
  // Solución: proxy a un puerto fijo intermedio NO — mejor:
  // Electron start:dev pone OPENMELD_API_PORT vía env que Vite lee.
  // Más simple para HMR: Vite proxy a 127.0.0.1:8765 y Electron fuerza ese puerto.
  const apiPort = 8765;
  const ui = `http://127.0.0.1:${vitePort}`;

  const vite = spawn(
    npm,
    ["run", "dev", "--", "--host", "127.0.0.1", "--port", String(vitePort), "--strictPort"],
    {
      cwd: frontend,
      env: { ...process.env, VITE_PROXY_API: `http://127.0.0.1:${apiPort}` },
      stdio: "inherit",
      shell: win,
    },
  );

  try {
    await waitHttp(ui);
  } catch (e) {
    vite.kill();
    throw e;
  }

  const electron = spawn(npm, ["start"], {
    cwd: __dirname,
    env: {
      ...process.env,
      OPENMELD_UI: ui,
      PORT: String(apiPort),
      OPENMELD_FIXED_PORT: String(apiPort),
    },
    stdio: "inherit",
    shell: win,
  });

  const stop = () => {
    try { electron.kill(); } catch { /* */ }
    try { vite.kill(); } catch { /* */ }
    process.exit(0);
  };
  process.on("SIGINT", stop);
  process.on("SIGTERM", stop);
  electron.on("exit", stop);
})().catch((err) => {
  console.error(err);
  process.exit(1);
});
