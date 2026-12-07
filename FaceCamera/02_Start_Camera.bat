@echo off
cd /d "%~dp0"
rem Usage: 02_Start_Camera.bat [camera number] [dshow^|msmf] [brain]
rem   built-in camera : 02_Start_Camera.bat
rem   Camo (iPhone)   : 02_Start_Camera.bat 1 msmf
set "CAMERA=%~1"
if not defined CAMERA set "CAMERA=0"
set "BACKEND=%~2"
if not defined BACKEND set "BACKEND=dshow"
set "ROUTE="
if /i "%~3"=="brain" set "ROUTE=--brain"
.venv\Scripts\python.exe run_camera.py --camera "%CAMERA%" --backend "%BACKEND%" %ROUTE%
if errorlevel 1 pause
