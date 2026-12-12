#!/usr/bin/env bash
# Instala solo lo que usa el motor de validación: Playwright, Semgrep, Trivy.
# No instala axe/jscpd/knip/gitleaks/ZAP (aún no cableados).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
pip install --user semgrep
mkdir -p /tmp/trivy-bin
if ! command -v trivy >/dev/null 2>&1; then
  curl -sfL https://raw.githubusercontent.com/aquasecurity/trivy/main/contrib/install.sh \
    | sh -s -- -b /tmp/trivy-bin
fi
echo "OK. PATH tip: export PATH=\"$ROOT/backend/.venv/bin:\$HOME/.local/bin:/tmp/trivy-bin:\$PATH\""
echo "Arranque: cd backend && source .venv/bin/activate && python -m uvicorn app.main:app --host 127.0.0.1 --port 8765"
