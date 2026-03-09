@echo off
REM Test Runner Script for Auto-SOW

echo ========================================
echo Running Auto-SOW Test Suite
echo ========================================
echo.

REM Activate virtual environment
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
    echo Virtual environment activated.
) else (
    echo ERROR: Virtual environment not found. Run start.bat first.
    pause
    exit /b 1
)

REM Install test dependencies if needed
pip install pytest pytest-cov > nul 2>&1

echo.
echo Running tests...
echo.

REM Run tests with coverage
pytest --verbose --cov=app --cov-report=html --cov-report=term-missing --tb=short tests/

echo.
echo Test suite completed!
echo Coverage report generated in: htmlcov\index.html
echo.

pause
