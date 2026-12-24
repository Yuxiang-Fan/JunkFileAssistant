# Build the portable single-file Windows exe for JunkFileAssistant.
#
# Usage (from anywhere):
#   powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1
#   powershell -ExecutionPolicy Bypass -File scripts\build_exe.ps1 -Python "C:\Path\To\python.exe"
#
# Output: dist\JunkFileAssistant.exe
param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Venv = Join-Path $Root ".venv-build"
$VenvPython = Join-Path $Venv "Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating build venv at $Venv ..."
    & $Python -m venv $Venv
    if ($LASTEXITCODE -ne 0) { throw "Failed to create venv with '$Python'. Pass -Python with a full path to python.exe." }
}

Write-Host "Installing PyInstaller ..."
& $VenvPython -m pip install --quiet --disable-pip-version-check -r (Join-Path $Root "requirements-dev.txt")
if ($LASTEXITCODE -ne 0) { throw "pip install failed." }

$Icon = Join-Path $Root "app.ico"
Write-Host "Building dist\JunkFileAssistant.exe ..."
& $VenvPython -m PyInstaller --noconfirm --clean --onefile --windowed `
    --name JunkFileAssistant `
    --icon $Icon `
    --add-data "$Icon;." `
    --distpath (Join-Path $Root "dist") `
    --workpath (Join-Path $Root "build\work") `
    --specpath (Join-Path $Root "build") `
    (Join-Path $Root "main.py")
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$Exe = Join-Path $Root "dist\JunkFileAssistant.exe"
$Hash = (Get-FileHash $Exe -Algorithm SHA256).Hash.ToLower()
$SizeMB = [math]::Round((Get-Item $Exe).Length / 1MB, 2)
Write-Host ""
Write-Host "Built:  $Exe ($SizeMB MB)"
Write-Host "SHA256: $Hash"
