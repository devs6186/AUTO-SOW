@echo off
REM Auto-SOW Startup Script for Windows

echo ========================================
echo Auto-SOW - Enterprise Meeting Documentation Agent
echo ========================================
echo.

REM Check if virtual environment exists
if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
)

REM Activate virtual environment
echo Activating virtual environment...
call .venv\Scripts\activate.bat

REM Install dependencies
echo Installing dependencies...
pip install -q -r requirements.txt

REM Check if .env file exists
if not exist ".env" (
    echo.
    echo WARNING: .env file not found!
    echo Copying .env.example to .env...
    copy .env.example .env
    echo.
    echo Please edit .env and add your GEMINI_API_KEY before running the application.
    echo.
    pause
    exit /b 1
)

REM Check if API key is set
findstr /C:"your-gemini-api-key" .env >nul
if %errorlevel% equ 0 (
    echo.
    echo WARNING: GEMINI_API_KEY not configured in .env file!
    echo Please edit .env and set your API key.
    echo.
    pause
    exit /b 1
)

REM Create logs directory
if not exist "logs" mkdir logs

echo.
echo Starting Auto-SOW API server...
echo API will be available at: http://localhost:8000
echo API Documentation: http://localhost:8000/docs
echo.
echo Press Ctrl+C to stop the server.
echo.

REM Start the server
python main.py
