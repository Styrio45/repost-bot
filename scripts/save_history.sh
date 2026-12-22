#!/usr/bin/env bash
# GitHub side: save history/reports. Your PC may have pushed meanwhile: merge history and
# planned posts (never lose a post), then push.
git config user.name "repost-bot"
git config user.email "repost-bot@users.noreply.github.com"
saved=0
for i in 1 2 3 4 5; do
  git fetch -q origin main
  python scripts/merge_shared.py || true
  git add data reports docs/stats.json 2>/dev/null || true
  git add docs/data 2>/dev/null || true
  git diff --cached --quiet || git commit -q -m "Update post history $(date -u +%F)"
  git rebase -q -X theirs origin/main || { git rebase --abort; sleep $((i*5)); continue; }
  git push -q origin HEAD:main && { saved=1; break; }
  sleep $((i*5))
done
[ "$saved" = 1 ] || { echo "history NOT saved: push failed 5 times"; exit 1; }
