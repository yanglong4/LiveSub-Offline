# Build a portable Windows release with PyInstaller.
#
# Usage:
#   powershell -ExecutionPolicy Bypass -File build_exe.ps1
#
# Output:
#   dist\LiveSub\LiveSub.exe          <- runnable folder
#   release\LiveSub-Offline-win64.zip <- upload this to GitHub Releases
#
# Notes:
#   - Build inside the project venv so ctranslate2 wheels are available.
#   - Model weights are NOT bundled. SenseVoice downloads on first run;
#     the NLLB translation model must be added manually (see models/README.md).

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

Write-Host "[1/6] Checking PyInstaller ..."
$null = python -m PyInstaller --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "      installing build dependencies ..."
    python -m pip install -r requirements-build.txt
    if ($LASTEXITCODE -ne 0) { throw "pip install failed" }
}

Write-Host "[2/6] Cleaning previous build ..."
if (Test-Path build) { Remove-Item build -Recurse -Force }
if (Test-Path dist)  { Remove-Item dist  -Recurse -Force }

Write-Host "[3/6] Running PyInstaller (this takes a few minutes) ..."
python -m PyInstaller --noconfirm --clean --windowed --onedir `
    --name LiveSub `
    --icon potsub.ico `
    --add-data "potsub.ico;." `
    potsub.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed" }

Write-Host "[4/6] Staging runtime files ..."
$Out = Join-Path $Root "dist\LiveSub"
Copy-Item "config.example.json" (Join-Path $Out "config.example.json") -Force
$ModelDir = Join-Path $Out "models"
New-Item -ItemType Directory -Force -Path $ModelDir | Out-Null
Copy-Item "models\README.md" (Join-Path $ModelDir "README.md") -Force

Write-Host "[5/6] Zipping release ..."
$RelDir = Join-Path $Root "release"
New-Item -ItemType Directory -Force -Path $RelDir | Out-Null
$Zip = Join-Path $RelDir "LiveSub-Offline-win64.zip"
if (Test-Path $Zip) { Remove-Item $Zip -Force }
Compress-Archive -Path (Join-Path $Out "*") -DestinationPath $Zip -CompressionLevel Optimal

Write-Host "[6/6] Done."
$Exe = Join-Path $Out "LiveSub.exe"
if (Test-Path $Exe) {
    Write-Host ("      exe : {0} ({1:N1} MB)" -f $Exe, ((Get-Item $Exe).Length / 1MB))
}
Write-Host ("      zip : {0} ({1:N1} MB)" -f $Zip, ((Get-Item $Zip).Length / 1MB))
Write-Host ""
Write-Host "Next: create a GitHub release and upload the zip."
