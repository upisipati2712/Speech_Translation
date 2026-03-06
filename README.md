# Nova Sonic Speech-to-Speech Translator

Real-time speech translation using Amazon Nova 2 Sonic model with bidirectional language support.

## Features

- 🎤 **Real-time Translation**: Speak and hear translations instantly
- 🌍 **7 Languages**: English, Spanish, French, German, Italian, Portuguese, Hindi
- ↔️ **Bidirectional**: Translate from any language to any language
- 🎧 **Audio Output**: High-quality speech synthesis
- 💾 **Audio Recording**: Save translations as WAV files
- 🖥️ **GUI Application**: Easy-to-use graphical interface
- ⚙️ **AWS Configuration**: Built-in credential management

## Requirements

- Python 3.8+
- AWS Account with Bedrock access
- Amazon Nova 2 Sonic model enabled in your region
- Microphone and headphones

## Installation

1. Clone the repository:
```bash
git clone <your-repo-url>
cd speech-translator
```

2. Install dependencies:
```bash
pip3 install -r requirements.txt
```

3. Configure AWS credentials:
```bash
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
export AWS_DEFAULT_REGION=us-west-2
```

## Usage

### GUI Application

```bash
python3 translator_gui_clean.py
```

### Command Line

```bash
python3 basic_translator.py
```

Or use the convenience script:
```bash
./run_translator.sh
```

## Building Standalone App (macOS)

```bash
./build_macos_app.sh
```

This creates:
- `dist/NovaSonicTranslator.app` - Standalone application
- `NovaSonicTranslator_Distribution.zip` - Distribution package

## Configuration

### AWS Credentials

You can configure AWS credentials in three ways:

1. **GUI Dialog**: Click "Configure AWS" button in the application
2. **Environment Variables**: Set `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_DEFAULT_REGION`
3. **AWS CLI**: Run `aws configure`

### Supported Regions

- us-west-2 (recommended)
- us-east-1

## How It Works

1. Select source and target languages
2. Click "Start Translation"
3. Speak in the source language
4. Hear the translation in your headphones
5. Click "Stop" when done

## Important Notes

- **Use headphones** to prevent echo feedback
- Speak clearly in the source language
- Ensure stable internet connection
- Audio files are saved to your home directory (`~/translation_*.wav`)

## Files

- `translator_gui_clean.py` - Main GUI application
- `basic_translator.py` - Command-line version
- `build_macos_app.sh` - Build script for macOS app
- `requirements.txt` - Python dependencies
- `run_translator.sh` - Quick launch script

## Troubleshooting

### No audio output
- Check headphones are connected
- Verify system volume
- Check microphone permissions

### Translation not working
- Verify AWS credentials: `aws sts get-caller-identity`
- Check internet connection
- Ensure Nova Sonic is available in your region

### Echo/repetition
- Always use headphones
- Don't use speakers

## License

MIT License - See LICENSE file for details

## Contributing

Contributions are welcome! Please feel free to submit a Pull Request.

## Support

For issues and questions, please open an issue on GitHub.
