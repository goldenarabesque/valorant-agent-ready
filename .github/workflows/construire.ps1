# Construction partagée par les workflows CI et Release (runner Windows).
# Usage : .github/workflows/construire.ps1 -Version 1.2.0
param([Parameter(Mandatory = $true)][string]$Version)
$ErrorActionPreference = "Stop"

# Version affichée dans l'application
(Get-Content agent_ready\__init__.py -Raw) -replace '__version__ = "[^"]*"', "__version__ = `"$Version`"" |
    Set-Content agent_ready\__init__.py -NoNewline -Encoding utf8

# Exécutable (dossier dist\VALORANT Agent Ready)
python -m PyInstaller --noconfirm --clean --windowed `
    --name "VALORANT Agent Ready" `
    --icon "ressources\icone.ico" `
    --add-data "agent_ready\donnees;agent_ready\donnees" `
    --collect-all rapidocr `
    --collect-binaries onnxruntime `
    --exclude-module tkinter `
    lancer_app.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller a échoué" }

# Installateur (Inno Setup)
if (-not (Test-Path "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe")) {
    choco install innosetup --no-progress -y
}
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" "/DMyAppVersion=$Version" installeur\agent_ready.iss
if ($LASTEXITCODE -ne 0) { throw "Inno Setup a échoué" }

# Version portable
Copy-Item README.md, LICENSE "dist\VALORANT Agent Ready\"
Compress-Archive -Path "dist\VALORANT Agent Ready" -DestinationPath "dist\VALORANT-Agent-Ready-Portable.zip" -Force

Get-ChildItem dist -File | Format-Table Name, Length
