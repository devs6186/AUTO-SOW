#!/bin/bash

# Auto-SOW Startup Script

set -e

echo "========================================"
echo "Auto-SOW - Enterprise Meeting Documentation Agent"
echo "========================================"
echo ""

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv .venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source .venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install -q -r requirements.txt

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo ""
    echo "WARNING: .env file not found!"
    echo "Copying .env.example to .env..."
    cp .env.example .env
    echo ""
    echo "Please edit .env and add your GEMINI_API_KEY before running the application."
    echo ""
    exit 1
fi

# Check if API key is set
if grep -q "your-gemini-api-key" .env; then
    echo ""
    echo "WARNING: GEMINI_API_KEY not configured in .env file!"
    echo "Please edit .env and set your API key."
    echo ""
    exit 1
fi

# Create logs directory
mkdir -p logs

echo ""
echo "Starting Auto-SOW API server..."
echo "API will be available at: http://localhost:8000"
echo "API Documentation: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop the server."
echo ""

# Start the server
python main.py
