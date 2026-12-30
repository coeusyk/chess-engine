#!/bin/bash
# Is the run folder still what prepare_run.sh made? Every step calls it before it starts, a match also after its last game, and the judge before a verdict.
set -eu; cd "$(dirname "$0")"
sha256sum -c --quiet SHA256SUMS
[ "$(git -C repo rev-parse HEAD)" = "$(head -1 commits.txt)" ] || { echo "repo is not at the registration" >&2; exit 1; }
changes=$(git -C repo status --porcelain)  # a file that was added can hide a registered module, so it counts too
[ -z "$changes" ] || { echo "repo differs from the registration: $changes" >&2; exit 1; }
