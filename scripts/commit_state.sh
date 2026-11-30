#!/usr/bin/env bash
# Commit robot state (posted slots, titles). Also keeps scheduled workflows alive.
set -uo pipefail
git config user.name "sim-labs-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add state/ || true
git diff --cached --quiet && { echo "no state change"; exit 0; }
git commit -m "${1:-state update}" -q
for i in 1 2 3 4 5 6; do
  git pull --rebase -q origin "${GITHUB_REF_NAME:-main}" && git push -q origin "HEAD:${GITHUB_REF_NAME:-main}" && exit 0
  sleep $((i * 7))
done
echo "could not push state"; exit 1
