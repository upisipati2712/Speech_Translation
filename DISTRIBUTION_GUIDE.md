# Nova Sonic Translator - Distribution Guide

## For the Person Building the App

### Build the App

```bash
cd speech-translator
chmod +x build_macos_app.sh
./build_macos_app.sh
```

This creates:
- `dist/NovaSonicTranslator.app` - The standalone app
- `NovaSonicTranslator_Distribution.zip` - Complete package for sharing

### Share with Colleagues

Send them the ZIP file: `NovaSonicTranslator_Distribution.zip`

The ZIP contains:
- The app bundle
- README with instructions
- Quick start guide

---

## For Your Colleagues (Recipients)

### Installation Steps

1. **Download and Extract**
   - Unzip `NovaSonicTranslator_Distribution.zip`
   - Drag `NovaSonicTranslator.app` to Applications folder

2. **First Launch**
   - Right-click the app → "Open" (first time only)
   - Click "Open" in the security dialog
   - Grant microphone permissions when prompted

3. **Launch the App**
   - Open NovaSonicTranslator from Applications
   - On first launch, you'll see a welcome dialog asking to configure AWS credentials
   - Click "Yes" to configure, or click "No" to configure later

4. **Configure AWS Credentials** (One-time setup)
   
   The app will show a configuration dialog where you can enter:
   - AWS Access Key ID
   - AWS Secret Access Key
   - AWS Region (us-west-2 recommended)
   
   Click "Save" to store credentials for this session.
   
   Alternatively, you can configure via Terminal:
   ```bash
   export AWS_ACCESS_KEY_ID=your_access_key_here
   export AWS_SECRET_ACCESS_KEY=your_secret_key_here
   export AWS_DEFAULT_REGION=us-west-2
   ```

5. **Start Translating**
   - Select target language
   - Click "Start Translation"
   - Speak in English
   - Hear translation in headphones
   
   If credentials aren't configured, the app will prompt you to configure them.

### Requirements

- macOS 10.13 or later
- AWS account with Bedrock access
- Nova Sonic model enabled
- Headphones (required to prevent echo)
- Internet connection

### Troubleshooting

**App won't open:**
- Right-click → Open (don't double-click first time)
- System Preferences → Security & Privacy → Allow

**No audio:**
- Check headphones are connected
- Verify system volume
- Check microphone permissions

**No translation:**
- Verify AWS credentials: `aws sts get-caller-identity`
- Check internet connection
- Ensure Nova Sonic is available in your region

**Echo/repetition:**
- Always use headphones
- Never use speakers

### Support

Contact your AWS administrator for:
- AWS credentials
- Bedrock access
- Nova Sonic model enablement

---

## Technical Details

### What's Included

The app bundles:
- Python runtime
- All dependencies (PyAudio, AWS SDK, etc.)
- Translation engine
- GUI interface

### No Installation Required

Recipients don't need to install:
- Python
- pip packages
- Command-line tools

Everything is self-contained in the .app bundle.

### Security

- App is not code-signed (may show security warning)
- AWS credentials stored in user's environment
- No data is collected or transmitted except to AWS

### Performance

- First translation: ~800-1200ms latency
- Subsequent translations: ~600-900ms latency
- Requires stable internet connection
- Audio quality: 24kHz, 16-bit, mono

### Limitations

- macOS only (Intel and Apple Silicon)
- Requires AWS credentials
- Internet connection required
- English input only
- One language at a time
