#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
EXT_DIR="$ROOT_DIR/chrome-extension"
DIST_DIR="$ROOT_DIR/dist"

VER="$(python3 -c "import json; print(json.load(open('$EXT_DIR/manifest.json'))['version'])")"
OUT_ZIP="$DIST_DIR/CSOROFLIX-chrome-extension-v${VER}.zip"

mkdir -p "$DIST_DIR"
rm -f "$OUT_ZIP"

cd "$EXT_DIR"
zip -rq "$OUT_ZIP" . \
  -x ".git/*" \
  -x "node_modules/*" \
  -x "*.map" \
  -x "store-assets/*" \
  -x "CHROMEWEBSTORE.md" \
  -x "README.md" \
  -x "*.md" \
  -x ".DS_Store" \
  -x "Thumbs.db" \
  -x "*.sh"

echo "Csomagolva: $OUT_ZIP ($(du -h "$OUT_ZIP" | cut -f1))"
