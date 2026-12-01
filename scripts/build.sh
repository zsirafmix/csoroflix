#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "=== 1. JavaScript szintaxis ellenőrzése ==="
if command -v node >/dev/null 2>&1; then
  for jsfile in webos-app/js/*.js admin/*.js; do
    node --check "$jsfile"
  done
  echo "Minden JS fájl szintaktikailag hibátlan."
else
  echo "Figyelem: node nem található, JS szintaxisellenőrzés kihagyva."
fi

echo "=== 2. Python tesztek és adatbázis-ellenőrzés ==="
python3 -m unittest discover -s tests -p "test_*.py" -v

echo "=== 3. Build ellenőrzés sikeres ==="
