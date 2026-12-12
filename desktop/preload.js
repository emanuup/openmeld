// Preload mínimo: la UI es la misma web servida por FastAPI (mismo origen).
const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("openmeldDesktop", {
  esApp: true,
});
