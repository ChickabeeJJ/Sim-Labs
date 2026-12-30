#!/usr/bin/env bash
# Installs the newest Blender 4.5 LTS build into ~/blender (cached by the workflow).
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y -qq ffmpeg libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libxkbcommon0 libsm6 libegl1 >/dev/null
if [ -x "$HOME/blender/blender" ]; then echo "blender cached"; exit 0; fi
V="${BLENDER_TARBALL:-}"
if [ -z "$V" ]; then
  V=$(curl -fsSL --retry 3 -A "Mozilla/5.0 sim-labs" https://download.blender.org/release/Blender4.5/ | grep -oE 'blender-4\.5\.[0-9]+-linux-x64\.tar\.xz' | sort -V | tail -1 || true)
  V="${V:-blender-4.5.17-linux-x64.tar.xz}"
fi
echo "downloading $V"
ok=0
for m in https://download.blender.org/release https://mirror.clarkson.edu/blender/release https://ftp.halifax.rwth-aachen.de/blender/release; do
  if curl -fsSL --connect-timeout 20 --max-time 180 --retry 2 --retry-delay 5 -A "Mozilla/5.0 sim-labs" "$m/Blender4.5/$V" -o /tmp/blender.tar.xz; then ok=1; break; fi
done
[ "$ok" = 1 ] || { echo "blender download failed"; exit 1; }
mkdir -p "$HOME/blender"
tar -xJf /tmp/blender.tar.xz -C "$HOME/blender" --strip-components=1
"$HOME/blender/blender" --version | head -1
