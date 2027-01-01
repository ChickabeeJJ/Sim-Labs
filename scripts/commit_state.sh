#!/usr/bin/env bash
# Commit robot state (posted slots, titles). Also keeps scheduled workflows alive.
set -uo pipefail
git config user.name "sim-labs-bot"
git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
git add state/ || true
git diff --cached --quiet && { echo "no state change"; exit 0; }
git commit -m "${1:-state update}" -q
B="${GITHUB_REF_NAME:-main}"
for i in 1 2 3 4 5 6; do
  if ! git pull --rebase -q origin "$B"; then
    # two runs added posts to the same file: keep both sides' records (losing one would make the
    # robot think that slot is still empty and post it twice)
    git rebase --abort 2>/dev/null || true
    mine=$(git rev-parse HEAD); base=$(git merge-base HEAD "origin/$B")
    git reset -q --hard "origin/$B"
    python3 "$(dirname "$0")/merge_state.py" "$base" "$mine" && git add state/
    git diff --cached --quiet || git commit -m "${1:-state update}" -q
  fi
  git push -q origin "HEAD:$B" && exit 0
  sleep $((i * 7))
done
echo "could not push state"; exit 1
