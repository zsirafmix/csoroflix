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
APP_CODE="$(grep -m1 'versionCode' "$AND_DIR/app/build.gradle.kts" | sed -E 's/[^0-9]*([0-9]+).*/\1/')"
APP_VER="${APP_VER:-1.0.6}"
APP_CODE="${APP_CODE:-7}"
mkdir -p "$DIST_DIR"
APK_PATH="$DIST_DIR/CSOROFLIX-android-v${APP_VER}.apk"
cp "$AND_DIR/app/build/outputs/apk/debug/app-debug.apk" "$APK_PATH"

APK_SHA256="$(sha256sum "$APK_PATH" | awk '{print $1}')"
APK_FILE_ID="11Wyq4kluuB6VayIirSHSc6LqXZxC9hi9"
cat > "$DIST_DIR/csoroflix-update.json" << EOF
{
  "versionCode": ${APP_CODE},
  "versionName": "${APP_VER}",
  "apkFilename": "CSOROFLIX-android-v${APP_VER}.apk",
  "apkFileId": "${APK_FILE_ID}",
  "sha256": "${APK_SHA256}",
  "driveFolderId": "1sb6fTBsNjdBmaJqBX0ezabYxKYKdoADA",
  "changelog": "Távirányítós D-pad navigáció javítása: oldalsáv/tartalom elválasztása, Beállítások azonnali fókusz és véletlen billentyűzet-felugrás tiltása, filmadatlap gomb-léptetés javítása, valamint lejátszó felső sáv és Belső vezérlés elérése."
}
EOF

echo "=== 3. Elkészült Android APK (v${APP_VER}) és Drive frissítési leíró ==="
ls -lh "$APK_PATH" "$DIST_DIR/csoroflix-update.json"
