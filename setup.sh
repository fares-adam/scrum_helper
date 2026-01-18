#!/bin/bash

# Setup script for Scrum Helper

echo "Setting up Scrum Helper..."

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt

# Create logs directory
mkdir -p logs

# Create .env file if it doesn't exist
if [ ! -f ".env" ]; then
    echo "Creating .env file from .env.example..."
    cp .env.example .env
    echo "Please edit .env file with your configuration"
fi

# Check for Ollama
echo "Checking for Ollama..."
if command -v ollama &> /dev/null; then
    echo "Ollama is installed"
    if curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
        echo "Ollama is running"
    else
        echo "Ollama is not running. Start it with: ollama serve"
    fi
else
    echo "Ollama is not installed. Please install it from https://ollama.com"
fi

# Check for Docker (for ClickHouse)
echo "Checking for Docker..."
if command -v docker &> /dev/null; then
    echo "Docker is installed"
    if docker ps | grep -q clickhouse; then
        echo "ClickHouse container is running"
    else
        echo "ClickHouse container is not running. Start it with: docker-compose up -d"
    fi
else
    echo "Docker is not installed. ClickHouse will not be available."
fi

echo ""
echo "Setup complete!"
echo ""
echo "Next steps:"
echo "1. Edit .env file with your configuration"
echo "2. Edit config/system_context.yaml with your project context"
echo "3. Start Ollama: ollama serve"
echo "4. Start ClickHouse: docker-compose up -d"
echo "5. Run the application: ./run.sh or python main.py"
