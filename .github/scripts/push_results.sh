#!/usr/bin/env bash
# Push this run's commit even when another workflow pushed first.
# Several workflows run at once and each regenerates the shared report files (REPORT.md,
# RUN_RECORDS.md, summary.json, figures). A plain `git pull --rebase` stops on those, and the
# push fails, losing the run's results. Here a conflicting hunk keeps this run's version
# (`-X theirs` replays our commit on top of the remote one); the shared report files are
# regenerated from all results afterwards (scripts/make_report.py, scripts/run_records.py).
set -u
for attempt in 1 2 3 4 5 6; do
  if git pull --rebase -X theirs --autostash; then
    if git push; then
      echo "pushed on attempt ${attempt}"
      exit 0
    fi
  else
    git rebase --abort 2>/dev/null || true
  fi
  sleep $((attempt * 15))
done
echo "could not push after 6 attempts" >&2
exit 1
