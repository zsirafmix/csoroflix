#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
AND_DIR="$ROOT_DIR/android-app"
WWW_DIR="$AND_DIR/app/src/main/assets/www"
DIST_DIR="$ROOT_DIR/dist"

echo "=== 1. Webes alkalmazás szinkronizálása az Android assets/www mappába ==="
rm -rf "$WWW_DIR"
mkdir -p "$WWW_DIR"
cp -r "$ROOT_DIR/webos-app/"* "$WWW_DIR/"
rm -f "$WWW_DIR/appinfo.json"

echo "=== 2. Android egységtesztek és APK build futtatása ==="
if [ -d "/usr/lib/jvm/java-17-openjdk-amd64" ]; then
  export JAVA_HOME="/usr/lib/jvm/java-17-openjdk-amd64"
  export PATH="$JAVA_HOME/bin:$PATH"
fi
cd "$AND_DIR"
./gradlew testDebugUnitTest assembleDebug

APP_VER="$(grep -m1 'versionName' "$AND_DIR/app/build.gradle.kts" | sed -E 's/.*"([^"]+)".*/\1/')"
APP_VER="${APP_VER:-1.0.1}"
mkdir -p "$DIST_DIR"
cp "$AND_DIR/app/build/outputs/apk/debug/app-debug.apk" "$DIST_DIR/CSOROFLIX-android-v${APP_VER}.apk"

echo "=== 3. Elkészült Android APK (v${APP_VER}) ==="
ls -lh "$DIST_DIR/CSOROFLIX-android-v${APP_VER}.apk"
