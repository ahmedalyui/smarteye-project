@echo off
rem SmartEye menu for Windows. Double-click this file.
cd /d "%~dp0"
if exist "laptop\.venv\Scripts\python.exe" goto run
echo SmartEye is not installed yet - starting the setup first.
call setup_windows.bat
if not exist "laptop\.venv\Scripts\python.exe" exit /b 1
:run
"laptop\.venv\Scripts\python.exe" launcher.py
pause
