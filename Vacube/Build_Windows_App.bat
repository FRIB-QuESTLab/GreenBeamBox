@echo off
setlocal
cd /d "%~dp0"
call scripts\find_python.bat || goto failed
rem Keep PyInstaller's temporary files outside OneDrive.
set "WORK=%LOCALAPPDATA%\Vacube-build"
if not exist "%WORK%" mkdir "%WORK%"
"%VACUBE_PYTHON%" -m pip install pyinstaller || goto failed
"%VACUBE_PYTHON%" -m PyInstaller --noconfirm --clean --onefile --windowed ^
    --workpath "%WORK%\work" --specpath "%WORK%" --distpath "%CD%\dist" ^
    --name Vacube --icon "%CD%\assets\vacube.ico" ^
    --add-data "%CD%\assets\vacube.ico;assets" ^
    --paths "%CD%" --exclude-module tkinter --exclude-module pkg_resources ^
    "%CD%\run_vacube.py" || goto failed
echo Build complete: dist\Vacube.exe
explorer "%CD%\dist"
pause
exit /b 0
:failed
echo Build failed. See the messages above.
pause
exit /b 1
