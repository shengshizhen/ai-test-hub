$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$BackendRoot = Join-Path $RepoRoot "backend"
$Python = Join-Path $BackendRoot "venv\Scripts\python.exe"
$HostAddress = if ($env:AITESTHUB_BACKEND_HOST) { $env:AITESTHUB_BACKEND_HOST } else { "0.0.0.0" }
$Port = if ($env:AITESTHUB_BACKEND_PORT) { $env:AITESTHUB_BACKEND_PORT } else { "8000" }

if (-not (Test-Path -LiteralPath $Python)) {
    throw "Backend virtual environment was not found: $Python"
}

Write-Host "Starting AI Test Hub backend on http://127.0.0.1:$Port"
Write-Host "Windows Playwright mode: uvicorn reload is disabled to preserve ProactorEventLoop support."
Set-Location -LiteralPath $BackendRoot
& $Python -m uvicorn app.main:app --host $HostAddress --port $Port
exit $LASTEXITCODE
