@echo off
cd /d "%~dp0"

echo.

python --version >nul 2>&1

if errorlevel 1 (
    pause
    exit /b 1
)

python --version
echo.

python -m pip install -r requirements.txt

if errorlevel 1 (
    echo.
    pause
    exit /b 1
)

echo.
echo.
echo http://localhost:5000
echo.

set FLASK_DEBUG=1
python backend/app.py

if errorlevel 1 (
    echo.
    echo.
    pause
    exit /b 1
)

pause
