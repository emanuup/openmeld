# Paneles Deska (+10 puntos)

Dos paneles (regla Deska: **red** y **agent** no van juntos).

## 1. `openmeld-estado` (hasta +7, con red)

- Muestra estado / veredicto / base de un proyecto vía API pública.
- `network`: `openforge-api.onrender.com` (HTTPS + CORS `*`).
- Instalar: Deska → Build a panel → Load a folder → esta carpeta.

## 2. `openmeld-licencias` (hasta +3, acciones de agente)

- Sin red. Permiso `agent` + acción `revisar_licencia` (mismas reglas que el backend).
- Otros agentes en Deska pueden llamarla.

## Cómo instalar (README de entrega)

1. Abre Deska → Marketplace → Yours → My panels → Create a panel → **Load a folder**.
2. Carga `deska-panel/openmeld-estado` y luego `deska-panel/openmeld-licencias`.
3. Prueba: pega un id de proyecto en el panel de estado; en licencias prueba MIT / GPL.
4. Submit… cuando esté listo (sube `version` en cada envío).

Ids: `openmeld-estado`, `openmeld-licencias` (no empiezan con `dev-` ni `deska-`).

API usada por el panel de red: `https://openforge-api.onrender.com`.
