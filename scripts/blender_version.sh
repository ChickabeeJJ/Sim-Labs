#!/usr/bin/env bash
set -euo pipefail
V=$(curl -fsSL https://download.blender.org/release/Blender4.5/ | grep -oE 'blender-4\.5\.[0-9]+-linux-x64\.tar\.xz' | sort -V | tail -1)
echo "tarball=$V" >> "$GITHUB_OUTPUT"
