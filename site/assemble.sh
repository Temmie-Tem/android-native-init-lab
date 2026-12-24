#!/bin/sh
# Usage: site/assemble.sh OUTPUT_DIR  Copy the page and the pictures it uses.
set -eu
cd "$(dirname "$0")/.."
out=$1
mkdir -p "$out/assets"
cp site/index.html "$out/"
while read -r name source; do
	cp "docs/images/$source" "$out/assets/$name"
done <<'LIST'
s22-boot.mp4 s22plus-native-runtime/05-boot-to-native-hud.mp4
s22-first-frame.jpg s22plus-native-runtime/03-first-native-frame.jpg
s22-corrupt.jpg s22plus-display/03-p353-pattern-corruption.jpg
s22-clean.jpg s22plus-display/06-p359-cached-pattern.jpg
a90-debian.jpg a90/01-debian-pid1-appliance.jpg
a90-doom.jpg a90/06-doom-native-runtime.jpg
LIST
for name in $(grep -oE 'assets/[a-z0-9.-]+' site/index.html | sort -u); do
	test -f "$out/$name" || { echo "missing $name" >&2; exit 1; }
done
