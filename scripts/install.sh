#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
DEFAULT_IPK="$DIST_DIR/hu.giraffecinema.tv_1.0.0_all.ipk"

DEVICE_NAME="${1:-lgtv}"
IPK_PATH="${2:-$DEFAULT_IPK}"
TV_IP="${3:-192.168.0.39}"
SSH_KEY="${4:-$HOME/.ssh/lgtv_webos_rsa}"

if [ ! -f "$IPK_PATH" ]; then
  echo "Az IPK fájl még nem létezik ($IPK_PATH). Csomagolás indítása..."
  "$ROOT_DIR/scripts/package.sh"
fi

ARES_INSTALL=""
ARES_LAUNCH=""
if command -v ares-install >/dev/null 2>&1; then
  ARES_INSTALL="ares-install"
  ARES_LAUNCH="ares-launch"
elif [ -x "/home/zsiraf/.gemini/antigravity/scratch/giraffe-webos/node_modules/.bin/ares-install" ]; then
  ARES_BIN_DIR="/home/zsiraf/.gemini/antigravity/scratch/giraffe-webos/node_modules/.bin"
  ARES_INSTALL="$ARES_BIN_DIR/ares-install"
  ARES_LAUNCH="$ARES_BIN_DIR/ares-launch"
fi

APP_ID="hu.giraffecinema.tv"
if [[ "$IPK_PATH" == *"compattest"* ]]; then
  APP_ID="hu.giraffecinema.compattest"
fi

echo "=== Telepítés az LG webOS TV-re ($APP_ID) ==="
if [ -n "$ARES_INSTALL" ] && "$ARES_INSTALL" --device "$DEVICE_NAME" "$IPK_PATH" 2>/dev/null; then
  echo "Telepítve ares-install segítségével."
elif [ -f "$SSH_KEY" ]; then
  echo "Közvetlen webOS Developer Mode SSH telepítés ($TV_IP)..."
  BNAME="$(basename "$IPK_PATH")"
  SSH_OPTS=(-i "$SSH_KEY" -p 9922 -o ConnectTimeout=8 -o StrictHostKeyChecking=no -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedKeyTypes=+ssh-rsa "prisoner@$TV_IP")
  cat "$IPK_PATH" | ssh "${SSH_OPTS[@]}" "cat > /media/developer/temp/$BNAME"
  ssh "${SSH_OPTS[@]}" "(sleep 8) | /usr/bin/luna-send-pub -i -f 'luna://com.webos.appInstallService/dev/install' '{\"id\":\"$APP_ID\",\"ipkUrl\":\"/media/developer/temp/$BNAME\",\"subscribe\":true}'" | grep -E '"state"|"errorText"|"statusValue"' || true
  ssh "${SSH_OPTS[@]}" "rm -f /media/developer/temp/$BNAME" || true
else
  echo "HIBA: sem az ares-install, sem az SSH kulcs ($SSH_KEY) nem használható."
  exit 1
fi

echo "=== Alkalmazás indítása ($APP_ID) ==="
if [ -n "$ARES_LAUNCH" ]; then
  "$ARES_LAUNCH" --device "$DEVICE_NAME" "$APP_ID" || true
elif [ -f "$SSH_KEY" ]; then
  ssh -i "$SSH_KEY" -p 9922 -o StrictHostKeyChecking=no -o HostKeyAlgorithms=+ssh-rsa -o PubkeyAcceptedKeyTypes=+ssh-rsa "prisoner@$TV_IP" "/usr/bin/luna-send-pub -n 1 'luna://com.webos.applicationManager/launch' '{\"id\":\"$APP_ID\"}'" || true
fi
echo "Kész!"
