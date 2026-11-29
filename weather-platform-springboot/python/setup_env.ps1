# Weather plotting env setup script (Windows PowerShell)
# Usage:
#   powershell -ExecutionPolicy Bypass -File setup_env.ps1                # default conda env: weather
#   powershell -ExecutionPolicy Bypass -File setup_env.ps1 -EnvName wx    # custom env name
#   powershell -ExecutionPolicy Bypass -File setup_env.ps1 -PipIndex https://pypi.tuna.tsinghua.edu.cn/simple
#
# Prefers conda (keeps eccodes DLL in <env>/Library/bin, which core/bootstrap.py relies on);
# falls back to python venv + pip when conda is not found.
param(
    [string]$EnvName = "weather",
    [string]$PipIndex = ""
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

function Find-Conda {
    $cmd = Get-Command conda -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    foreach ($p in @("$env:USERPROFILE\miniconda3\Scripts\conda.exe",
                     "$env:USERPROFILE\anaconda3\Scripts\conda.exe",
                     "C:\ProgramData\miniconda3\Scripts\conda.exe",
                     "C:\ProgramData\anaconda3\Scripts\conda.exe")) {
        if (Test-Path $p) { return $p }
    }
    return $null
}

# ---------------------------------------------------------------- conda path
$conda = Find-Conda
if ($conda) {
    Write-Host "==> Using conda: $conda" -ForegroundColor Green
    $envs = & $conda env list
    if (-not ($envs -match "(^|\s)$EnvName(\s|$)")) {
        Write-Host "==> Creating conda env $EnvName (python 3.10)..."
        & $conda create -y -n $EnvName python=3.10
        if ($LASTEXITCODE -ne 0) { throw "conda create failed" }
    } else {
        Write-Host "==> Conda env $EnvName already exists, skip create"
    }
    Write-Host "==> Installing deps (conda-forge, includes eccodes binaries, may take a while)..."
    & $conda install -y -n $EnvName -c conda-forge `
        numpy matplotlib pillow cartopy shapely xarray cfgrib ecmwf-opendata requests pdbufr pyyaml
    if ($LASTEXITCODE -ne 0) { throw "conda install failed" }
    $pythonExe = & $conda run -n $EnvName python -c "import sys; print(sys.executable)"
    Write-Host ""
    Write-Host "==> Done" -ForegroundColor Green
    Write-Host "Run command (Java ProcessBuilder can call this exe directly, no activate needed):"
    Write-Host "  $pythonExe plot.py --help"
    exit 0
}

# ---------------------------------------------------------------- venv fallback
Write-Host "==> conda not found, falling back to venv + pip" -ForegroundColor Yellow
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) { throw "python not found, please install Python 3.10+ or Miniconda first" }
Write-Host "Python version: $(& python --version)"

$VenvDir = Join-Path $ScriptDir ".venv"
if (-not (Test-Path $VenvDir)) {
    Write-Host "==> Creating venv $VenvDir ..."
    & python -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) { throw "venv creation failed" }
}
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$pipIndexArgs = @()
if ($PipIndex) { $pipIndexArgs = @("-i", $PipIndex) }
Write-Host "==> Upgrading pip and installing requirements.txt ..."
& $VenvPython -m pip install --upgrade pip @pipIndexArgs
& $VenvPython -m pip install -r (Join-Path $ScriptDir "requirements.txt") @pipIndexArgs
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

# ---------------------------------------------------------------- verify
Write-Host "==> Verifying imports ..."
& $VenvPython -c "import numpy, matplotlib, cartopy, shapely, xarray, cfgrib, requests, PIL; from ecmwf.opendata import Client; print('OK: all imports succeeded')"
if ($LASTEXITCODE -ne 0) { throw "verification failed, check errors above" }

Write-Host ""
Write-Host "==> Done" -ForegroundColor Green
Write-Host "Run command:"
Write-Host "  $VenvPython plot.py --help"
