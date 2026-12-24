<#
.SYNOPSIS
    Sets up Aika local development environment (Python venv + Node dependencies).
#>
$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvDir = Join-Path $BackendDir ".venv"

Write-Host "==> Checking prerequisites..." -ForegroundColor Cyan
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Error "Python is required but not found on PATH."
}
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Error "Node.js / npm is required but not found on PATH."
}

Write-Host "==> Setting up Python virtual environment..." -ForegroundColor Cyan
if (-not (Test-Path $VenvDir)) {
    python -m venv $VenvDir
}

$PipExe = Join-Path $VenvDir "Scripts\pip.exe"
$PythonExe = Join-Path $VenvDir "Scripts\python.exe"

& $PythonExe -m pip install --upgrade pip
& $PipExe install -e "$BackendDir[dev]"

Write-Host "==> Setting up Frontend dependencies..." -ForegroundColor Cyan
Push-Location $FrontendDir
try {
    npm install
} finally {
    Pop-Location
}

Write-Host "==> Checking optional local runtimes..." -ForegroundColor Cyan
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Warning "Ollama not found. Install Ollama (https://ollama.com) and run 'ollama pull qwen2.5:3b' for local LLM chat."
}
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Warning "ffmpeg not found. Install ffmpeg before Phase 2/6 for audio format decoding."
}

Write-Host "==> Setup complete!" -ForegroundColor Green
