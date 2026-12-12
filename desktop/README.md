# OpenMeld Desktop (Electron)

Ventana propia + backend en **tu PC**. Un solo puerto (API y web juntos), salvo modo live.

## Tres formas de ver la UI (sin rebuild completo del .exe)

| Modo | Comando | Cuándo |
|------|---------|--------|
| **Navegador** | Vite en `:5173` + API | Iterar UI al instante |
| **Live en ventana** | `npm run start:dev` | Electron + Vite HMR (sin empaquetar) |
| **Actualizar UI del .exe** | `npm run update:ui` | Copia `frontend/dist` → `~/.openmeld/frontend-dist`. Al reabrir OpenMeld usa esa UI **sin reinstalar** |
| **Instalador nuevo** | `npm run dist:win` / `dist:linux` | Solo para publicar Release / .exe fresco |

Prioridad de UI empaquetada: `OPENFORGE_FRONTEND` → `~/.openmeld/frontend-dist` → `frontend-dist` del instalador.

## Arranque (desarrollo)

```bash
cd desktop
npm install
npm start          # usa frontend/dist (build si falta)
npm run start:dev  # Vite HMR dentro de Electron
npm run update:ui  # refresca UI del .exe ya instalado
```

## Instaladores (.exe / AppImage / DMG)

```bash
cd desktop
npm install
npm run dist:win     # OpenMeld-Setup-0.1.0.exe  (mejor en Windows o CI)
npm run dist:linux   # AppImage + .deb
npm run dist:mac     # .dmg (en macOS)
```

Salida: `desktop/dist-installers/`.  
CI: copia `docs/desktop-release.workflow.yml` → `.github/workflows/` si el token lo permite.  
Landing: `https://github.com/felipevillamil200/openmeld/releases/latest`.

Requisitos: `python3`/`python`, `npm`/`node`. Cursor CLI opcional.

## Por qué un puerto

Si el front y el API usan puertos fijos distintos, fallan las llamadas.  
En modo normal FastAPI sirve `frontend/dist` y Electron carga `http://127.0.0.1:<puerto>/inicio`.  
En `start:dev`, Vite proxy `/api` → puerto fijo `8765` (Electron fuerza ese puerto).
