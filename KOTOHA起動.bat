@echo off
rem KOTOHA: start everything and restart anything that stops (python\launcher.py).
rem To stop everything, close this window (or press Ctrl+C).
title KOTOHA launcher
cd /d "%~dp0python"
".venv\Scripts\python.exe" -m launcher
pause
