@echo off
chcp 65001 >nul
title Installation du repost bot
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py
echo [1/3] Installation des modules Python (quelques minutes la premiere fois)...
%PY% -m pip install --upgrade pip >nul
%PY% -m pip install -r requirements-pc.txt
if errorlevel 1 (echo. & echo ERREUR : installation des modules ratee. Envoie une capture de cette fenetre. & pause & exit /b 1)
where ffmpeg >nul 2>nul || (echo. & echo ATTENTION : ffmpeg est introuvable. Installe-le avec : winget install ffmpeg & pause)
echo [2/3] Demarrage automatique avec Windows...
set STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup
> "%STARTUP%\repost-bot.bat" echo @start "Repost bot" /min cmd /c "%~dp0demarrer_bot.bat"
echo    OK : le bot se lancera tout seul a chaque demarrage du PC.
echo [3/3] Lancement du bot...
start "Repost bot" cmd /c "%~dp0demarrer_bot.bat"
echo.
echo Termine. La fenetre "Repost bot" va te demander tes cles la premiere fois.
pause
