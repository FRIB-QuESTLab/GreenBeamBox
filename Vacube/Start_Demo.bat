@echo off
setlocal
cd /d "%~dp0"
call scripts\find_python.bat || goto failed
rem Check dependencies before launching without a console.
"%VACUBE_PYTHON%" -c "import PySide6, pyqtgraph, serial, matplotlib" || goto failed
set "VACUBE_GUI_PYTHON=%VACUBE_PYTHON:python.exe=pythonw.exe%"
if not exist "%VACUBE_GUI_PYTHON%" goto failed
start "" "%VACUBE_GUI_PYTHON%" run_vacube.py --demo
exit /b 0
:failed
echo Could not start Vacube. Run Setup_Windows.bat, or check the error above.
pause
exit /b 1
