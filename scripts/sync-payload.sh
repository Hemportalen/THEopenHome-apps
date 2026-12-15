#!/usr/bin/env bash
# Copy "Home Assistant/config" from the main THEopenHome repository into the setup app.
set -euo pipefail
src="${1:?usage: sync-payload.sh /path/to/THEopenHome}/Home Assistant/config"
dst="$(cd "$(dirname "$0")/.." && pwd)/theopenhome_setup/rootfs/usr/share/theopenhome/config"
[ -d "$src" ] || { echo "Not found: $src" >&2; exit 1; }
rm -rf "$dst"
mkdir -p "$dst"
cp -R "$src/." "$dst/"
echo "Synced $src -> $dst"
