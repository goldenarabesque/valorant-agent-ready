@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
title VALORANT Agent Ready - installation

echo.
echo  VALORANT Agent Ready - installation
echo  ===================================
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
    echo  Python 3.11, 3.12 ou 3.13 est introuvable.
    echo  Installe Python 3.12 depuis https://www.python.org/downloads/windows/
    echo  en cochant "Add python.exe to PATH", puis relance ce fichier.
    echo.
    pause
    exit /b 1
)

echo  Python trouvé : %PY%
echo.
echo  [1/3] Création de l'environnement isolé .venv ...
%PY% -m venv .venv
if errorlevel 1 goto :erreur

echo  [2/3] Mise à jour de pip ...
".venv\Scripts\python.exe" -m pip install --upgrade pip --disable-pip-version-check -q
if errorlevel 1 goto :erreur

echo  [3/3] Installation des dépendances : environ 200 Mo, quelques minutes ...
".venv\Scripts\python.exe" -m pip install -r requirements.txt --disable-pip-version-check
if errorlevel 1 goto :erreur

echo.
echo  Installation terminée. Lance "lancer.bat" pour démarrer l'application.
echo  C'est la seule étape qui utilise Internet : l'application elle-même fonctionne hors ligne.
echo.
pause
exit /b 0

:erreur
echo.
echo  L'installation a échoué. Vérifie ta connexion Internet puis relance installer.bat.
echo.
pause
exit /b 1
