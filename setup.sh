#!/bin/bash
# Setup script for Medical Reception Chatbot

echo "==================================="
echo "Medical Chatbot - Quick Setup"
echo "==================================="
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is not installed. Please install Python 3.10 or higher."
    exit 1
fi

echo "✓ Python found: $(python3 --version)"
echo ""

# Create virtual environment
if [ ! -d "venv" ]; then
    echo "Creating virtual environment..."
    python3 -m venv venv
    echo "✓ Virtual environment created"
else
    echo "✓ Virtual environment already exists"
fi
echo ""

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate
echo "✓ Virtual environment activated"
echo ""

# Install dependencies
echo "Installing dependencies..."
pip install --upgrade pip
pip install -r requirements.txt
echo "✓ Dependencies installed"
echo ""

# Check if .env file exists
if [ ! -f ".env" ]; then
    echo "⚠ .env file not found!"
    echo "Creating .env from .env.example..."
    cp .env.example .env
    echo "✓ .env file created"
    echo ""
    echo "IMPORTANT: Please edit .env and add your:"
    echo "  - MongoDB connection string"
    echo "  - Encryption key (generate with: python -c \"from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())\")"
    echo "  - Flask secret key"
    echo ""
    read -p "Press Enter when you've configured .env..."
else
    echo "✓ .env file exists"
fi
echo ""

# Test Python imports
echo "Testing Python imports..."
python3 -c "from backend.config import Config; print('✓ Config module OK')" 2>/dev/null || echo "⚠ Config module issue - check .env file"
echo ""

echo "==================================="
echo "Setup complete!"
echo "==================================="
echo ""
echo "To start the application:"
echo "  1. Make sure .env is configured"
echo "  2. Run: python app.py"
echo "  3. Open: http://localhost:5000"
echo ""
echo "For development mode:"
echo "  pip install -r requirements-dev.txt"
echo ""
