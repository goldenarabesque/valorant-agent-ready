@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
title VALORANT Agent Ready - setup

echo.
echo  VALORANT Agent Ready - setup from source
echo  =======================================
echo.

set "PY="
for %%V in (3.12 3.13 3.11) do (
    if not defined PY (
        py -%%V -c "import sys" >nul 2>&1 && set "PY=py -%%V"
    )
)
if not defined PY (
    python -c "import sys; sys.exit(0 if (3, 11) <= sys.version_info[:2] <= (3, 13) else 1)" >nul 2>&1 && set "PY=python"
)
if not defined PY (
    echo  Python 3.11, 3.12 or 3.13 was not found.
    echo  Install Python 3.12 from https://www.python.org/downloads/windows/
    echo  and tick "Add python.exe to PATH", then run this file again.
    echo.
    pause
    exit /b 1
)

echo  Python found: %PY%
echo.
echo  [1/3] Creating the isolated environment .venv ...
%PY% -m venv .venv
if errorlevel 1 goto :error

echo  [2/3] Updating pip ...
".venv\Scripts\python.exe" -m pip install --upgrade pip --disable-pip-version-check -q
if errorlevel 1 goto :error

echo  [3/3] Installing dependencies: about 200 MB, a few minutes ...
".venv\Scripts\python.exe" -m pip install -r requirements.txt --disable-pip-version-check
if errorlevel 1 goto :error

echo.
echo  Done. Run "lancer.bat" to start the app.
echo  This is the only step that needs the Internet: detection itself runs offline.
echo.
pause
exit /b 0

:error
echo.
echo  Setup failed. Check your Internet connection, then run installer.bat again.
echo.
pause
exit /b 1
