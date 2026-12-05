@echo off
cd /d "%~dp0"
set "CAMERA=%~1"
if not defined CAMERA set "CAMERA=0"
.venv\Scripts\python.exe setup_memory_model.py
if errorlevel 1 goto failed
.venv\Scripts\python.exe run_camera.py --memory --camera "%CAMERA%"
if not errorlevel 1 exit /b 0
:failed
echo Memory mode failed. See the error above.
pause
