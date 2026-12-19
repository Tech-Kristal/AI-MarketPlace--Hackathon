
@echo off
title Synthetic Market - Setup
color 0B

echo ==========================================
echo       SYNTHETIC MARKET - SETUP
echo ==========================================
echo.

cd /d "%~dp0"

echo [1/4] Checking Python 3.12...
py -3.12 --version
if errorlevel 1 (
    echo ERROR: Python 3.12 is not installed.
    echo Install Python 3.12 and try again.
    pause
    exit /b 1
)

echo.
echo [2/4] Creating virtual environment...
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto error
) else (
    echo Virtual environment already exists.
)

echo.
echo [3/4] Updating pip...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto error

echo.
echo [4/4] Installing dependencies...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto error

echo.
echo ==========================================
echo       SETUP COMPLETED SUCCESSFULLY
echo ==========================================
echo.
echo You can now double-click run.bat
pause
exit /b 0

:error
echo.
echo SETUP FAILED. Check the error above.
pause
exit /b 1
