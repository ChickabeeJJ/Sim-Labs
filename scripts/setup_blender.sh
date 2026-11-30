#!/usr/bin/env bash
# Installs the newest Blender 4.5 LTS build into ~/blender (cached by the workflow).
set -euo pipefail
sudo apt-get update -qq
sudo apt-get install -y -qq ffmpeg libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libxkbcommon0 libsm6 libegl1 >/dev/null
if [ -x "$HOME/blender/blender" ]; then echo "blender cached"; exit 0; fi
V="${BLENDER_TARBALL:-}"
if [ -z "$V" ]; then
  V=$(curl -fsSL https://download.blender.org/release/Blender4.5/ | grep -oE 'blender-4\.5\.[0-9]+-linux-x64\.tar\.xz' | sort -V | tail -1)
fi
echo "downloading $V"
curl -fsSL "https://download.blender.org/release/Blender4.5/$V" -o /tmp/blender.tar.xz
mkdir -p "$HOME/blender"
tar -xJf /tmp/blender.tar.xz -C "$HOME/blender" --strip-components=1
"$HOME/blender/blender" --version | head -1
