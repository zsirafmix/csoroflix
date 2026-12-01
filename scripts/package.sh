#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
mkdir -p "$DIST_DIR"

find_ares_package() {
  if command -v ares-package >/dev/null 2>&1; then
    command -v ares-package
    return 0
  fi
  local local_bin="/home/zsiraf/.gemini/antigravity/scratch/giraffe-webos/node_modules/.bin/ares-package"
  if [ -x "$local_bin" ]; then
    echo "$local_bin"
    return 0
  fi
  if [ -x "$ROOT_DIR/node_modules/.bin/ares-package" ]; then
    echo "$ROOT_DIR/node_modules/.bin/ares-package"
    return 0
  fi
  return 1
}

ARES_PKG="$(find_ares_package || true)"
if [ -z "$ARES_PKG" ]; then
  echo "HIBA: Az ares-package eszköz nem található."
  echo "Telepítse Ubuntu Linuxon: npm install -g @webosose/ares-cli"
  exit 1
fi

echo "Használt csomagoló: $ARES_PKG"
echo "=== 1. Giraffe Cinema IPK csomagolása ==="
"$ARES_PKG" -o "$DIST_DIR" "$ROOT_DIR/webos-app"

echo "=== 2. Videa Kompatibilitási Teszt IPK csomagolása ==="
"$ARES_PKG" -o "$DIST_DIR" "$ROOT_DIR/player-compat-test"

echo "=== Elkészült IPK fájlok ==="
ls -lh "$DIST_DIR"/*.ipk
