
@echo off
title Synthetic Market
color 0A

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo ERROR: Environment not found.
    echo Please run setup.bat first.
    pause
    exit /b 1
)

if not exist "gui_main.py" (
    echo ERROR: gui_main.py not found.
    pause
    exit /b 1
)

echo Starting Synthetic Market...
echo.

".venv\Scripts\python.exe" gui_main.py

if errorlevel 1 (
    echo.
    echo Application exited with an error.
    pause
)
