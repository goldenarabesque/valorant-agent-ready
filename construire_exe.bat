@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run installer.bat first.
    pause
    exit /b 1
)
echo Installing PyInstaller ...
".venv\Scripts\python.exe" -m pip install "pyinstaller>=6.6" --disable-pip-version-check -q
if errorlevel 1 goto :error

echo Building the executable: a few minutes ...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --windowed ^
  --name "VALORANT Agent Ready" ^
  --icon "ressources\icone.ico" ^
  --add-data "agent_ready\donnees;agent_ready\donnees" ^
  --collect-all rapidocr ^
  --collect-binaries onnxruntime ^
  --exclude-module tkinter ^
  lancer_app.py
if errorlevel 1 goto :error

echo.
echo Done: dist\VALORANT Agent Ready\VALORANT Agent Ready.exe
echo Move the whole "dist\VALORANT Agent Ready" folder wherever you like.
pause
exit /b 0

:error
echo.
echo The build failed: see the messages above.
pause
exit /b 1
