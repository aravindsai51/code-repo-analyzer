@echo off
REM =============================================================================
REM Code Repository Analyzer - Windows Run Script
REM =============================================================================

echo Code Repository Analyzer - Starting...
echo.

REM Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python is not installed or not in PATH
    echo Please install Python 3.11+ from https://www.python.org/
    pause
    exit /b 1
)

REM Check if virtual environment exists
if not exist "venv" (
    echo Creating virtual environment...
    python -m venv venv
)

REM Activate virtual environment
call venv\Scripts\activate

REM Install dependencies
echo Installing dependencies...
pip install -r requirements.txt --quiet

REM Check if config exists
if not exist "config\repo_config.yaml" (
    echo.
    echo WARNING: Configuration file not found!
    echo Please copy config\repo_config.example.yaml to config\repo_config.yaml
    echo and fill in your GitLab repository details.
    echo.
    copy config\repo_config.example.yaml config\repo_config.yaml >nul 2>&1
    echo Created config\repo_config.yaml from example. Please edit it with your settings.
    pause
)

REM Start the server
echo.
echo Starting server at http://127.0.0.1:8000
echo API Documentation: http://127.0.0.1:8000/docs
echo.
echo Press Ctrl+C to stop the server
echo.

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
