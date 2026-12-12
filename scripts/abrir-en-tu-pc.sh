#!/usr/bin/env bash
# OpenMeld en TU PC: backend + frontend en un solo proceso. Sin Render.
# Cada persona corre su copia, conecta su Cursor y usa GitHub desde su red.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PORT="${OPENFORGE_PORT:-8765}"
DATA_DIR="${HOME}/.openmeld"
mkdir -p "$DATA_DIR"

if [[ ! -f backend/.env ]]; then
  cp backend/.env.example backend/.env
  echo "Creé backend/.env — opcional: GITHUB_TOKEN, GEMINI_API_KEY."
fi

# venv
if [[ ! -d backend/.venv ]]; then
  python3 -m venv backend/.venv
fi
# shellcheck disable=SC1091
source backend/.venv/bin/activate
pip install -q -r backend/requirements.txt
python -m playwright install chromium >/dev/null 2>&1 || true

# frontend build (API sirve dist/; VITE_API_URL vacío = mismo origen)
if [[ ! -f frontend/dist/index.html ]]; then
  echo "==> Construyendo frontend…"
  (cd frontend && npm ci && npm run build)
fi

export OPENFORGE_LOCAL=1
export OPENFORGE_DATA="${OPENFORGE_DATA:-$DATA_DIR/db.json}"
export OPENFORGE_SESIONES="${OPENFORGE_SESIONES:-$DATA_DIR/sesiones}"
export OPENFORGE_FRONTEND="${OPENFORGE_FRONTEND:-$ROOT/frontend/dist}"
export OPENFORGE_SANDBOX="${OPENFORGE_SANDBOX:-local}"
export OPENFORGE_FAST="${OPENFORGE_FAST:-1}"
export API_URL="${API_URL:-http://127.0.0.1:$PORT}"
export CORS_ORIGINS="${CORS_ORIGINS:-*}"
# Sin MOCK forzado: si no hay Cursor/clave, el backend cae a modo prueba solo.
export PATH="${HOME}/.local/bin:/tmp/trivy-bin:${PATH}"

echo "==> OpenMeld local → http://127.0.0.1:${PORT}"
echo "    Datos: ${OPENFORGE_DATA}"
echo "    Conecta TU Cursor en la UI. GitHub usa tu red (GITHUB_TOKEN opcional)."
cd backend
exec python -m uvicorn app.main:app --host 127.0.0.1 --port "$PORT"
