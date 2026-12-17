@echo off
setlocal
cd /d "%~dp0"
call scripts\find_python.bat || goto failed
"%VACUBE_PYTHON%" run_vacube.py --demo || goto failed
exit /b 0
:failed
echo Could not start Vacube. Run Setup_Windows.bat, or check the error above.
pause
exit /b 1
