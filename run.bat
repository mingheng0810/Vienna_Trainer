@echo off
chcp 65001 >nul
title Vienna Trim Trainer v0.6
cd /d "%~dp0"

echo ==========================================
echo   Vienna Trim Trainer v0.6
echo ==========================================
echo.

py -3.12 --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python 3.12 was not found.
    echo Please install Python 3.12 first.
    echo.
    pause
    exit /b 1
)

echo [OK] Python 3.12 detected.

py -3.12 -c "import pygame" >nul 2>&1
if errorlevel 1 (
    echo [INFO] pygame not found. Installing...
    py -3.12 -m pip install -r requirements.txt

    if errorlevel 1 (
        echo.
        echo [ERROR] pygame installation failed.
        pause
        exit /b 1
    )
)

echo [OK] pygame ready.
echo [START] Launching V6...
echo.

py -3.12 main.py

echo.
echo Program closed.
pause
