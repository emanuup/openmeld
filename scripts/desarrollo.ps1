param([switch]$Reiniciar, [switch]$SinNavegador)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend"
$Python = Join-Path $Backend ".venv\Scripts\python.exe"
$Data = Join-Path $env:USERPROFILE ".openmeld"
$Headers = @{"X-Sesion"="diagnostico_local_12345678"}
$started = @()

function Get-Listeners($Port) {
    @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -ExpandProperty OwningProcess -Unique)
}
function Assert-Owner($ProcessId, $Kind) {
    $p = Get-CimInstance Win32_Process -Filter "ProcessId=$ProcessId"
    $cmd = $p.CommandLine
    if ($cmd -and $cmd -match $Kind -and $cmd.IndexOf($Root, [StringComparison]::OrdinalIgnoreCase) -ge 0) {
        # Prefer the venv parent when it is the same project and server.
        $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)"
        if ($parent.CommandLine -and $parent.CommandLine -match $Kind -and $parent.CommandLine.IndexOf($Root, [StringComparison]::OrdinalIgnoreCase) -ge 0) { return $parent.ProcessId }
        return $p.ProcessId
    }
    $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)"
    if ($cmd -and $cmd -match $Kind -and $parent.CommandLine -and $parent.CommandLine -match $Kind -and $parent.CommandLine.IndexOf($Root, [StringComparison]::OrdinalIgnoreCase) -ge 0) { return $parent.ProcessId }
    throw "Puerto ocupado por otro proceso (PID $ProcessId). No se detendra automaticamente."
}
function Stop-Owned($Port, $Kind) {
    foreach ($owner in (Get-Listeners $Port)) {
        $owned = Assert-Owner $owner $Kind
        & taskkill.exe /PID $owned /T /F | Out-Host
        if ($LASTEXITCODE -ne 0) { throw "No se pudo reiniciar el proceso $owner." }
    }
}
function Wait-Url($Url) {
    for ($i=0; $i -lt 50; $i++) {
        try { $result = Invoke-RestMethod -Uri $Url -Headers $Headers -TimeoutSec 2; return $result | ForEach-Object { $_ } } catch { Start-Sleep -Milliseconds 400 }
    }
    throw "No responde: $Url. Revisa los logs en $Data\dev."
}

Set-Location $Root
New-Item -ItemType Directory -Force -Path (Join-Path $Data "dev") | Out-Null
if (-not (Test-Path $Python)) {
    & python -m venv (Join-Path $Backend ".venv")
    if ($LASTEXITCODE -ne 0) { throw "No se pudo crear el entorno Python." }
}
& $Python -c "import fastapi, uvicorn, anthropic, httpx, dotenv, winpty" 2>$null
if ($LASTEXITCODE -ne 0) {
    & $Python -m pip install -r (Join-Path $Backend "requirements.txt")
    if ($LASTEXITCODE -ne 0) { throw "Error instalando backend." }
}
if (-not (Test-Path (Join-Path $Frontend "node_modules\.bin\vite.cmd"))) {
    Push-Location $Frontend
    try { & npm.cmd ci; if ($LASTEXITCODE -ne 0) { throw "Error instalando frontend." } } finally { Pop-Location }
}
$env:OPENFORGE_LOCAL = "1"
# Preserve the existing development data file; never overwrite or migrate it silently.
if (-not $env:OPENFORGE_DATA) {
    $oldData = Join-Path $Backend "data\db.json"
    $env:OPENFORGE_DATA = if (Test-Path $oldData) { $oldData } else { Join-Path $Data "db.json" }
}
$env:OPENFORGE_SESIONES = Join-Path $Data "sesiones"
$env:OPENFORGE_CREDENTIAL_DIR = Join-Path $Data "credenciales"
$env:API_URL = "http://127.0.0.1:8000"
$env:VITE_PROXY_API = $env:API_URL
$env:VITE_API_URL = ""
$env:CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"

if ($Reiniciar) {
    Stop-Owned 8000 "uvicorn"
    Stop-Owned 5173 "vite"
}
try {
    if (Get-Listeners 8000) {
        try { $null = Invoke-RestMethod -Uri "http://127.0.0.1:8000/api/conexiones/api-key" -Headers $Headers -TimeoutSec 5 }
        catch {
            if ($_.Exception.Response -and [int]$_.Exception.Response.StatusCode -eq 403) {
                Write-Host "Backend iniciado sin modo local. Reiniciando OpenMeld con su configuracion correcta."
                Stop-Owned 8000 "uvicorn"
            } else { throw }
        }
    }
    if (-not (Get-Listeners 8000)) {
        $p = Start-Process -FilePath $Python -ArgumentList "-m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload" -WorkingDirectory $Backend -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $Data "dev\backend.out.log") -RedirectStandardError (Join-Path $Data "dev\backend.err.log")
        $started += $p
    }
    $providers = @(Wait-Url "http://127.0.0.1:8000/api/conexiones/api-key")
    if ($providers.Count -lt 3 -or -not ($providers | Where-Object {$_.id -eq "openai"})) { throw "Backend incompatible. Ejecuta el lanzador con -Reiniciar." }
    if (-not (Get-Listeners 5173)) {
        $node = (Get-Command node.exe).Source
        $p = Start-Process -FilePath $node -ArgumentList 'node_modules/vite/bin/vite.js --host localhost --port 5173 --strictPort' -WorkingDirectory $Frontend -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $Data "dev\frontend.out.log") -RedirectStandardError (Join-Path $Data "dev\frontend.err.log")
        $started += $p
    }
    $proxy = @(Wait-Url "http://localhost:5173/api/conexiones/api-key")
    if ($proxy.Count -lt 3 -or -not ($proxy | Where-Object {$_.id -eq "gemini"})) { throw "Vite no esta conectado a la API local." }
    Write-Host "OpenMeld listo: http://localhost:5173/inicio" -ForegroundColor Green
    Write-Host "API local: http://127.0.0.1:8000 | Proveedores API disponibles: $($proxy.Count)"
    Write-Host "Logs: $Data\dev"
    if (-not $SinNavegador) { Start-Process "http://localhost:5173/inicio" }
} catch {
    foreach ($p in $started) { if (-not $p.HasExited) { & taskkill.exe /PID $p.Id /T /F | Out-Null } }
    throw
}
