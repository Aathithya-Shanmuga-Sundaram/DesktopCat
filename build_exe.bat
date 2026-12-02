@echo off
REM Optional: build a single DesktopCat.exe you can double-click (or put in shell:startup).
setlocal
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py
%PY% -m pip install --user -r requirements.txt pyinstaller || goto :err
%PY% -m PyInstaller --noconsole --onefile --name DesktopCat --add-data "skins;skins" cat.py || goto :err
echo.
echo Done: dist\DesktopCat.exe
pause
exit /b 0
:err
echo Build failed.
pause
exit /b 1
