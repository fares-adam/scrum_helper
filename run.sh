#!/bin/bash

# Startup script for Scrum Helper

echo "Starting Scrum Helper..."

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "Warning: Ollama doesn't seem to be running. Please start it with: ollama serve"
fi

# Check if ClickHouse is running (optional)
if ! curl -s http://localhost:8123/ping > /dev/null 2>&1; then
    echo "Warning: ClickHouse doesn't seem to be running. RAG features will be limited."
    echo "Start it with: docker-compose up -d"
fi

# Create logs directory
mkdir -p logs

# Start the API
echo "Starting FastAPI server..."
python main.py
