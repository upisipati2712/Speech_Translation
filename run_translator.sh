#!/bin/bash
# Quick launcher for Nova Sonic Translator

echo "🎤 Nova Sonic Translator"
echo "========================"
echo ""

# Set AWS credentials (replace with your actual credentials)
export AWS_ACCESS_KEY_ID=YOUR_ACCESS_KEY_HERE
export AWS_SECRET_ACCESS_KEY=YOUR_SECRET_KEY_HERE
export AWS_DEFAULT_REGION=us-west-2

# Run the translator
python3 basic_translator.py
