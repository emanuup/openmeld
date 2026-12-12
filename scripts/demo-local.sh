#!/usr/bin/env bash
# Demo en la PC del presentador: API + front. Lo pesado corre aquí, no en Render free.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

API_PORT="${OPENFORGE_DEMO_API_PORT:-8765}"
WEB_PORT="${OPENFORGE_DEMO_WEB_PORT:-5173}"

if [[ ! -f backend/.env ]]; then
  cp backend/.env.example backend/.env
  echo "Creé backend/.env desde .env.example — revisa OPENFORGE_MOCK y claves."
fi

# Forzar puerto API y sandbox local en esta shell (no pisa el .env en disco salvo export)
export PORT="$API_PORT"
export OPENFORGE_SANDBOX="${OPENFORGE_SANDBOX:-local}"
export OPENFORGE_SESIONES="${OPENFORGE_SESIONES:-/tmp/openforge-sesiones-demo}"
export OPENFORGE_CLI_CONCURRENCIA="${OPENFORGE_CLI_CONCURRENCIA:-1}"

echo "==> API en 127.0.0.1:${API_PORT}"
(cd backend && python3 -m uvicorn app.main:app --host 127.0.0.1 --port "$API_PORT" --reload) &
API_PID=$!

cleanup() {
  kill "$API_PID" 2>/dev/null || true
}
trap cleanup EXIT

sleep 2
if ! curl -sf -m 3 "http://127.0.0.1:${API_PORT}/api/health" >/dev/null; then
  echo "La API no respondió aún; sigue arrancando…"
fi

echo "==> Front (proxy /api → 127.0.0.1:${API_PORT})"
export VITE_PROXY_API="http://127.0.0.1:${API_PORT}"
cd frontend
if [[ ! -d node_modules ]]; then
  npm ci
fi
echo "Abre http://127.0.0.1:${WEB_PORT}/inicio"
npm run dev -- --host 127.0.0.1 --port "$WEB_PORT"
