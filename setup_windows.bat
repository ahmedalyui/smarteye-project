@echo off
rem SmartEye setup for Windows. Double-click this file.
rem Checks everything and installs what is missing. Safe to run again at any time.
cd /d "%~dp0"

set "PY="
py -3 --version >nul 2>&1 && set "PY=py -3"
if not defined PY python --version >nul 2>&1 && set "PY=python"
if defined PY goto have_python

echo Python is not installed.
where winget >nul 2>&1
if errorlevel 1 goto manual_python
set /p ANSWER="Install Python 3.12 now with winget? [Y/n] "
if /i "%ANSWER%"=="n" goto manual_python
winget install -e --id Python.Python.3.12 --accept-package-agreements
echo.
echo Python was installed. CLOSE this window and double-click setup_windows.bat again.
pause
exit /b 0

:manual_python
echo Download Python 3.12 from https://www.python.org/downloads/windows/
echo IMPORTANT: tick "Add python.exe to PATH" in the installer. Then run this file again.
pause
exit /b 1

:have_python
%PY% setup_env.py %*
set STATUS=%ERRORLEVEL%
echo.
pause
exit /b %STATUS%
