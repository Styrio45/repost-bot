@echo off
chcp 65001 >nul
title Repost bot
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py
echo Demarrage du bot... (laisse cette fenetre ouverte, tu peux la reduire)
:loop
%PY% scripts\pc_bot.py
if %errorlevel%==3 goto loop
if %errorlevel%==4 exit /b 0
echo.
echo Arret du bot. Redemarrage dans 30 secondes (ferme cette fenetre pour l arreter pour de bon)...
timeout /t 30 >nul
goto loop
