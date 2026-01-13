#!/bin/bash
# =============================================================================
# Code Repository Analyzer - Unix Run Script
# =============================================================================

echo "Code Repository Analyzer - Starting..."
echo

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed"
    echo "Please install Python 3.11+"
    exit 1
fi

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt --quiet

# Check if config exists
if [ ! -f "config/repo_config.yaml" ]; then
    echo
    echo "WARNING: Configuration file not found!"
    echo "Please copy config/repo_config.example.yaml to config/repo_config.yaml"
    echo "and fill in your GitLab repository details."
    echo
    cp config/repo_config.example.yaml config/repo_config.yaml 2>/dev/null
    echo "Created config/repo_config.yaml from example. Please edit it with your settings."
fi

# Start the server
echo
echo "Starting server at http://127.0.0.1:8000"
echo "API Documentation: http://127.0.0.1:8000/docs"
echo
echo "Press Ctrl+C to stop the server"
echo

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
