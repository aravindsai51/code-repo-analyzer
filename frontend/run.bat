@echo off
REM =============================================================================
REM Code Repository Analyzer Frontend - Windows Run Script
REM =============================================================================

echo Code Repository Analyzer Frontend - Starting...
echo.

REM Check if Node is installed
node --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Node.js is not installed or not in PATH
    echo Please install Node.js from https://nodejs.org/
    pause
    exit /b 1
)

REM Install dependencies if node_modules doesn't exist
if not exist "node_modules" (
    echo Installing dependencies...
    call npm install
)

echo.
echo Starting frontend at http://localhost:5173
echo.
echo Make sure the backend is running at http://localhost:8000
echo.

npm run dev
