@echo off
setlocal
cd /d "%~dp0"
call scripts\find_python.bat || goto failed
"%VACUBE_PYTHON%" -m pytest -q || goto failed
pause
exit /b 0
:failed
echo Tests did not pass. See the messages above.
pause
exit /b 1
