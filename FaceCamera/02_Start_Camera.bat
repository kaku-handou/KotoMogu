@echo off
cd /d "%~dp0"
set "CAMERA=%~1"
if not defined CAMERA set "CAMERA=0"
.venv\Scripts\python.exe run_camera.py --camera "%CAMERA%"
if errorlevel 1 pause
