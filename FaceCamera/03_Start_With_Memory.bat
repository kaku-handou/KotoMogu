@echo off
cd /d "%~dp0"
rem Usage: 03_Start_With_Memory.bat [camera number] [dshow^|msmf] [brain]
set "CAMERA=%~1"
if not defined CAMERA set "CAMERA=0"
set "BACKEND=%~2"
if not defined BACKEND set "BACKEND=dshow"
set "ROUTE="
if /i "%~3"=="brain" set "ROUTE=--brain"
.venv\Scripts\python.exe setup_memory_model.py
if errorlevel 1 goto failed
.venv\Scripts\python.exe run_camera.py --memory --camera "%CAMERA%" --backend "%BACKEND%" %ROUTE%
if not errorlevel 1 exit /b 0
:failed
echo Memory mode failed. See the error above.
pause
