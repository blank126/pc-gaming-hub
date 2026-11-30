@echo off
title Gaming Hub Installer
echo ====================================================
echo   AI Smart PC Gaming Hub Installer
echo ====================================================
echo.

python --version > nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python is not installed. Please install Python first.
    pause
    exit /b
)

echo [1/4] Creating virtual environment (venv)...
if not exist "venv" (
    python -m venv venv
)

echo [2/4] Installing required packages...
call venv\Scripts\activate.bat
python -m pip install --upgrade pip > nul
pip install -r requirements.txt

echo.
echo [3/4] Gemini API Key Setup
if not exist ".env" (
    set /p USER_KEY=Paste your GEMINI_API_KEY and press Enter: 
    echo GEMINI_API_KEY=%USER_KEY%> .env
    echo .env file created!
) else (
    echo Existing .env file found.
)

echo.
echo [4/4] Creating Desktop Shortcut...
python create_shortcut.py

echo.
echo ====================================================
echo   DONE! Double-click [Gaming Hub] on your Desktop!
echo ====================================================
pause
