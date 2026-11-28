@echo off
cd /d "%~dp0."

if exist ".venv\Scripts\pythonw.exe" (
    start "" ".venv\Scripts\pythonw.exe" potsub.py --font-size 28 --bottom 88
    exit /b 0
)
if exist ".venv312\Scripts\pythonw.exe" (
    start "" ".venv312\Scripts\pythonw.exe" potsub.py --font-size 28 --bottom 88
    exit /b 0
)

where pythonw >nul 2>nul
if errorlevel 1 (
    echo [X] No environment found. Run setup.bat first.
    pause
    exit /b 1
)
start "" pythonw potsub.py --font-size 28 --bottom 88
