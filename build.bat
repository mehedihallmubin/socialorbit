@echo off
REM SocialOrbit - build the Windows .exe
REM Run this once on the PC where SocialOrbit will be used.
REM Needs Python 3.11+ installed with "Add Python to PATH" ticked.
title SocialOrbit - Build

python --version >nul 2>&1
if errorlevel 1 (
  echo Python is not installed or not on PATH.
  echo Install Python 3.11+ from https://www.python.org/downloads/
  echo and tick "Add Python to PATH" during setup.
  pause
  exit /b 1
)

echo Installing dependencies...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo pip install failed. Check your internet connection and try again.
  pause
  exit /b 1
)

echo Installing Chromium for Playwright (one time, a few minutes)...
python -m playwright install chromium
if errorlevel 1 (
  echo Chromium install failed. Check your internet connection and try again.
  pause
  exit /b 1
)

echo Building SocialOrbit.exe...
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --clean --onefile --name SocialOrbit --collect-all playwright --add-data "dashboard;dashboard" app.py
if errorlevel 1 (
  echo Build failed. Read the messages above.
  pause
  exit /b 1
)

echo.
echo Done. The program is at: dist\SocialOrbit.exe
echo Double-click it to start SocialOrbit.
pause
