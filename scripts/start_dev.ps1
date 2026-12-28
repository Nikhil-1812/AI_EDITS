# Starts both FastAPI backend (port 8000) and Next.js frontend (port 3000)
# in separate PowerShell windows so you can close them easily with Ctrl+C.

$root = Split-Path -Parent $PSScriptRoot
$backendDir = Join-Path $root "backend"
$frontendDir = Join-Path $root "frontend"

Write-Host "Starting AI Video Studio backend on http://localhost:8000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList @(
  "-NoExit",
  "-Command",
  "Set-Location '$backendDir'; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000"
)

Write-Host "Starting AI Video Studio frontend on http://localhost:3000 ..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList @(
  "-NoExit",
  "-Command",
  "Set-Location '$frontendDir'; npm.cmd run dev"
)

Write-Host "Done! Open http://localhost:3000 in your browser." -ForegroundColor Green
