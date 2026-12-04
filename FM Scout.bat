@echo off
rem Double-clic : lance FM Scout et ouvre la page dans le navigateur.
cd /d "%~dp0"
title FM Scout
if not exist ".venv\Scripts\fm-scout.exe" (
  echo FM Scout n est pas installe : voir le README, section Installation sur Windows.
  pause
  exit /b 1
)
echo FM Scout tourne. Ferme cette fenetre pour l arreter.
".venv\Scripts\fm-scout.exe" web
if errorlevel 1 pause
