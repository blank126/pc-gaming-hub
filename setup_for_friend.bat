@echo off
title Gaming Hub Installer
echo ====================================================
echo   AI Smart PC Gaming Hub Installer
echo ====================================================
echo.

python --version > nul 2>&1
if errorlevel 1 (
    echo [0/4] Python not found. Installing Python automatically...
    winget install -e --id Python.Python.3.12 --silent --accept-package-agreements --accept-source-agreements
    echo.
    echo [NOTICE] Python installation finished!
    echo Please CLOSE this window and double-click [setup_for_friend.bat] ONE MORE TIME.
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
