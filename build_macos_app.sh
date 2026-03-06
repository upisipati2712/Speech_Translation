#!/bin/bash
# Build standalone macOS app for Nova Sonic Translator
# Creates a distributable .app bundle

echo "================================================"
echo "Building Nova Sonic Translator App"
echo "================================================"
echo ""

# Check if running on macOS
if [[ "$OSTYPE" != "darwin"* ]]; then
    echo "❌ Error: This script must be run on macOS"
    exit 1
fi

# Install PyInstaller
echo "📦 Installing PyInstaller..."
pip3 install pyinstaller pillow

# Create app icon
echo "🎨 Creating app icon..."
python3 - << 'EOF'
from PIL import Image, ImageDraw
size = 512
img = Image.new('RGB', (size, size), color='#4CAF50')
draw = ImageDraw.Draw(img)
mic_color = 'white'
draw.ellipse([180, 150, 332, 280], fill=mic_color)
draw.rectangle([230, 280, 282, 350], fill=mic_color)
draw.rectangle([200, 350, 312, 370], fill=mic_color)
draw.rectangle([246, 370, 266, 420], fill=mic_color)
img.save('app_icon.png')
EOF

# Convert to ICNS
if command -v sips &> /dev/null && command -v iconutil &> /dev/null; then
    mkdir -p app_icon.iconset
    sips -z 16 16 app_icon.png --out app_icon.iconset/icon_16x16.png 2>/dev/null
    sips -z 32 32 app_icon.png --out app_icon.iconset/icon_32x32.png 2>/dev/null
    sips -z 128 128 app_icon.png --out app_icon.iconset/icon_128x128.png 2>/dev/null
    sips -z 256 256 app_icon.png --out app_icon.iconset/icon_256x256.png 2>/dev/null
    sips -z 512 512 app_icon.png --out app_icon.iconset/icon_512x512.png 2>/dev/null
    iconutil -c icns app_icon.iconset 2>/dev/null
    rm -rf app_icon.iconset app_icon.png
fi

# Build the app
echo ""
echo "🔨 Building application..."
pyinstaller --clean --noconfirm \
    --name="NovaSonicTranslator" \
    --windowed \
    --onefile \
    --icon=app_icon.icns \
    --osx-bundle-identifier=com.novasonic.translator \
    --hidden-import=pyaudio \
    --hidden-import=wave \
    --hidden-import=tkinter \
    --hidden-import=PIL \
    --hidden-import=queue \
    --hidden-import=aws_sdk_bedrock_runtime \
    --hidden-import=smithy_aws_core \
    --collect-all=aws_sdk_bedrock_runtime \
    --collect-all=smithy_aws_core \
    translator_gui_clean.py

# Check if build was successful
if [ -d "dist/NovaSonicTranslator.app" ]; then
    echo ""
    echo "================================================"
    echo "✅ Build successful!"
    echo "================================================"
    echo ""
    
    # Create distribution package
    echo "📦 Creating distribution package..."
    DIST_DIR="NovaSonicTranslator_Distribution"
    rm -rf "$DIST_DIR"
    mkdir -p "$DIST_DIR"
    
    # Copy app
    cp -r dist/NovaSonicTranslator.app "$DIST_DIR/"
    
    # Create README for distribution
    cat > "$DIST_DIR/README.txt" << 'README_EOF'
Nova Sonic Translator
=====================

INSTALLATION
------------
1. Drag NovaSonicTranslator.app to your Applications folder
2. Double-click to run

FIRST TIME SETUP
-----------------
1. When you first open the app, macOS may show a security warning
   - Right-click the app and select "Open"
   - Click "Open" in the dialog

2. Grant microphone permissions when prompted

3. Configure AWS credentials:
   The app will show a welcome dialog on first launch.
   Click "Yes" to configure AWS credentials in the app.
   
   Enter your:
   - AWS Access Key ID
   - AWS Secret Access Key
   - AWS Region (us-west-2 recommended)
   
   Click "Save" to store credentials.
   
   You can also configure later using the "Configure AWS" button.

USAGE
-----
1. Launch the app
2. Configure AWS credentials if not already done
3. Select target language (Spanish, French, German, etc.)
4. Select AWS region (us-west-2 or us-east-1)
5. Click "Start Translation"
6. Speak in English
7. Hear the translation in your headphones
8. Click "Stop" when done

IMPORTANT
---------
- USE HEADPHONES to prevent echo feedback
- Speak clearly and at normal pace
- Ensure stable internet connection
- AWS credentials must be configured

REQUIREMENTS
------------
- macOS 10.13 or later
- AWS account with Bedrock access
- Nova Sonic model enabled in your region
- Microphone access
- Internet connection

TROUBLESHOOTING
---------------
No audio output:
  - Check headphones are connected
  - Verify system volume
  - Check microphone permissions

Translation not working:
  - Verify AWS credentials: aws sts get-caller-identity
  - Check internet connection
  - Ensure Nova Sonic is available in your region

Echo/repetition:
  - Always use headphones
  - Don't use speakers

For support, contact your AWS administrator.
README_EOF
    
    # Create a quick start guide
    cat > "$DIST_DIR/QUICK_START.txt" << 'QUICK_EOF'
QUICK START GUIDE
=================

1. INSTALL
   Drag NovaSonicTranslator.app to Applications folder

2. FIRST LAUNCH
   - Right-click app → Open (first time only)
   - Grant microphone permissions

3. CONFIGURE AWS (one-time)
   The app will show a configuration dialog.
   
   Enter your credentials:
   - Access Key ID: [your key]
   - Secret Access Key: [your secret]
   - Region: us-west-2
   
   Click "Save"
   
   You can also use the "Configure AWS" button anytime.

4. RUN
   - Select language
   - Click "Start Translation"
   - Speak English
   - Hear translation

REMEMBER: Use headphones to prevent echo!
QUICK_EOF
    
    # Create ZIP for distribution
    echo "📦 Creating ZIP archive..."
    zip -r "${DIST_DIR}.zip" "$DIST_DIR" > /dev/null
    
    echo ""
    echo "📱 App: $(pwd)/dist/NovaSonicTranslator.app"
    echo "📦 Distribution: $(pwd)/${DIST_DIR}.zip"
    echo ""
    echo "🚀 To test locally:"
    echo "   open dist/NovaSonicTranslator.app"
    echo ""
    echo "📤 To share with colleagues:"
    echo "   Send them: ${DIST_DIR}.zip"
    echo ""
else
    echo ""
    echo "❌ Build failed"
    exit 1
fi
