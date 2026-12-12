# OpenMeld en TU PC (Windows): un proceso, sin Render.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $Root

$Port = if ($env:OPENFORGE_PORT) { $env:OPENFORGE_PORT } else { "8765" }
$DataDir = Join-Path $env:USERPROFILE ".openmeld"
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null

if (-not (Test-Path "backend\.env")) {
  Copy-Item "backend\.env.example" "backend\.env"
  Write-Host "Creé backend\.env — opcional: GITHUB_TOKEN, GEMINI_API_KEY."
}

if (-not (Test-Path "backend\.venv")) {
  python -m venv backend\.venv
}
& "backend\.venv\Scripts\Activate.ps1"
pip install -q -r backend\requirements.txt
python -m playwright install chromium 2>$null

if (-not (Test-Path "frontend\dist\index.html")) {
  Write-Host "==> Construyendo frontend…"
  Push-Location frontend
  npm ci
  npm run build
  Pop-Location
}

$env:OPENFORGE_LOCAL = "1"
$env:OPENFORGE_DATA = if ($env:OPENFORGE_DATA) { $env:OPENFORGE_DATA } else { Join-Path $DataDir "db.json" }
$env:OPENFORGE_SESIONES = if ($env:OPENFORGE_SESIONES) { $env:OPENFORGE_SESIONES } else { Join-Path $DataDir "sesiones" }
$env:OPENFORGE_FRONTEND = if ($env:OPENFORGE_FRONTEND) { $env:OPENFORGE_FRONTEND } else { Join-Path $Root "frontend\dist" }
$env:OPENFORGE_SANDBOX = if ($env:OPENFORGE_SANDBOX) { $env:OPENFORGE_SANDBOX } else { "local" }
$env:OPENFORGE_FAST = if ($env:OPENFORGE_FAST) { $env:OPENFORGE_FAST } else { "1" }
$env:API_URL = if ($env:API_URL) { $env:API_URL } else { "http://127.0.0.1:$Port" }
$env:CORS_ORIGINS = if ($env:CORS_ORIGINS) { $env:CORS_ORIGINS } else { "*" }

Write-Host "==> OpenMeld local → http://127.0.0.1:$Port"
Set-Location backend
python -m uvicorn app.main:app --host 127.0.0.1 --port $Port
