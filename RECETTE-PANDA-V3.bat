@echo off
cd /d "%~dp0"
echo PANDA V3 - Recette locale Chromium, aucun email reel.
py -3.14 -m pip install -r requirements.txt
if errorlevel 1 (
  pause
  exit /b 1
)
set "PANDA_TEST_OUTPUT=%USERPROFILE%\Downloads\PANDA-V3-recette"
py -3.14 -X utf8 tests\navigateur.py
echo.
echo Rapport et captures : %PANDA_TEST_OUTPUT%
pause
