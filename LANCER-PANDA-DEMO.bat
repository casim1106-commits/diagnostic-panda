@echo off
cd /d "%~dp0"
echo PANDA V3 - Demonstration locale, aucun email reel.
py -3.14 -m pip install -r requirements.txt
if errorlevel 1 (
  echo Installation impossible. Copiez le message d'erreur.
  pause
  exit /b 1
)
start "" /b cmd /c "timeout /t 2 /nobreak >nul & start http://127.0.0.1:8000"
py -3.14 -X utf8 serveur.py --demo
pause
