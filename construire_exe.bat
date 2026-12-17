@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Lance d'abord installer.bat.
    pause
    exit /b 1
)
echo Installation de PyInstaller ...
".venv\Scripts\python.exe" -m pip install "pyinstaller>=6.6" --disable-pip-version-check -q
if errorlevel 1 goto :erreur

echo Construction de l'exécutable : quelques minutes ...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed ^
  --name "VALORANT Agent Ready" ^
  --icon "ressources\icone.ico" ^
  --add-data "agent_ready\donnees;agent_ready\donnees" ^
  --collect-all rapidocr ^
  --collect-binaries onnxruntime ^
  --exclude-module tkinter ^
  lancer_app.py
if errorlevel 1 goto :erreur

echo.
echo Terminé : dist\VALORANT Agent Ready\VALORANT Agent Ready.exe
echo Copie tout le dossier "dist\VALORANT Agent Ready" où tu veux.
pause
exit /b 0

:erreur
echo.
echo La construction a échoué : lis les messages ci-dessus.
pause
exit /b 1
