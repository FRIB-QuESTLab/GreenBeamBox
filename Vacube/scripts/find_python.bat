@echo off
rem Prefer the dedicated environment, then Ale's existing QuEST environment.
set "VACUBE_PYTHON=%LOCALAPPDATA%\Vacube-venv\Scripts\python.exe"
if exist "%VACUBE_PYTHON%" exit /b 0
set "VACUBE_PYTHON=%LOCALAPPDATA%\QuEST-venv\Scripts\python.exe"
if exist "%VACUBE_PYTHON%" exit /b 0
echo Python environment not found. Double-click Setup_Windows.bat first.
exit /b 1
