#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$ROOT_DIR/dist"
STAGE_DIR="$DIST_DIR/web-deploy"
VER="$(python3 -c "import json; print(json.load(open('$ROOT_DIR/webos-app/appinfo.json'))['version'])")"
OUT_ZIP="$DIST_DIR/CSOROFLIX-web-site-v${VER}.zip"

rm -rf "$STAGE_DIR" "$OUT_ZIP"
mkdir -p "$STAGE_DIR/database"

cp -r "$ROOT_DIR/webos-app/"* "$STAGE_DIR/"
cp "$ROOT_DIR/webos-app/.htaccess" "$STAGE_DIR/"
rm -f "$STAGE_DIR/appinfo.json"
cp -r "$ROOT_DIR/database/"* "$STAGE_DIR/database/"

cd "$STAGE_DIR"
zip -rq "$OUT_ZIP" .

echo "Web / PWA tárhely csomag elkészült: $OUT_ZIP ($(du -h "$OUT_ZIP" | cut -f1))"
