#!/bin/bash

# Test Runner Script for Auto-SOW

set -e

echo "========================================"
echo "Running Auto-SOW Test Suite"
echo "========================================"
echo ""

# Activate virtual environment
if [ -d ".venv" ]; then
    source .venv/bin/activate
    echo "Virtual environment activated."
else
    echo "ERROR: Virtual environment not found. Run start.sh first."
    exit 1
fi

# Install test dependencies if needed
pip install pytest pytest-cov > /dev/null 2>&1

echo ""
echo "Running tests..."
echo ""

# Run tests with coverage
pytest \
    --verbose \
    --cov=app \
    --cov-report=html \
    --cov-report=term-missing \
    --tb=short \
    tests/

echo ""
echo "Test suite completed!"
echo "Coverage report generated in: htmlcov/index.html"
