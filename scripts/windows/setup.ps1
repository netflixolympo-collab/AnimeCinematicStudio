# AnimeCinematicStudio - setup no Windows (GTX 1660 Super)
# Uso (PowerShell, na pasta do projeto):  powershell -ExecutionPolicy Bypass -File scripts\windows\setup.ps1
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")

function Need($cmd, $wingetId) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Host "Instalando $wingetId ..." -ForegroundColor Cyan
        winget install --id $wingetId -e --accept-source-agreements --accept-package-agreements
        Write-Host "Feche e reabra o PowerShell se '$cmd' ainda nao for encontrado." -ForegroundColor Yellow
    } else { Write-Host "ok: $cmd" -ForegroundColor Green }
}

Need git    "Git.Git"
Need uv     "astral-sh.uv"
Need ffmpeg "Gyan.FFmpeg"

# GPU
if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
    nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv
} else {
    Write-Host "nvidia-smi nao encontrado: atualize o driver NVIDIA (GeForce Experience ou nvidia.com)." -ForegroundColor Yellow
}

# Python 3.13 + Blender (bpy 5.3, ~340 MB) + dependencias, tudo dentro de .venv
uv sync
uv run python -c "import bpy; print('Blender', bpy.app.version_string)"
uv run pytest -q
Write-Host "`nPronto. Teste: scripts\windows\render.ps1 -Shot SHOT-T01 -Still 60" -ForegroundColor Green
