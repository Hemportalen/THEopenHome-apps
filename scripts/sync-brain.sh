#!/usr/bin/env bash
# Copy THEaiBrain from the main THEsmartHome repository into the THEaiBrain app.
# The main repository is private, so the app carries its own copy of the brain.
set -euo pipefail
src="${1:?usage: sync-brain.sh /path/to/THEsmartHome}/THEaiBrain"
dst="$(cd "$(dirname "$0")/.." && pwd)/theaibrain/brain"
[ -f "$src/pyproject.toml" ] || { echo "Not found: $src" >&2; exit 1; }
rm -rf "$dst"
mkdir -p "$dst"
cp "$src/pyproject.toml" "$dst/"
cp -R "$src/theaibrain" "$dst/"
find "$dst" -name __pycache__ -type d -prune -exec rm -rf {} +
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$dst/theaibrain/__init__.py")
echo "Synced THEaiBrain $version: $src -> $dst"
grep -q "^version: \"$version\"" "$(dirname "$dst")/config.yaml" || echo "Raise version in theaibrain/config.yaml to \"$version\" and add a line to CHANGELOG.md"
