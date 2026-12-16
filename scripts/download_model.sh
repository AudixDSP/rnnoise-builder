#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"

DEST_DIR="${1:-$ROOT_DIR/upstream/src}"

echo "=== RNNoise Pretrained Weights Downloader ==="
echo "Target destination: $DEST_DIR"

python3 "$SCRIPT_DIR/download_model.py" --dest "$DEST_DIR"
