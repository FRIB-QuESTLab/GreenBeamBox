@echo off
setlocal
cd /d "%~dp0"
if not exist requirements-dev.txt goto failed
set "ENVIRONMENT=%LOCALAPPDATA%\Vacube-venv"
if not exist "%ENVIRONMENT%\Scripts\python.exe" (
    py -3 -m venv "%ENVIRONMENT%" || goto failed
)
"%ENVIRONMENT%\Scripts\python.exe" -m pip install -r requirements-dev.txt || goto failed
echo Setup complete. Double-click Start_Demo.bat.
pause
exit /b 0
:failed
echo Setup failed. Check the messages above and make sure Python is installed.
pause
exit /b 1
