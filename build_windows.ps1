$ErrorActionPreference = 'Stop'
$Root = $PSScriptRoot
$Python = Join-Path $Root '.venv-app\Scripts\python.exe'
$PyInstaller = Join-Path $Root '.venv-app\Scripts\pyinstaller.exe'

if (-not (Test-Path -LiteralPath $Python)) {
    throw 'Desktop environment is missing. Follow the Development setup in README.md first.'
}
if (-not (Test-Path -LiteralPath $PyInstaller)) {
    throw 'PyInstaller is missing. Install it with: pip --python .venv-app\Scripts\python.exe install -r requirements.build.txt'
}
foreach ($Asset in @(
    (Join-Path $Root 'assets\models\kokoro-v1.0.onnx'),
    (Join-Path $Root 'assets\models\voices-v1.0.bin')
)) {
    if (-not (Test-Path -LiteralPath $Asset)) {
        throw "Required offline model asset is missing: $Asset"
    }
}

& $PyInstaller --clean --noconfirm --distpath (Join-Path $Root 'dist') --workpath (Join-Path $Root 'build\pyinstaller') (Join-Path $Root 'Lilt.spec')
if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller failed with exit code $LASTEXITCODE"
}

$Bundle = Join-Path $Root 'dist\Lilt'
Copy-Item -LiteralPath (Join-Path $Root 'THIRD_PARTY_NOTICES.md') -Destination $Bundle -Force
Copy-Item -LiteralPath (Join-Path $Root 'packaging\README.txt') -Destination $Bundle -Force
# Lilt.exe is a windowed app, so wait for it explicitly to read its exit code.
$Verify = Start-Process -FilePath (Join-Path $Bundle 'Lilt.exe') -ArgumentList '--verify-bundle' -Wait -PassThru -NoNewWindow
if ($Verify.ExitCode -ne 0) {
    $Log = Join-Path ([IO.Path]::GetTempPath()) 'lilt-verify-bundle.log'
    if (Test-Path -LiteralPath $Log) { Get-Content -LiteralPath $Log | Write-Host }
    throw "The packaged offline inference check failed with exit code $($Verify.ExitCode)"
}
Write-Host "Portable folder ready at $Bundle"

$Zip = Join-Path $Root 'dist\Lilt-windows-x64.zip'
& $Python -c "import shutil, sys; shutil.make_archive(sys.argv[1][:-4], 'zip', sys.argv[2], 'Lilt')" $Zip (Join-Path $Root 'dist')
if ($LASTEXITCODE -ne 0) {
    throw "Creating $Zip failed with exit code $LASTEXITCODE"
}
Write-Host ("Zip ready at {0} ({1:N0} bytes)" -f $Zip, (Get-Item -LiteralPath $Zip).Length)
