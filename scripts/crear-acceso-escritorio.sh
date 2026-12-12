#!/usr/bin/env bash
# Crea un acceso en el Escritorio: doble clic → OpenMeld (Electron).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DESK="${XDG_DESKTOP_DIR:-$HOME/Desktop}"
mkdir -p "$DESK" "$ROOT/desktop/node_modules" 2>/dev/null || true
if [[ ! -d "$ROOT/desktop/node_modules/electron" ]]; then
  (cd "$ROOT/desktop" && npm install)
fi
FILE="$DESK/OpenMeld.desktop"
cat > "$FILE" <<EOF
[Desktop Entry]
Type=Application
Name=OpenMeld
Comment=Agentes que arman tu app desde open source
Exec=bash -lc 'cd "$ROOT/desktop" && npm start'
Path=$ROOT/desktop
Terminal=false
Categories=Development;
EOF
chmod +x "$FILE"
echo "Creado: $FILE"
echo "Si el escritorio bloquea el lanzador: clic derecho → Allow Launching."
