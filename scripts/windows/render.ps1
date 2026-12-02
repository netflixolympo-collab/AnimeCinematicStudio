# Renderiza planos. Exemplos:
#   scripts\windows\render.ps1                                  # todos os planos de teste, perfil preview
#   scripts\windows\render.ps1 -Profile final                   # 1080p, EEVEE na GPU
#   scripts\windows\render.ps1 -Shot SHOT-T02 -Still 40         # um quadro só
#   scripts\windows\render.ps1 -SaveBlend                       # salva .blend para abrir no Blender com interface
param(
    [string]$Shots = "story\tests\tech_test.yaml",
    [string]$Profile = "preview",
    [string[]]$Shot = @(),
    [int]$Still = 0,
    [switch]$SaveBlend
)
$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..\..")
$args2 = @("run", "python", "-m", "pipeline", "render", $Shots, "--profile", $Profile)
foreach ($s in $Shot) { $args2 += @("--shot", $s) }
if ($Still -gt 0) { $args2 += @("--still", "$Still") }
if ($SaveBlend) { $args2 += "--save-blend" }
& uv @args2
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($Still -eq 0 -and $Shot.Count -eq 0) { & uv run python -m pipeline assemble $Shots --profile $Profile }
