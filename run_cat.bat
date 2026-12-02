@echo off
REM Starts the desktop cat with no console window. Installs PySide6 on first run.
setlocal
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py
%PY% -c "import PySide6" >nul 2>nul
if errorlevel 1 (
    echo Installing PySide6 (first run only, ~150 MB)...
    %PY% -m pip install --user -r requirements.txt
    if errorlevel 1 (
        echo.
        echo Could not install PySide6. Make sure Python 3.9+ is installed from python.org
        echo ^(tick "Add python.exe to PATH"^) and try again.
        pause
        exit /b 1
    )
)
if "%PY%"=="py" ( start "" pyw "%~dp0cat.py" ) else ( start "" pythonw "%~dp0cat.py" )
