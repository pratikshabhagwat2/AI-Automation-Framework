@echo off
echo =============================================
echo   AI Text Optimizer - Setup
echo =============================================
echo.

python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.11+ from python.org
    pause
    exit /b 1
)

echo [1/3] Creating virtual environment...
python -m venv venv
if errorlevel 1 (
    echo ERROR: Failed to create virtual environment.
    pause
    exit /b 1
)

echo [2/3] Activating and installing dependencies...
call venv\Scripts\activate.bat
pip install --upgrade pip --quiet
pip install -r requirements.txt

echo [3/3] Done!
echo.
echo NEXT STEP: Open config.json and paste your Anthropic API key.
echo Then run:  run.bat
echo.
pause
