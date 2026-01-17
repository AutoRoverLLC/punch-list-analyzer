#!/bin/bash
# Start AutoRover Punch List Analyzer with Claude Agent SDK

cd "$(dirname "$0")"

# Activate virtual environment
source venv/bin/activate

echo "Starting AutoRover Punch List Analyzer..."
echo "Using Claude Agent SDK for automatic image analysis"
echo "Open http://localhost:5000 in your browser"
echo ""

python app.py
