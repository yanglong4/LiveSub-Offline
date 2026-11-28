@echo off
cd /d "%~dp0."
title LiveSub-Offline - setup

where python >nul 2>nul
if errorlevel 1 (
    echo [X] Python not found. Install Python 3.10+ first:
    echo     https://www.python.org/downloads/
    pause
    exit /b 1
)

echo Creating virtual environment .venv ...
if not exist ".venv" python -m venv .venv
if errorlevel 1 ( echo [X] venv creation failed & pause & exit /b 1 )

echo Installing dependencies ...
".venv\Scripts\python.exe" -m pip install -q --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements-full.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
if errorlevel 1 ( echo [X] dependency install failed & pause & exit /b 1 )

echo.
echo Done. Models will be downloaded on first launch (~230 MB).
echo Double-click "start.bat" to run.
pause
