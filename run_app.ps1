$ErrorActionPreference = 'Stop'
$Python = Join-Path $PSScriptRoot '.venv-app\Scripts\python.exe'

if (-not (Test-Path -LiteralPath $Python)) {
    throw 'Desktop environment is missing. Create .venv-app and install requirements.desktop.txt first.'
}

& $Python (Join-Path $PSScriptRoot 'app\main.py')
