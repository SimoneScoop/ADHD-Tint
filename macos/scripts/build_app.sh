#!/bin/bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
if [ -x "/Library/Frameworks/Python.framework/Versions/3.9/bin/python3" ]; then
  PYTHON_BIN="/Library/Frameworks/Python.framework/Versions/3.9/bin/python3"
else
  PYTHON_BIN="$(command -v python3)"
fi
APP_NAME="ADHD-Tint"
APP_DIR="$PROJECT_DIR/dist/${APP_NAME}.app"
CONTENTS="$APP_DIR/Contents"
MACOS_DIR="$CONTENTS/MacOS"
RESOURCES="$CONTENTS/Resources"
BUILD_TMP="$PROJECT_DIR/build_tmp"

echo "==> 清理旧构建..."
rm -rf "$APP_DIR" "$BUILD_TMP"
mkdir -p "$MACOS_DIR" "$RESOURCES/src"

echo "==> 生成多分辨率 AppIcon.icns..."
arch -arm64 "$PYTHON_BIN" "$PROJECT_DIR/scripts/make_icon.py" "$RESOURCES/AppIcon.icns"

echo "==> 拷贝源码..."
cp "$PROJECT_DIR/src/"*.py "$RESOURCES/src/"

echo "==> 写入 Info.plist..."
cat > "$CONTENTS/Info.plist" << 'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleDevelopmentRegion</key>
    <string>zh_CN</string>
    <key>CFBundleExecutable</key>
    <string>ADHD-Tint</string>
    <key>CFBundleIconFile</key>
    <string>AppIcon</string>
    <key>CFBundleIdentifier</key>
    <string>io.simonescoop.adhdtint.mac</string>
    <key>CFBundleInfoDictionaryVersion</key>
    <string>6.0</string>
    <key>CFBundleName</key>
    <string>ADHD-Tint</string>
    <key>CFBundleDisplayName</key>
    <string>ADHD透卡 · ADHD-Tint</string>
    <key>CFBundlePackageType</key>
    <string>APPL</string>
    <key>CFBundleShortVersionString</key>
    <string>1.0.0</string>
    <key>CFBundleVersion</key>
    <string>1</string>
    <key>LSMinimumSystemVersion</key>
    <string>12.0</string>
    <key>LSUIElement</key>
    <true/>
    <key>NSHighResolutionCapable</key>
    <true/>
    <key>NSScreenCaptureUsageDescription</key>
    <string>ADHD透卡仅在本地内存中实时计算屏幕底层文档的垂直滚动像素，用于让彩色透卡 1:1 跟随文字滚动，不会录制、保存或上传任何画面。</string>
</dict>
</plist>
EOF

echo "==> 写入 arm64 启动脚本..."
cat > "$MACOS_DIR/$APP_NAME" << 'EOF'
#!/bin/bash
DIR="$(cd "$(dirname "$0")" && pwd)"
RESOURCES="$(cd "$DIR/../Resources" && pwd)"
export PYTHONDONTWRITEBYTECODE=1
if [ -x "/Library/Frameworks/Python.framework/Versions/3.9/bin/python3" ]; then
  PYTHON_BIN="/Library/Frameworks/Python.framework/Versions/3.9/bin/python3"
elif [ -x "/opt/homebrew/bin/python3" ]; then
  PYTHON_BIN="/opt/homebrew/bin/python3"
else
  PYTHON_BIN="$(command -v python3)"
fi
if [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = "1" ]; then
  exec arch -arm64 "$PYTHON_BIN" "$RESOURCES/src/app.py" "$@"
else
  exec "$PYTHON_BIN" "$RESOURCES/src/app.py" "$@"
fi
EOF
chmod +x "$MACOS_DIR/$APP_NAME"

echo "==> 执行 Ad-Hoc 本地签名（用于 macOS 稳定识别录屏权限）..."
codesign --force --deep --sign - --identifier io.simonescoop.adhdtint.mac "$APP_DIR"

rm -rf "$BUILD_TMP"
echo "✅ 打包完成: $APP_DIR"
