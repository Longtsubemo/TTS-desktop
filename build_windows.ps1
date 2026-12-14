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
Copy-Item -LiteralPath (Join-Path $Root 'LICENSE') -Destination (Join-Path $Bundle 'LICENSE.txt') -Force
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

# Installer, when the Inno Setup 6 compiler is installed (winget install JRSoftware.InnoSetup).
$Iscc = @(
    (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source,
    "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -First 1
if ($Iscc) {
    & $Iscc /Q (Join-Path $Root 'packaging\Lilt.iss')
    if ($LASTEXITCODE -ne 0) {
        throw "Inno Setup failed with exit code $LASTEXITCODE"
    }
    $Setup = Join-Path $Root 'dist\Lilt-setup-x64.exe'
    # Smoke test: silent install to a temp folder, verify the installed app, uninstall.
    $Target = Join-Path ([IO.Path]::GetTempPath()) "lilt-install-check-$PID"
    $Install = Start-Process -FilePath $Setup -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/CURRENTUSER', "/DIR=$Target" -Wait -PassThru
    if ($Install.ExitCode -ne 0) { throw "Silent install failed with exit code $($Install.ExitCode)" }
    $Installed = Start-Process -FilePath (Join-Path $Target 'Lilt.exe') -ArgumentList '--verify-bundle' -Wait -PassThru -NoNewWindow
    $Uninstall = Start-Process -FilePath (Join-Path $Target 'unins000.exe') -ArgumentList '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART' -Wait -PassThru
    if ($Installed.ExitCode -ne 0) { throw "The installed app failed --verify-bundle with exit code $($Installed.ExitCode)" }
    if ($Uninstall.ExitCode -ne 0) { throw "Silent uninstall failed with exit code $($Uninstall.ExitCode)" }
    Write-Host ("Installer ready at {0} ({1:N0} bytes); install, verify and uninstall passed" -f $Setup, (Get-Item -LiteralPath $Setup).Length)
} else {
    Write-Host 'Inno Setup not found; skipped the installer.'
}
