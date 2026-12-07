@echo off
cd /d "%~dp0"
py -3.11 -m venv .venv
if errorlevel 1 goto failed
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo Ready to run 02_Start_Camera.bat.
goto end
:failed
echo Setup failed. Check that Windows x64 Python 3.11 is installed.
:end
pause
