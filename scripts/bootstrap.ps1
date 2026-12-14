<#
.SYNOPSIS
    One-command environment setup for the Rankuno automation repository.

.DESCRIPTION
    Creates a virtual environment, installs the package with its dev extras, and
    seeds a local .env. Safe to re-run.

.EXAMPLE
    .\scripts\bootstrap.ps1
#>
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
Set-Location $RepoRoot

# --- 1. Locate a Python 3.11+ interpreter --------------------------------
$python = $null
# 3.11 first: it is the version GitHub checks with and constraints.txt was made on
foreach ($candidate in @('py -3.11', 'py -3.12', 'python')) {
    $parts = $candidate.Split(' ')
    if (-not (Get-Command $parts[0] -ErrorAction SilentlyContinue)) { continue }
    $options = @($parts | Select-Object -Skip 1) + @('-c', 'import sys; sys.exit(sys.version_info < (3, 11))')
    try { & $parts[0] @options 2>$null | Out-Null } catch { continue }
    if ($LASTEXITCODE -eq 0) { $python = $candidate; break }
}

if (-not $python) {
    Write-Error @'
No Python interpreter found.

Install Python 3.11 or newer, then re-run this script:
  winget install Python.Python.3.11

Note: the "python3" stub under WindowsApps is a Microsoft Store placeholder,
not a real interpreter.
'@
}

Write-Host "Using interpreter: $python" -ForegroundColor Cyan

# --- 2. Create the virtual environment ------------------------------------
if (-not (Test-Path '.venv')) {
    Write-Host 'Creating virtual environment (.venv)...' -ForegroundColor Cyan
    Invoke-Expression "$python -m venv .venv"
} else {
    Write-Host 'Virtual environment already exists.' -ForegroundColor DarkGray
}

$venvPython = Join-Path $RepoRoot '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPython)) { Write-Error "venv creation failed: $venvPython not found." }

# --- 3. Install dependencies ----------------------------------------------
Write-Host 'Installing dependencies...' -ForegroundColor Cyan
& $venvPython -m pip install --upgrade pip
# the locked versions, and every extra the checks need: the same set GitHub installs
& $venvPython -m pip install -c constraints.txt -e '.[dev,browser,docs,auditor,unblock,office,pdf,fallback,claude,mcp]'
if ($LASTEXITCODE -ne 0) { Write-Error 'Dependency installation failed.' }
& $venvPython -m playwright install chromium
if ($LASTEXITCODE -ne 0) { Write-Error 'Browser installation failed.' }

# --- 4. Seed the local environment file -----------------------------------
if (-not (Test-Path '.env')) {
    Copy-Item '.env.example' '.env'
    Write-Host 'Created .env from .env.example - fill in your credentials.' -ForegroundColor Yellow
} else {
    Write-Host '.env already exists; leaving it untouched.' -ForegroundColor DarkGray
}

# --- 5. Switch on the guard ------------------------------------------------
# .githooks checks every commit and every push (docs/TEAM_WORKFLOW.md).
git config core.hooksPath .githooks
if ($LASTEXITCODE -ne 0) { Write-Error 'The guard could not be switched on.' }
Write-Host 'Guard switched on: every push is checked first.' -ForegroundColor Green

Write-Host ''
Write-Host 'Bootstrap complete.' -ForegroundColor Green
Write-Host 'Activate with:  .\.venv\Scripts\Activate.ps1'
Write-Host 'Verify with:    .\scripts\verify.ps1'
