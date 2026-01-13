#!/bin/bash
# =============================================================================
# Code Repository Analyzer Frontend - Unix Run Script
# =============================================================================

echo "Code Repository Analyzer Frontend - Starting..."
echo

# Check if Node is installed
if ! command -v node &> /dev/null; then
    echo "ERROR: Node.js is not installed"
    echo "Please install Node.js from https://nodejs.org/"
    exit 1
fi

# Install dependencies if needed
if [ ! -d "node_modules" ]; then
    echo "Installing dependencies..."
    npm install
fi

echo
echo "Starting frontend at http://localhost:5173"
echo
echo "Make sure the backend is running at http://localhost:8000"
echo

npm run dev
