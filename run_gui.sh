#!/bin/bash
# Launch Nova Sonic Translator GUI

echo "🎤 Starting Nova Sonic Translator..."

# Set AWS credentials (replace with your actual credentials)
export AWS_ACCESS_KEY_ID=YOUR_ACCESS_KEY_HERE
export AWS_SECRET_ACCESS_KEY=YOUR_SECRET_KEY_HERE
export AWS_DEFAULT_REGION=us-west-2

# Run the GUI
python3 translator_gui_clean.py
