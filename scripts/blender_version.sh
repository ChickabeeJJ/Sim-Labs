#!/usr/bin/env bash
# Resolve the newest Blender 4.5 LTS tarball name; fall back to a pinned build if the
# index is unreachable (so a blip at download.blender.org never stops the robot).
set -uo pipefail
PIN="blender-4.5.17-linux-x64.tar.xz"
V=""
for u in https://download.blender.org/release/Blender4.5/ https://mirror.clarkson.edu/blender/release/Blender4.5/; do
  V=$(curl -fsSL --retry 3 --retry-delay 5 -A "Mozilla/5.0 sim-labs" "$u" 2>/dev/null | grep -oE 'blender-4\.5\.[0-9]+-linux-x64\.tar\.xz' | sort -V | tail -1)
  [ -n "$V" ] && break
done
[ -z "$V" ] && V="$PIN"
echo "tarball=$V" >> "$GITHUB_OUTPUT"
echo "tarball=$V"
