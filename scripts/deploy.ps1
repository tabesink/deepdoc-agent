param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$CliArgs
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

function Resolve-Python {
    if (Get-Command python -ErrorAction SilentlyContinue) {
        return "python"
    }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        return "py -3"
    }
    throw "Python was not found. Install Python 3.10+ and retry."
}

$Python = Resolve-Python
$VenvDir = Join-Path $ProjectRoot ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$BootstrapMarker = Join-Path $VenvDir ".deepdoc_bootstrapped"

if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating virtual environment..."
    & $Python -m venv $VenvDir
}

Write-Host "Bootstrapping environment..."
& $VenvPython -m pip install --upgrade pip | Out-Null
if (-not (Test-Path $BootstrapMarker)) {
    & $VenvPython -m pip install -e .
    New-Item -Path $BootstrapMarker -ItemType File -Force | Out-Null
}

if (-not $CliArgs -or $CliArgs.Count -eq 0) {
    $CliArgs = @("chat")
}

Write-Host "Launching Deepdoc CLI..."
& $VenvPython -m cli.main @CliArgs
