#!/bin/sh
# Assemble the Hugging Face Space folder from the repo: deploy/build_space.sh <out_dir>
set -e
OUT="$1"; ROOT="$(cd "$(dirname "$0")/.." && pwd)"
rm -rf "$OUT"; mkdir -p "$OUT/data"
cp "$ROOT"/deploy/space/app.py "$ROOT"/deploy/space/requirements.txt "$ROOT"/deploy/space/README.md "$OUT"/
cp -r "$ROOT"/app "$ROOT"/padhke_sunao "$OUT"/
cp -r "$ROOT"/data/kaggle_results "$OUT"/data/
find "$OUT" -name __pycache__ -type d -prune -exec rm -rf {} +
echo "space folder ready: $OUT ($(du -sh "$OUT" | cut -f1))"
